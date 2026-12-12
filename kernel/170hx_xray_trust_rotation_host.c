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
