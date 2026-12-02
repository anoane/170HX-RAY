/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _UAPI_170HX_XRAY_OTP_H
#define _UAPI_170HX_XRAY_OTP_H

#include <linux/ioctl.h>
#include <linux/types.h>

/*
 * Sealed irreversible-transaction contract, revision 1.
 *
 * This ABI intentionally contains no MMIO offset, fuse row, fuse bit, program
 * word, GPIO value, or "execute next" primitive.  A future qualified kernel
 * executor may select an operation only by a group ID from a verified sealed
 * capsule.  The contract-only implementation advertises no execution bit and
 * may admit immutable bytes only as far as CAPSULE_LOADED.  It returns
 * -EOPNOTSUPP for preflight and every mutating transition.
 */
#define XRAY_OTP_ABI_VERSION 1U
#define XRAY_OTP_REAL_HW_SUPPORTED 0U

#define XRAY_OTP_CAP_CONTRACT_ONLY (1U << 0)
#define XRAY_OTP_CAP_SEALED_MEMFD (1U << 1)
#define XRAY_OTP_CAP_TYPED_PLANES (1U << 2)
#define XRAY_OTP_CAP_PERSISTENT_JOURNAL (1U << 3)
#define XRAY_OTP_CAP_KERNEL_ED25519 (1U << 4)
#define XRAY_OTP_CAP_EXECUTION (1U << 31)

#define XRAY_OTP_LOAD_F_REQUIRE_WRITE_SEAL (1U << 0)
#define XRAY_OTP_LOAD_F_REQUIRE_GROW_SEAL (1U << 1)
#define XRAY_OTP_LOAD_F_REQUIRE_SHRINK_SEAL (1U << 2)
#define XRAY_OTP_LOAD_F_REQUIRE_SEAL_SEAL (1U << 3)
#define XRAY_OTP_LOAD_F_REQUIRED_SEALS         \
	(XRAY_OTP_LOAD_F_REQUIRE_WRITE_SEAL |  \
	 XRAY_OTP_LOAD_F_REQUIRE_GROW_SEAL |   \
	 XRAY_OTP_LOAD_F_REQUIRE_SHRINK_SEAL | \
	 XRAY_OTP_LOAD_F_REQUIRE_SEAL_SEAL)

#define XRAY_OTP_MAX_CAPSULE_BYTES (16U * 1024U * 1024U)
#define XRAY_OTP_MAX_SIGNATURE_BYTES (1024U * 1024U)

enum xray_otp_plane {
	XRAY_OTP_PLANE_UNSPECIFIED = 0,
	XRAY_OTP_PLANE_FF_APPEND = 1,
	XRAY_OTP_PLANE_FPF_COLUMN = 2,
	XRAY_OTP_PLANE_IFF = 3,
	XRAY_OTP_PLANE_SW_IFF = 4,
	XRAY_OTP_PLANE_RIR = 5,
	XRAY_OTP_PLANE_VBIOS = 6,
};

enum xray_otp_evidence_stage {
	XRAY_OTP_EVIDENCE_OBSERVED = 1U << 0,
	XRAY_OTP_EVIDENCE_REPRESENTABLE = 1U << 1,
	XRAY_OTP_EVIDENCE_PLANNABLE = 1U << 2,
	XRAY_OTP_EVIDENCE_EXECUTION_ELIGIBLE = 1U << 3,
	XRAY_OTP_EVIDENCE_PHYSICALLY_VALIDATED = 1U << 4,
};

enum xray_otp_session_state {
	XRAY_OTP_STATE_EMPTY = 0,
	XRAY_OTP_STATE_CAPSULE_LOADED,
	XRAY_OTP_STATE_CAPSULE_VERIFIED,
	XRAY_OTP_STATE_PREFLIGHT_OK,
	XRAY_OTP_STATE_SETUP_DIRTY,
	XRAY_OTP_STATE_GROUP_ACTIVE,
	XRAY_OTP_STATE_ATTEMPT_DURABLE,
	XRAY_OTP_STATE_COMMAND_UNCERTAIN,
	XRAY_OTP_STATE_COMMAND_IDLE,
	XRAY_OTP_STATE_SOURCE_LOW,
	XRAY_OTP_STATE_OP_VERIFIED,
	XRAY_OTP_STATE_PENDING_COLD,
	XRAY_OTP_STATE_COMPLETE,
	XRAY_OTP_STATE_REFUSED,
	XRAY_OTP_STATE_POISONED,
	XRAY_OTP_STATE_REMOVED,
};

enum xray_otp_verdict_bit {
	XRAY_OTP_VERDICT_CRYPTOGRAPHIC_VALID = 1U << 0,
	XRAY_OTP_VERDICT_SEMANTIC_CORRECT = 1U << 1,
	XRAY_OTP_VERDICT_INDEPENDENT_APPROVAL = 1U << 2,
	XRAY_OTP_VERDICT_AUTHORIZED = 1U << 3,
	XRAY_OTP_VERDICT_EXECUTION_ELIGIBLE = 1U << 4,
};

struct xray_otp_sha256 {
	__u8 bytes[32];
};

struct xray_otp_target_identity {
	__aligned_u64 probe_generation;
	__aligned_u64 device_epoch;
	__u16 domain;
	__u8 bus;
	__u8 devfn;
	__u16 vendor;
	__u16 device;
	__u16 subvendor;
	__u16 subdevice;
	__u8 revision;
	__u8 class_code[3];
	__u32 pci_command_mask;
	__u32 pci_command_expected;
	__aligned_u64 bar0_start;
	__aligned_u64 bar0_length;
	struct xray_otp_sha256 main_idv2;
	struct xray_otp_sha256 rir_sha256;
};

struct xray_otp_caps {
	__u32 abi_version;
	__u32 struct_size;
	__u32 capabilities;
	__u32 real_hardware_supported;
	/* Static implementation ceiling, never evidence about a loaded plan or
	 * current device.  Instance evidence belongs in a verified capsule and
	 * preflight verdict. */
	__u32 plane_maximum_supported_stage[7];
	__u32 reserved0;
	__aligned_u64 max_capsule_bytes;
	__aligned_u64 max_signature_bytes;
};

/* capsule_fd and signatures_fd must refer to separate, fully sealed memfds.
 * The kernel copies and validates their complete contents at load time; it
 * never retains userspace pointers or follows paths.  The signatures object
 * remains opaque until a later ABI defines and verifies its grammar; hashing
 * and retaining it does not set a cryptographic or authorization verdict. */
struct xray_otp_load_capsule {
	__u32 abi_version;
	__u32 struct_size;
	__s32 capsule_fd;
	__s32 signatures_fd;
	__u32 required_seals;
	__u32 reserved0;
	__aligned_u64 capsule_size;
	__aligned_u64 signatures_size;
	struct xray_otp_sha256 capsule_sha256;
	struct xray_otp_sha256 signatures_sha256;
	__u8 session_nonce[16];
	__s32 status;
	__u32 state;
};

struct xray_otp_preflight {
	__u32 abi_version;
	__u32 struct_size;
	struct xray_otp_target_identity identity;
	struct xray_otp_sha256 capsule_sha256;
	struct xray_otp_sha256 policy_sha256;
	struct xray_otp_sha256 journal_head_sha256;
	__aligned_u64 trustworthy_time_seconds;
	__u32 verdict_bits;
	__s32 status;
	__u32 state;
	__u32 reserved0;
};

/* A caller can name only a signed group and session nonce.  All operation
 * kinds, coordinates, values, ordering, conditions, and expected images come
 * from the immutable capsule selected by the kernel. */
struct xray_otp_exec_group {
	__u32 abi_version;
	__u32 struct_size;
	__u32 group_id;
	__u32 reserved0;
	__u8 session_nonce[16];
	__s32 status;
	__u32 state;
};

struct xray_otp_query {
	__u32 abi_version;
	__u32 struct_size;
	__u32 state;
	__u32 verdict_bits;
	__u32 poisoned;
	__u32 attempt_consumed;
	__aligned_u64 probe_generation;
	__aligned_u64 device_epoch;
	struct xray_otp_sha256 capsule_sha256;
	struct xray_otp_sha256 journal_head_sha256;
	__s32 last_status;
	__u32 reserved0;
};

struct xray_otp_attestation {
	__u32 abi_version;
	__u32 struct_size;
	__s32 output_fd;
	__u32 reserved0;
	__aligned_u64 max_output_bytes;
	__aligned_u64 bytes_written;
	struct xray_otp_sha256 attestation_sha256;
	__s32 status;
	__u32 state;
};

#define XRAY_OTP_IOC_MAGIC 'Y'
#define XRAY_OTP_IOC_GET_CAPS \
	_IOR(XRAY_OTP_IOC_MAGIC, 0x01, struct xray_otp_caps)
#define XRAY_OTP_IOC_LOAD_CAPSULE \
	_IOWR(XRAY_OTP_IOC_MAGIC, 0x02, struct xray_otp_load_capsule)
#define XRAY_OTP_IOC_PREFLIGHT \
	_IOWR(XRAY_OTP_IOC_MAGIC, 0x03, struct xray_otp_preflight)
#define XRAY_OTP_IOC_EXEC_GROUP \
	_IOWR(XRAY_OTP_IOC_MAGIC, 0x04, struct xray_otp_exec_group)
#define XRAY_OTP_IOC_QUERY \
	_IOWR(XRAY_OTP_IOC_MAGIC, 0x05, struct xray_otp_query)
#define XRAY_OTP_IOC_EXPORT_ATTESTATION \
	_IOWR(XRAY_OTP_IOC_MAGIC, 0x06, struct xray_otp_attestation)
#define XRAY_OTP_IOC_LOAD_RECOVERY_CAPSULE \
	_IOWR(XRAY_OTP_IOC_MAGIC, 0x07, struct xray_otp_load_capsule)

#endif /* _UAPI_170HX_XRAY_OTP_H */
