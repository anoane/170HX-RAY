/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
/*
 * Hardware-inert journal record/replay model. No storage or command backend is
 * provided here. A record is accepted only after an independent durable sink
 * has acknowledged it; the current OTP module never calls this interface.
 */
#ifndef _170HX_XRAY_OTP_JOURNAL_H
#define _170HX_XRAY_OTP_JOURNAL_H

#ifdef XRAY_OTP_HOST_TEST
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef uint8_t xray_j_u8;
typedef uint32_t xray_j_u32;
typedef uint64_t xray_j_u64;
#else
#include <linux/types.h>
typedef __u8 xray_j_u8;
typedef __u32 xray_j_u32;
typedef __u64 xray_j_u64;
#endif

#define XRAY_OTP_JOURNAL_RECORD_BYTES 96U
#define XRAY_OTP_JOURNAL_VERSION 1U
#define XRAY_OTP_JOURNAL_MAX_RECORDS 12U

enum xray_otp_journal_event {
	XRAY_OTP_J_SESSION_CREATED = 1,
	XRAY_OTP_J_CAPSULE_VERIFIED,
	XRAY_OTP_J_PREFLIGHT_VERIFIED,
	XRAY_OTP_J_SETUP_INTENT,
	XRAY_OTP_J_WATCHDOG_ARMED,
	XRAY_OTP_J_SOURCE_ASSERTED,
	XRAY_OTP_J_ATTEMPT_CONSUMED,
	XRAY_OTP_J_COMMAND_IDLE,
	XRAY_OTP_J_SOURCE_LOW,
	XRAY_OTP_J_POST_VERIFIED,
	XRAY_OTP_J_PENDING_COLD,
	XRAY_OTP_J_COMPLETE,
	XRAY_OTP_J_POISON,
};

enum xray_otp_journal_recovery {
	XRAY_OTP_J_RECOVERY_NO_RECORD = 0,
	XRAY_OTP_J_RECOVERY_REFUSE,
	XRAY_OTP_J_RECOVERY_POISON,
	XRAY_OTP_J_RECOVERY_PENDING_COLD,
	XRAY_OTP_J_RECOVERY_COMPLETE,
	XRAY_OTP_J_RECOVERY_UNCHECKED,
};

struct xray_otp_journal_ctx {
	xray_j_u8 capsule_sha256[32];
	xray_j_u8 session_nonce[16];
	xray_j_u64 probe_generation;
	xray_j_u64 device_epoch;
	xray_j_u64 next_sequence;
	xray_j_u32 previous_crc32c;
	enum xray_otp_journal_event last_event;
	bool invalid;
	bool replayed;
};

/* In-memory fault-model input, not a wire format or a trust anchor. A future
 * production caller must authenticate and independently persist these values
 * before using them. Exact equality intentionally poisons partial commits. */
struct xray_otp_journal_anchor_model {
	xray_j_u8 capsule_sha256[32];
	xray_j_u8 session_nonce[16];
	xray_j_u64 probe_generation;
	xray_j_u64 device_epoch;
	xray_j_u64 tail_sequence;
	xray_j_u32 tail_crc32c;
	enum xray_otp_journal_event tail_event;
};

/* ctx must be zero-initialized and never used; a same-context reinit refuses
 * so a poisoned or consumed local state cannot be erased through this API. */
int xray_otp_journal_init(struct xray_otp_journal_ctx *ctx,
			  const xray_j_u8 capsule_sha256[32],
			  const xray_j_u8 session_nonce[16],
			  xray_j_u64 probe_generation, xray_j_u64 device_epoch);
/* Prepare does not change ctx. The caller must persist and flush the exact
 * bytes before calling accept. Neither function proves a flush occurred. */
int xray_otp_journal_prepare(const struct xray_otp_journal_ctx *ctx,
			     enum xray_otp_journal_event event,
			     xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES]);
int xray_otp_journal_accept(
	struct xray_otp_journal_ctx *ctx,
	const xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES]);
int xray_otp_journal_replay(struct xray_otp_journal_ctx *ctx,
			    const xray_j_u8 *records, size_t length,
			    xray_j_u64 trusted_minimum_sequence);
/* Checks an externally declared anchor and an optional independent sequence
 * floor against a read-only replay. Neither input is trusted by this model. */
int xray_otp_journal_replay_anchor_model(
	struct xray_otp_journal_ctx *ctx, const xray_j_u8 *records,
	size_t length, const struct xray_otp_journal_anchor_model *anchor,
	xray_j_u64 declared_minimum_sequence);
enum xray_otp_journal_recovery
xray_otp_journal_recovery_state(const struct xray_otp_journal_ctx *ctx);

#endif /* _170HX_XRAY_OTP_JOURNAL_H */
