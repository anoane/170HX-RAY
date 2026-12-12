/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _170HX_XRAY_CIB1_HOST_ADMISSION_H
#define _170HX_XRAY_CIB1_HOST_ADMISSION_H

/* Host-only composition of three otherwise independent parsers. The root
 * pin, clock, rollback floor, hash functions and source bytes are supplied
 * by the caller. No result from this API grants hardware authority. */
#if !defined(XRAY_CIB1_HOST_TEST) || !defined(XRAY_CIB1_TRUST_HOST_TEST) || \
	!defined(XRAY_TRUST_DOCS_HOST_TEST)
#error "Host admission must never be linked into a hardware module"
#endif

#include "170hx_xray_cib1.h"
#include "170hx_xray_cib1_trust.h"
#include "170hx_xray_trust_docs.h"
#include "170hx_xray_trust_rotation_host.h"

struct xray_cib1_host_admission_inputs {
	const unsigned char *binary;
	size_t binary_bytes;
	const unsigned char *root;
	size_t root_bytes;
	const unsigned char *keyset;
	size_t keyset_bytes;
	const unsigned char *approval_first;
	size_t approval_first_bytes;
	const unsigned char *approval_second;
	size_t approval_second_bytes;
	const unsigned char *pinned_root_sha256; /* exactly 32 bytes */
	const char *now_utc;
	uint64_t previously_seen_epoch;
};

struct xray_cib1_host_admission_result {
	unsigned char structural_valid;
	unsigned char trust_documents_valid;
	unsigned char policy_document_match;
	unsigned char two_person_approvals_valid;
	unsigned char caller_supplied_trust_inputs;
	unsigned char execution_authorized; /* invariant: always zero */
	unsigned int eligible_author_pairs_checked;
};

/* A distinct result keeps the original diagnostic API/ABI intact. Its
 * continuity member records a caller-supplied prior snapshot comparison,
 * not the provenance of that snapshot or hardware authority. */
struct xray_cib1_host_continuity_result {
	struct xray_cib1_host_admission_result admission;
	struct xray_td_rotation_result rotation;
	/* Caller-retained consistency only; root handoff is not authenticated. */
	unsigned char root_transition_consistent;
};

/* The callback context is shared by the SHA-256, streaming SHA-256, and
 * Ed25519 callbacks, so the caller must keep them reentrant across these
 * synchronous calls. All input buffers must remain immutable until return.
 * A zero return records only host-model checks, never eligibility. */
int xray_cib1_host_admit(const struct xray_cib1_host_admission_inputs *input,
			 xray_cib1_sha256_fn sha256_two_segments,
			 const struct xray_cib1_stream_hash_ops *stream,
			 xray_td_sha256_fn sha256_one_segment,
			 xray_cib1_trust_ed25519_fn verify_ed25519,
			 void *context,
			 struct xray_cib1_host_admission_result *result);

/* Require a retained prior trust snapshot before policy/approval checks.
 * The old host diagnostic entrypoint above remains deliberately unqualified.
 * The prior snapshot must remain immutable throughout this synchronous call.
 * It and all root/clock/rollback inputs are caller supplied;
 * a zero return still never grants permission to access hardware. */
int xray_cib1_host_admit_continuous(
	const struct xray_cib1_host_admission_inputs *input,
	const struct xray_td_snapshot *retained_prior,
	xray_cib1_sha256_fn sha256_two_segments,
	const struct xray_cib1_stream_hash_ops *stream,
	xray_td_sha256_fn sha256_one_segment,
	xray_cib1_trust_ed25519_fn verify_ed25519, void *context,
	struct xray_cib1_host_continuity_result *result);

#endif /* _170HX_XRAY_CIB1_HOST_ADMISSION_H */
