/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _170HX_XRAY_TRUST_ROTATION_HOST_H
#define _170HX_XRAY_TRUST_ROTATION_HOST_H

/* A host-only continuity model. The retained prior snapshot must come from
 * an independently trusted durable source; this function cannot establish
 * that provenance or authorize a hardware command. */
#ifndef XRAY_TRUST_DOCS_HOST_TEST
#error "Trust rotation model must never be linked into a hardware module"
#endif

#include "170hx_xray_trust_docs.h"

struct xray_td_rotation_result {
	uint64_t retained_epoch;
	uint64_t candidate_epoch;
	unsigned char retained_keyset_sha256[32];
	unsigned char candidate_keyset_sha256[32];
	unsigned char continuity_valid;
	unsigned char advanced_one_epoch;
	unsigned char caller_supplied_prior;
	unsigned char execution_authorized; /* invariant: always zero */
};

/* This intentionally conservative policy accepts either the exact same
 * epoch and keyset bytes, or one epoch advance with an exact backlink to the
 * retained prior keyset digest. Skipped epochs require their intermediate
 * snapshots to be checked one by one. A zero return is not trust authority.
 * On failure, *result is cleared except caller_supplied_prior reflects whether
 * a prior pointer was supplied. This flag does not attest its provenance. */
int xray_td_rotation_check(const struct xray_td_snapshot *retained_prior,
			   const struct xray_td_snapshot *candidate,
			   struct xray_td_rotation_result *result);

/* A separate, host-only consistency guard for an already checked keyset
 * transition. Same-epoch root bytes must be identical; a one-step keyset
 * rotation must retain the root fingerprint and exact policy ID/hash set,
 * must not lower the minimum accepted keyset epoch, and must preserve any
 * revocation of a key retained in the successor at the same or earlier
 * effective time. This is not a root signature or authenticated handoff:
 * both snapshots and pins remain caller supplied. A policy/root-identity
 * change needs a separate reviewed handoff grammar that does not exist here. */
int xray_td_root_transition_consistent(
	const struct xray_td_snapshot *retained_prior,
	const struct xray_td_snapshot *candidate);

/* Additive diagnostic API: a positive result establishes only the keyset
 * epoch/digest chain. It does not authenticate a root transition, even if a
 * caller supplies two separately pinned root documents. No result grants
 * execution authority. The return value is a static string. */
const char *
xray_td_rotation_scope(const struct xray_td_rotation_result *result);

#endif /* _170HX_XRAY_TRUST_ROTATION_HOST_H */
