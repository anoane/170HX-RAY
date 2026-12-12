/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
/* Hardware-inert journal/anchor sink composition. Never link to live OTP. */
#ifndef _170HX_XRAY_OTP_DURABLE_MODEL_H
#define _170HX_XRAY_OTP_DURABLE_MODEL_H

#include "170hx_xray_otp_journal.h"

#define XRAY_OTP_DURABLE_MODEL_MAX_BYTES \
	(XRAY_OTP_JOURNAL_MAX_RECORDS * XRAY_OTP_JOURNAL_RECORD_BYTES)

/* The caller must hold exclusive ownership across every callback and the
 * final in-memory accept. A callback's success asserts a flush; this model
 * cannot establish that the media or an independent anchor really persisted.
 * load_pair must set present=false, length=0, and a zeroed anchor for an
 * empty pair. Any one-sided residue makes the session stale. */
struct xray_otp_durable_sink_model {
	int (*load_pair)(void *opaque, xray_j_u8 *records, size_t capacity,
			 size_t *length,
			 struct xray_otp_journal_anchor_model *anchor,
			 bool *present);
	int (*append_record_flush)(
		void *opaque,
		const xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES]);
	int (*write_anchor_flush)(
		void *opaque,
		const struct xray_otp_journal_anchor_model *anchor);
};

/* Requires exact prior journal/anchor state, appends one record, writes its
 * anchor, reads the pair back, then accepts the in-memory event. Any uncertain
 * callback or mismatch poisons ctx. A successful return is only consistency
 * inside a caller-supplied sink model; it is never permission to issue OTP. */
int xray_otp_journal_commit_pair_model(
	struct xray_otp_journal_ctx *ctx, enum xray_otp_journal_event event,
	const struct xray_otp_durable_sink_model *sink, void *opaque,
	xray_j_u64 declared_minimum_sequence);

#endif /* _170HX_XRAY_OTP_DURABLE_MODEL_H */
