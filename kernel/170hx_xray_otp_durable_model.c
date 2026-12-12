// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
#ifdef XRAY_OTP_HOST_TEST
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#else
#include <linux/errno.h>
#include <linux/slab.h>
#include <linux/string.h>
#endif

#include "170hx_xray_otp_durable_model.h"

#if defined(XRAY_OTP_ENABLE_REAL_HW)
#error "The durable sink model cannot authorize a real-hardware OTP backend"
#endif

static xray_j_u32 xray_d_get32(const xray_j_u8 *bytes)
{
	xray_j_u32 result = 0;
	unsigned int index;

	for (index = 0; index < 4; ++index)
		result |= (xray_j_u32)bytes[index] << (8U * index);
	return result;
}

static struct xray_otp_journal_anchor_model
xray_d_anchor(const struct xray_otp_journal_ctx *ctx, xray_j_u64 sequence,
	      xray_j_u32 crc, enum xray_otp_journal_event event)
{
	struct xray_otp_journal_anchor_model anchor = { 0 };

	memcpy(anchor.capsule_sha256, ctx->capsule_sha256,
	       sizeof(anchor.capsule_sha256));
	memcpy(anchor.session_nonce, ctx->session_nonce,
	       sizeof(anchor.session_nonce));
	anchor.probe_generation = ctx->probe_generation;
	anchor.device_epoch = ctx->device_epoch;
	anchor.tail_sequence = sequence;
	anchor.tail_crc32c = crc;
	anchor.tail_event = event;
	return anchor;
}

static bool
xray_d_anchor_equal(const struct xray_otp_journal_anchor_model *left,
		    const struct xray_otp_journal_anchor_model *right)
{
	return !memcmp(left->capsule_sha256, right->capsule_sha256, 32) &&
	       !memcmp(left->session_nonce, right->session_nonce, 16) &&
	       left->probe_generation == right->probe_generation &&
	       left->device_epoch == right->device_epoch &&
	       left->tail_sequence == right->tail_sequence &&
	       left->tail_crc32c == right->tail_crc32c &&
	       left->tail_event == right->tail_event;
}

static int xray_d_load(const struct xray_otp_durable_sink_model *sink,
		       void *opaque, xray_j_u8 *records, size_t *length,
		       struct xray_otp_journal_anchor_model *anchor,
		       bool *present)
{
	const struct xray_otp_journal_anchor_model empty = { 0 };

	*length = 0;
	*present = false;
	memset(anchor, 0, sizeof(*anchor));
	if (sink->load_pair(opaque, records, XRAY_OTP_DURABLE_MODEL_MAX_BYTES,
			    length, anchor, present) ||
	    *length > XRAY_OTP_DURABLE_MODEL_MAX_BYTES ||
	    *length % XRAY_OTP_JOURNAL_RECORD_BYTES)
		return -EIO;
	/* An absent pair must be empty in both stores. A stale anchor with its
	 * presence bit cleared is still evidence of an uncertain prior session. */
	if ((!*present && (*length || !xray_d_anchor_equal(anchor, &empty))) ||
	    (*present && !*length))
		return -ESTALE;
	return 0;
}

int xray_otp_journal_commit_pair_model(
	struct xray_otp_journal_ctx *ctx, enum xray_otp_journal_event event,
	const struct xray_otp_durable_sink_model *sink, void *opaque,
	xray_j_u64 declared_minimum_sequence)
{
	xray_j_u8 before[XRAY_OTP_DURABLE_MODEL_MAX_BYTES] = { 0 };
	xray_j_u8 *after;
	xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES];
	struct xray_otp_journal_anchor_model prior_anchor, read_anchor;
	struct xray_otp_journal_anchor_model next_anchor;
	struct xray_otp_journal_ctx replay = { 0 };
	size_t before_length, after_length;
	bool prior_present, after_present;
	int ret;

	if (!ctx || !sink || !sink->load_pair || !sink->append_record_flush ||
	    !sink->write_anchor_flush)
		return -EINVAL;
	ret = xray_otp_journal_prepare(ctx, event, record);
	if (ret)
		return ret;
	if (ctx->next_sequence > XRAY_OTP_JOURNAL_MAX_RECORDS) {
		ctx->invalid = true;
		return -E2BIG;
	}
#ifdef XRAY_OTP_HOST_TEST
	after = malloc(XRAY_OTP_DURABLE_MODEL_MAX_BYTES);
#else
	after = kmalloc(XRAY_OTP_DURABLE_MODEL_MAX_BYTES, GFP_KERNEL);
#endif
	if (!after) {
		ctx->invalid = true;
		return -ENOMEM;
	}
	ret = xray_d_load(sink, opaque, before, &before_length, &prior_anchor,
			  &prior_present);
	if (ret)
		goto poison;
	if (ctx->next_sequence == 1) {
		if (before_length || prior_present ||
		    declared_minimum_sequence) {
			ret = -ESTALE;
			goto poison;
		}
	} else {
		struct xray_otp_journal_anchor_model expected =
			xray_d_anchor(ctx, ctx->next_sequence - 1,
				      ctx->previous_crc32c, ctx->last_event);

		if (!prior_present ||
		    before_length != (size_t)(ctx->next_sequence - 1) *
					     XRAY_OTP_JOURNAL_RECORD_BYTES ||
		    !xray_d_anchor_equal(&prior_anchor, &expected)) {
			ret = -ESTALE;
			goto poison;
		}
		ret = xray_otp_journal_init(&replay, ctx->capsule_sha256,
					    ctx->session_nonce,
					    ctx->probe_generation,
					    ctx->device_epoch);
		if (ret)
			goto poison;
		ret = xray_otp_journal_replay_anchor_model(
			&replay, before, before_length, &prior_anchor,
			declared_minimum_sequence);
		if (ret)
			goto poison;
	}
	next_anchor = xray_d_anchor(ctx, ctx->next_sequence,
				    xray_d_get32(record + 92U), event);
	if (sink->append_record_flush(opaque, record) ||
	    sink->write_anchor_flush(opaque, &next_anchor)) {
		ret = -EIO;
		goto poison;
	}
	ret = xray_d_load(sink, opaque, after, &after_length, &read_anchor,
			  &after_present);
	if (ret)
		goto poison;
	if (!after_present ||
	    after_length != before_length + XRAY_OTP_JOURNAL_RECORD_BYTES ||
	    memcmp(after, before, before_length) ||
	    memcmp(after + before_length, record, sizeof(record)) ||
	    !xray_d_anchor_equal(&read_anchor, &next_anchor)) {
		ret = -ESTALE;
		goto poison;
	}
	ret = xray_otp_journal_accept(ctx, record);
	if (ret)
		goto poison;
#ifdef XRAY_OTP_HOST_TEST
	free(after);
#else
	kfree(after);
#endif
	return 0;

poison:
	ctx->invalid = true;
#ifdef XRAY_OTP_HOST_TEST
	free(after);
#else
	kfree(after);
#endif
	return ret;
}
