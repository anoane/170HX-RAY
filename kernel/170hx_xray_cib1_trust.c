// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
/* Host-only detached-approval binding model. It has no hardware authority. */
#include "170hx_xray_cib1_trust.h"

#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#define TRUST_MAX_APPROVAL (1U << 16)
#define TRUST_MAX_BINARY (1U << 20)
#define TRUST_MAX_TEXT 4096U

struct trust_slice {
	const unsigned char *data;
	size_t length;
};

struct trust_cursor {
	const unsigned char *next;
	const unsigned char *end;
};

struct trust_statement {
	struct trust_slice expires;
	struct trust_slice binary_sha;
	uint64_t binary_size;
	struct trust_slice campaign;
	uint64_t epoch;
	struct trust_slice key_id;
	uint64_t minimum_epoch;
	struct trust_slice policy_id;
	struct trust_slice policy_sha;
	struct trust_slice principal;
	struct trust_slice role;
	struct trust_slice signed_at;
	struct trust_slice source_sha;
	struct trust_slice kind;
	struct trust_slice trust_domain;
	struct trust_slice raw;
};

static bool trust_take(struct trust_cursor *cursor, const char *literal)
{
	size_t length = strlen(literal);

	if ((size_t)(cursor->end - cursor->next) < length ||
	    memcmp(cursor->next, literal, length))
		return false;
	cursor->next += length;
	return true;
}

static bool trust_string(struct trust_cursor *cursor, struct trust_slice *value)
{
	const unsigned char *start;

	if (cursor->next == cursor->end || *cursor->next++ != '"')
		return false;
	start = cursor->next;
	while (cursor->next < cursor->end && *cursor->next != '"') {
		/* Python's canonical JSON accepts escaped Unicode. This bounded
		 * subset refuses it instead of treating it as a different string. */
		if (*cursor->next < 0x20 || *cursor->next > 0x7e ||
		    *cursor->next == '\\' ||
		    (size_t)(cursor->next - start) >= TRUST_MAX_TEXT)
			return false;
		++cursor->next;
	}
	if (cursor->next == cursor->end)
		return false;
	value->data = start;
	value->length = (size_t)(cursor->next - start);
	++cursor->next;
	return true;
}

static bool trust_string_field(struct trust_cursor *cursor, const char *key,
			       struct trust_slice *value)
{
	return trust_take(cursor, key) && trust_string(cursor, value);
}

static bool trust_uint(struct trust_cursor *cursor, uint64_t *value)
{
	uint64_t number = 0;
	unsigned int digits = 0;

	if (cursor->next == cursor->end || *cursor->next < '0' ||
	    *cursor->next > '9')
		return false;
	if (*cursor->next == '0' && cursor->next + 1 < cursor->end &&
	    cursor->next[1] >= '0' && cursor->next[1] <= '9')
		return false;
	while (cursor->next < cursor->end && *cursor->next >= '0' &&
	       *cursor->next <= '9') {
		unsigned int digit = (unsigned int)(*cursor->next - '0');

		if (++digits > 19 || number > (UINT64_MAX - digit) / 10)
			return false;
		number = number * 10 + digit;
		++cursor->next;
	}
	if (number >= (1ULL << 63))
		return false;
	*value = number;
	return true;
}

static bool trust_uint_field(struct trust_cursor *cursor, const char *key,
			     uint64_t *value)
{
	return trust_take(cursor, key) && trust_uint(cursor, value);
}

static bool trust_equal(struct trust_slice value, const char *literal)
{
	size_t length;

	if (!literal)
		return false;
	length = strlen(literal);
	return value.length == length && !memcmp(value.data, literal, length);
}

static bool trust_hex(struct trust_slice value, const unsigned char bytes[32])
{
	static const char alphabet[] = "0123456789abcdef";
	unsigned int index;

	if (!bytes || value.length != 64)
		return false;
	for (index = 0; index < 32; ++index)
		if (value.data[index * 2] != alphabet[bytes[index] >> 4] ||
		    value.data[index * 2 + 1] != alphabet[bytes[index] & 15])
			return false;
	return true;
}

static bool trust_text(struct trust_slice value)
{
	return value.data && value.length && value.length <= 256;
}

static bool trust_key_id(struct trust_slice value)
{
	static const char prefix[] = "ed25519-spki-sha256:";
	unsigned int index;

	if (value.length != sizeof(prefix) - 1 + 64 ||
	    memcmp(value.data, prefix, sizeof(prefix) - 1))
		return false;
	for (index = sizeof(prefix) - 1; index < value.length; ++index)
		if (!((value.data[index] >= '0' && value.data[index] <= '9') ||
		      (value.data[index] >= 'a' && value.data[index] <= 'f')))
			return false;
	return true;
}

static bool trust_evidence(struct trust_cursor *cursor)
{
	struct trust_slice media, sha;
	uint64_t size;
	unsigned int count = 0, index;

	if (!trust_take(cursor, "["))
		return false;
	do {
		if (++count > 64 || !trust_take(cursor, "{\"media_type\":") ||
		    !trust_string(cursor, &media) || !media.length ||
		    media.length > 256 ||
		    !trust_string_field(cursor, ",\"sha256\":", &sha) ||
		    sha.length != 64 ||
		    !trust_uint_field(cursor, ",\"size_bytes\":", &size) ||
		    !size || size >= (1ULL << 40) || !trust_take(cursor, "}"))
			return false;
		for (index = 0; index < sha.length; ++index)
			if (!((sha.data[index] >= '0' &&
			       sha.data[index] <= '9') ||
			      (sha.data[index] >= 'a' &&
			       sha.data[index] <= 'f')))
				return false;
		if (trust_take(cursor, "]"))
			return true;
	} while (trust_take(cursor, ","));
	return false;
}

static bool trust_statement(struct trust_cursor *cursor,
			    struct trust_statement *statement)
{
	struct trust_slice ignored;
	const unsigned char *start = cursor->next;

	if (!trust_take(cursor, "{") ||
	    !trust_string_field(
		    cursor, "\"approval_expires_utc\":", &statement->expires) ||
	    !trust_string_field(cursor, ",\"binary_schema\":", &ignored) ||
	    !trust_equal(ignored, "170hx-xray-binary-cold-intent-v1") ||
	    !trust_string_field(
		    cursor, ",\"binary_sha256\":", &statement->binary_sha) ||
	    !trust_uint_field(cursor, ",\"binary_size_bytes\":",
			      &statement->binary_size) ||
	    !trust_string_field(cursor,
				",\"campaign_id\":", &statement->campaign) ||
	    !trust_string_field(cursor, ",\"decision\":", &ignored) ||
	    !trust_equal(ignored, "approve-reviewed-binary-cold-intent-v1") ||
	    !trust_uint_field(cursor, ",\"epoch_index\":", &statement->epoch) ||
	    !trust_string_field(cursor, ",\"key_id\":", &statement->key_id) ||
	    !trust_uint_field(cursor, ",\"minimum_trust_epoch\":",
			      &statement->minimum_epoch) ||
	    !trust_string_field(cursor,
				",\"policy_id\":", &statement->policy_id) ||
	    !trust_string_field(
		    cursor, ",\"policy_sha256\":", &statement->policy_sha) ||
	    !trust_string_field(cursor,
				",\"principal_id\":", &statement->principal) ||
	    !trust_take(cursor, ",\"review_evidence\":") ||
	    !trust_evidence(cursor) ||
	    !trust_string_field(cursor, ",\"role\":", &statement->role) ||
	    !trust_string_field(cursor, ",\"schema\":", &ignored) ||
	    !trust_equal(
		    ignored,
		    "170hx-xray-binary-cold-intent-approval-statement-v1") ||
	    !trust_string_field(cursor,
				",\"signature_algorithm\":", &ignored) ||
	    !trust_equal(ignored, "Ed25519") ||
	    !trust_string_field(cursor,
				",\"signed_at_utc\":", &statement->signed_at) ||
	    !trust_string_field(cursor, ",\"source_intent_sha256\":",
				&statement->source_sha) ||
	    !trust_string_field(cursor,
				",\"transaction_kind\":", &statement->kind) ||
	    !trust_string_field(
		    cursor, ",\"trust_domain\":", &statement->trust_domain) ||
	    !trust_take(cursor, "}"))
		return false;
	statement->raw.data = start;
	statement->raw.length = (size_t)(cursor->next - start);
	return true;
}

static int trust_base64(unsigned char out[64], struct trust_slice encoded)
{
	static const char alphabet[] =
		"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
	unsigned int group, item;

	if (encoded.length != 88 || encoded.data[86] != '=' ||
	    encoded.data[87] != '=')
		return -1;
	for (group = 0; group < 21; ++group) {
		unsigned char v[4];

		for (item = 0; item < 4; ++item) {
			const char *found = strchr(
				alphabet, encoded.data[group * 4 + item]);

			if (!found)
				return -1;
			v[item] = (unsigned char)(found - alphabet);
		}
		out[group * 3] = (unsigned char)(v[0] << 2 | v[1] >> 4);
		out[group * 3 + 1] = (unsigned char)(v[1] << 4 | v[2] >> 2);
		out[group * 3 + 2] = (unsigned char)(v[2] << 6 | v[3]);
	}
	{
		const char *first = strchr(alphabet, encoded.data[84]);
		const char *second = strchr(alphabet, encoded.data[85]);

		if (!first || !second || ((second - alphabet) & 15))
			return -1;
		out[63] = (unsigned char)((first - alphabet) << 2 |
					  (second - alphabet) >> 4);
	}
	return 0;
}

static bool trust_digit(unsigned char value)
{
	return value >= '0' && value <= '9';
}

static unsigned int trust_decimal(const unsigned char *value,
				  unsigned int count)
{
	unsigned int result = 0, index;

	for (index = 0; index < count; ++index)
		result = result * 10 + (unsigned int)(value[index] - '0');
	return result;
}

static bool trust_zero_zone(struct trust_slice value)
{
	if (value.length == 20)
		return value.data[19] == 'Z';
	if (value.data[19] != '+' && value.data[19] != '-')
		return false;
	if (value.length == 22)
		return !memcmp(value.data + 20, "00", 2);
	if (value.length == 24)
		return !memcmp(value.data + 20, "0000", 4);
	return value.length == 25 &&
	       !memcmp(value.data + 20, "00:00", 5);
}

static bool trust_utc(struct trust_slice value)
{
	static const unsigned int days[12] = { 31, 28, 31, 30, 31, 30,
					       31, 31, 30, 31, 30, 31 };
	unsigned int index, year, month, day, maximum;

	if ((value.length != 20 && value.length != 22 &&
	     value.length != 24 && value.length != 25) ||
	    value.data[4] != '-' ||
	    value.data[7] != '-' || value.data[10] != 'T' ||
	    value.data[13] != ':' || value.data[16] != ':' ||
	    !trust_zero_zone(value))
		return false;
	for (index = 0; index < 19; ++index)
		if (index != 4 && index != 7 && index != 10 && index != 13 &&
		    index != 16 && !trust_digit(value.data[index]))
			return false;
	year = trust_decimal(value.data, 4);
	month = trust_decimal(value.data + 5, 2);
	day = trust_decimal(value.data + 8, 2);
	if (!year || !month || month > 12)
		return false;
	maximum = days[month - 1];
	if (month == 2 && ((!(year % 4) && (year % 100)) || !(year % 400)))
		++maximum;
	return day && day <= maximum &&
	       trust_decimal(value.data + 11, 2) <= 23 &&
	       trust_decimal(value.data + 14, 2) <= 59 &&
	       trust_decimal(value.data + 17, 2) <= 59;
}

static struct trust_slice trust_cstr(const char *text)
{
	struct trust_slice result = { (const unsigned char *)text, 0 };

	if (text)
		result.length = strlen(text);
	return result;
}

static bool trust_before(struct trust_slice left, struct trust_slice right)
{
	return memcmp(left.data, right.data, 19) < 0;
}

static bool trust_not_after(struct trust_slice left, struct trust_slice right)
{
	return memcmp(left.data, right.data, 19) <= 0;
}

static bool trust_interval(struct trust_slice start, struct trust_slice current,
			   struct trust_slice end)
{
	return trust_utc(start) && trust_utc(current) && trust_utc(end) &&
	       trust_not_after(start, current) && trust_before(current, end);
}

static bool trust_times(const struct trust_statement *statement,
			const struct xray_cib1_trust_expectation *expected,
			const struct xray_cib1_trust_signer *signer)
{
	struct trust_slice now = trust_cstr(expected->now_utc);
	struct trust_slice created = trust_cstr(expected->intent_created_utc);
	struct trust_slice intent_start =
		trust_cstr(expected->intent_not_before_utc);
	struct trust_slice intent_end =
		trust_cstr(expected->intent_expires_utc);
	struct trust_slice root_start =
		trust_cstr(expected->root_valid_from_utc);
	struct trust_slice root_end = trust_cstr(expected->root_expires_utc);
	struct trust_slice keyset_start =
		trust_cstr(expected->keyset_valid_from_utc);
	struct trust_slice keyset_end =
		trust_cstr(expected->keyset_expires_utc);
	struct trust_slice key_start = trust_cstr(signer->valid_from_utc);
	struct trust_slice key_end = trust_cstr(signer->expires_utc);
	struct trust_slice revoked = trust_cstr(signer->revoked_effective_utc);

	if (!trust_interval(root_start, now, root_end) ||
	    !trust_interval(root_start, statement->signed_at, root_end) ||
	    !trust_interval(keyset_start, now, keyset_end) ||
	    !trust_interval(keyset_start, statement->signed_at, keyset_end) ||
	    !trust_interval(key_start, now, key_end) ||
	    !trust_interval(key_start, statement->signed_at, key_end) ||
	    !trust_interval(created, now, intent_end) ||
	    !trust_interval(intent_start, now, intent_end) ||
	    !trust_utc(statement->expires) ||
	    !trust_not_after(created, statement->signed_at) ||
	    !trust_not_after(statement->signed_at, now) ||
	    !trust_before(now, statement->expires) ||
	    !trust_not_after(statement->expires, intent_end))
		return false;
	return !signer->revoked_effective_utc ||
	       (trust_utc(revoked) && trust_before(now, revoked));
}

static bool trust_binding(const struct trust_statement *statement,
			  const struct xray_cib1_trust_expectation *expected,
			  const struct xray_cib1_trust_signer *signer,
			  const unsigned char binary_sha[32])
{
	return trust_text(statement->role) &&
	       trust_text(statement->principal) &&
	       trust_key_id(statement->key_id) &&
	       trust_text(statement->trust_domain) &&
	       trust_text(statement->policy_id) &&
	       trust_text(statement->campaign) && trust_text(statement->kind) &&
	       trust_equal(statement->role, signer->role) &&
	       trust_equal(statement->principal, signer->principal_id) &&
	       trust_equal(statement->key_id, signer->key_id) &&
	       trust_equal(statement->trust_domain, expected->trust_domain) &&
	       trust_equal(statement->policy_id, expected->policy_id) &&
	       trust_hex(statement->policy_sha, expected->policy_sha256) &&
	       trust_hex(statement->binary_sha, binary_sha) &&
	       trust_hex(statement->source_sha,
			 expected->source_intent_sha256) &&
	       statement->binary_size == expected->binary_bytes &&
	       trust_equal(statement->campaign, expected->campaign_id) &&
	       trust_equal(statement->kind, expected->transaction_kind) &&
	       statement->minimum_epoch == expected->minimum_trust_epoch &&
	       statement->epoch == expected->epoch_index &&
	       trust_times(statement, expected, signer);
}

static bool trust_check_one(const unsigned char *approval, size_t length,
			    const struct xray_cib1_trust_expectation *expected,
			    const unsigned char binary_sha[32],
			    xray_cib1_trust_ed25519_fn verify, void *context,
			    unsigned int signer_index)
{
	static const unsigned char domain[] =
		"170HX-XRAY\0BINARY-COLD-INTENT-APPROVAL\0V1\0";
	struct trust_cursor cursor;
	struct trust_slice ignored, encoded;
	struct trust_statement statement = { 0 };
	unsigned char signature[64], *preimage;
	size_t domain_bytes = sizeof(domain) - 1, total;
	uint64_t statement_bytes;
	unsigned int index;
	bool okay;

	if (!approval || !length || length > TRUST_MAX_APPROVAL)
		return false;
	cursor.next = approval;
	cursor.end = approval + length;
	if (!trust_take(&cursor, "{\"schema\":") ||
	    !trust_string(&cursor, &ignored) ||
	    !trust_equal(ignored,
			 "170hx-xray-detached-binary-cold-intent-approval-v1") ||
	    !trust_string_field(&cursor,
				",\"signature_algorithm\":", &ignored) ||
	    !trust_equal(ignored, "Ed25519") ||
	    !trust_string_field(&cursor, ",\"signature_base64\":", &encoded) ||
	    trust_base64(signature, encoded) ||
	    !trust_take(&cursor, ",\"statement\":") ||
	    !trust_statement(&cursor, &statement) ||
	    !trust_take(&cursor, "}") || cursor.next != cursor.end ||
	    !trust_binding(&statement, expected,
			   &expected->signer[signer_index], binary_sha))
		return false;
	statement_bytes = statement.raw.length;
	total = domain_bytes + 8 + statement.raw.length;
	preimage = malloc(total);
	if (!preimage)
		return false;
	memcpy(preimage, domain, domain_bytes);
	for (index = 0; index < 8; ++index)
		preimage[domain_bytes + index] =
			(unsigned char)(statement_bytes >> ((7 - index) * 8));
	memcpy(preimage + domain_bytes + 8, statement.raw.data,
	       statement.raw.length);
	okay = !verify(
		expected->signer[signer_index].ed25519_public_key,
		sizeof(expected->signer[signer_index].ed25519_public_key),
		signature, preimage, total, context);
	free(preimage);
	return okay;
}

int xray_cib1_trust_check_pair(
	const unsigned char *first, size_t first_bytes,
	const unsigned char *second, size_t second_bytes,
	const struct xray_cib1_trust_expectation *expected,
	xray_cib1_trust_sha256_fn sha256, xray_cib1_trust_ed25519_fn verify,
	void *context, struct xray_cib1_trust_result *result)
{
	unsigned char binary_sha[32];

	if (!result)
		return -1;
	memset(result, 0, sizeof(*result));
	if (!expected || !sha256 || !verify || !expected->binary ||
	    expected->binary_bytes < 56 ||
	    expected->binary_bytes > TRUST_MAX_BINARY ||
	    expected->epoch_index >= (1U << 31) ||
	    expected->minimum_trust_epoch >= (1ULL << 63) ||
	    expected->root_minimum_keyset_epoch >= (1ULL << 63) ||
	    expected->previously_seen_epoch >= (1ULL << 63) ||
	    expected->keyset_epoch >= (1ULL << 63) ||
	    !expected->signer[0].principal_id ||
	    !expected->signer[1].principal_id || !expected->signer[0].key_id ||
	    !expected->signer[1].key_id ||
	    !strcmp(expected->signer[0].principal_id,
		    expected->signer[1].principal_id) ||
	    !strcmp(expected->signer[0].key_id, expected->signer[1].key_id) ||
	    strcmp(expected->signer[0].role ? expected->signer[0].role : "",
		   "author") ||
	    strcmp(expected->signer[1].role ? expected->signer[1].role : "",
		   "independent-reviewer") ||
	    expected->keyset_epoch < expected->minimum_trust_epoch ||
	    expected->keyset_epoch < expected->root_minimum_keyset_epoch ||
	    expected->keyset_epoch < expected->previously_seen_epoch ||
	    sha256(expected->binary, expected->binary_bytes, binary_sha,
		   context) ||
	    !((trust_check_one(first, first_bytes, expected, binary_sha, verify,
			       context, 0) &&
	       trust_check_one(second, second_bytes, expected, binary_sha,
			       verify, context, 1)) ||
	      (trust_check_one(first, first_bytes, expected, binary_sha, verify,
			       context, 1) &&
	       trust_check_one(second, second_bytes, expected, binary_sha,
			       verify, context, 0))))
		return -1;
	result->exact_statement_binding_verified = 1;
	result->cryptographic_validity = 1;
	result->independent_approval = 1;
	result->caller_supplied_trust_inputs = 1;
	/* No trusted root, rollback anchor, clock, device capture or electrical
	 * qualification exists in this host model. */
	result->execution_authorized = 0;
	return 0;
}
