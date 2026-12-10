/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _170HX_XRAY_TRUST_DOCS_H
#define _170HX_XRAY_TRUST_DOCS_H

/* Deliberately host-only. A caller-supplied pin, clock and hash callback are
 * not a production trust anchor, trusted clock or execution authorization. */
#ifndef XRAY_TRUST_DOCS_HOST_TEST
#error "The trust-document model cannot be linked into a hardware module"
#endif

#include <stddef.h>
#include <stdint.h>

#define XRAY_TD_MAX_DOCUMENT 32768U
#define XRAY_TD_MAX_KEYS 16U
#define XRAY_TD_MAX_POLICIES 8U
#define XRAY_TD_MAX_REVOCATIONS 16U

struct xray_td_key {
	char key_id[85];
	char principal_id[97];
	char organization_id[97];
	char not_before_utc[26];
	char expires_utc[26];
	char revoked_effective_utc[26];
	unsigned char public_key[32];
	unsigned char author_role;
	unsigned char reviewer_role;
	unsigned char active_now;
	unsigned char revoked_now;
};

struct xray_td_policy {
	char policy_id[97];
	unsigned char policy_sha256[32];
};

/* All fields are inline copies, with no pointer into the caller's buffers.
 * Treat this as a read-only value after the function returns. No authority
 * flag exists: document validity alone cannot approve a plan or a pulse. */
struct xray_td_snapshot {
	unsigned char root_sha256[32];
	unsigned char keyset_sha256[32];
	unsigned char previous_keyset_sha256[32];
	unsigned char has_previous_keyset;
	char root_fingerprint[65];
	char trust_domain[97];
	char root_valid_from_utc[26];
	char root_expires_utc[26];
	char keyset_valid_from_utc[26];
	char keyset_expires_utc[26];
	uint64_t root_minimum_keyset_epoch;
	uint64_t keyset_epoch;
	unsigned int key_count;
	unsigned int policy_count;
	unsigned int revocation_count;
	struct xray_td_key keys[XRAY_TD_MAX_KEYS];
	struct xray_td_policy policies[XRAY_TD_MAX_POLICIES];
};

typedef int (*xray_td_sha256_fn)(const void *data, size_t length,
				 unsigned char out[32], void *context);

/* Return 0 only for the strict canonical-JSON subset documented in the C
 * implementation. In particular, unlike the Python keyset validator, this
 * subset refuses repeated principal IDs anywhere in the keyset. The root
 * fingerprint has the Python schema's digest-shape rule, not derived-hash
 * equality. Reject all unsupported bytes. On failure, *snapshot is zeroed.
 * `pin` and `now_utc` must come from an independent, trusted provisioner for
 * any real-world trust conclusion; this host model cannot provide one. */
int xray_td_parse(const unsigned char *root, size_t root_bytes,
		  const unsigned char *keyset, size_t keyset_bytes,
		  const unsigned char pin[32], const char *now_utc,
		  uint64_t previously_seen_epoch, xray_td_sha256_fn sha256,
		  void *context, struct xray_td_snapshot *snapshot);

#endif /* _170HX_XRAY_TRUST_DOCS_H */
