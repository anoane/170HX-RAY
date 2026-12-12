// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
/* Hardware-inert pair-commit fault harness; no GPU or persistent backend. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "170hx_xray_otp_durable_model.h"

enum fake_cut {
	CUT_NONE,
	CUT_PRE_READ,
	CUT_APPEND_BEFORE,
	CUT_APPEND_TORN,
	CUT_APPEND_AFTER,
	CUT_ANCHOR_BEFORE,
	CUT_ANCHOR_AFTER,
	CUT_POST_READ,
	CUT_POST_READ_STALE,
	CUT_POST_READ_PRIOR_BYTE,
	CUT_POST_READ_NEW_BYTE,
	CUT_APPEND_PRIOR_CHANGE,
};

struct fake_store {
	uint8_t records[XRAY_OTP_DURABLE_MODEL_MAX_BYTES];
	size_t length;
	struct xray_otp_journal_anchor_model anchor;
	bool present;
	enum fake_cut cut;
	unsigned int loads;
	unsigned int appends;
	unsigned int anchors;
};

static uint8_t capsule[32];
static uint8_t nonce[16];

static struct xray_otp_journal_ctx new_ctx(void)
{
	struct xray_otp_journal_ctx ctx = { 0 };

	assert(xray_otp_journal_init(&ctx, capsule, nonce, 0x1234, 0x5678) == 0);
	return ctx;
}

static int fake_load(void *opaque, xray_j_u8 *records, size_t capacity,
		     size_t *length,
		     struct xray_otp_journal_anchor_model *anchor,
		     bool *present)
{
	struct fake_store *store = opaque;
	unsigned int ordinal = store->loads++;

	if ((ordinal == 0 && store->cut == CUT_PRE_READ) ||
	    (ordinal == 1 && store->cut == CUT_POST_READ))
		return -EIO;
	assert(store->length <= capacity);
	memcpy(records, store->records, store->length);
	*length = store->length;
	*anchor = store->anchor;
	*present = store->present;
	if (ordinal == 1 && store->cut == CUT_POST_READ_STALE)
		anchor->tail_crc32c ^= 1U;
	if (ordinal == 1 && store->cut == CUT_POST_READ_PRIOR_BYTE)
		records[40U] ^= 1U;
	if (ordinal == 1 && store->cut == CUT_POST_READ_NEW_BYTE)
		records[store->length - 1U] ^= 1U;
	return 0;
}

static int fake_append(void *opaque,
		       const xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES])
{
	struct fake_store *store = opaque;

	store->appends++;
	if (store->cut == CUT_APPEND_BEFORE)
		return -EIO;
	assert(store->length + XRAY_OTP_JOURNAL_RECORD_BYTES <=
	       sizeof(store->records));
	if (store->cut == CUT_APPEND_TORN) {
		memcpy(store->records + store->length, record,
		       XRAY_OTP_JOURNAL_RECORD_BYTES / 2U);
		store->length += XRAY_OTP_JOURNAL_RECORD_BYTES / 2U;
		return -EIO;
	}
	memcpy(store->records + store->length, record,
	       XRAY_OTP_JOURNAL_RECORD_BYTES);
	store->length += XRAY_OTP_JOURNAL_RECORD_BYTES;
	if (store->cut == CUT_APPEND_PRIOR_CHANGE)
		store->records[40U] ^= 1U;
	return store->cut == CUT_APPEND_AFTER ? -EIO : 0;
}

static int fake_anchor(void *opaque,
		       const struct xray_otp_journal_anchor_model *anchor)
{
	struct fake_store *store = opaque;

	store->anchors++;
	if (store->cut == CUT_ANCHOR_BEFORE)
		return -EIO;
	store->anchor = *anchor;
	store->present = true;
	return store->cut == CUT_ANCHOR_AFTER ? -EIO : 0;
}

static const struct xray_otp_durable_sink_model fake_ops = {
	.load_pair = fake_load,
	.append_record_flush = fake_append,
	.write_anchor_flush = fake_anchor,
};

static void reset_calls(struct fake_store *store, enum fake_cut cut)
{
	store->cut = cut;
	store->loads = 0;
	store->appends = 0;
	store->anchors = 0;
}

static void prefill_source_asserted(struct fake_store *store,
				    struct xray_otp_journal_ctx *ctx)
{
	unsigned int event;

	for (event = XRAY_OTP_J_SESSION_CREATED;
	     event <= XRAY_OTP_J_SOURCE_ASSERTED; ++event) {
		reset_calls(store, CUT_NONE);
		assert(xray_otp_journal_commit_pair_model(
			       ctx, (enum xray_otp_journal_event)event,
			       &fake_ops, store, event - 1U) == 0);
		assert(store->loads == 2);
		assert(store->appends == 1);
		assert(store->anchors == 1);
	}
}

static enum xray_otp_journal_recovery recover(struct fake_store *store,
					      int *replay_result)
{
	struct xray_otp_journal_ctx recovered = new_ctx();

	*replay_result = xray_otp_journal_replay_anchor_model(
		&recovered, store->records, store->length,
		&store->anchor, 0);
	assert(xray_otp_journal_prepare(
		       &recovered, XRAY_OTP_J_COMMAND_IDLE,
		       (uint8_t[XRAY_OTP_JOURNAL_RECORD_BYTES]){ 0 }) == -EPERM);
	return xray_otp_journal_recovery_state(&recovered);
}

static void test_complete_pair_and_terminal_state(void)
{
	struct fake_store store = { 0 };
	struct xray_otp_journal_ctx ctx = new_ctx();
	unsigned int event;
	int replay_result;

	for (event = XRAY_OTP_J_SESSION_CREATED;
	     event <= XRAY_OTP_J_COMPLETE; ++event) {
		reset_calls(&store, CUT_NONE);
		assert(xray_otp_journal_commit_pair_model(
			       &ctx, (enum xray_otp_journal_event)event,
			       &fake_ops, &store, event - 1U) == 0);
		assert(store.length ==
		       (size_t)event * XRAY_OTP_JOURNAL_RECORD_BYTES);
	}
	assert(recover(&store, &replay_result) ==
	       XRAY_OTP_J_RECOVERY_COMPLETE);
	assert(replay_result == 0);
	reset_calls(&store, CUT_NONE);
	assert(xray_otp_journal_commit_pair_model(
		       &ctx, XRAY_OTP_J_ATTEMPT_CONSUMED,
		       &fake_ops, &store, XRAY_OTP_J_COMPLETE) == -EPROTO);
	assert(store.loads == 0 && store.appends == 0);
}

static void test_every_attempt_cut_poisoned(void)
{
	const enum fake_cut cuts[] = {
		CUT_PRE_READ, CUT_APPEND_BEFORE, CUT_APPEND_TORN,
		CUT_APPEND_AFTER, CUT_ANCHOR_BEFORE, CUT_ANCHOR_AFTER,
		CUT_POST_READ, CUT_POST_READ_STALE,
		CUT_POST_READ_PRIOR_BYTE, CUT_POST_READ_NEW_BYTE,
		CUT_APPEND_PRIOR_CHANGE,
	};
	size_t index;

	for (index = 0; index < sizeof(cuts) / sizeof(cuts[0]); ++index) {
		struct fake_store store = { 0 };
		struct xray_otp_journal_ctx ctx = new_ctx();
		unsigned int appends;
		int replay_result;

		prefill_source_asserted(&store, &ctx);
		reset_calls(&store, cuts[index]);
		assert(xray_otp_journal_commit_pair_model(
			       &ctx, XRAY_OTP_J_ATTEMPT_CONSUMED,
			       &fake_ops, &store,
			       XRAY_OTP_J_SOURCE_ASSERTED) < 0);
		assert(ctx.invalid);
		assert(xray_otp_journal_recovery_state(&ctx) ==
		       XRAY_OTP_J_RECOVERY_POISON);
		appends = store.appends;
		assert(xray_otp_journal_commit_pair_model(
			       &ctx, XRAY_OTP_J_ATTEMPT_CONSUMED,
			       &fake_ops, &store,
			       XRAY_OTP_J_SOURCE_ASSERTED) == -EPERM);
		assert(store.appends == appends);
		assert(recover(&store, &replay_result) ==
		       XRAY_OTP_J_RECOVERY_POISON);
		if (cuts[index] == CUT_APPEND_TORN ||
		    cuts[index] == CUT_APPEND_AFTER ||
		    cuts[index] == CUT_ANCHOR_BEFORE)
			assert(replay_result < 0);
	}
}

static void test_stale_prior_pair_refuses_without_append(void)
{
	struct fake_store store = { 0 };
	struct xray_otp_journal_ctx ctx = new_ctx();

	prefill_source_asserted(&store, &ctx);
	store.anchor.tail_crc32c ^= 1U;
	reset_calls(&store, CUT_NONE);
	assert(xray_otp_journal_commit_pair_model(
		       &ctx, XRAY_OTP_J_ATTEMPT_CONSUMED,
		       &fake_ops, &store, XRAY_OTP_J_SOURCE_ASSERTED) == -ESTALE);
	assert(ctx.invalid && store.appends == 0 && store.anchors == 0);

	memset(&store, 0, sizeof(store));
	ctx = new_ctx();
	prefill_source_asserted(&store, &ctx);
	store.records[3U * XRAY_OTP_JOURNAL_RECORD_BYTES + 40U] ^= 1U;
	reset_calls(&store, CUT_NONE);
	assert(xray_otp_journal_commit_pair_model(
		       &ctx, XRAY_OTP_J_ATTEMPT_CONSUMED,
		       &fake_ops, &store, XRAY_OTP_J_SOURCE_ASSERTED) < 0);
	assert(ctx.invalid && store.appends == 0 && store.anchors == 0);

	memset(&store, 0, sizeof(store));
	ctx = new_ctx();
	prefill_source_asserted(&store, &ctx);
	reset_calls(&store, CUT_NONE);
	assert(xray_otp_journal_commit_pair_model(
		       &ctx, XRAY_OTP_J_ATTEMPT_CONSUMED,
		       &fake_ops, &store, XRAY_OTP_J_ATTEMPT_CONSUMED) == -ESTALE);
	assert(ctx.invalid && store.appends == 0 && store.anchors == 0);
}

static void test_orphan_pair_refuses_new_session(void)
{
	struct fake_store store = { 0 };
	struct xray_otp_journal_ctx ctx;

	/* A missing presence marker cannot hide a retained anchor. */
	store.anchor.tail_sequence = 1U;
	ctx = new_ctx();
	reset_calls(&store, CUT_NONE);
	assert(xray_otp_journal_commit_pair_model(
		       &ctx, XRAY_OTP_J_SESSION_CREATED,
		       &fake_ops, &store, 0) == -ESTALE);
	assert(ctx.invalid && store.appends == 0 && store.anchors == 0);

	/* Neither a record without an anchor nor an anchor without records is
	 * a verified empty pair. Both refuse before a new append. */
	memset(&store, 0, sizeof(store));
	store.length = XRAY_OTP_JOURNAL_RECORD_BYTES;
	ctx = new_ctx();
	reset_calls(&store, CUT_NONE);
	assert(xray_otp_journal_commit_pair_model(
		       &ctx, XRAY_OTP_J_SESSION_CREATED,
		       &fake_ops, &store, 0) == -ESTALE);
	assert(ctx.invalid && store.appends == 0 && store.anchors == 0);

	memset(&store, 0, sizeof(store));
	store.present = true;
	ctx = new_ctx();
	reset_calls(&store, CUT_NONE);
	assert(xray_otp_journal_commit_pair_model(
		       &ctx, XRAY_OTP_J_SESSION_CREATED,
		       &fake_ops, &store, 0) == -ESTALE);
	assert(ctx.invalid && store.appends == 0 && store.anchors == 0);
}

int main(void)
{
	unsigned int index;

	for (index = 0; index < sizeof(capsule); ++index)
		capsule[index] = (uint8_t)(index + 1U);
	for (index = 0; index < sizeof(nonce); ++index)
		nonce[index] = (uint8_t)(index + 0x80U);
	test_complete_pair_and_terminal_state();
	test_every_attempt_cut_poisoned();
	test_stale_prior_pair_refuses_without_append();
	test_orphan_pair_refuses_new_session();
	puts("hardware-inert paired-sink commit fault tests: pass");
	return 0;
}
