/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later */
#ifndef _170HX_XRAY_CIB1_H
#define _170HX_XRAY_CIB1_H

#ifdef XRAY_CIB1_HOST_TEST
#include <stddef.h>
#else
#include <linux/types.h>
#endif

#define XRAY_CIB1_MAX_BYTES (1U << 20)
#define XRAY_CIB1_HEADER_BYTES 56U
#define XRAY_CIB1_CORE_BYTES 4608U
#define XRAY_CIB1_MAX_DEPTH 20U
#define XRAY_CIB1_MAX_NODES 50000U

/* A pure digest callback keeps this parser free of PCI, crypto allocation,
 * mutable policy, and execution dependencies. The second segment may be NULL
 * only when its length is zero. It must compute SHA-256(a || b). */
typedef int (*xray_cib1_sha256_fn)(const void *a, size_t a_bytes, const void *b,
				   size_t b_bytes, unsigned char out[32],
				   void *context);

/* A separate incremental SHA-256 interface hashes the canonical JSON
 * reconstructed from the typed map without allocating a large scratch
 * buffer. The caller owns/reset its opaque context across failed parses. */
struct xray_cib1_stream_hash_ops {
	int (*begin)(void *context);
	int (*update)(void *context, const void *bytes, size_t length);
	int (*finish)(void *context, unsigned char out[32]);
};

enum xray_cib1_kind {
	XRAY_CIB1_KIND_FF = 1,
	XRAY_CIB1_KIND_FPF = 2,
	XRAY_CIB1_KIND_IFF_PREFIX = 3,
	XRAY_CIB1_KIND_IFF_RETARGET = 4,
	XRAY_CIB1_KIND_IFF_EMPTY = 5,
};

/* Structural/integrity, bounded image replay and storage-result digest facts
 * only. There is no authority, eligibility, trusted time/identity or
 * hardware bit. */
struct xray_cib1_summary {
	enum xray_cib1_kind kind;
	/* Independent typed storage-result digest check for all five grammars.
	 * This does not cover the surrounding v3 policy and identity semantics. */
	unsigned char storage_result_digest_verified;
	unsigned int epoch_index;
	size_t binary_bytes;
	size_t document_bytes;
	unsigned char source_json_sha256[32];
	unsigned char main_pre_sha256[32];
	unsigned char main_post_sha256[32];
	unsigned char rir_sha256[32];
};

/* `data` must be a stable, immutable, kernel-owned copy for the entire call;
 * const alone cannot prevent a concurrent writer. This API never admits a
 * userspace pointer or produces an authorization verdict. */
int xray_cib1_parse_structural(const void *data, size_t length,
			       xray_cib1_sha256_fn sha256,
			       const struct xray_cib1_stream_hash_ops *stream,
			       void *hash_context,
			       struct xray_cib1_summary *summary);

/* Parse one already bounded typed-string timestamp using the structural
 * CIB1 UTC grammar. This is a conversion primitive, not a trust or policy
 * verdict. The caller must still check chronology and origin. */
int xray_cib1_parse_utc_typed(const void *typed, size_t typed_bytes,
			      unsigned long long *epoch_seconds,
			      unsigned int *microseconds);

#endif /* _170HX_XRAY_CIB1_H */
