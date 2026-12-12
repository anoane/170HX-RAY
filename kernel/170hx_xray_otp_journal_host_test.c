// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
/* Host-only fsync/replay fault harness. It never opens a device or issues IOCTLs. */
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include "170hx_xray_otp_journal.h"

#define MAX_RECORDS 13U
#define MAX_BYTES ((size_t)MAX_RECORDS * XRAY_OTP_JOURNAL_RECORD_BYTES)

static uint8_t capsule[32];
static uint8_t nonce[16];

static struct xray_otp_journal_ctx new_ctx(void)
{
	struct xray_otp_journal_ctx ctx = { 0 };

	assert(xray_otp_journal_init(&ctx, capsule, nonce, 0x1234, 0x5678) ==
	       0);
	return ctx;
}

static void test_init_does_not_clear_same_context_history(void)
{
	struct xray_otp_journal_ctx active = new_ctx();
	struct xray_otp_journal_ctx poisoned = new_ctx();
	uint8_t record[XRAY_OTP_JOURNAL_RECORD_BYTES];
	uint8_t damaged[XRAY_OTP_JOURNAL_RECORD_BYTES] = { 0 };

	assert(xray_otp_journal_prepare(&active, XRAY_OTP_J_SESSION_CREATED,
					 record) == 0);
	assert(xray_otp_journal_accept(&active, record) == 0);
	assert(xray_otp_journal_init(&active, capsule, nonce, 0x1234,
				     0x5678) == -EALREADY);
	assert(active.last_event == XRAY_OTP_J_SESSION_CREATED);
	assert(active.next_sequence == 2);

	assert(xray_otp_journal_accept(&poisoned, damaged) == -EBADMSG);
	assert(poisoned.invalid);
	assert(xray_otp_journal_init(&poisoned, capsule, nonce, 0x1234,
				     0x5678) == -EALREADY);
	assert(xray_otp_journal_recovery_state(&poisoned) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_prepare(&poisoned, XRAY_OTP_J_SESSION_CREATED,
					 record) == -EPERM);
}

static struct xray_otp_journal_anchor_model
anchor_from_ctx(const struct xray_otp_journal_ctx *ctx)
{
	struct xray_otp_journal_anchor_model anchor = { 0 };

	memcpy(anchor.capsule_sha256, ctx->capsule_sha256,
	       sizeof(anchor.capsule_sha256));
	memcpy(anchor.session_nonce, ctx->session_nonce,
	       sizeof(anchor.session_nonce));
	anchor.probe_generation = ctx->probe_generation;
	anchor.device_epoch = ctx->device_epoch;
	anchor.tail_sequence = ctx->next_sequence - 1U;
	anchor.tail_crc32c = ctx->previous_crc32c;
	anchor.tail_event = ctx->last_event;
	return anchor;
}

static void write_all(int fd, const uint8_t *bytes, size_t length)
{
	size_t done = 0;

	while (done < length) {
		ssize_t count = write(fd, bytes + done, length - done);

		assert(count > 0);
		done += (size_t)count;
	}
}

static size_t read_all(int fd, uint8_t bytes[MAX_BYTES])
{
	size_t done = 0;

	assert(lseek(fd, 0, SEEK_SET) == 0);
	while (done < MAX_BYTES) {
		ssize_t count = read(fd, bytes + done, MAX_BYTES - done);

		assert(count >= 0);
		if (count == 0)
			break;
		done += (size_t)count;
	}
	return done;
}

static void commit_record(int fd, struct xray_otp_journal_ctx *ctx,
			  enum xray_otp_journal_event event)
{
	uint8_t record[XRAY_OTP_JOURNAL_RECORD_BYTES];

	assert(xray_otp_journal_prepare(ctx, event, record) == 0);
	assert(lseek(fd, 0, SEEK_END) >= 0);
	write_all(fd, record, sizeof(record));
	/* This is a host durability acknowledgement, not a proof of FUA or a
	 * power-loss-safe storage device. The model advances only after success. */
	assert(fsync(fd) == 0);
	assert(xray_otp_journal_accept(ctx, record) == 0);
}

static void test_each_cut_and_replay(void)
{
	char path[] = "/tmp/xray-otp-journal-XXXXXX";
	uint8_t bytes[MAX_BYTES];
	struct xray_otp_journal_ctx ctx = new_ctx();
	struct xray_otp_journal_ctx recovered;
	int dirfd, fd;
	size_t length;
	unsigned int event;

	dirfd = open("/tmp", O_RDONLY);
	assert(dirfd >= 0);
	fd = mkstemp(path);
	assert(fd >= 0);
	assert(fsync(dirfd) == 0);
	for (event = XRAY_OTP_J_SESSION_CREATED; event <= XRAY_OTP_J_COMPLETE;
	     ++event) {
		commit_record(fd, &ctx, (enum xray_otp_journal_event)event);
		assert(close(fd) == 0);
		fd = open(path, O_RDWR);
		assert(fd >= 0);
		length = read_all(fd, bytes);
		assert(length == (size_t)event * XRAY_OTP_JOURNAL_RECORD_BYTES);
		recovered = new_ctx();
		assert(xray_otp_journal_replay(&recovered, bytes, length,
					       event) == 0);
		assert(recovered.last_event ==
		       (enum xray_otp_journal_event)event);
		assert(recovered.next_sequence == event + 1U);
		assert(xray_otp_journal_prepare(
			       &recovered, XRAY_OTP_J_ATTEMPT_CONSUMED,
			       (uint8_t[XRAY_OTP_JOURNAL_RECORD_BYTES]){ 0 }) ==
		       -EPERM);
		assert(xray_otp_journal_accept(&recovered, bytes) == -EPERM);
		if (event < XRAY_OTP_J_SETUP_INTENT)
			assert(xray_otp_journal_recovery_state(&recovered) ==
			       XRAY_OTP_J_RECOVERY_REFUSE);
		else if (event == XRAY_OTP_J_PENDING_COLD)
			assert(xray_otp_journal_recovery_state(&recovered) ==
			       XRAY_OTP_J_RECOVERY_PENDING_COLD);
		else if (event < XRAY_OTP_J_COMPLETE)
			assert(xray_otp_journal_recovery_state(&recovered) ==
			       XRAY_OTP_J_RECOVERY_POISON);
		else
			assert(xray_otp_journal_recovery_state(&recovered) ==
			       XRAY_OTP_J_RECOVERY_COMPLETE);
	}
	/* An older valid prefix is rejected only when a separate trusted
	 * high-water value survives rollback. Without one it remains parseable. */
	recovered = new_ctx();
	assert(xray_otp_journal_replay(&recovered, bytes,
				       (size_t)(XRAY_OTP_J_COMPLETE - 1U) *
					       XRAY_OTP_JOURNAL_RECORD_BYTES,
				       XRAY_OTP_J_COMPLETE) == -ESTALE);
	assert(xray_otp_journal_recovery_state(&recovered) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	recovered = new_ctx();
	assert(xray_otp_journal_replay(&recovered, bytes,
				       (size_t)(XRAY_OTP_J_COMPLETE - 1U) *
					       XRAY_OTP_JOURNAL_RECORD_BYTES,
				       0) == 0);
	assert(recovered.last_event == XRAY_OTP_J_PENDING_COLD);

	/* Torn final record, bit flip, reordered/duplicate record and identity
	 * substitution all poison the recovered model. */
	recovered = new_ctx();
	assert(xray_otp_journal_replay(&recovered, bytes, length - 1, 0) ==
	       -EBADMSG);
	assert(xray_otp_journal_recovery_state(&recovered) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	bytes[XRAY_OTP_JOURNAL_RECORD_BYTES + 40] ^= 1U;
	recovered = new_ctx();
	assert(xray_otp_journal_replay(&recovered, bytes, length, 0) ==
	       -EBADMSG);
	bytes[XRAY_OTP_JOURNAL_RECORD_BYTES + 40] ^= 1U;
	memcpy(bytes + XRAY_OTP_JOURNAL_RECORD_BYTES, bytes,
	       XRAY_OTP_JOURNAL_RECORD_BYTES);
	recovered = new_ctx();
	assert(xray_otp_journal_replay(&recovered, bytes, length, 0) < 0);
	length = read_all(fd, bytes);
	nonce[0] ^= 1U;
	recovered = new_ctx();
	assert(xray_otp_journal_replay(&recovered, bytes, length, 0) ==
	       -ESTALE);
	nonce[0] ^= 1U;
	assert(close(fd) == 0);
	assert(close(dirfd) == 0);
	assert(unlink(path) == 0);
}

static void test_failed_flush_and_poison_record(void)
{
	struct xray_otp_journal_ctx ctx = new_ctx();
	struct xray_otp_journal_ctx replayed = new_ctx();
	uint8_t records[7U * XRAY_OTP_JOURNAL_RECORD_BYTES];
	uint8_t candidate[XRAY_OTP_JOURNAL_RECORD_BYTES];
	unsigned int event;

	for (event = XRAY_OTP_J_SESSION_CREATED;
	     event <= XRAY_OTP_J_SOURCE_ASSERTED; ++event) {
		uint8_t *record =
			records +
			(size_t)(event - 1U) * XRAY_OTP_JOURNAL_RECORD_BYTES;

		assert(xray_otp_journal_prepare(
			       &ctx, (enum xray_otp_journal_event)event,
			       record) == 0);
		assert(xray_otp_journal_accept(&ctx, record) == 0);
	}
	assert(xray_otp_journal_prepare(&ctx, XRAY_OTP_J_ATTEMPT_CONSUMED,
					candidate) == 0);
	/* A failed/ambiguous flush cannot be acknowledged as consumed. The
	 * already-dirty state still requires poison and no command retry. */
	assert(ctx.last_event == XRAY_OTP_J_SOURCE_ASSERTED);
	assert(xray_otp_journal_recovery_state(&ctx) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_replay(
		       &replayed, records,
		       (size_t)6U * XRAY_OTP_JOURNAL_RECORD_BYTES, 6U) == 0);
	assert(xray_otp_journal_recovery_state(&replayed) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_prepare(&replayed, XRAY_OTP_J_ATTEMPT_CONSUMED,
					candidate) == -EPERM);
	assert(xray_otp_journal_prepare(&ctx, XRAY_OTP_J_POISON, candidate) ==
	       0);
	assert(xray_otp_journal_accept(&ctx, candidate) == 0);
	memcpy(records + (size_t)6U * XRAY_OTP_JOURNAL_RECORD_BYTES, candidate,
	       sizeof(candidate));
	replayed = new_ctx();
	assert(xray_otp_journal_replay(
		       &replayed, records,
		       (size_t)7U * XRAY_OTP_JOURNAL_RECORD_BYTES, 7U) == 0);
	assert(replayed.last_event == XRAY_OTP_J_POISON);
	assert(xray_otp_journal_recovery_state(&ctx) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_prepare(&ctx, XRAY_OTP_J_POISON, candidate) ==
	       -EPROTO);
}

static void test_duplicate_attempt_is_terminal(void)
{
	struct xray_otp_journal_ctx writer = new_ctx();
	struct xray_otp_journal_ctx recovered;
	uint8_t records[8U * XRAY_OTP_JOURNAL_RECORD_BYTES];
	uint8_t candidate[XRAY_OTP_JOURNAL_RECORD_BYTES];
	unsigned int event;

	for (event = XRAY_OTP_J_SESSION_CREATED;
	     event <= XRAY_OTP_J_ATTEMPT_CONSUMED; ++event) {
		uint8_t *record = records +
			(size_t)(event - 1U) * XRAY_OTP_JOURNAL_RECORD_BYTES;

		assert(xray_otp_journal_prepare(
			       &writer, (enum xray_otp_journal_event)event,
			       record) == 0);
		assert(xray_otp_journal_accept(&writer, record) == 0);
	}
	assert(xray_otp_journal_prepare(&writer,
					XRAY_OTP_J_ATTEMPT_CONSUMED,
					candidate) == -EPROTO);
	memcpy(records + 7U * XRAY_OTP_JOURNAL_RECORD_BYTES,
	       records + 6U * XRAY_OTP_JOURNAL_RECORD_BYTES,
	       XRAY_OTP_JOURNAL_RECORD_BYTES);
	recovered = new_ctx();
	assert(xray_otp_journal_replay(&recovered, records,
				       sizeof(records), 7U) < 0);
	assert(xray_otp_journal_recovery_state(&recovered) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_prepare(&recovered, XRAY_OTP_J_COMMAND_IDLE,
					candidate) == -EPERM);
	assert(xray_otp_journal_accept(
		       &writer, records + 6U * XRAY_OTP_JOURNAL_RECORD_BYTES) <
	       0);
	assert(xray_otp_journal_recovery_state(&writer) ==
	       XRAY_OTP_J_RECOVERY_POISON);
}

static void test_empty_and_oversized_replay(void)
{
	struct xray_otp_journal_ctx ctx = new_ctx();
	uint8_t oversized[(XRAY_OTP_JOURNAL_MAX_RECORDS + 1U) *
			  XRAY_OTP_JOURNAL_RECORD_BYTES] = { 0 };

	assert(xray_otp_journal_recovery_state(&ctx) ==
	       XRAY_OTP_J_RECOVERY_UNCHECKED);
	assert(xray_otp_journal_replay(&ctx, NULL, 0, 0) == -ENODATA);
	assert(xray_otp_journal_recovery_state(&ctx) ==
	       XRAY_OTP_J_RECOVERY_NO_RECORD);
	ctx = new_ctx();
	assert(xray_otp_journal_replay(&ctx, NULL, 0, 1) == -ESTALE);
	assert(xray_otp_journal_recovery_state(&ctx) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	ctx = new_ctx();
	assert(xray_otp_journal_replay(&ctx, oversized, sizeof(oversized), 0) ==
	       -E2BIG);
	assert(xray_otp_journal_recovery_state(&ctx) ==
	       XRAY_OTP_J_RECOVERY_POISON);
}

static void test_replay_requires_fresh_context(void)
{
	struct xray_otp_journal_ctx active = new_ctx();
	struct xray_otp_journal_ctx failed = new_ctx();
	struct xray_otp_journal_ctx anchored = new_ctx();
	struct xray_otp_journal_ctx zeroed = { 0 };
	struct xray_otp_journal_ctx shaped = { .next_sequence = 1 };
	struct xray_otp_journal_anchor_model anchor;
	uint8_t record[XRAY_OTP_JOURNAL_RECORD_BYTES];
	uint8_t damaged[XRAY_OTP_JOURNAL_RECORD_BYTES] = { 0 };
	uint8_t sequence_zero[XRAY_OTP_JOURNAL_RECORD_BYTES] = { 0 };

	/* Independent fixed record: sequence, identities and previous CRC are
	 * zero; CRC32C over bytes 0..91 is 0xabdd606a. The old accept path
	 * treated this as SESSION_CREATED on a zeroed context. */
	memcpy(sequence_zero, "XRAYJNL1", 8);
	sequence_zero[8] = 1;
	sequence_zero[12] = 1;
	sequence_zero[92] = 0x6a;
	sequence_zero[93] = 0x60;
	sequence_zero[94] = 0xdd;
	sequence_zero[95] = 0xab;
	assert(xray_otp_journal_recovery_state(&zeroed) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_prepare(&zeroed, XRAY_OTP_J_SESSION_CREATED,
					record) == -EPERM);
	assert(xray_otp_journal_accept(&zeroed, sequence_zero) == -EPERM);
	assert(xray_otp_journal_recovery_state(&zeroed) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_replay(&shaped, NULL, 0, 0) == -EPERM);
	assert(xray_otp_journal_recovery_state(&shaped) ==
	       XRAY_OTP_J_RECOVERY_POISON);

	assert(xray_otp_journal_prepare(&active, XRAY_OTP_J_SESSION_CREATED,
					record) == 0);
	assert(xray_otp_journal_accept(&active, record) == 0);
	assert(xray_otp_journal_replay(&active, NULL, 0, 0) == -EPERM);
	assert(xray_otp_journal_recovery_state(&active) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_prepare(&active, XRAY_OTP_J_POISON, record) ==
	       -EPERM);
	assert(xray_otp_journal_accept(&failed, damaged) == -EBADMSG);
	assert(xray_otp_journal_replay(&failed, NULL, 0, 0) == -EPERM);
	assert(xray_otp_journal_recovery_state(&failed) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	assert(xray_otp_journal_prepare(&anchored, XRAY_OTP_J_SESSION_CREATED,
					record) == 0);
	assert(xray_otp_journal_accept(&anchored, record) == 0);
	anchor = anchor_from_ctx(&anchored);
	assert(xray_otp_journal_replay_anchor_model(&anchored, record,
						    sizeof(record), &anchor,
						    0) == -EPERM);
	assert(xray_otp_journal_recovery_state(&anchored) ==
	       XRAY_OTP_J_RECOVERY_POISON);
}

static void test_anchor_journal_cut_matrix(void)
{
	struct xray_otp_journal_ctx writer = new_ctx();
	struct xray_otp_journal_ctx replayed;
	struct xray_otp_journal_anchor_model anchors[XRAY_OTP_J_COMPLETE];
	struct xray_otp_journal_anchor_model changed;
	uint8_t records[XRAY_OTP_J_COMPLETE * XRAY_OTP_JOURNAL_RECORD_BYTES];
	uint8_t candidate[XRAY_OTP_JOURNAL_RECORD_BYTES];
	unsigned int event;

	for (event = XRAY_OTP_J_SESSION_CREATED; event <= XRAY_OTP_J_COMPLETE;
	     ++event) {
		uint8_t *record =
			records +
			(size_t)(event - 1U) * XRAY_OTP_JOURNAL_RECORD_BYTES;

		assert(xray_otp_journal_prepare(
			       &writer, (enum xray_otp_journal_event)event,
			       record) == 0);
		assert(xray_otp_journal_accept(&writer, record) == 0);
		anchors[event - 1U] = anchor_from_ctx(&writer);
	}
	for (event = XRAY_OTP_J_SESSION_CREATED; event <= XRAY_OTP_J_COMPLETE;
	     ++event) {
		size_t length = (size_t)event * XRAY_OTP_JOURNAL_RECORD_BYTES;

		/* Exact pair is internally coherent. It is not authenticated. */
		replayed = new_ctx();
		assert(xray_otp_journal_replay_anchor_model(
			       &replayed, records, length, &anchors[event - 1U],
			       event) == 0);
		assert(replayed.replayed);
		assert(xray_otp_journal_prepare(&replayed, XRAY_OTP_J_POISON,
						candidate) == -EPERM);
		if (event == XRAY_OTP_J_PENDING_COLD)
			assert(xray_otp_journal_recovery_state(&replayed) ==
			       XRAY_OTP_J_RECOVERY_PENDING_COLD);
		else if (event == XRAY_OTP_J_COMPLETE)
			assert(xray_otp_journal_recovery_state(&replayed) ==
			       XRAY_OTP_J_RECOVERY_COMPLETE);
		else if (event >= XRAY_OTP_J_SETUP_INTENT)
			assert(xray_otp_journal_recovery_state(&replayed) ==
			       XRAY_OTP_J_RECOVERY_POISON);
		else
			assert(xray_otp_journal_recovery_state(&replayed) ==
			       XRAY_OTP_J_RECOVERY_REFUSE);
		if (event == XRAY_OTP_J_COMPLETE)
			continue;
		/* Journal append persisted but anchor update did not. */
		replayed = new_ctx();
		assert(xray_otp_journal_replay_anchor_model(
			       &replayed, records,
			       length + XRAY_OTP_JOURNAL_RECORD_BYTES,
			       &anchors[event - 1U], event) == -ESTALE);
		assert(xray_otp_journal_recovery_state(&replayed) ==
		       XRAY_OTP_J_RECOVERY_POISON);
		/* Anchor advanced but journal append did not. */
		replayed = new_ctx();
		assert(xray_otp_journal_replay_anchor_model(
			       &replayed, records, length, &anchors[event],
			       event) == -ESTALE);
		assert(xray_otp_journal_recovery_state(&replayed) ==
		       XRAY_OTP_J_RECOVERY_POISON);
	}
	/* A snapshot of both stores is undetectable without an independently
	 * retained monotonic floor; the model refuses it when one is supplied. */
	replayed = new_ctx();
	assert(xray_otp_journal_replay_anchor_model(
		       &replayed, records, 3U * XRAY_OTP_JOURNAL_RECORD_BYTES,
		       &anchors[2], 0) == 0);
	replayed = new_ctx();
	assert(xray_otp_journal_replay_anchor_model(
		       &replayed, records, 3U * XRAY_OTP_JOURNAL_RECORD_BYTES,
		       &anchors[2], XRAY_OTP_J_COMPLETE) == -ESTALE);
	assert(xray_otp_journal_recovery_state(&replayed) ==
	       XRAY_OTP_J_RECOVERY_POISON);
	changed = anchors[XRAY_OTP_J_COMPLETE - 1U];
	changed.tail_crc32c ^= 1U;
	replayed = new_ctx();
	assert(xray_otp_journal_replay_anchor_model(
		       &replayed, records, sizeof(records), &changed,
		       XRAY_OTP_J_COMPLETE) == -ESTALE);
	changed = anchors[XRAY_OTP_J_COMPLETE - 1U];
	changed.session_nonce[0] ^= 1U;
	replayed = new_ctx();
	assert(xray_otp_journal_replay_anchor_model(
		       &replayed, records, sizeof(records), &changed,
		       XRAY_OTP_J_COMPLETE) == -ESTALE);
	replayed = new_ctx();
	assert(xray_otp_journal_replay_anchor_model(
		       &replayed, NULL, 0, &anchors[XRAY_OTP_J_COMPLETE - 1U],
		       0) == -ESTALE);
	assert(xray_otp_journal_recovery_state(&replayed) ==
	       XRAY_OTP_J_RECOVERY_POISON);
}

int main(void)
{
	unsigned int index;

	for (index = 0; index < sizeof(capsule); ++index)
		capsule[index] = (uint8_t)(index + 1U);
	for (index = 0; index < sizeof(nonce); ++index)
		nonce[index] = (uint8_t)(index + 0x80U);
	test_each_cut_and_replay();
	test_failed_flush_and_poison_record();
	test_duplicate_attempt_is_terminal();
	test_empty_and_oversized_replay();
	test_replay_requires_fresh_context();
	test_init_does_not_clear_same_context_history();
	test_anchor_journal_cut_matrix();
	puts("hardware-inert OTP journal host fault tests: pass");
	return 0;
}
