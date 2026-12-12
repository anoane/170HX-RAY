/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#include "170hx_xray_trust_docs.h"

#include <limits.h>
#include <string.h>

/* This is a deliberately narrow, actual parser of Python's sorted, compact
 * canonical JSON. It accepts printable unescaped ASCII strings, nonnegative
 * integers and whole-second UTC zero-offset timestamps only. It refuses escaped
 * strings (including Unicode), nonzero/alternate ISO dates/zones, more than the
 * bounded arrays, unknown fields, whitespace, and noncanonical key order.
 * Those are unsupported grammar, not valid documents with absent fields. */

struct td_cursor {
	const unsigned char *data;
	size_t length;
	size_t pos;
};

static int td_chr(struct td_cursor *c, unsigned char v)
{
	if (c->pos >= c->length || c->data[c->pos] != v)
		return -1;
	c->pos++;
	return 0;
}

static int td_literal(struct td_cursor *c, const char *s)
{
	size_t n = strlen(s);

	if (n > c->length - c->pos || memcmp(c->data + c->pos, s, n) != 0)
		return -1;
	c->pos += n;
	return 0;
}

static int td_field(struct td_cursor *c, const char *name, int first)
{
	if ((!first && td_chr(c, ',')) || td_chr(c, '"') ||
	    td_literal(c, name) || td_chr(c, '"') || td_chr(c, ':'))
		return -1;
	return 0;
}

static int td_string(struct td_cursor *c, char *out, size_t capacity)
{
	size_t n = 0;

	if (!capacity || td_chr(c, '"'))
		return -1;
	while (c->pos < c->length && c->data[c->pos] != '"') {
		unsigned char v = c->data[c->pos++];

		if (v < 0x20 || v > 0x7e || v == '\\' || n + 1 >= capacity)
			return -1;
		out[n++] = (char)v;
	}
	if (td_chr(c, '"'))
		return -1;
	out[n] = '\0';
	return 0;
}

static int td_nonempty_string(struct td_cursor *c, char *out, size_t n)
{
	return td_string(c, out, n) || !out[0] ? -1 : 0;
}

static int td_uint(struct td_cursor *c, uint64_t *out)
{
	uint64_t value = 0;
	size_t start = c->pos;

	if (start >= c->length || c->data[start] < '0' || c->data[start] > '9')
		return -1;
	if (c->data[start] == '0') {
		c->pos++;
		if (c->pos < c->length && c->data[c->pos] >= '0' &&
		    c->data[c->pos] <= '9')
			return -1;
		*out = 0;
		return 0;
	}
	while (c->pos < c->length && c->data[c->pos] >= '0' &&
	       c->data[c->pos] <= '9') {
		unsigned int digit = c->data[c->pos++] - '0';

		if (value > (UINT64_MAX - digit) / 10)
			return -1;
		value = value * 10 + digit;
	}
	*out = value;
	return 0;
}

static int td_hex_digit(char c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'a' && c <= 'f')
		return c - 'a' + 10;
	return -1;
}

static int td_hex(const char *s, unsigned char out[32])
{
	size_t i;

	if (strlen(s) != 64)
		return -1;
	for (i = 0; i < 32; i++) {
		int hi = td_hex_digit(s[i * 2]);
		int lo = td_hex_digit(s[i * 2 + 1]);

		if (hi < 0 || lo < 0)
			return -1;
		out[i] = (unsigned char)(((unsigned int)hi << 4U) |
					 (unsigned int)lo);
	}
	return 0;
}

static int td_digest(struct td_cursor *c, unsigned char out[32])
{
	char s[65];

	return td_string(c, s, sizeof(s)) || td_hex(s, out) ? -1 : 0;
}

static int td_decimal(const char *s, size_t n)
{
	int value = 0;
	size_t i;

	for (i = 0; i < n; i++) {
		if (s[i] < '0' || s[i] > '9')
			return -1;
		value = value * 10 + s[i] - '0';
	}
	return value;
}

static int td_leap(int y)
{
	return y % 4 == 0 && (y % 100 != 0 || y % 400 == 0);
}

static int td_zero_zone(const char *s, size_t length)
{
	if (length == 20)
		return s[19] == 'Z';
	if (s[19] != '+' && s[19] != '-')
		return 0;
	if (length == 22)
		return memcmp(s + 20, "00", 2) == 0;
	if (length == 24)
		return memcmp(s + 20, "0000", 4) == 0;
	return length == 25 && memcmp(s + 20, "00:00", 5) == 0;
}

static int td_timestamp_text(const char *s)
{
	static const int days[12] = { 31, 28, 31, 30, 31, 30,
				      31, 31, 30, 31, 30, 31 };
	size_t length = strlen(s);
	int y, m, d, h, minute, second, max_day;

	if ((length != 20 && length != 22 && length != 24 &&
	     length != 25) ||
	    s[4] != '-' || s[7] != '-' || s[10] != 'T' || s[13] != ':' ||
	    s[16] != ':' || !td_zero_zone(s, length))
		return -1;
	y = td_decimal(s, 4);
	m = td_decimal(s + 5, 2);
	d = td_decimal(s + 8, 2);
	h = td_decimal(s + 11, 2);
	minute = td_decimal(s + 14, 2);
	second = td_decimal(s + 17, 2);
	if (y < 1 || m < 1 || m > 12 || h < 0 || h > 23 || minute < 0 ||
	    minute > 59 || second < 0 || second > 59)
		return -1;
	max_day = days[m - 1] + (m == 2 && td_leap(y));
	return d >= 1 && d <= max_day ? 0 : -1;
}

static int td_timestamp(struct td_cursor *c, char out[26])
{
	char raw[26];

	if (td_string(c, raw, sizeof(raw)) || td_timestamp_text(raw))
		return -1;
	/* All accepted suffixes denote the same UTC second. The snapshot holds
	 * normalized values for its lexical window comparisons; source bytes
	 * remain unchanged for the root/keyset digest checks. */
	memcpy(out, raw, 19);
	memcpy(out + 19, "+00:00", 7);
	return 0;
}

static int td_window(const char *start, const char *end, const char *now)
{
	return strcmp(start, end) < 0 && strcmp(start, now) <= 0 &&
			       strcmp(now, end) < 0 ?
		       0 :
		       -1;
}

static int td_base64_digit(char c)
{
	if (c >= 'A' && c <= 'Z')
		return c - 'A';
	if (c >= 'a' && c <= 'z')
		return c - 'a' + 26;
	if (c >= '0' && c <= '9')
		return c - '0' + 52;
	if (c == '+')
		return 62;
	if (c == '/')
		return 63;
	return -1;
}

static int td_spki(const char *base64, unsigned char der[44])
{
	static const unsigned char prefix[12] = { 0x30, 0x2a, 0x30, 0x05,
						  0x06, 0x03, 0x2b, 0x65,
						  0x70, 0x03, 0x21, 0x00 };
	size_t i, n = 0;

	if (strlen(base64) != 60 || base64[59] != '=')
		return -1;
	for (i = 0; i < 60; i += 4) {
		int a = td_base64_digit(base64[i]);
		int b = td_base64_digit(base64[i + 1]);
		int c = td_base64_digit(base64[i + 2]);
		int d = base64[i + 3] == '=' ? 0 :
					       td_base64_digit(base64[i + 3]);

		if (a < 0 || b < 0 || c < 0 || d < 0 ||
		    (i != 56 && base64[i + 3] == '=') ||
		    (i == 56 && ((unsigned int)c & 3U)))
			return -1;
		der[n++] = (unsigned char)(((unsigned int)a << 2U) |
					   ((unsigned int)b >> 4U));
		der[n++] = (unsigned char)((((unsigned int)b & 15U) << 4U) |
					   ((unsigned int)c >> 2U));
		if (base64[i + 3] != '=')
			der[n++] =
				(unsigned char)((((unsigned int)c & 3U) << 6U) |
						(unsigned int)d);
	}
	return n == 44 && memcmp(der, prefix, sizeof(prefix)) == 0 ? 0 : -1;
}

static int td_key(struct td_cursor *c, struct xray_td_key *key,
		  xray_td_sha256_fn sha256, void *context, const char *now)
{
	char spki[61], status[16], role[32];
	unsigned char der[44], digest[32];
	size_t i;
	int second;

	if (td_chr(c, '{') || td_field(c, "expires_utc", 1) ||
	    td_timestamp(c, key->expires_utc) || td_field(c, "key_id", 0) ||
	    td_nonempty_string(c, key->key_id, sizeof(key->key_id)) ||
	    td_field(c, "not_before_utc", 0) ||
	    td_timestamp(c, key->not_before_utc) ||
	    td_field(c, "organization_id", 0) ||
	    td_nonempty_string(c, key->organization_id,
			       sizeof(key->organization_id)) ||
	    td_field(c, "principal_id", 0) ||
	    td_nonempty_string(c, key->principal_id,
			       sizeof(key->principal_id)) ||
	    td_field(c, "roles", 0) || td_chr(c, '['))
		return -1;
	for (i = 0; i < 2; i++) {
		if (i && td_chr(c, ','))
			return -1;
		if (td_string(c, role, sizeof(role)))
			return -1;
		if (!strcmp(role, "author")) {
			if (key->author_role)
				return -1;
			key->author_role = 1;
		} else if (!strcmp(role, "independent-reviewer")) {
			if (key->reviewer_role)
				return -1;
			key->reviewer_role = 1;
		} else {
			return -1;
		}
		second = c->pos < c->length && c->data[c->pos] == ',';
		if (!second)
			break;
	}
	if (td_chr(c, ']') || td_field(c, "spki_der_base64", 0) ||
	    td_string(c, spki, sizeof(spki)) || td_spki(spki, der) ||
	    td_field(c, "status", 0) || td_string(c, status, sizeof(status)) ||
	    strcmp(status, "active") != 0 || td_chr(c, '}'))
		return -1;
	if (strcmp(key->not_before_utc, key->expires_utc) >= 0 ||
	    sha256(der, sizeof(der), digest, context))
		return -1;
	if (strlen(key->key_id) != 84 ||
	    memcmp(key->key_id, "ed25519-spki-sha256:", 20) != 0)
		return -1;
	for (i = 0; i < 32; i++) {
		if (td_hex_digit(key->key_id[20 + i * 2]) !=
			    (int)((unsigned int)digest[i] >> 4U) ||
		    td_hex_digit(key->key_id[21 + i * 2]) !=
			    (int)((unsigned int)digest[i] & 15U))
			return -1;
	}
	memcpy(key->public_key, der + 12, 32);
	key->active_now = strcmp(key->not_before_utc, now) <= 0 &&
			  strcmp(now, key->expires_utc) < 0;
	return 0;
}

static int td_policy(struct td_cursor *c, struct xray_td_policy *policy)
{
	uint64_t required;
	char role[32];

	if (td_chr(c, '{') || td_field(c, "approvals_required", 1) ||
	    td_uint(c, &required) || required != 2 ||
	    td_field(c, "policy_id", 0) ||
	    td_nonempty_string(c, policy->policy_id,
			       sizeof(policy->policy_id)) ||
	    td_field(c, "policy_sha256", 0) ||
	    td_digest(c, policy->policy_sha256) ||
	    td_field(c, "require_distinct_keys", 0) || td_literal(c, "true") ||
	    td_field(c, "require_distinct_principals", 0) ||
	    td_literal(c, "true") || td_field(c, "required_roles", 0) ||
	    td_chr(c, '[') || td_string(c, role, sizeof(role)) ||
	    strcmp(role, "author") != 0 || td_chr(c, ',') ||
	    td_string(c, role, sizeof(role)) ||
	    strcmp(role, "independent-reviewer") != 0 || td_chr(c, ']') ||
	    td_chr(c, '}'))
		return -1;
	return 0;
}

static int td_root(struct td_cursor *c, struct xray_td_snapshot *s,
		   unsigned char pinned_keyset[32])
{
	char schema[64];
	unsigned char fingerprint[32];

	if (td_chr(c, '{') || td_field(c, "expires_utc", 1) ||
	    td_timestamp(c, s->root_expires_utc) ||
	    td_field(c, "minimum_keyset_epoch", 0) ||
	    td_uint(c, &s->root_minimum_keyset_epoch) ||
	    td_field(c, "root_fingerprint", 0) ||
	    td_string(c, s->root_fingerprint, sizeof(s->root_fingerprint)) ||
	    td_hex(s->root_fingerprint, fingerprint) ||
	    td_field(c, "schema", 0) || td_string(c, schema, sizeof(schema)) ||
	    strcmp(schema, "170hx-xray-trust-root-v1") != 0 ||
	    td_field(c, "trust_domain", 0) ||
	    td_nonempty_string(c, s->trust_domain, sizeof(s->trust_domain)) ||
	    td_field(c, "trusted_keyset_sha256", 0) ||
	    td_digest(c, pinned_keyset) || td_field(c, "valid_from_utc", 0) ||
	    td_timestamp(c, s->root_valid_from_utc) || td_chr(c, '}') ||
	    c->pos != c->length)
		return -1;
	return 0;
}

static int td_keys(struct td_cursor *c, struct xray_td_snapshot *s,
		   xray_td_sha256_fn sha256, void *context, const char *now)
{
	unsigned int i, j;

	if (td_chr(c, '[') || c->pos >= c->length || c->data[c->pos] == ']')
		return -1;
	for (i = 0;; i++) {
		if (i >= XRAY_TD_MAX_KEYS ||
		    td_key(c, &s->keys[i], sha256, context, now))
			return -1;
		for (j = 0; j < i; j++) {
			if (!strcmp(s->keys[i].key_id, s->keys[j].key_id))
				return -1;
		}
		s->key_count++;
		if (c->pos >= c->length || c->data[c->pos] != ',')
			break;
		c->pos++;
	}
	return td_chr(c, ']');
}

static int td_policies(struct td_cursor *c, struct xray_td_snapshot *s)
{
	unsigned int i, j;

	if (td_chr(c, '[') || c->pos >= c->length || c->data[c->pos] == ']')
		return -1;
	for (i = 0;; i++) {
		if (i >= XRAY_TD_MAX_POLICIES || td_policy(c, &s->policies[i]))
			return -1;
		for (j = 0; j < i; j++) {
			if (!strcmp(s->policies[i].policy_id,
				    s->policies[j].policy_id))
				return -1;
		}
		s->policy_count++;
		if (c->pos >= c->length || c->data[c->pos] != ',')
			break;
		c->pos++;
	}
	return td_chr(c, ']');
}

static int td_revocations(struct td_cursor *c, struct xray_td_snapshot *s,
			  const char *now)
{
	unsigned int i, j;
	char effective[26], key_id[85], reason[97];

	if (td_chr(c, '['))
		return -1;
	if (c->pos < c->length && c->data[c->pos] == ']') {
		c->pos++;
		return 0;
	}
	for (i = 0;; i++) {
		if (i >= XRAY_TD_MAX_REVOCATIONS || td_chr(c, '{') ||
		    td_field(c, "effective_utc", 1) ||
		    td_timestamp(c, effective) || td_field(c, "key_id", 0) ||
		    td_nonempty_string(c, key_id, sizeof(key_id)) ||
		    td_field(c, "reason", 0) ||
		    td_nonempty_string(c, reason, sizeof(reason)) ||
		    td_chr(c, '}'))
			return -1;
		for (j = 0; j < s->key_count; j++) {
			if (!strcmp(key_id, s->keys[j].key_id))
				break;
		}
		if (j == s->key_count || s->keys[j].revoked_effective_utc[0])
			return -1;
		memcpy(s->keys[j].revoked_effective_utc, effective,
		       sizeof(effective));
		s->keys[j].revoked_now = strcmp(now, effective) >= 0;
		s->revocation_count++;
		if (c->pos >= c->length || c->data[c->pos] != ',')
			break;
		c->pos++;
	}
	return td_chr(c, ']');
}

static int td_keyset(struct td_cursor *c, struct xray_td_snapshot *s,
		     xray_td_sha256_fn sha256, void *context, const char *now)
{
	char schema[64], domain[97];
	unsigned int i, j;

	if (td_chr(c, '{') || td_field(c, "epoch", 1) ||
	    td_uint(c, &s->keyset_epoch) || td_field(c, "expires_utc", 0) ||
	    td_timestamp(c, s->keyset_expires_utc) || td_field(c, "keys", 0) ||
	    td_keys(c, s, sha256, context, now) || td_field(c, "policies", 0) ||
	    td_policies(c, s) || td_field(c, "previous_keyset_sha256", 0))
		return -1;
	if (c->pos < c->length && c->data[c->pos] == 'n') {
		if (td_literal(c, "null"))
			return -1;
	} else {
		if (td_digest(c, s->previous_keyset_sha256))
			return -1;
		s->has_previous_keyset = 1;
	}
	if (td_field(c, "revocations", 0) || td_revocations(c, s, now) ||
	    td_field(c, "schema", 0) || td_string(c, schema, sizeof(schema)) ||
	    strcmp(schema, "170hx-xray-trust-keyset-v1") != 0 ||
	    td_field(c, "trust_domain", 0) ||
	    td_nonempty_string(c, domain, sizeof(domain)) ||
	    strcmp(domain, s->trust_domain) != 0 ||
	    td_field(c, "valid_from_utc", 0) ||
	    td_timestamp(c, s->keyset_valid_from_utc) || td_chr(c, '}') ||
	    c->pos != c->length)
		return -1;
	/* Distinct principals are required for an eventual two-person approval.
	 * We do not select approvals or claim that this keyset authorizes them. */
	for (i = 0; i < s->key_count; i++) {
		for (j = 0; j < i; j++) {
			if (!strcmp(s->keys[i].principal_id,
				    s->keys[j].principal_id))
				return -1;
		}
	}
	return 0;
}

int xray_td_parse(const unsigned char *root, size_t root_bytes,
		  const unsigned char *keyset, size_t keyset_bytes,
		  const unsigned char pin[32], const char *now_utc,
		  uint64_t previously_seen_epoch, xray_td_sha256_fn sha256,
		  void *context, struct xray_td_snapshot *snapshot)
{
	struct td_cursor r, k;
	struct xray_td_snapshot staged;
	unsigned char pinned_keyset[32];
	char normalized_now[26];
	int valid = -1;

	if (!snapshot)
		return -1;
	memset(snapshot, 0, sizeof(*snapshot));
	if (!root || !keyset || !pin || !now_utc || !sha256 || !root_bytes ||
	    !keyset_bytes || root_bytes > XRAY_TD_MAX_DOCUMENT ||
	    keyset_bytes > XRAY_TD_MAX_DOCUMENT || td_timestamp_text(now_utc))
		return -1;
	memcpy(normalized_now, now_utc, 19);
	memcpy(normalized_now + 19, "+00:00", 7);
	memset(&staged, 0, sizeof(staged));
	r.data = root;
	r.length = root_bytes;
	r.pos = 0;
	k.data = keyset;
	k.length = keyset_bytes;
	k.pos = 0;
	if (sha256(root, root_bytes, staged.root_sha256, context) ||
	    memcmp(staged.root_sha256, pin, 32) != 0 ||
	    sha256(keyset, keyset_bytes, staged.keyset_sha256, context) ||
	    td_root(&r, &staged, pinned_keyset) ||
	    memcmp(staged.keyset_sha256, pinned_keyset, 32) != 0 ||
	    td_keyset(&k, &staged, sha256, context, normalized_now) ||
	    staged.keyset_epoch < staged.root_minimum_keyset_epoch ||
	    staged.keyset_epoch < previously_seen_epoch ||
	    td_window(staged.root_valid_from_utc, staged.root_expires_utc,
		      normalized_now) ||
	    td_window(staged.keyset_valid_from_utc, staged.keyset_expires_utc,
		      normalized_now))
		goto done;
	valid = 0;
	*snapshot = staged;
done:
	memset(&staged, 0, sizeof(staged));
	return valid;
}
