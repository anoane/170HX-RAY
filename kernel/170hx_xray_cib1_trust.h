/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _170HX_XRAY_CIB1_TRUST_H
#define _170HX_XRAY_CIB1_TRUST_H

/* This is a host-only, hardware-inert approval-binding model. The expected
 * values and keys are supplied by a test harness, not a trusted kernel root.
 * A success result is never an execution or hardware-eligibility verdict. */
#ifndef XRAY_CIB1_TRUST_HOST_TEST
#error "The approval model cannot be linked into a hardware module"
#endif

#include <stddef.h>
#include <stdint.h>

struct xray_cib1_trust_signer {
	const char *role;
	const char *principal_id;
	const char *key_id;
	unsigned char ed25519_public_key[32];
	const char *valid_from_utc;
	const char *expires_utc;
	/* NULL means not revoked. The caller must independently authenticate
	 * this value before it can have any production meaning. */
	const char *revoked_effective_utc;
};

struct xray_cib1_trust_expectation {
	const unsigned char *binary;
	size_t binary_bytes;
	unsigned char source_intent_sha256[32];
	unsigned char policy_sha256[32];
	const char *trust_domain;
	const char *policy_id;
	const char *campaign_id;
	const char *transaction_kind;
	const char *intent_created_utc;
	const char *intent_not_before_utc;
	const char *intent_expires_utc;
	const char *root_valid_from_utc;
	const char *root_expires_utc;
	const char *keyset_valid_from_utc;
	const char *keyset_expires_utc;
	const char *now_utc;
	uint64_t minimum_trust_epoch;
	uint64_t root_minimum_keyset_epoch;
	uint64_t previously_seen_epoch;
	uint64_t keyset_epoch;
	uint32_t epoch_index;
	struct xray_cib1_trust_signer signer[2];
};

/* A host harness supplies SHA-256 and Ed25519 implementations. The verifier
 * receives the exact domain-separated preimage; its return value is zero on
 * valid signature and nonzero on any failure. No private key is passed here. */
typedef int (*xray_cib1_trust_sha256_fn)(const void *data, size_t length,
					 unsigned char out[32], void *context);
typedef int (*xray_cib1_trust_ed25519_fn)(const unsigned char *public_key,
					  size_t public_key_bytes,
					  const unsigned char signature[64],
					  const void *preimage,
					  size_t preimage_bytes, void *context);

struct xray_cib1_trust_result {
	unsigned char exact_statement_binding_verified;
	unsigned char cryptographic_validity;
	unsigned char independent_approval;
	unsigned char caller_supplied_trust_inputs;
	unsigned char execution_authorized;
};

/* Strict, deliberately limited canonical-JSON subset: printable unescaped
 * ASCII strings and whole-second zero-offset timestamps spelled Z, +00,
 * +0000, +00:00 or the corresponding negative-zero forms. Python accepts
 * more spellings; those fail closed here. This checks exact detached approval
 * bytes and signatures against the caller's independent expectation, but
 * does not parse a trust root/keyset or validate the binary itself. */
int xray_cib1_trust_check_pair(
	const unsigned char *first, size_t first_bytes,
	const unsigned char *second, size_t second_bytes,
	const struct xray_cib1_trust_expectation *expected,
	xray_cib1_trust_sha256_fn sha256, xray_cib1_trust_ed25519_fn verify,
	void *context, struct xray_cib1_trust_result *result);

#endif /* _170HX_XRAY_CIB1_TRUST_H */
