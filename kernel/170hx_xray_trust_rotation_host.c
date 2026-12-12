/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
/* Host-only keyset continuity check. It performs no parsing or I/O. */
#include "170hx_xray_trust_rotation_host.h"

#include <string.h>

static int td_domain_valid(const char domain[97])
{
	const char *end;
	const char *cursor;

	if (!domain[0])
		return 0;
	end = memchr(domain, '\0', 97);
	if (!end)
		return 0;
	for (cursor = end + 1; cursor < domain + 97; ++cursor)
		if (*cursor)
			return 0;
	return 1;
}

static int td_padded_string(const char *text, size_t capacity)
{
	const char *end;
	const char *cursor;

	if (!text[0])
		return 0;
	end = memchr(text, '\0', capacity);
	if (!end)
		return 0;
	for (cursor = end + 1; cursor < text + capacity; ++cursor)
		if (*cursor)
			return 0;
	return 1;
}

/* A successor may retire a key, but it may not make a retained key usable by
 * dropping or postponing an already recorded revocation. This is a one-step
 * snapshot check, not a durable revocation tombstone or a root handoff. */
static int
td_retained_revocations_preserved(const struct xray_td_snapshot *prior,
				  const struct xray_td_snapshot *candidate)
{
	unsigned int i, j;

	if (!prior->key_count || prior->key_count > XRAY_TD_MAX_KEYS ||
	    !candidate->key_count || candidate->key_count > XRAY_TD_MAX_KEYS)
		return 0;
	for (i = 0; i < prior->key_count; ++i) {
		const struct xray_td_key *old = &prior->keys[i];

		if (!td_padded_string(old->key_id, sizeof(old->key_id)))
			return 0;
		if (!old->revoked_effective_utc[0])
			continue;
		if (!td_padded_string(old->revoked_effective_utc,
				      sizeof(old->revoked_effective_utc)))
			return 0;
		for (j = 0; j < candidate->key_count; ++j) {
			const struct xray_td_key *next = &candidate->keys[j];

			if (!td_padded_string(next->key_id,
					      sizeof(next->key_id)))
				return 0;
			if (strcmp(old->key_id, next->key_id))
				continue;
			if (!td_padded_string(
				    next->revoked_effective_utc,
				    sizeof(next->revoked_effective_utc)) ||
			    strcmp(next->revoked_effective_utc,
				   old->revoked_effective_utc) > 0)
				return 0;
			break;
		}
	}
	return 1;
}

int xray_td_root_transition_consistent(
	const struct xray_td_snapshot *retained_prior,
	const struct xray_td_snapshot *candidate)
{
	unsigned int i, j, matches;

	if (!retained_prior || !candidate ||
	    !td_domain_valid(retained_prior->trust_domain) ||
	    !td_domain_valid(candidate->trust_domain) ||
	    strcmp(retained_prior->trust_domain, candidate->trust_domain) ||
	    !td_padded_string(retained_prior->root_fingerprint, 65) ||
	    !td_padded_string(candidate->root_fingerprint, 65) ||
	    strcmp(retained_prior->root_fingerprint,
		   candidate->root_fingerprint) ||
	    retained_prior->root_minimum_keyset_epoch >
		    retained_prior->keyset_epoch ||
	    candidate->root_minimum_keyset_epoch > candidate->keyset_epoch ||
	    candidate->root_minimum_keyset_epoch <
		    retained_prior->root_minimum_keyset_epoch ||
	    !td_retained_revocations_preserved(retained_prior, candidate) ||
	    !retained_prior->policy_count ||
	    retained_prior->policy_count > XRAY_TD_MAX_POLICIES ||
	    candidate->policy_count != retained_prior->policy_count)
		return -1;
	if (candidate->keyset_epoch == retained_prior->keyset_epoch &&
	    memcmp(candidate->root_sha256, retained_prior->root_sha256, 32))
		return -1;
	for (i = 0; i < retained_prior->policy_count; ++i) {
		const struct xray_td_policy *prior =
			&retained_prior->policies[i];

		if (!td_padded_string(prior->policy_id,
				      sizeof(prior->policy_id)))
			return -1;
		for (j = 0; j < i; ++j)
			if (!strcmp(prior->policy_id,
				    retained_prior->policies[j].policy_id))
				return -1;
		matches = 0;
		for (j = 0; j < candidate->policy_count; ++j) {
			const struct xray_td_policy *next =
				&candidate->policies[j];

			if (!td_padded_string(next->policy_id,
					      sizeof(next->policy_id)))
				return -1;
			if (!strcmp(prior->policy_id, next->policy_id) &&
			    !memcmp(prior->policy_sha256, next->policy_sha256,
				    32))
				matches++;
		}
		if (matches != 1)
			return -1;
	}
	return 0;
}

int xray_td_rotation_check(const struct xray_td_snapshot *retained_prior,
			   const struct xray_td_snapshot *candidate,
			   struct xray_td_rotation_result *result)
{
	struct xray_td_rotation_result staged = { 0 };
	int advanced = 0;

	if (!result)
		return -1;
	memset(result, 0, sizeof(*result));
	result->caller_supplied_prior = retained_prior != NULL;
	if (!retained_prior || !candidate ||
	    !td_domain_valid(retained_prior->trust_domain) ||
	    !td_domain_valid(candidate->trust_domain) ||
	    strcmp(retained_prior->trust_domain, candidate->trust_domain))
		return -1;
	if (candidate->keyset_epoch == retained_prior->keyset_epoch) {
		if (memcmp(candidate->keyset_sha256,
			   retained_prior->keyset_sha256, 32))
			return -1;
	} else {
		if (retained_prior->keyset_epoch == UINT64_MAX ||
		    candidate->keyset_epoch !=
			    retained_prior->keyset_epoch + 1 ||
		    candidate->has_previous_keyset != 1 ||
		    memcmp(candidate->previous_keyset_sha256,
			   retained_prior->keyset_sha256, 32))
			return -1;
		advanced = 1;
	}
	staged.retained_epoch = retained_prior->keyset_epoch;
	staged.candidate_epoch = candidate->keyset_epoch;
	memcpy(staged.retained_keyset_sha256, retained_prior->keyset_sha256,
	       32);
	memcpy(staged.candidate_keyset_sha256, candidate->keyset_sha256, 32);
	staged.continuity_valid = 1;
	staged.advanced_one_epoch = advanced;
	staged.caller_supplied_prior = retained_prior != NULL;
	*result = staged;
	return 0;
}

const char *xray_td_rotation_scope(const struct xray_td_rotation_result *result)
{
	if (!result || !result->continuity_valid)
		return "no-keyset-continuity";
	return "keyset-only;root-transition-unverified";
}
