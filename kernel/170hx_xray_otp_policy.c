// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
#include <crypto/hash.h>
#include <linux/errno.h>
#include <linux/crypto.h>
#include <linux/err.h>
#include <linux/overflow.h>
#include <linux/slab.h>
#include <linux/stddef.h>
#include <linux/string.h>

#include "170hx_xray_otp_policy.h"

static bool xray_otp_known_section(__u32 type)
{
	return type >= XRAY_OTP_SECTION_TARGET &&
	       type <= XRAY_OTP_SECTION_COMMIT_GROUPS;
}

static bool xray_otp_hash_nonzero(const struct xray_otp_sha256 *hash)
{
	unsigned int index;

	for (index = 0; index < sizeof(hash->bytes); ++index)
		if (hash->bytes[index] != 0)
			return true;
	return false;
}

int xray_otp_sha256_bytes(const void *data, size_t length,
			  struct xray_otp_sha256 *digest)
{
	struct crypto_shash *transform;
	struct shash_desc *description;
	int ret;

	transform = crypto_alloc_shash("sha256", 0, 0);
	if (IS_ERR(transform))
		return PTR_ERR(transform);
	description =
		kmalloc(sizeof(*description) + crypto_shash_descsize(transform),
			GFP_KERNEL);
	if (!description) {
		crypto_free_shash(transform);
		return -ENOMEM;
	}
	description->tfm = transform;
	ret = crypto_shash_digest(description, data, length, digest->bytes);
	kfree(description);
	crypto_free_shash(transform);
	return ret;
}

static int xray_otp_capsule_digest(const void *data, size_t length,
				   struct xray_otp_sha256 *digest)
{
	static const __u8 zeros[sizeof(digest->bytes)];
	const size_t hash_offset =
		offsetof(struct xray_otp_capsule_header_v1, capsule_sha256);
	const size_t suffix_offset = hash_offset + sizeof(digest->bytes);
	struct crypto_shash *transform;
	struct shash_desc *description;
	int ret;

	if (length < suffix_offset)
		return -EINVAL;
	transform = crypto_alloc_shash("sha256", 0, 0);
	if (IS_ERR(transform))
		return PTR_ERR(transform);
	description =
		kmalloc(sizeof(*description) + crypto_shash_descsize(transform),
			GFP_KERNEL);
	if (!description) {
		crypto_free_shash(transform);
		return -ENOMEM;
	}
	description->tfm = transform;
	ret = crypto_shash_init(description);
	if (!ret)
		ret = crypto_shash_update(description, data, hash_offset);
	if (!ret)
		ret = crypto_shash_update(description, zeros, sizeof(zeros));
	if (!ret)
		ret = crypto_shash_update(description,
					  (const __u8 *)data + suffix_offset,
					  length - suffix_offset);
	if (!ret)
		ret = crypto_shash_final(description, digest->bytes);
	kfree(description);
	crypto_free_shash(transform);
	return ret;
}

__u32 xray_otp_plane_maximum_supported_stage(enum xray_otp_plane plane)
{
	const __u32 observed = XRAY_OTP_EVIDENCE_OBSERVED;
	const __u32 represented = observed | XRAY_OTP_EVIDENCE_REPRESENTABLE;
	const __u32 planned = represented | XRAY_OTP_EVIDENCE_PLANNABLE;

	/* This is a static parser/model ceiling, not instance evidence.  No plane
	 * is execution eligible in the contract-only implementation. */
	switch (plane) {
	case XRAY_OTP_PLANE_FF_APPEND:
	case XRAY_OTP_PLANE_FPF_COLUMN:
	case XRAY_OTP_PLANE_IFF:
	case XRAY_OTP_PLANE_SW_IFF:
		return planned;
	case XRAY_OTP_PLANE_RIR:
	case XRAY_OTP_PLANE_VBIOS:
		return represented;
	case XRAY_OTP_PLANE_UNSPECIFIED:
	default:
		return 0;
	}
}

int xray_otp_validate_capsule_header(const void *data, size_t length,
				     __u64 trustworthy_time_seconds)
{
	const struct xray_otp_capsule_header_v1 *header = data;
	const struct xray_otp_capsule_section_v1 *sections;
	size_t table_bytes, table_end;
	__u64 previous_end;
	__u32 count, index, previous_type = 0;
	__u32 seen = 0;

	if (!data || length < sizeof(*header) ||
	    length > XRAY_OTP_MAX_CAPSULE_BYTES)
		return -EINVAL;
	if (memcmp(header->magic, XRAY_OTP_CAPSULE_MAGIC,
		   XRAY_OTP_CAPSULE_MAGIC_SIZE) != 0)
		return -EBADMSG;
	if (le32_to_cpu(header->version) != XRAY_OTP_CAPSULE_FORMAT_VERSION ||
	    le32_to_cpu(header->header_size) != sizeof(*header) ||
	    le64_to_cpu(header->total_size) != length ||
	    le32_to_cpu(header->flags) != 0 ||
	    le32_to_cpu(header->reserved0) != 0)
		return -EBADMSG;
	if (!xray_otp_hash_nonzero(&header->capsule_sha256) ||
	    !xray_otp_hash_nonzero(&header->policy_sha256))
		return -EBADMSG;
	/* Validity is half-open, matching authenticated native plans: [start,end). */
	if (le64_to_cpu(header->not_before_seconds) >=
		    le64_to_cpu(header->expires_seconds) ||
	    trustworthy_time_seconds <
		    le64_to_cpu(header->not_before_seconds) ||
	    trustworthy_time_seconds >= le64_to_cpu(header->expires_seconds))
		return -ETIME;

	count = le32_to_cpu(header->section_count);
	if (!count || count > XRAY_OTP_CAPSULE_MAX_SECTIONS)
		return -E2BIG;
	if (check_mul_overflow((size_t)count, sizeof(*sections),
			       &table_bytes) ||
	    check_add_overflow(sizeof(*header), table_bytes, &table_end) ||
	    table_end > length)
		return -EOVERFLOW;
	sections = (const void *)((const __u8 *)data + sizeof(*header));
	previous_end = table_end;
	for (index = 0; index < count; ++index) {
		__u32 type = le32_to_cpu(sections[index].type);
		__u32 flags = le32_to_cpu(sections[index].flags);
		__u64 offset = le64_to_cpu(sections[index].offset);
		__u64 size = le64_to_cpu(sections[index].length);
		__u64 end;

		if (!xray_otp_known_section(type) || type <= previous_type ||
		    flags != XRAY_OTP_SECTION_F_MANDATORY || !size ||
		    !xray_otp_hash_nonzero(&sections[index].sha256))
			return -EBADMSG;
		if (check_add_overflow(offset, size, &end) ||
		    offset != previous_end || end > length)
			return -EOVERFLOW;
		seen |= 1U << type;
		previous_type = type;
		previous_end = end;
	}
	if (previous_end != length)
		return -EBADMSG;
	/* Revision 1 intentionally requires every typed section.  Optional or
	 * unknown mandatory records need a later ABI, not permissive guessing. */
	for (index = XRAY_OTP_SECTION_TARGET;
	     index <= XRAY_OTP_SECTION_COMMIT_GROUPS; ++index)
		if (!(seen & (1U << index)))
			return -ENODATA;
	return 0;
}

int xray_otp_validate_capsule_bytes(const void *data, size_t length,
				    __u64 trustworthy_time_seconds)
{
	const struct xray_otp_capsule_header_v1 *header = data;
	const struct xray_otp_capsule_section_v1 *sections;
	struct xray_otp_sha256 digest;
	__u32 count, index;
	int ret;

	ret = xray_otp_validate_capsule_header(data, length,
					       trustworthy_time_seconds);
	if (ret)
		return ret;
	sections = (const void *)((const __u8 *)data + sizeof(*header));
	count = le32_to_cpu(header->section_count);
	for (index = 0; index < count; ++index) {
		__u64 offset = le64_to_cpu(sections[index].offset);
		__u64 section_length = le64_to_cpu(sections[index].length);

		ret = xray_otp_sha256_bytes((const __u8 *)data + offset,
					    section_length, &digest);
		if (ret)
			return ret;
		if (memcmp(&digest, &sections[index].sha256, sizeof(digest)))
			return -EBADMSG;
		if (le32_to_cpu(sections[index].type) ==
			    XRAY_OTP_SECTION_AUTHORIZATION_POLICY &&
		    memcmp(&digest, &header->policy_sha256, sizeof(digest)))
			return -EKEYREJECTED;
	}
	ret = xray_otp_capsule_digest(data, length, &digest);
	if (ret)
		return ret;
	return memcmp(&digest, &header->capsule_sha256, sizeof(digest)) ?
		       -EBADMSG :
		       0;
}

int xray_otp_validate_loaded_bytes(
	const void *capsule, size_t capsule_length,
	const struct xray_otp_sha256 *expected_capsule_sha256,
	const void *signatures, size_t signatures_length,
	const struct xray_otp_sha256 *expected_signatures_sha256,
	__u64 trustworthy_time_seconds, struct xray_otp_sha256 *capsule_sha256,
	struct xray_otp_sha256 *signatures_sha256)
{
	struct xray_otp_sha256 capsule_digest;
	struct xray_otp_sha256 signatures_digest;
	int ret;

	if (!capsule || !capsule_length || !expected_capsule_sha256 ||
	    !signatures || !signatures_length || !expected_signatures_sha256 ||
	    !capsule_sha256 || !signatures_sha256)
		return -EINVAL;
	ret = xray_otp_sha256_bytes(capsule, capsule_length, &capsule_digest);
	if (ret)
		return ret;
	ret = xray_otp_sha256_bytes(signatures, signatures_length,
				    &signatures_digest);
	if (ret)
		return ret;
	if (memcmp(&capsule_digest, expected_capsule_sha256,
		   sizeof(capsule_digest)) ||
	    memcmp(&signatures_digest, expected_signatures_sha256,
		   sizeof(signatures_digest)))
		return -EBADMSG;
	ret = xray_otp_validate_capsule_bytes(capsule, capsule_length,
					      trustworthy_time_seconds);
	if (ret)
		return ret;
	*capsule_sha256 = capsule_digest;
	*signatures_sha256 = signatures_digest;
	return 0;
}

int xray_otp_policy_init(struct xray_otp_policy_ctx *ctx,
			 __u64 probe_generation, __u64 device_epoch)
{
	if (!ctx || !probe_generation || !device_epoch)
		return -EINVAL;
	*ctx = (struct xray_otp_policy_ctx){
		.state = XRAY_OTP_STATE_EMPTY,
		.probe_generation = probe_generation,
		.device_epoch = device_epoch,
		.source_proven_low = true,
	};
	return 0;
}

static int xray_otp_poison(struct xray_otp_policy_ctx *ctx)
{
	ctx->poisoned = true;
	ctx->terminal = true;
	ctx->state = XRAY_OTP_STATE_POISONED;
	return -EUCLEAN;
}

int xray_otp_policy_transition(struct xray_otp_policy_ctx *ctx,
			       enum xray_otp_policy_event event)
{
	const __u32 approvals = XRAY_OTP_VERDICT_CRYPTOGRAPHIC_VALID |
				XRAY_OTP_VERDICT_SEMANTIC_CORRECT |
				XRAY_OTP_VERDICT_INDEPENDENT_APPROVAL;
	const __u32 all_verdicts = approvals | XRAY_OTP_VERDICT_AUTHORIZED |
				   XRAY_OTP_VERDICT_EXECUTION_ELIGIBLE;

	if (!ctx || ctx->terminal || ctx->poisoned)
		return -EPERM;
	if (event == XRAY_OTP_EVENT_FAULT)
		return ctx->setup_started || ctx->attempt_consumed ?
			       xray_otp_poison(ctx) :
			       (ctx->state = XRAY_OTP_STATE_REFUSED,
				ctx->terminal = true, -ECANCELED);
	if (event == XRAY_OTP_EVENT_REMOVE) {
		if (ctx->setup_started || ctx->attempt_consumed)
			return xray_otp_poison(ctx);
		ctx->state = XRAY_OTP_STATE_REMOVED;
		ctx->terminal = true;
		return -ENODEV;
	}
	if (event == XRAY_OTP_EVENT_REFUSE) {
		if (ctx->setup_started || ctx->attempt_consumed)
			return xray_otp_poison(ctx);
		ctx->state = XRAY_OTP_STATE_REFUSED;
		ctx->terminal = true;
		return -ECANCELED;
	}

	switch (ctx->state) {
	case XRAY_OTP_STATE_EMPTY:
		if (event != XRAY_OTP_EVENT_LOAD)
			return -EPROTO;
		ctx->state = XRAY_OTP_STATE_CAPSULE_LOADED;
		return 0;
	case XRAY_OTP_STATE_CAPSULE_LOADED:
		if (event != XRAY_OTP_EVENT_VERIFY ||
		    (ctx->verdict_bits & approvals) != approvals)
			return -EKEYREJECTED;
		ctx->state = XRAY_OTP_STATE_CAPSULE_VERIFIED;
		return 0;
	case XRAY_OTP_STATE_CAPSULE_VERIFIED:
		if (event != XRAY_OTP_EVENT_PREFLIGHT ||
		    (ctx->verdict_bits & all_verdicts) != all_verdicts)
			return -EACCES;
		ctx->state = XRAY_OTP_STATE_PREFLIGHT_OK;
		return 0;
	case XRAY_OTP_STATE_PREFLIGHT_OK:
		if (event != XRAY_OTP_EVENT_SETUP_BEGIN)
			return -EPROTO;
		ctx->setup_started = true;
		ctx->state = XRAY_OTP_STATE_SETUP_DIRTY;
		return 0;
	case XRAY_OTP_STATE_SETUP_DIRTY:
		if (event != XRAY_OTP_EVENT_GROUP_BEGIN)
			return -EPROTO;
		ctx->state = XRAY_OTP_STATE_GROUP_ACTIVE;
		return 0;
	case XRAY_OTP_STATE_GROUP_ACTIVE:
		if (event != XRAY_OTP_EVENT_ATTEMPT_FLUSHED ||
		    ctx->attempt_consumed)
			return -EALREADY;
		/* Model-only assertion. The live contract never reaches this state;
		 * no real journal sink or durability proof exists yet. */
		ctx->journal_durable = true;
		ctx->attempt_consumed = true;
		ctx->attempts_consumed++;
		ctx->state = XRAY_OTP_STATE_ATTEMPT_DURABLE;
		return 0;
	case XRAY_OTP_STATE_ATTEMPT_DURABLE:
		if (event != XRAY_OTP_EVENT_COMMAND_BOUNDARY ||
		    !ctx->journal_durable)
			return -EPROTO;
		ctx->source_proven_low = false;
		ctx->state = XRAY_OTP_STATE_COMMAND_UNCERTAIN;
		return 0;
	case XRAY_OTP_STATE_COMMAND_UNCERTAIN:
		if (event != XRAY_OTP_EVENT_COMMAND_IDLE)
			return -EPROTO;
		ctx->state = XRAY_OTP_STATE_COMMAND_IDLE;
		return 0;
	case XRAY_OTP_STATE_COMMAND_IDLE:
		if (event != XRAY_OTP_EVENT_SOURCE_LOW)
			return -EPROTO;
		ctx->source_proven_low = true;
		ctx->state = XRAY_OTP_STATE_SOURCE_LOW;
		return 0;
	case XRAY_OTP_STATE_SOURCE_LOW:
		if (event != XRAY_OTP_EVENT_VERIFY_OPERATION ||
		    !ctx->source_proven_low)
			return -EPROTO;
		ctx->state = XRAY_OTP_STATE_OP_VERIFIED;
		return 0;
	case XRAY_OTP_STATE_OP_VERIFIED:
		if (event == XRAY_OTP_EVENT_GROUP_BEGIN) {
			ctx->attempt_consumed = false;
			ctx->journal_durable = false;
			ctx->state = XRAY_OTP_STATE_GROUP_ACTIVE;
			return 0;
		}
		if (event == XRAY_OTP_EVENT_PENDING_COLD) {
			ctx->state = XRAY_OTP_STATE_PENDING_COLD;
			return 0;
		}
		return -EPROTO;
	case XRAY_OTP_STATE_PENDING_COLD:
		if (event != XRAY_OTP_EVENT_COMPLETE)
			return -EPROTO;
		ctx->state = XRAY_OTP_STATE_COMPLETE;
		ctx->terminal = true;
		return 0;
	case XRAY_OTP_STATE_COMPLETE:
	case XRAY_OTP_STATE_REFUSED:
	case XRAY_OTP_STATE_POISONED:
	case XRAY_OTP_STATE_REMOVED:
		return -EPERM;
	default:
		break;
	}
	return -EPROTO;
}

bool xray_otp_policy_monotonic_u32(__u32 before, __u32 after,
				   __u32 allowed_delta)
{
	__u32 delta = before ^ after;

	return (after & before) == before && delta &&
	       (delta & ~allowed_delta) == 0;
}
