/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _170HX_XRAY_OTP_MODEL_H
#define _170HX_XRAY_OTP_MODEL_H

#ifdef XRAY_OTP_HOST_TEST
#include <stdbool.h>
#include <stddef.h>
#else
#include <linux/types.h>
#endif

#include "170hx_xray_otp_policy.h"

/*
 * Hardware-inert ownership and transaction model.
 *
 * This is deliberately not a PCI driver and has no MMIO address, device ID
 * table, command register, row, bit, voltage, GPIO, or programming callback.
 * It lets KUnit exercise the invariants that a future qualified owner must
 * satisfy before and after each command boundary.
 */

enum xray_otp_lock_rank {
	XRAY_OTP_LOCK_NONE = 0,
	XRAY_OTP_LOCK_DEVICE = 1,
	XRAY_OTP_LOCK_TRANSACTION = 2,
	XRAY_OTP_LOCK_SESSION = 3,
};

enum xray_otp_device_event {
	XRAY_OTP_DEVICE_REMOVE = 1,
	XRAY_OTP_DEVICE_HOT_UNPLUG,
	XRAY_OTP_DEVICE_AER,
	XRAY_OTP_DEVICE_RESET,
	XRAY_OTP_DEVICE_SUSPEND,
	XRAY_OTP_DEVICE_D3,
	XRAY_OTP_DEVICE_BAR_MOVE,
	XRAY_OTP_DEVICE_GENERATION_CHANGE,
	XRAY_OTP_DEVICE_EPOCH_CHANGE,
};

struct xray_otp_device_model {
	bool driver_bound;
	bool exclusive_owner;
	bool present;
	bool removing;
	bool resetting;
	bool suspended;
	bool aer_recovery;
	bool runtime_pm_held;
	bool power_d0;
	bool memory_decode;
	bool bar_resource_claimed;
	bool bar_mapping_valid;
	__u16 domain;
	__u8 bus;
	__u8 devfn;
	__u16 vendor;
	__u16 device;
	__u16 subvendor;
	__u16 subdevice;
	__u8 revision;
	__u8 class_code[3];
	__u8 reserved0[4];
	__u64 probe_generation;
	__u64 device_epoch;
	__u64 bar0_start;
	__u64 bar0_length;
	__u64 decoded_bar0_start;
	__u64 mapping_generation;
	__u32 bar0_flags;
	__u32 pci_command;
	struct xray_otp_sha256 physical_path_sha256;
	struct xray_otp_sha256 board_identity_sha256;
};

struct xray_otp_model_ctx {
	struct xray_otp_policy_ctx *policy;
	struct xray_otp_device_model expected;
	struct xray_otp_device_model observed;
	__u32 pci_command_mask;
	__u32 pci_command_expected;
	__u32 revalidation_count;
	__u32 fake_command_count;
	__u32 power_loss_count;
	__u8 lock_depth;
	bool command_window_open;
	bool handoff_started;
	bool handoff_completed;
	bool poisoned_by_device_change;
};

/* Immutable result of admitting already copied and structurally validated
 * capsule/signature bytes.  Signatures remain opaque at this stage: binding
 * their digest must not be confused with verifying an approval. */
struct xray_otp_capsule_binding {
	struct xray_otp_sha256 capsule_sha256;
	struct xray_otp_sha256 signatures_sha256;
	struct xray_otp_sha256 policy_sha256;
	__u64 capsule_size;
	__u64 signatures_size;
	__u64 validation_time_seconds;
	__u8 session_nonce[16];
	bool bound;
};

int xray_otp_model_bind_validated_capsule(
	struct xray_otp_capsule_binding *binding,
	const struct xray_otp_sha256 *capsule_sha256,
	const struct xray_otp_sha256 *signatures_sha256,
	const struct xray_otp_sha256 *policy_sha256, __u64 capsule_size,
	__u64 signatures_size, __u64 validation_time_seconds,
	const __u8 session_nonce[16]);

/* model must be zero-initialized, never-used storage.  Reinitializing the
 * same object returns -EALREADY without erasing its local state. */
int xray_otp_model_init(struct xray_otp_model_ctx *model,
			struct xray_otp_policy_ctx *policy,
			const struct xray_otp_device_model *expected,
			__u32 pci_command_mask, __u32 pci_command_expected);
int xray_otp_model_lock(struct xray_otp_model_ctx *model,
			enum xray_otp_lock_rank rank);
int xray_otp_model_unlock(struct xray_otp_model_ctx *model,
			  enum xray_otp_lock_rank rank);
int xray_otp_model_revalidate(struct xray_otp_model_ctx *model);
int xray_otp_model_fake_command_begin(struct xray_otp_model_ctx *model);
int xray_otp_model_fake_command_end(struct xray_otp_model_ctx *model);
int xray_otp_model_fake_command(struct xray_otp_model_ctx *model);
int xray_otp_model_device_event(struct xray_otp_model_ctx *model,
				enum xray_otp_device_event event);
int xray_otp_model_power_loss(struct xray_otp_model_ctx *model);

#endif /* _170HX_XRAY_OTP_MODEL_H */
