/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _170HX_XRAY_OTP_POLICY_H
#define _170HX_XRAY_OTP_POLICY_H

#include <linux/types.h>

#include "170hx_xray_otp_uapi.h"

#define XRAY_OTP_CAPSULE_FORMAT_VERSION 1U
#define XRAY_OTP_CAPSULE_MAGIC "XRAYOTP1"
#define XRAY_OTP_CAPSULE_MAGIC_SIZE 8U
#define XRAY_OTP_CAPSULE_MAX_SECTIONS 64U

#define XRAY_OTP_SECTION_F_MANDATORY (1U << 0)

enum xray_otp_capsule_section_type {
	XRAY_OTP_SECTION_TARGET = 1,
	XRAY_OTP_SECTION_MAIN_PRE = 2,
	XRAY_OTP_SECTION_MAIN_POST = 3,
	XRAY_OTP_SECTION_RIR_PRE = 4,
	XRAY_OTP_SECTION_RIR_POST = 5,
	XRAY_OTP_SECTION_CONDITIONS = 6,
	XRAY_OTP_SECTION_RCHK = 7,
	XRAY_OTP_SECTION_TYPED_OPERATIONS = 8,
	XRAY_OTP_SECTION_EXPECTED_POST = 9,
	XRAY_OTP_SECTION_TOOLCHAIN = 10,
	XRAY_OTP_SECTION_WAVEFORM = 11,
	XRAY_OTP_SECTION_AUTHORIZATION_POLICY = 12,
	XRAY_OTP_SECTION_COMMIT_GROUPS = 13,
};

/* Canonical little-endian file header.  The SHA-256 covers the complete
 * capsule with capsule_sha256 bytes zeroed.  No kernel implementation may
 * accept native-endian or packed-struct reinterpretation without explicit
 * little-endian conversion and overflow checks. */
struct xray_otp_capsule_header_v1 {
	__u8 magic[XRAY_OTP_CAPSULE_MAGIC_SIZE];
	__le32 version;
	__le32 header_size;
	__le64 total_size;
	__le32 section_count;
	__le32 flags;
	__le64 created_seconds;
	__le64 not_before_seconds;
	__le64 expires_seconds;
	__u8 campaign_id[16];
	__le32 epoch_index;
	__le32 reserved0;
	struct xray_otp_sha256 capsule_sha256;
	struct xray_otp_sha256 policy_sha256;
};

struct xray_otp_capsule_section_v1 {
	__le32 type;
	__le32 flags;
	__le64 offset;
	__le64 length;
	struct xray_otp_sha256 sha256;
};

enum xray_otp_policy_event {
	XRAY_OTP_EVENT_LOAD = 1,
	XRAY_OTP_EVENT_VERIFY,
	XRAY_OTP_EVENT_PREFLIGHT,
	XRAY_OTP_EVENT_SETUP_BEGIN,
	XRAY_OTP_EVENT_GROUP_BEGIN,
	XRAY_OTP_EVENT_ATTEMPT_FLUSHED,
	XRAY_OTP_EVENT_COMMAND_BOUNDARY,
	XRAY_OTP_EVENT_COMMAND_IDLE,
	XRAY_OTP_EVENT_SOURCE_LOW,
	XRAY_OTP_EVENT_VERIFY_OPERATION,
	XRAY_OTP_EVENT_PENDING_COLD,
	XRAY_OTP_EVENT_COMPLETE,
	XRAY_OTP_EVENT_REFUSE,
	XRAY_OTP_EVENT_FAULT,
	XRAY_OTP_EVENT_REMOVE,
};

struct xray_otp_policy_ctx {
	enum xray_otp_session_state state;
	__u32 verdict_bits;
	__u64 probe_generation;
	__u64 device_epoch;
	bool setup_started;
	bool attempt_consumed;
	__u32 attempts_consumed;
	bool journal_durable;
	bool source_proven_low;
	bool poisoned;
	bool terminal;
};

__u32 xray_otp_plane_maximum_supported_stage(enum xray_otp_plane plane);
int xray_otp_sha256_bytes(const void *data, size_t length,
			  struct xray_otp_sha256 *digest);
int xray_otp_validate_capsule_header(const void *data, size_t length,
				     __u64 trustworthy_time_seconds);
int xray_otp_validate_capsule_bytes(const void *data, size_t length,
				    __u64 trustworthy_time_seconds);
int xray_otp_validate_loaded_bytes(
	const void *capsule, size_t capsule_length,
	const struct xray_otp_sha256 *expected_capsule_sha256,
	const void *signatures, size_t signatures_length,
	const struct xray_otp_sha256 *expected_signatures_sha256,
	__u64 trustworthy_time_seconds, struct xray_otp_sha256 *capsule_sha256,
	struct xray_otp_sha256 *signatures_sha256);
int xray_otp_policy_init(struct xray_otp_policy_ctx *ctx,
			 __u64 probe_generation, __u64 device_epoch);
int xray_otp_policy_transition(struct xray_otp_policy_ctx *ctx,
			       enum xray_otp_policy_event event);
bool xray_otp_policy_monotonic_u32(__u32 before, __u32 after,
				   __u32 allowed_delta);

#endif /* _170HX_XRAY_OTP_POLICY_H */
