// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
#ifdef XRAY_OTP_HOST_TEST
#include <errno.h>
#include <string.h>
#else
#include <linux/errno.h>
#include <linux/string.h>
#endif

#include "170hx_xray_otp_model.h"

/* PCI COMMAND bit 1 enables memory-space decoding for BAR accesses. */
#define XRAY_OTP_PCI_COMMAND_MEMORY 0x2U
#define XRAY_OTP_PCI_COMMAND_VALID_MASK 0xffffU

static bool xray_otp_model_hash_nonzero(const struct xray_otp_sha256 *hash)
{
	unsigned int index;

	for (index = 0; index < sizeof(hash->bytes); ++index)
		if (hash->bytes[index])
			return true;
	return false;
}

static bool xray_otp_model_bytes_nonzero(const __u8 *bytes, size_t length)
{
	size_t index;

	for (index = 0; index < length; ++index)
		if (bytes[index])
			return true;
	return false;
}

static bool xray_otp_model_context_zeroed(const struct xray_otp_model_ctx *model)
{
	const unsigned char *bytes = (const unsigned char *)model;
	size_t index;

	for (index = 0; index < sizeof(*model); ++index)
		if (bytes[index])
			return false;
	return true;
}

int xray_otp_model_bind_validated_capsule(
	struct xray_otp_capsule_binding *binding,
	const struct xray_otp_sha256 *capsule_sha256,
	const struct xray_otp_sha256 *signatures_sha256,
	const struct xray_otp_sha256 *policy_sha256, __u64 capsule_size,
	__u64 signatures_size, __u64 validation_time_seconds,
	const __u8 session_nonce[16])
{
	if (!binding || !capsule_sha256 || !signatures_sha256 ||
	    !policy_sha256 || !session_nonce)
		return -EINVAL;
	if (binding->bound)
		return -EALREADY;
	if (!capsule_size || capsule_size > XRAY_OTP_MAX_CAPSULE_BYTES ||
	    !signatures_size ||
	    signatures_size > XRAY_OTP_MAX_SIGNATURE_BYTES ||
	    !validation_time_seconds ||
	    !xray_otp_model_hash_nonzero(capsule_sha256) ||
	    !xray_otp_model_hash_nonzero(signatures_sha256) ||
	    !xray_otp_model_hash_nonzero(policy_sha256) ||
	    !xray_otp_model_bytes_nonzero(session_nonce, 16))
		return -EINVAL;

	*binding = (struct xray_otp_capsule_binding){
		.capsule_sha256 = *capsule_sha256,
		.signatures_sha256 = *signatures_sha256,
		.policy_sha256 = *policy_sha256,
		.capsule_size = capsule_size,
		.signatures_size = signatures_size,
		.validation_time_seconds = validation_time_seconds,
		.bound = true,
	};
	memcpy(binding->session_nonce, session_nonce,
	       sizeof(binding->session_nonce));
	return 0;
}

static int xray_otp_model_poison(struct xray_otp_model_ctx *model, int error)
{
	int transition;

	if (!model || !model->policy)
		return -EINVAL;
	transition =
		xray_otp_policy_transition(model->policy, XRAY_OTP_EVENT_FAULT);
	model->poisoned_by_device_change = model->policy->poisoned;
	if (transition == -EPERM && model->policy->poisoned)
		return error;
	return transition < 0 ? transition : error;
}

int xray_otp_model_init(struct xray_otp_model_ctx *model,
			struct xray_otp_policy_ctx *policy,
			const struct xray_otp_device_model *expected,
			__u32 pci_command_mask, __u32 pci_command_expected)
{
	if (!model || !policy || !expected)
		return -EINVAL;
	/* A second initialization of the same memory object must not erase a
	 * command-open, consumed or poisoned owner session.  This is local
	 * fail-stop only; persistent anti-rollback needs a separate sink. */
	if (!xray_otp_model_context_zeroed(model))
		return -EALREADY;
	if (!expected->probe_generation ||
	    !expected->device_epoch || !expected->bar0_length ||
	    policy->probe_generation != expected->probe_generation ||
	    policy->device_epoch != expected->device_epoch ||
	    !expected->mapping_generation ||
	    !xray_otp_model_hash_nonzero(&expected->physical_path_sha256) ||
	    !xray_otp_model_hash_nonzero(&expected->board_identity_sha256) ||
	    ((pci_command_mask | pci_command_expected | expected->pci_command) &
	     ~XRAY_OTP_PCI_COMMAND_VALID_MASK) ||
	    (pci_command_expected & ~pci_command_mask) ||
	    !(pci_command_mask & XRAY_OTP_PCI_COMMAND_MEMORY) ||
	    !(pci_command_expected & XRAY_OTP_PCI_COMMAND_MEMORY) ||
	    (expected->pci_command & pci_command_mask) != pci_command_expected)
		return -EINVAL;
	memset(model, 0, sizeof(*model));
	model->policy = policy;
	model->expected = *expected;
	model->observed = *expected;
	model->pci_command_mask = pci_command_mask;
	model->pci_command_expected = pci_command_expected;
	return 0;
}

int xray_otp_model_lock(struct xray_otp_model_ctx *model,
			enum xray_otp_lock_rank rank)
{
	if (!model || !model->policy || rank < XRAY_OTP_LOCK_DEVICE ||
	    rank > XRAY_OTP_LOCK_SESSION)
		return -EINVAL;
	if ((__u8)rank != model->lock_depth + 1)
		return -EDEADLK;
	if (model->handoff_started || model->handoff_completed)
		return -EPERM;
	model->lock_depth = rank;
	return 0;
}

static int xray_otp_model_revalidate_owned(struct xray_otp_model_ctx *model);

int xray_otp_model_unlock(struct xray_otp_model_ctx *model,
			  enum xray_otp_lock_rank rank)
{
	int ret;

	if (!model || !model->policy || rank < XRAY_OTP_LOCK_DEVICE ||
	    rank > XRAY_OTP_LOCK_SESSION)
		return -EINVAL;
	if ((__u8)rank != model->lock_depth)
		return -EDEADLK;
	/* A poisoned setup has no qualified recovery or source-isolation proof.
	 * COMPLETE belongs to a later, independently checked cold epoch: marking
	 * this transaction terminal while it still owns the device must not
	 * bypass the PENDING_COLD handoff revalidation below. */
	if (model->policy && model->policy->terminal &&
	    model->policy->setup_started)
		return -EUCLEAN;
	/* Releasing ownership after setup began, including the interval after
	 * command return but before source-low and verification, would let a
	 * different owner race the remaining transaction. */
	if (model->policy && !model->policy->terminal &&
	    (model->command_window_open ||
	     (model->policy->setup_started &&
	      !(model->policy->state == XRAY_OTP_STATE_PENDING_COLD &&
		model->policy->source_proven_low &&
		model->policy->journal_durable &&
		model->policy->attempt_consumed)))) {
		ret = xray_otp_policy_transition(model->policy,
						 XRAY_OTP_EVENT_FAULT);
		return ret ? ret : -EUCLEAN;
	}
	/* Each handoff step checks the device under its remaining modeled locks.
	 * The first check still holds all three; no relock is allowed midway. */
	if (model->policy &&
	    (model->policy->state == XRAY_OTP_STATE_PENDING_COLD ||
	     model->handoff_started)) {
		ret = xray_otp_model_revalidate_owned(model);
		if (ret)
			return ret;
		model->handoff_started = true;
	}
	model->lock_depth--;
	if (model->lock_depth == XRAY_OTP_LOCK_NONE &&
	    model->handoff_started) {
		model->handoff_started = false;
		model->handoff_completed = true;
	}
	return 0;
}

static int xray_otp_model_revalidate_owned(struct xray_otp_model_ctx *model)
{
	const struct xray_otp_device_model *expected;
	const struct xray_otp_device_model *observed;

	if (!model || !model->policy)
		return -EINVAL;
	if (model->lock_depth == XRAY_OTP_LOCK_NONE)
		return -EDEADLK;
	expected = &model->expected;
	observed = &model->observed;
	model->revalidation_count++;
	/* Revalidation is a command gate, not a way to rehabilitate a
	 * poisoned or already terminal session with an unchanged PCI snapshot. */
	if (model->policy->poisoned)
		return -EUCLEAN;
	if (model->policy->terminal)
		return -EPERM;

	if (!observed->driver_bound || !observed->exclusive_owner ||
	    !observed->present || observed->removing || observed->resetting ||
	    observed->suspended || observed->aer_recovery ||
	    !observed->runtime_pm_held || !observed->power_d0 ||
	    !observed->memory_decode || !observed->bar_resource_claimed ||
	    !observed->bar_mapping_valid)
		return xray_otp_model_poison(model, -ENODEV);
	if (observed->domain != expected->domain ||
	    model->policy->probe_generation != expected->probe_generation ||
	    model->policy->device_epoch != expected->device_epoch ||
	    observed->bus != expected->bus ||
	    observed->devfn != expected->devfn ||
	    observed->vendor != expected->vendor ||
	    observed->device != expected->device ||
	    observed->subvendor != expected->subvendor ||
	    observed->subdevice != expected->subdevice ||
	    observed->revision != expected->revision ||
	    memcmp(observed->class_code, expected->class_code,
		   sizeof(expected->class_code)) ||
	    observed->probe_generation != expected->probe_generation ||
	    observed->device_epoch != expected->device_epoch ||
	    observed->bar0_start != expected->bar0_start ||
	    observed->bar0_length != expected->bar0_length ||
	    observed->decoded_bar0_start != expected->decoded_bar0_start ||
	    observed->mapping_generation != expected->mapping_generation ||
	    observed->bar0_flags != expected->bar0_flags ||
	    memcmp(&observed->physical_path_sha256,
		   &expected->physical_path_sha256,
		   sizeof(expected->physical_path_sha256)) ||
	    memcmp(&observed->board_identity_sha256,
		   &expected->board_identity_sha256,
		   sizeof(expected->board_identity_sha256)) ||
	    (observed->pci_command & ~XRAY_OTP_PCI_COMMAND_VALID_MASK) ||
	    (observed->pci_command & model->pci_command_mask) !=
		    model->pci_command_expected)
		return xray_otp_model_poison(model, -ESTALE);
	return 0;
}

int xray_otp_model_revalidate(struct xray_otp_model_ctx *model)
{
	if (!model || !model->policy)
		return -EINVAL;
	if (model->lock_depth != XRAY_OTP_LOCK_SESSION)
		return -EDEADLK;
	return xray_otp_model_revalidate_owned(model);
}

int xray_otp_model_fake_command_begin(struct xray_otp_model_ctx *model)
{
	int ret;

	if (!model || !model->policy)
		return -EINVAL;
	if (model->command_window_open)
		return xray_otp_model_poison(model, -EALREADY);
	ret = xray_otp_model_revalidate(model);
	if (ret)
		return ret;
	if (model->policy->state != XRAY_OTP_STATE_ATTEMPT_DURABLE ||
	    !model->policy->journal_durable || !model->policy->attempt_consumed)
		return -EPROTO;

	/* This is the entire fake boundary: no callback and no hardware access. */
	ret = xray_otp_policy_transition(model->policy,
					 XRAY_OTP_EVENT_COMMAND_BOUNDARY);
	if (ret)
		return ret;
	model->command_window_open = true;
	model->fake_command_count++;
	return 0;
}

int xray_otp_model_fake_command_end(struct xray_otp_model_ctx *model)
{
	int ret;

	if (!model || !model->policy)
		return -EINVAL;
	if (!model->command_window_open ||
	    model->policy->state != XRAY_OTP_STATE_COMMAND_UNCERTAIN)
		return -EPROTO;
	ret = xray_otp_model_revalidate(model);
	if (ret)
		return ret;
	model->command_window_open = false;
	return 0;
}

int xray_otp_model_fake_command(struct xray_otp_model_ctx *model)
{
	int ret;

	ret = xray_otp_model_fake_command_begin(model);
	return ret ? ret : xray_otp_model_fake_command_end(model);
}

int xray_otp_model_device_event(struct xray_otp_model_ctx *model,
				enum xray_otp_device_event event)
{
	if (!model || !model->policy)
		return -EINVAL;
	switch (event) {
	case XRAY_OTP_DEVICE_REMOVE:
	case XRAY_OTP_DEVICE_HOT_UNPLUG:
		model->observed.present = false;
		model->observed.removing = true;
		return xray_otp_policy_transition(model->policy,
						  XRAY_OTP_EVENT_REMOVE);
	case XRAY_OTP_DEVICE_AER:
		model->observed.aer_recovery = true;
		break;
	case XRAY_OTP_DEVICE_RESET:
		model->observed.resetting = true;
		break;
	case XRAY_OTP_DEVICE_SUSPEND:
		model->observed.suspended = true;
		break;
	case XRAY_OTP_DEVICE_D3:
		model->observed.power_d0 = false;
		break;
	case XRAY_OTP_DEVICE_BAR_MOVE:
		model->observed.bar0_start++;
		break;
	case XRAY_OTP_DEVICE_GENERATION_CHANGE:
		model->observed.probe_generation++;
		break;
	case XRAY_OTP_DEVICE_EPOCH_CHANGE:
		model->observed.device_epoch++;
		break;
	default:
		return -EINVAL;
	}
	return xray_otp_model_poison(model, -ESTALE);
}

int xray_otp_model_power_loss(struct xray_otp_model_ctx *model)
{
	if (!model || !model->policy)
		return -EINVAL;
	model->power_loss_count++;
	return xray_otp_policy_transition(model->policy, XRAY_OTP_EVENT_FAULT);
}
