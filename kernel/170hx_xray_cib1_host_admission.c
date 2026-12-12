/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
/*
 * Hardware-inert host composition. These bytes and trust anchors are caller
 * supplied; this file is deliberately forbidden from any kernel build.
 */
#include "170hx_xray_cib1_host_admission.h"

#include <stdio.h>
#include <string.h>

/* Offset within the fixed 4608-byte CIB1 core. The structural parser also
 * checks authorization_policy.policy_sha256 against this wire field. */
#define XRAY_CIB1_CORE_POLICY_SHA256_OFFSET 352U
#if XRAY_CIB1_CORE_POLICY_SHA256_OFFSET + 32U > XRAY_CIB1_CORE_BYTES
#error "CIB1 policy digest exceeds the fixed core"
#endif

struct admission_span {
	const unsigned char *data;
	size_t length;
};

struct admission_cursor {
	const unsigned char *data;
	size_t length;
	size_t position;
	unsigned int nodes;
};

struct admission_facts {
	char trust_domain[97];
	char policy_id[97];
	char campaign_id[97];
	char created_utc[26];
	char not_before_utc[26];
	char expires_utc[26];
	unsigned char policy_sha256[32];
	uint64_t minimum_trust_epoch;
	const char *transaction_kind;
};

static unsigned int admission_le16(const unsigned char *bytes)
{
	return (unsigned int)bytes[0] | ((unsigned int)bytes[1] << 8);
}

static unsigned int admission_le32(const unsigned char *bytes)
{
	return (unsigned int)bytes[0] | ((unsigned int)bytes[1] << 8) |
	       ((unsigned int)bytes[2] << 16) | ((unsigned int)bytes[3] << 24);
}

static uint64_t admission_le64(const unsigned char *bytes)
{
	uint64_t value = 0;
	unsigned int index;

	for (index = 0; index < 8; ++index)
		value |= (uint64_t)bytes[index] << (8 * index);
	return value;
}

static int admission_take(struct admission_cursor *cursor, size_t count,
			  const unsigned char **bytes)
{
	if (cursor->position > cursor->length ||
	    count > cursor->length - cursor->position)
		return -1;
	*bytes = cursor->data + cursor->position;
	cursor->position += count;
	return 0;
}

/* This duplicate walker is a bounded navigation guard, not a second source
 * of structural authority. The full parser runs on the same bytes first. */
static int admission_scan(struct admission_cursor *cursor, unsigned int depth)
{
	const unsigned char *bytes;
	unsigned int count, index, length;

	if (depth > XRAY_CIB1_MAX_DEPTH ||
	    ++cursor->nodes > XRAY_CIB1_MAX_NODES ||
	    admission_take(cursor, 1, &bytes))
		return -1;
	switch (*bytes) {
	case 0:
	case 1:
	case 2:
		return 0;
	case 3:
		return admission_take(cursor, 8, &bytes);
	case 4:
		if (admission_take(cursor, 4, &bytes))
			return -1;
		length = admission_le32(bytes);
		return length > 4096 || admission_take(cursor, length, &bytes) ?
			       -1 :
			       0;
	case 5:
		if (admission_take(cursor, 2, &bytes))
			return -1;
		count = admission_le16(bytes);
		if (count > 2048)
			return -1;
		for (index = 0; index < count; ++index)
			if (admission_scan(cursor, depth + 1))
				return -1;
		return 0;
	case 6:
		if (admission_take(cursor, 2, &bytes))
			return -1;
		count = admission_le16(bytes);
		if (count > 64)
			return -1;
		for (index = 0; index < count; ++index) {
			if (admission_take(cursor, 1, &bytes))
				return -1;
			length = *bytes;
			if (!length || length > 64 ||
			    admission_take(cursor, length, &bytes) ||
			    admission_scan(cursor, depth + 1))
				return -1;
		}
		return 0;
	default:
		return -1;
	}
}

static int admission_map_get(struct admission_span map, const char *name,
			     struct admission_span *found)
{
	struct admission_cursor cursor = { map.data, map.length, 0, 0 };
	const unsigned char *bytes, *key;
	size_t start, key_length = strlen(name);
	unsigned int count, index, length;
	int seen = 0;

	if (admission_take(&cursor, 1, &bytes) || *bytes != 6 ||
	    admission_take(&cursor, 2, &bytes))
		return -1;
	count = admission_le16(bytes);
	if (count > 64)
		return -1;
	for (index = 0; index < count; ++index) {
		if (admission_take(&cursor, 1, &bytes))
			return -1;
		length = *bytes;
		if (!length || length > 64 ||
		    admission_take(&cursor, length, &key))
			return -1;
		start = cursor.position;
		if (admission_scan(&cursor, 1))
			return -1;
		if (length == key_length && !memcmp(key, name, length)) {
			if (seen)
				return -1;
			found->data = map.data + start;
			found->length = cursor.position - start;
			seen = 1;
		}
	}
	return seen && cursor.position == cursor.length ? 0 : -1;
}

static int admission_text(struct admission_span value, char *out,
			  size_t capacity)
{
	unsigned int length, index;

	if (value.length < 6 || value.data[0] != 4)
		return -1;
	length = admission_le32(value.data + 1);
	if (!length || length + 5 != value.length || length >= capacity)
		return -1;
	for (index = 0; index < length; ++index)
		if (value.data[5 + index] < 0x20 ||
		    value.data[5 + index] > 0x7e ||
		    value.data[5 + index] == '\\' ||
		    value.data[5 + index] == '"')
			return -1;
	memcpy(out, value.data + 5, length);
	out[length] = '\0';
	return 0;
}

static int admission_get_text(struct admission_span map, const char *key,
			      char *out, size_t capacity)
{
	struct admission_span value;

	return admission_map_get(map, key, &value) ||
			       admission_text(value, out, capacity) ?
		       -1 :
		       0;
}

/* The signed CIB1 document permits several ISO-8601 UTC spellings, whereas
 * the separate host trust checker compares a fixed whole-second UTC form.
 * Convert the already structurally checked typed value without changing the
 * signed bytes. For creation, round a fractional instant *up*: a whole-second
 * approval or clock cannot be after a fractional creation in that same
 * second. Validity bounds must be exact seconds in the CIB1 fixed core. */
static int admission_utc_text(unsigned long long seconds, char *out,
			      size_t capacity)
{
	unsigned long long days = seconds / 86400, day_time = seconds % 86400;
	unsigned long long z = days + 719468, era = z / 146097;
	unsigned long long doe = z - era * 146097;
	unsigned long long yoe =
		(doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
	unsigned long long year = yoe + era * 400;
	unsigned long long doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
	unsigned long long mp = (5 * doy + 2) / 153;
	unsigned long long day = doy - (153 * mp + 2) / 5 + 1;
	unsigned long long month = mp < 10 ? mp + 3 : mp - 9;
	int written;

	year += month <= 2;
	if (capacity < 26 || year < 1970 || year > 9999)
		return -1;
	written = snprintf(out, capacity,
			   "%04llu-%02llu-%02lluT%02llu:%02llu:%02llu+00:00",
			   year, month, day, day_time / 3600,
			   day_time / 60 % 60, day_time % 60);
	return written == 25 ? 0 : -1;
}

static int admission_get_utc(struct admission_span map, const char *key,
			     char *out, size_t capacity, int round_up)
{
	struct admission_span field;
	unsigned long long seconds;
	unsigned int microseconds;

	if (admission_map_get(map, key, &field) ||
	    xray_cib1_parse_utc_typed(field.data, field.length, &seconds,
				      &microseconds) ||
	    (microseconds && !round_up))
		return -1;
	if (microseconds)
		++seconds;
	return admission_utc_text(seconds, out, capacity);
}

static int admission_get_u64(struct admission_span map, const char *key,
			     uint64_t *value)
{
	struct admission_span field;

	if (admission_map_get(map, key, &field) || field.length != 9 ||
	    field.data[0] != 3)
		return -1;
	*value = admission_le64(field.data + 1);
	return *value < (1ULL << 63) ? 0 : -1;
}

static int admission_hex_digit(unsigned char value)
{
	if (value >= '0' && value <= '9')
		return value - '0';
	if (value >= 'a' && value <= 'f')
		return value - 'a' + 10;
	return -1;
}

static int admission_get_sha256(struct admission_span map, const char *key,
				unsigned char out[32])
{
	struct admission_span field;
	unsigned int index;

	if (admission_map_get(map, key, &field) || field.length != 69 ||
	    field.data[0] != 4 || admission_le32(field.data + 1) != 64)
		return -1;
	for (index = 0; index < 32; ++index) {
		int high = admission_hex_digit(field.data[5 + 2 * index]);
		int low = admission_hex_digit(field.data[6 + 2 * index]);

		if (high < 0 || low < 0)
			return -1;
		out[index] = (unsigned char)((high << 4) | low);
	}
	return 0;
}

static const char *admission_kind(enum xray_cib1_kind kind)
{
	switch (kind) {
	case XRAY_CIB1_KIND_FF:
		return "ff-append";
	case XRAY_CIB1_KIND_FPF:
		return "fpf-columns";
	case XRAY_CIB1_KIND_IFF_PREFIX:
		return "iff-prefix";
	case XRAY_CIB1_KIND_IFF_RETARGET:
		return "iff-retarget";
	case XRAY_CIB1_KIND_IFF_EMPTY:
		return "iff-empty-initialize";
	default:
		return NULL;
	}
}

static int admission_extract(const unsigned char *binary, size_t binary_bytes,
			     const struct xray_cib1_summary *summary,
			     struct admission_facts *facts)
{
	const size_t document_offset =
		XRAY_CIB1_HEADER_BYTES + XRAY_CIB1_CORE_BYTES;
	struct admission_span document, policy, campaign, validity;
	uint64_t epoch;

	if (binary_bytes < document_offset ||
	    summary->document_bytes != binary_bytes - document_offset)
		return -1;
	document.data = binary + document_offset;
	document.length = summary->document_bytes;
	if (admission_map_get(document, "authorization_policy", &policy) ||
	    admission_map_get(document, "campaign", &campaign) ||
	    admission_map_get(document, "validity", &validity) ||
	    admission_get_text(policy, "trust_domain", facts->trust_domain,
			       sizeof(facts->trust_domain)) ||
	    admission_get_text(policy, "policy_id", facts->policy_id,
			       sizeof(facts->policy_id)) ||
	    admission_get_sha256(policy, "policy_sha256",
				 facts->policy_sha256) ||
	    admission_get_u64(policy, "minimum_trust_epoch",
			      &facts->minimum_trust_epoch) ||
	    admission_get_text(campaign, "campaign_id", facts->campaign_id,
			       sizeof(facts->campaign_id)) ||
	    admission_get_u64(campaign, "epoch_index", &epoch) ||
	    epoch != summary->epoch_index ||
	    admission_get_utc(document, "created_utc", facts->created_utc,
			      sizeof(facts->created_utc), 1) ||
	    admission_get_utc(validity, "not_before_utc", facts->not_before_utc,
			      sizeof(facts->not_before_utc), 0) ||
	    admission_get_utc(validity, "expires_utc", facts->expires_utc,
			      sizeof(facts->expires_utc), 0) ||
	    memcmp(facts->policy_sha256,
		   binary + XRAY_CIB1_HEADER_BYTES +
			   XRAY_CIB1_CORE_POLICY_SHA256_OFFSET,
		   32))
		return -1;
	facts->transaction_kind = admission_kind(summary->kind);
	return facts->transaction_kind ? 0 : -1;
}

static const struct xray_td_policy *
admission_policy(const struct xray_td_snapshot *trusted,
		 const struct admission_facts *facts)
{
	unsigned int index;

	if (strcmp(trusted->trust_domain, facts->trust_domain) ||
	    trusted->keyset_epoch < facts->minimum_trust_epoch)
		return NULL;
	for (index = 0; index < trusted->policy_count; ++index)
		if (!strcmp(trusted->policies[index].policy_id,
			    facts->policy_id) &&
		    !memcmp(trusted->policies[index].policy_sha256,
			    facts->policy_sha256, 32))
			return &trusted->policies[index];
	return NULL;
}

static void admission_signer(struct xray_cib1_trust_signer *signer,
			     const struct xray_td_key *key, const char *role)
{
	memset(signer, 0, sizeof(*signer));
	signer->role = role;
	signer->principal_id = key->principal_id;
	signer->key_id = key->key_id;
	memcpy(signer->ed25519_public_key, key->public_key, 32);
	signer->valid_from_utc = key->not_before_utc;
	signer->expires_utc = key->expires_utc;
	signer->revoked_effective_utc = key->revoked_effective_utc[0] ?
						key->revoked_effective_utc :
						NULL;
}

static int admission_run(const struct xray_cib1_host_admission_inputs *input,
			 const struct xray_td_snapshot *retained_prior,
			 struct xray_td_rotation_result *rotation,
			 unsigned char *root_transition_consistent,
			 xray_cib1_sha256_fn sha256_two_segments,
			 const struct xray_cib1_stream_hash_ops *stream,
			 xray_td_sha256_fn sha256_one_segment,
			 xray_cib1_trust_ed25519_fn verify_ed25519,
			 void *context,
			 struct xray_cib1_host_admission_result *result)
{
	struct xray_cib1_trust_expectation expected = { 0 };
	struct xray_cib1_trust_result approval_result;
	struct xray_cib1_summary summary;
	struct xray_td_snapshot trusted;
	struct admission_facts facts = { 0 };
	unsigned int author, reviewer;

	if (!result)
		return -1;
	memset(result, 0, sizeof(*result));
	result->caller_supplied_trust_inputs = 1;
	if (rotation) {
		memset(rotation, 0, sizeof(*rotation));
		rotation->caller_supplied_prior = retained_prior != NULL;
	}
	if (!input || !input->binary || !input->root || !input->keyset ||
	    !input->approval_first || !input->approval_second ||
	    !input->pinned_root_sha256 || !input->now_utc ||
	    !sha256_two_segments || !stream || !sha256_one_segment ||
	    !verify_ed25519)
		return -1;
	if (xray_cib1_parse_structural(input->binary, input->binary_bytes,
				       sha256_two_segments, stream, context,
				       &summary))
		return -1;
	result->structural_valid = 1;
	if (xray_td_parse(input->root, input->root_bytes, input->keyset,
			  input->keyset_bytes, input->pinned_root_sha256,
			  input->now_utc, input->previously_seen_epoch,
			  sha256_one_segment, context, &trusted))
		return -1;
	result->trust_documents_valid = 1;
	if (rotation &&
	    xray_td_rotation_check(retained_prior, &trusted, rotation))
		return -1;
	if (root_transition_consistent) {
		if (xray_td_root_transition_consistent(retained_prior,
						       &trusted))
			return -1;
		*root_transition_consistent = 1;
	}
	if (!summary.storage_result_digest_verified ||
	    admission_extract(input->binary, input->binary_bytes, &summary,
			      &facts))
		return -1;
	if (!admission_policy(&trusted, &facts))
		return -1;
	result->policy_document_match = 1;
	expected.binary = input->binary;
	expected.binary_bytes = input->binary_bytes;
	memcpy(expected.source_intent_sha256, summary.source_json_sha256, 32);
	memcpy(expected.policy_sha256, facts.policy_sha256, 32);
	expected.trust_domain = facts.trust_domain;
	expected.policy_id = facts.policy_id;
	expected.campaign_id = facts.campaign_id;
	expected.transaction_kind = facts.transaction_kind;
	expected.intent_created_utc = facts.created_utc;
	expected.intent_not_before_utc = facts.not_before_utc;
	expected.intent_expires_utc = facts.expires_utc;
	expected.root_valid_from_utc = trusted.root_valid_from_utc;
	expected.root_expires_utc = trusted.root_expires_utc;
	expected.keyset_valid_from_utc = trusted.keyset_valid_from_utc;
	expected.keyset_expires_utc = trusted.keyset_expires_utc;
	expected.now_utc = input->now_utc;
	expected.minimum_trust_epoch = facts.minimum_trust_epoch;
	expected.root_minimum_keyset_epoch = trusted.root_minimum_keyset_epoch;
	expected.previously_seen_epoch = input->previously_seen_epoch;
	expected.keyset_epoch = trusted.keyset_epoch;
	expected.epoch_index = summary.epoch_index;
	for (author = 0; author < trusted.key_count; ++author) {
		const struct xray_td_key *first = &trusted.keys[author];

		if (!first->author_role || !first->active_now ||
		    first->revoked_now)
			continue;
		admission_signer(&expected.signer[0], first, "author");
		for (reviewer = 0; reviewer < trusted.key_count; ++reviewer) {
			const struct xray_td_key *second =
				&trusted.keys[reviewer];

			if (!second->reviewer_role || !second->active_now ||
			    second->revoked_now ||
			    !strcmp(first->principal_id, second->principal_id))
				continue;
			admission_signer(&expected.signer[1], second,
					 "independent-reviewer");
			result->eligible_author_pairs_checked++;
			if (!xray_cib1_trust_check_pair(
				    input->approval_first,
				    input->approval_first_bytes,
				    input->approval_second,
				    input->approval_second_bytes, &expected,
				    sha256_one_segment, verify_ed25519, context,
				    &approval_result) &&
			    approval_result.exact_statement_binding_verified &&
			    approval_result.cryptographic_validity &&
			    approval_result.independent_approval &&
			    !approval_result.execution_authorized) {
				result->two_person_approvals_valid = 1;
				return 0;
			}
		}
	}
	return -1;
}

int xray_cib1_host_admit(const struct xray_cib1_host_admission_inputs *input,
			 xray_cib1_sha256_fn sha256_two_segments,
			 const struct xray_cib1_stream_hash_ops *stream,
			 xray_td_sha256_fn sha256_one_segment,
			 xray_cib1_trust_ed25519_fn verify_ed25519,
			 void *context,
			 struct xray_cib1_host_admission_result *result)
{
	return admission_run(input, NULL, NULL, NULL, sha256_two_segments,
			     stream, sha256_one_segment, verify_ed25519,
			     context, result);
}

int xray_cib1_host_admit_continuous(
	const struct xray_cib1_host_admission_inputs *input,
	const struct xray_td_snapshot *retained_prior,
	xray_cib1_sha256_fn sha256_two_segments,
	const struct xray_cib1_stream_hash_ops *stream,
	xray_td_sha256_fn sha256_one_segment,
	xray_cib1_trust_ed25519_fn verify_ed25519, void *context,
	struct xray_cib1_host_continuity_result *result)
{
	if (!result)
		return -1;
	memset(result, 0, sizeof(*result));
	return admission_run(input, retained_prior, &result->rotation,
			     &result->root_transition_consistent,
			     sha256_two_segments, stream, sha256_one_segment,
			     verify_ed25519, context, &result->admission);
}
