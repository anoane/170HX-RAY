// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
#ifdef XRAY_OTP_HOST_TEST
#include <errno.h>
#include <string.h>
#else
#include <linux/errno.h>
#include <linux/string.h>
#endif

#include "170hx_xray_otp_journal.h"

#if defined(XRAY_OTP_ENABLE_REAL_HW)
#error "The journal model cannot authorize a real-hardware OTP backend"
#endif

/* Fixed little-endian wire record. These checks detect accidental tearing and
 * reorder. CRC32C is not an authenticator or a rollback-resistant anchor. */
#define XRAY_J_MAGIC "XRAYJNL1"
#define XRAY_J_OFF_VERSION 8U
#define XRAY_J_OFF_EVENT 12U
#define XRAY_J_OFF_SEQUENCE 16U
#define XRAY_J_OFF_GENERATION 24U
#define XRAY_J_OFF_EPOCH 32U
#define XRAY_J_OFF_NONCE 40U
#define XRAY_J_OFF_CAPSULE 56U
#define XRAY_J_OFF_PREVIOUS_CRC 88U
#define XRAY_J_OFF_CRC 92U

static bool xray_j_nonzero(const xray_j_u8 *bytes, size_t count)
{
	size_t index;

	for (index = 0; index < count; ++index)
		if (bytes[index])
			return true;
	return false;
}

static void xray_j_put32(xray_j_u8 *bytes, xray_j_u32 value)
{
	unsigned int index;

	for (index = 0; index < 4; ++index)
		bytes[index] = (xray_j_u8)(value >> (index * 8));
}

static void xray_j_put64(xray_j_u8 *bytes, xray_j_u64 value)
{
	unsigned int index;

	for (index = 0; index < 8; ++index)
		bytes[index] = (xray_j_u8)(value >> (index * 8));
}

static xray_j_u32 xray_j_get32(const xray_j_u8 *bytes)
{
	xray_j_u32 value = 0;
	unsigned int index;

	for (index = 0; index < 4; ++index)
		value |= (xray_j_u32)bytes[index] << (index * 8);
	return value;
}

static xray_j_u64 xray_j_get64(const xray_j_u8 *bytes)
{
	xray_j_u64 value = 0;
	unsigned int index;

	for (index = 0; index < 8; ++index)
		value |= (xray_j_u64)bytes[index] << (index * 8);
	return value;
}

static xray_j_u32 xray_j_crc32c(const xray_j_u8 *bytes, size_t count)
{
	xray_j_u32 crc = ~0U;
	size_t index;
	unsigned int bit;

	for (index = 0; index < count; ++index) {
		crc ^= bytes[index];
		for (bit = 0; bit < 8; ++bit)
			crc = (crc >> 1U) ^ ((crc & 1U) ? 0x82f63b78U : 0U);
	}
	return ~crc;
}

static bool xray_j_event_allowed(enum xray_otp_journal_event previous,
				 enum xray_otp_journal_event next)
{
	if (previous == XRAY_OTP_J_COMPLETE || previous == XRAY_OTP_J_POISON)
		return false;
	if (next == XRAY_OTP_J_POISON)
		return previous != 0;
	return next == previous + 1 && next <= XRAY_OTP_J_COMPLETE;
}

int xray_otp_journal_init(struct xray_otp_journal_ctx *ctx,
			  const xray_j_u8 capsule_sha256[32],
			  const xray_j_u8 session_nonce[16],
			  xray_j_u64 probe_generation, xray_j_u64 device_epoch)
{
	if (!ctx || !capsule_sha256 || !session_nonce || !probe_generation ||
	    !device_epoch || !xray_j_nonzero(capsule_sha256, 32) ||
	    !xray_j_nonzero(session_nonce, 16))
		return -EINVAL;
	/* The caller must pass a zero-initialized, never-used context. Resetting
	 * an active or failed object would erase its local consumed/poison state.
	 * Persistent anti-rollback still requires an independent trusted sink. */
	if (ctx->next_sequence || ctx->previous_crc32c || ctx->last_event ||
	    ctx->probe_generation || ctx->device_epoch || ctx->invalid ||
	    ctx->replayed || xray_j_nonzero(ctx->capsule_sha256, 32) ||
	    xray_j_nonzero(ctx->session_nonce, 16))
		return -EALREADY;
	memset(ctx, 0, sizeof(*ctx));
	memcpy(ctx->capsule_sha256, capsule_sha256, 32);
	memcpy(ctx->session_nonce, session_nonce, 16);
	ctx->probe_generation = probe_generation;
	ctx->device_epoch = device_epoch;
	ctx->next_sequence = 1;
	return 0;
}

int xray_otp_journal_prepare(const struct xray_otp_journal_ctx *ctx,
			     enum xray_otp_journal_event event,
			     xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES])
{
	if (!ctx || !record)
		return -EINVAL;
	if (ctx->invalid || ctx->replayed || !ctx->next_sequence ||
	    !ctx->probe_generation || !ctx->device_epoch ||
	    !xray_j_nonzero(ctx->capsule_sha256, 32) ||
	    !xray_j_nonzero(ctx->session_nonce, 16))
		return -EPERM;
	if (!xray_j_event_allowed(ctx->last_event, event))
		return -EPROTO;
	memset(record, 0, XRAY_OTP_JOURNAL_RECORD_BYTES);
	memcpy(record, XRAY_J_MAGIC, 8);
	xray_j_put32(record + XRAY_J_OFF_VERSION, XRAY_OTP_JOURNAL_VERSION);
	xray_j_put32(record + XRAY_J_OFF_EVENT, (xray_j_u32)event);
	xray_j_put64(record + XRAY_J_OFF_SEQUENCE, ctx->next_sequence);
	xray_j_put64(record + XRAY_J_OFF_GENERATION, ctx->probe_generation);
	xray_j_put64(record + XRAY_J_OFF_EPOCH, ctx->device_epoch);
	memcpy(record + XRAY_J_OFF_NONCE, ctx->session_nonce, 16);
	memcpy(record + XRAY_J_OFF_CAPSULE, ctx->capsule_sha256, 32);
	xray_j_put32(record + XRAY_J_OFF_PREVIOUS_CRC, ctx->previous_crc32c);
	xray_j_put32(record + XRAY_J_OFF_CRC,
		     xray_j_crc32c(record, XRAY_J_OFF_CRC));
	return 0;
}

int xray_otp_journal_accept(
	struct xray_otp_journal_ctx *ctx,
	const xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES])
{
	enum xray_otp_journal_event event;
	xray_j_u32 crc;
	int ret = -EBADMSG;

	if (!ctx || !record)
		return -EINVAL;
	if (ctx->invalid || ctx->replayed)
		return -EPERM;
	/* A zeroed context could otherwise accept a CRC-correct sequence-zero
	 * record with all-zero identity fields and then prepare the next event. */
	if (!ctx->next_sequence || !ctx->probe_generation ||
	    !ctx->device_epoch || !xray_j_nonzero(ctx->capsule_sha256, 32) ||
	    !xray_j_nonzero(ctx->session_nonce, 16)) {
		ctx->invalid = true;
		return -EPERM;
	}
	crc = xray_j_get32(record + XRAY_J_OFF_CRC);
	if (memcmp(record, XRAY_J_MAGIC, 8) != 0 ||
	    xray_j_get32(record + XRAY_J_OFF_VERSION) !=
		    XRAY_OTP_JOURNAL_VERSION ||
	    crc != xray_j_crc32c(record, XRAY_J_OFF_CRC) ||
	    xray_j_get32(record + XRAY_J_OFF_PREVIOUS_CRC) !=
		    ctx->previous_crc32c)
		goto invalid;
	if (xray_j_get64(record + XRAY_J_OFF_SEQUENCE) != ctx->next_sequence) {
		ret = -ESTALE;
		goto invalid;
	}
	if (xray_j_get64(record + XRAY_J_OFF_GENERATION) !=
		    ctx->probe_generation ||
	    xray_j_get64(record + XRAY_J_OFF_EPOCH) != ctx->device_epoch ||
	    memcmp(record + XRAY_J_OFF_NONCE, ctx->session_nonce, 16) != 0 ||
	    memcmp(record + XRAY_J_OFF_CAPSULE, ctx->capsule_sha256, 32) != 0) {
		ret = -ESTALE;
		goto invalid;
	}
	event = (enum xray_otp_journal_event)xray_j_get32(record +
							  XRAY_J_OFF_EVENT);
	if (!xray_j_event_allowed(ctx->last_event, event)) {
		ret = -EPROTO;
		goto invalid;
	}
	ctx->last_event = event;
	ctx->previous_crc32c = crc;
	ctx->next_sequence++;
	if (!ctx->next_sequence)
		ctx->invalid = true;
	return ctx->invalid ? -EOVERFLOW : 0;

invalid:
	ctx->invalid = true;
	return ret;
}

int xray_otp_journal_replay(struct xray_otp_journal_ctx *ctx,
			    const xray_j_u8 *records, size_t length,
			    xray_j_u64 trusted_minimum_sequence)
{
	size_t offset;
	int ret;

	if (!ctx || !ctx->next_sequence)
		return -EINVAL;
	/* Replay is valid only on a fresh context. In particular, a failed
	 * accept must never be laundered into NO_RECORD by an empty replay. */
	if (ctx->invalid || ctx->replayed || ctx->last_event ||
	    ctx->next_sequence != 1 || ctx->previous_crc32c ||
	    !ctx->probe_generation || !ctx->device_epoch ||
	    !xray_j_nonzero(ctx->capsule_sha256, 32) ||
	    !xray_j_nonzero(ctx->session_nonce, 16)) {
		ctx->invalid = true;
		ctx->replayed = true;
		return -EPERM;
	}
	if (!records || !length) {
		ctx->invalid = trusted_minimum_sequence != 0 || length != 0;
		ctx->replayed = true;
		return ctx->invalid ? -ESTALE : -ENODATA;
	}
	if (length > (size_t)XRAY_OTP_JOURNAL_MAX_RECORDS *
			     XRAY_OTP_JOURNAL_RECORD_BYTES) {
		ctx->invalid = true;
		ctx->replayed = true;
		return -E2BIG;
	}
	if (length % XRAY_OTP_JOURNAL_RECORD_BYTES) {
		ctx->invalid = true;
		ctx->replayed = true;
		return -EBADMSG;
	}
	for (offset = 0; offset < length;
	     offset += XRAY_OTP_JOURNAL_RECORD_BYTES) {
		ret = xray_otp_journal_accept(ctx, records + offset);
		if (ret) {
			ctx->replayed = true;
			return ret;
		}
	}
	if (ctx->next_sequence - 1 < trusted_minimum_sequence) {
		ctx->invalid = true;
		ctx->replayed = true;
		return -ESTALE;
	}
	ctx->replayed = true;
	return 0;
}

int xray_otp_journal_replay_anchor_model(
	struct xray_otp_journal_ctx *ctx, const xray_j_u8 *records,
	size_t length, const struct xray_otp_journal_anchor_model *anchor,
	xray_j_u64 declared_minimum_sequence)
{
	int ret;

	if (!ctx || !anchor || !ctx->next_sequence)
		return -EINVAL;
	if (ctx->invalid || ctx->replayed || ctx->last_event ||
	    ctx->next_sequence != 1 || ctx->previous_crc32c) {
		ctx->invalid = true;
		ctx->replayed = true;
		return -EPERM;
	}
	if (!records || !length || !anchor->tail_sequence ||
	    anchor->tail_sequence > XRAY_OTP_JOURNAL_MAX_RECORDS ||
	    anchor->tail_sequence < declared_minimum_sequence ||
	    anchor->tail_event < XRAY_OTP_J_SESSION_CREATED ||
	    anchor->tail_event > XRAY_OTP_J_POISON ||
	    anchor->probe_generation != ctx->probe_generation ||
	    anchor->device_epoch != ctx->device_epoch ||
	    memcmp(anchor->session_nonce, ctx->session_nonce, 16) != 0 ||
	    memcmp(anchor->capsule_sha256, ctx->capsule_sha256, 32) != 0) {
		ctx->invalid = true;
		ctx->replayed = true;
		return -ESTALE;
	}
	ret = xray_otp_journal_replay(ctx, records, length,
				      declared_minimum_sequence);
	if (ret)
		return ret;
	if (ctx->next_sequence - 1 != anchor->tail_sequence ||
	    ctx->previous_crc32c != anchor->tail_crc32c ||
	    ctx->last_event != anchor->tail_event) {
		ctx->invalid = true;
		return -ESTALE;
	}
	return 0;
}

enum xray_otp_journal_recovery
xray_otp_journal_recovery_state(const struct xray_otp_journal_ctx *ctx)
{
	if (!ctx || ctx->invalid || !ctx->next_sequence ||
	    !ctx->probe_generation || !ctx->device_epoch ||
	    !xray_j_nonzero(ctx->capsule_sha256, 32) ||
	    !xray_j_nonzero(ctx->session_nonce, 16) ||
	    ctx->last_event == XRAY_OTP_J_POISON)
		return XRAY_OTP_J_RECOVERY_POISON;
	if (!ctx->replayed && ctx->last_event == 0)
		return XRAY_OTP_J_RECOVERY_UNCHECKED;
	if (ctx->last_event == XRAY_OTP_J_COMPLETE)
		return XRAY_OTP_J_RECOVERY_COMPLETE;
	if (ctx->last_event == XRAY_OTP_J_PENDING_COLD)
		return XRAY_OTP_J_RECOVERY_PENDING_COLD;
	if (ctx->last_event >= XRAY_OTP_J_SETUP_INTENT)
		return XRAY_OTP_J_RECOVERY_POISON;
	if (ctx->last_event != 0)
		return XRAY_OTP_J_RECOVERY_REFUSE;
	return XRAY_OTP_J_RECOVERY_NO_RECORD;
}
