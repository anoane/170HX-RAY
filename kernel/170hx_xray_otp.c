// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
/*
 * Hardware-inert sealed OTP executor contract.
 *
 * This module is excluded from the ordinary ``all`` build and is available
 * only through the explicit ``otp-contract`` target.  It owns no PCI function,
 * maps no BAR, defines no MMIO address and cannot issue a fuse command.  It
 * exists to make the future UAPI and fail-closed state boundary reviewable
 * before any hardware backend is considered.
 */
#include <linux/errno.h>
#include <linux/fcntl.h>
#include <linux/file.h>
#include <linux/fs.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/random.h>
#include <linux/shmem_fs.h>
#include <linux/slab.h>
#include <linux/timekeeping.h>
#include <linux/uaccess.h>

#include "170hx_xray_otp_model.h"
#include "170hx_xray_otp_policy.h"
#include "170hx_xray_otp_uapi.h"

#if XRAY_OTP_REAL_HW_SUPPORTED
#error "Contract-only executor must never compile with hardware support"
#endif

struct xray_otp_contract_session {
	struct mutex lock;
	struct xray_otp_policy_ctx policy;
	struct xray_otp_capsule_binding binding;
	struct xray_otp_sha256 journal_head_sha256;
	const void *capsule_bytes;
	const void *signatures_bytes;
	int last_status;
};

static u64 xray_otp_nonzero_random_u64(void)
{
	u64 value;

	do {
		value = get_random_u64();
	} while (!value);
	return value;
}

static int xray_otp_contract_open(struct inode *inode, struct file *file)
{
	struct xray_otp_contract_session *session;
	int ret;

	session = kzalloc(sizeof(*session), GFP_KERNEL);
	if (!session)
		return -ENOMEM;
	mutex_init(&session->lock);
	ret = xray_otp_policy_init(&session->policy,
				   xray_otp_nonzero_random_u64(),
				   xray_otp_nonzero_random_u64());
	if (ret) {
		kfree(session);
		return ret;
	}
	file->private_data = session;
	return 0;
}

static int xray_otp_contract_release(struct inode *inode, struct file *file)
{
	struct xray_otp_contract_session *session = file->private_data;

	if (session) {
		/* A future executor must durably poison before release once setup
		 * begins.  The contract module can never enter that state. */
		WARN_ON_ONCE(session->policy.setup_started ||
			     session->policy.attempt_consumed);
		kvfree(session->capsule_bytes);
		kvfree(session->signatures_bytes);
		kfree(session);
	}
	return 0;
}

static long xray_otp_get_caps(void __user *argument)
{
	struct xray_otp_caps caps = {
		.abi_version = XRAY_OTP_ABI_VERSION,
		.struct_size = sizeof(caps),
		.capabilities = XRAY_OTP_CAP_CONTRACT_ONLY |
				XRAY_OTP_CAP_SEALED_MEMFD |
				XRAY_OTP_CAP_TYPED_PLANES,
		.real_hardware_supported = 0,
		.max_capsule_bytes = XRAY_OTP_MAX_CAPSULE_BYTES,
		.max_signature_bytes = XRAY_OTP_MAX_SIGNATURE_BYTES,
	};
	unsigned int plane;

	for (plane = XRAY_OTP_PLANE_FF_APPEND; plane <= XRAY_OTP_PLANE_VBIOS;
	     ++plane)
		caps.plane_maximum_supported_stage[plane] =
			xray_otp_plane_maximum_supported_stage(plane);
	return copy_to_user(argument, &caps, sizeof(caps)) ? -EFAULT : 0;
}

static int xray_otp_copy_abi_header(void __user *argument, u32 expected_size);

static long xray_otp_query(struct xray_otp_contract_session *session,
			   void __user *argument)
{
	struct xray_otp_query request;
	struct xray_otp_query query = {
		.abi_version = XRAY_OTP_ABI_VERSION,
		.struct_size = sizeof(query),
	};
	int ret;

	ret = xray_otp_copy_abi_header(argument, sizeof(request));
	if (ret)
		return ret;
	if (copy_from_user(&request, argument, sizeof(request)))
		return -EFAULT;
	if (request.reserved0)
		return -EINVAL;

	mutex_lock(&session->lock);
	query.state = session->policy.state;
	query.verdict_bits = session->policy.verdict_bits;
	query.poisoned = session->policy.poisoned;
	query.attempt_consumed = session->policy.attempt_consumed;
	query.probe_generation = session->policy.probe_generation;
	query.device_epoch = session->policy.device_epoch;
	query.capsule_sha256 = session->binding.capsule_sha256;
	query.journal_head_sha256 = session->journal_head_sha256;
	query.last_status = session->last_status;
	mutex_unlock(&session->lock);
	return copy_to_user(argument, &query, sizeof(query)) ? -EFAULT : 0;
}

static int xray_otp_copy_abi_header(void __user *argument, u32 expected_size)
{
	struct {
		u32 abi_version;
		u32 struct_size;
	} header;

	if (copy_from_user(&header, argument, sizeof(header)))
		return -EFAULT;
	if (header.abi_version != XRAY_OTP_ABI_VERSION ||
	    header.struct_size != expected_size)
		return -EPROTO;
	return 0;
}

static int xray_otp_check_sealed_memfd(struct file *file, __u64 expected_size,
				       __u64 maximum_size)
{
	struct inode *inode;
	unsigned int seals;
	loff_t actual_size;

	if (!file || !expected_size || expected_size > maximum_size ||
	    !(file->f_mode & FMODE_READ))
		return -EINVAL;
	inode = file_inode(file);
	/* memfd_create() uses an unlinked shmem regular file.  The property that
	 * matters here is anonymous shmem plus immutable seals; a pathname or
	 * userspace-supplied name is never trusted as provenance. */
	if (!inode || !S_ISREG(inode->i_mode) || !shmem_file(file) ||
	    READ_ONCE(inode->i_nlink) != 0)
		return -EINVAL;
	actual_size = i_size_read(inode);
	if (actual_size < 0 || (__u64)actual_size != expected_size)
		return -EMSGSIZE;
	seals = READ_ONCE(SHMEM_I(inode)->seals);
	if ((seals &
	     (F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL)) !=
	    (F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL))
		return -EPERM;
	return 0;
}

static int xray_otp_copy_sealed_memfd(struct file *file, __u64 expected_size,
				      __u64 maximum_size, void **output)
{
	void *bytes;
	loff_t position = 0;
	size_t copied = 0;
	int ret;

	if (!output)
		return -EINVAL;
	*output = NULL;
	ret = xray_otp_check_sealed_memfd(file, expected_size, maximum_size);
	if (ret)
		return ret;
	bytes = kvzalloc((size_t)expected_size, GFP_KERNEL);
	if (!bytes)
		return -ENOMEM;
	while (copied < (size_t)expected_size) {
		ssize_t count = kernel_read(file, (__u8 *)bytes + copied,
					    (size_t)expected_size - copied,
					    &position);

		if (count < 0) {
			ret = count;
			goto fail;
		}
		if (!count) {
			ret = -EIO;
			goto fail;
		}
		copied += count;
	}
	/* F_SEAL_SEAL makes the required seal set irreversible.  Rechecking the
	 * complete invariant still detects implementation or backing-file drift. */
	ret = xray_otp_check_sealed_memfd(file, expected_size, maximum_size);
	if (ret)
		goto fail;
	*output = bytes;
	return 0;

fail:
	kvfree(bytes);
	return ret;
}

static bool
xray_otp_load_arguments_valid(const struct xray_otp_load_capsule *load)
{
	return load->capsule_fd >= 0 && load->signatures_fd >= 0 &&
	       load->capsule_fd != load->signatures_fd &&
	       load->required_seals == XRAY_OTP_LOAD_F_REQUIRED_SEALS &&
	       load->reserved0 == 0 && load->capsule_size &&
	       load->capsule_size <= XRAY_OTP_MAX_CAPSULE_BYTES &&
	       load->signatures_size &&
	       load->signatures_size <= XRAY_OTP_MAX_SIGNATURE_BYTES;
}

static long xray_otp_load_capsule(struct xray_otp_contract_session *session,
				  void __user *argument)
{
	struct xray_otp_load_capsule load;
	struct xray_otp_capsule_binding binding = { 0 };
	struct xray_otp_policy_ctx policy;
	const struct xray_otp_capsule_header_v1 *header;
	struct xray_otp_sha256 capsule_sha256;
	struct xray_otp_sha256 signatures_sha256;
	struct file *capsule_file = NULL;
	struct file *signatures_file = NULL;
	void *capsule_bytes = NULL;
	void *signatures_bytes = NULL;
	__u64 validation_time_seconds;
	int ret;

	ret = xray_otp_copy_abi_header(argument, sizeof(load));
	if (ret)
		return ret;
	if (copy_from_user(&load, argument, sizeof(load)))
		return -EFAULT;
	if (!xray_otp_load_arguments_valid(&load))
		ret = -EINVAL;
	else
		ret = 0;
	mutex_lock(&session->lock);
	if (ret)
		goto report_failure;
	if (session->policy.state != XRAY_OTP_STATE_EMPTY ||
	    session->binding.bound) {
		ret = -EALREADY;
		goto report_failure;
	}
	capsule_file = fget(load.capsule_fd);
	if (!capsule_file) {
		ret = -EBADF;
		goto report_failure;
	}
	signatures_file = fget(load.signatures_fd);
	if (!signatures_file) {
		ret = -EBADF;
		goto report_failure;
	}
	if (file_inode(capsule_file) == file_inode(signatures_file)) {
		ret = -EINVAL;
		goto report_failure;
	}
	ret = xray_otp_copy_sealed_memfd(capsule_file, load.capsule_size,
					 XRAY_OTP_MAX_CAPSULE_BYTES,
					 &capsule_bytes);
	if (ret)
		goto report_failure;
	ret = xray_otp_copy_sealed_memfd(signatures_file, load.signatures_size,
					 XRAY_OTP_MAX_SIGNATURE_BYTES,
					 &signatures_bytes);
	if (ret)
		goto report_failure;
	validation_time_seconds = ktime_get_real_seconds();
	ret = xray_otp_validate_loaded_bytes(
		capsule_bytes, (size_t)load.capsule_size, &load.capsule_sha256,
		signatures_bytes, (size_t)load.signatures_size,
		&load.signatures_sha256, validation_time_seconds,
		&capsule_sha256, &signatures_sha256);
	if (ret)
		goto report_failure;
	header = capsule_bytes;
	ret = xray_otp_model_bind_validated_capsule(
		&binding, &capsule_sha256, &signatures_sha256,
		&header->policy_sha256, load.capsule_size, load.signatures_size,
		validation_time_seconds, load.session_nonce);
	if (ret)
		goto report_failure;
	policy = session->policy;
	ret = xray_otp_policy_transition(&policy, XRAY_OTP_EVENT_LOAD);
	if (ret)
		goto report_failure;

	load.status = 0;
	load.state = policy.state;
	if (copy_to_user(argument, &load, sizeof(load))) {
		ret = -EFAULT;
		goto report_failure_without_copy;
	}
	/* Commit only after every file, byte, hash, parser and userspace-copy
	 * check has succeeded.  From this point the session owns both copies and
	 * the model refuses any attempt to rebind them. */
	session->policy = policy;
	session->binding = binding;
	session->capsule_bytes = capsule_bytes;
	session->signatures_bytes = signatures_bytes;
	session->last_status = 0;
	capsule_bytes = NULL;
	signatures_bytes = NULL;
	goto out;

report_failure:
	session->last_status = ret;
	load.status = ret;
	load.state = session->policy.state;
	if (copy_to_user(argument, &load, sizeof(load))) {
		ret = -EFAULT;
		session->last_status = ret;
	}
report_failure_without_copy:
	if (ret == -EFAULT)
		session->last_status = ret;
out:
	if (signatures_file)
		fput(signatures_file);
	if (capsule_file)
		fput(capsule_file);
	kvfree(signatures_bytes);
	kvfree(capsule_bytes);
	mutex_unlock(&session->lock);
	return ret;
}

static long
xray_otp_refuse_recovery_load(struct xray_otp_contract_session *session,
			      void __user *argument)
{
	struct xray_otp_load_capsule load;
	int ret;

	ret = xray_otp_copy_abi_header(argument, sizeof(load));
	if (ret)
		return ret;
	if (copy_from_user(&load, argument, sizeof(load)))
		return -EFAULT;
	ret = xray_otp_load_arguments_valid(&load) ? -EOPNOTSUPP : -EINVAL;
	mutex_lock(&session->lock);
	session->last_status = ret;
	load.status = ret;
	load.state = session->policy.state;
	mutex_unlock(&session->lock);
	if (copy_to_user(argument, &load, sizeof(load)))
		return -EFAULT;
	return ret;
}

static long xray_otp_refuse_preflight(struct xray_otp_contract_session *session,
				      void __user *argument)
{
	struct xray_otp_preflight preflight;
	int ret;

	ret = xray_otp_copy_abi_header(argument, sizeof(preflight));
	if (ret)
		return ret;
	if (copy_from_user(&preflight, argument, sizeof(preflight)))
		return -EFAULT;
	ret = preflight.reserved0 ? -EINVAL : -EOPNOTSUPP;
	mutex_lock(&session->lock);
	session->last_status = ret;
	preflight.verdict_bits = session->policy.verdict_bits;
	preflight.status = ret;
	preflight.state = session->policy.state;
	mutex_unlock(&session->lock);
	if (copy_to_user(argument, &preflight, sizeof(preflight)))
		return -EFAULT;
	return ret;
}

static long xray_otp_refuse_exec(struct xray_otp_contract_session *session,
				 void __user *argument)
{
	struct xray_otp_exec_group group;
	int ret;

	ret = xray_otp_copy_abi_header(argument, sizeof(group));
	if (ret)
		return ret;
	if (copy_from_user(&group, argument, sizeof(group)))
		return -EFAULT;
	ret = group.reserved0 ? -EINVAL : -EOPNOTSUPP;
	mutex_lock(&session->lock);
	session->last_status = ret;
	group.status = ret;
	group.state = session->policy.state;
	mutex_unlock(&session->lock);
	if (copy_to_user(argument, &group, sizeof(group)))
		return -EFAULT;
	return ret;
}

static long
xray_otp_refuse_attestation(struct xray_otp_contract_session *session,
			    void __user *argument)
{
	struct xray_otp_attestation attestation;
	int ret;

	ret = xray_otp_copy_abi_header(argument, sizeof(attestation));
	if (ret)
		return ret;
	if (copy_from_user(&attestation, argument, sizeof(attestation)))
		return -EFAULT;
	ret = attestation.reserved0 ? -EINVAL : -EOPNOTSUPP;
	mutex_lock(&session->lock);
	session->last_status = ret;
	attestation.status = ret;
	attestation.state = session->policy.state;
	mutex_unlock(&session->lock);
	if (copy_to_user(argument, &attestation, sizeof(attestation)))
		return -EFAULT;
	return ret;
}

static long xray_otp_contract_ioctl(struct file *file, unsigned int command,
				    unsigned long argument)
{
	struct xray_otp_contract_session *session = file->private_data;
	void __user *user = (void __user *)argument;

	if (!session)
		return -ENODEV;
	switch (command) {
	case XRAY_OTP_IOC_GET_CAPS:
		return xray_otp_get_caps(user);
	case XRAY_OTP_IOC_LOAD_CAPSULE:
		return xray_otp_load_capsule(session, user);
	case XRAY_OTP_IOC_LOAD_RECOVERY_CAPSULE:
		return xray_otp_refuse_recovery_load(session, user);
	case XRAY_OTP_IOC_PREFLIGHT:
		return xray_otp_refuse_preflight(session, user);
	case XRAY_OTP_IOC_EXEC_GROUP:
		return xray_otp_refuse_exec(session, user);
	case XRAY_OTP_IOC_QUERY:
		return xray_otp_query(session, user);
	case XRAY_OTP_IOC_EXPORT_ATTESTATION:
		return xray_otp_refuse_attestation(session, user);
	default:
		return -ENOTTY;
	}
}

static const struct file_operations xray_otp_contract_fops = {
	.owner = THIS_MODULE,
	.open = xray_otp_contract_open,
	.release = xray_otp_contract_release,
	.unlocked_ioctl = xray_otp_contract_ioctl,
#ifdef CONFIG_COMPAT
	.compat_ioctl = xray_otp_contract_ioctl,
#endif
	.llseek = noop_llseek,
};

static struct miscdevice xray_otp_contract_device = {
	.minor = MISC_DYNAMIC_MINOR,
	.name = "170hx_xray_otp_contract",
	.fops = &xray_otp_contract_fops,
	.mode = 0600,
};

static int __init xray_otp_contract_init(void)
{
	/* The execution capability must remain absent until every physical and
	 * persistence gate documented in KERNEL_SEALED_EXECUTOR.md is closed. */
	BUILD_BUG_ON(XRAY_OTP_REAL_HW_SUPPORTED != 0);
	return misc_register(&xray_otp_contract_device);
}

static void __exit xray_otp_contract_exit(void)
{
	misc_deregister(&xray_otp_contract_device);
}

module_init(xray_otp_contract_init);
module_exit(xray_otp_contract_exit);

MODULE_DESCRIPTION("170HX-XRAY hardware-inert sealed OTP contract");
MODULE_AUTHOR("Fabiano Anemone <fabiano.anemone@gmail.com>");
MODULE_LICENSE("GPL v2");
