// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: GPL-2.0-only OR AGPL-3.0-or-later
#include <crypto/hash.h>
#include <kunit/test.h>
#include <linux/errno.h>
#include <linux/err.h>
#include <linux/kernel.h>
#include <linux/slab.h>
#include <linux/stddef.h>
#include <linux/string.h>

#include "170hx_xray_otp_model.h"
#include "170hx_xray_otp_journal.h"
#include "170hx_xray_otp_durable_model.h"
#include "170hx_xray_otp_policy.h"
#include "170hx_xray_otp_uapi.h"

#define TEST_SECTION_COUNT XRAY_OTP_SECTION_COMMIT_GROUPS
#define TEST_PAYLOAD_BYTES TEST_SECTION_COUNT

struct xray_otp_test_capsule {
	struct xray_otp_capsule_header_v1 header;
	struct xray_otp_capsule_section_v1 sections[TEST_SECTION_COUNT];
	__u8 payload[TEST_PAYLOAD_BYTES];
};

static int xray_otp_test_digest(const void *data, size_t length,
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

static int xray_otp_test_capsule_init(struct xray_otp_test_capsule *capsule)
{
	__u64 offset = sizeof(capsule->header) + sizeof(capsule->sections);
	unsigned int index;
	int ret;

	memset(capsule, 0, sizeof(*capsule));
	memcpy(capsule->header.magic, XRAY_OTP_CAPSULE_MAGIC,
	       XRAY_OTP_CAPSULE_MAGIC_SIZE);
	capsule->header.version = cpu_to_le32(XRAY_OTP_CAPSULE_FORMAT_VERSION);
	capsule->header.header_size = cpu_to_le32(sizeof(capsule->header));
	capsule->header.total_size = cpu_to_le64(sizeof(*capsule));
	capsule->header.section_count = cpu_to_le32(TEST_SECTION_COUNT);
	capsule->header.created_seconds = cpu_to_le64(150);
	capsule->header.not_before_seconds = cpu_to_le64(100);
	capsule->header.expires_seconds = cpu_to_le64(200);
	capsule->header.campaign_id[0] = 1;
	for (index = 0; index < TEST_SECTION_COUNT; ++index) {
		capsule->sections[index].type = cpu_to_le32(index + 1);
		capsule->sections[index].flags =
			cpu_to_le32(XRAY_OTP_SECTION_F_MANDATORY);
		capsule->sections[index].offset = cpu_to_le64(offset + index);
		capsule->sections[index].length = cpu_to_le64(
			index + 1 == TEST_SECTION_COUNT ?
				sizeof(*capsule) - (offset + index) :
				1);
		capsule->payload[index] = index + 1;
		ret = xray_otp_test_digest(capsule->payload + index,
					   index + 1 == TEST_SECTION_COUNT ?
						   sizeof(*capsule) -
							   (offset + index) :
						   1,
					   &capsule->sections[index].sha256);
		if (ret)
			return ret;
	}
	capsule->header.policy_sha256 =
		capsule->sections[XRAY_OTP_SECTION_AUTHORIZATION_POLICY - 1]
			.sha256;
	return xray_otp_test_digest(capsule, sizeof(*capsule),
				    &capsule->header.capsule_sha256);
}

static void xray_otp_capsule_header_test(struct kunit *test)
{
	struct xray_otp_test_capsule capsule;

	KUNIT_ASSERT_EQ(test, xray_otp_test_capsule_init(&capsule), 0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_header(&capsule,
							 sizeof(capsule), 150),
			0);
	capsule.header.reserved0 = cpu_to_le32(1);
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_header(&capsule,
							 sizeof(capsule), 150),
			-EBADMSG);
	KUNIT_ASSERT_EQ(test, xray_otp_test_capsule_init(&capsule), 0);
	capsule.sections[2].type = capsule.sections[1].type;
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_header(&capsule,
							 sizeof(capsule), 150),
			-EBADMSG);
	KUNIT_ASSERT_EQ(test, xray_otp_test_capsule_init(&capsule), 0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_header(&capsule,
							 sizeof(capsule), 200),
			-ETIME);
	KUNIT_ASSERT_EQ(test, xray_otp_test_capsule_init(&capsule), 0);
	capsule.header.not_before_seconds = capsule.header.expires_seconds;
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_header(&capsule,
							 sizeof(capsule), 200),
			-ETIME);
}

static void xray_otp_capsule_hash_test(struct kunit *test)
{
	struct xray_otp_test_capsule capsule;

	KUNIT_ASSERT_EQ(test, xray_otp_test_capsule_init(&capsule), 0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_bytes(&capsule,
							sizeof(capsule), 150),
			0);
	capsule.payload[0] ^= 1;
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_bytes(&capsule,
							sizeof(capsule), 150),
			-EBADMSG);

	KUNIT_ASSERT_EQ(test, xray_otp_test_capsule_init(&capsule), 0);
	capsule.header.policy_sha256.bytes[0] ^= 1;
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_capsule_bytes(&capsule,
							sizeof(capsule), 150),
			-EKEYREJECTED);
}

static void xray_otp_loaded_bytes_test(struct kunit *test)
{
	static const __u8 signatures[] = { 0x58, 0x52, 0x41, 0x59, 0x01 };
	struct xray_otp_test_capsule capsule;
	struct xray_otp_sha256 capsule_sha256;
	struct xray_otp_sha256 signatures_sha256;
	struct xray_otp_sha256 actual_capsule;
	struct xray_otp_sha256 actual_signatures;
	struct xray_otp_sha256 wrong_capsule;

	KUNIT_ASSERT_EQ(test, xray_otp_test_capsule_init(&capsule), 0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_test_digest(&capsule, sizeof(capsule),
					     &capsule_sha256),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_test_digest(signatures, sizeof(signatures),
					     &signatures_sha256),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_validate_loaded_bytes(
				&capsule, sizeof(capsule), &capsule_sha256,
				signatures, sizeof(signatures),
				&signatures_sha256, 150, &actual_capsule,
				&actual_signatures),
			0);
	KUNIT_EXPECT_MEMEQ(test, &actual_capsule, &capsule_sha256,
			   sizeof(actual_capsule));
	KUNIT_EXPECT_MEMEQ(test, &actual_signatures, &signatures_sha256,
			   sizeof(actual_signatures));

	wrong_capsule = capsule_sha256;
	wrong_capsule.bytes[0] ^= 1;
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_loaded_bytes(
				&capsule, sizeof(capsule), &wrong_capsule,
				signatures, sizeof(signatures),
				&signatures_sha256, 150, &actual_capsule,
				&actual_signatures),
			-EBADMSG);

	capsule.payload[0] ^= 1;
	KUNIT_ASSERT_EQ(test,
			xray_otp_test_digest(&capsule, sizeof(capsule),
					     &capsule_sha256),
			0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_validate_loaded_bytes(
				&capsule, sizeof(capsule), &capsule_sha256,
				signatures, sizeof(signatures),
				&signatures_sha256, 150, &actual_capsule,
				&actual_signatures),
			-EBADMSG);
}

static void xray_otp_capsule_binding_test(struct kunit *test)
{
	struct xray_otp_capsule_binding binding = { 0 };
	struct xray_otp_capsule_binding snapshot;
	struct xray_otp_sha256 capsule_sha256 = { .bytes = { 1 } };
	struct xray_otp_sha256 signatures_sha256 = { .bytes = { 2 } };
	struct xray_otp_sha256 policy_sha256 = { .bytes = { 3 } };
	__u8 session_nonce[16] = { 4 };

	KUNIT_ASSERT_EQ(test,
			xray_otp_model_bind_validated_capsule(
				&binding, &capsule_sha256, &signatures_sha256,
				&policy_sha256, 4096, 128, 150, session_nonce),
			0);
	KUNIT_EXPECT_TRUE(test, binding.bound);
	KUNIT_EXPECT_EQ(test, binding.capsule_size, 4096ULL);
	KUNIT_EXPECT_EQ(test, binding.signatures_size, 128ULL);
	KUNIT_EXPECT_MEMEQ(test, binding.session_nonce, session_nonce,
			   sizeof(session_nonce));
	snapshot = binding;
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_bind_validated_capsule(
				&binding, &capsule_sha256, &signatures_sha256,
				&policy_sha256, 4096, 128, 150, session_nonce),
			-EALREADY);
	KUNIT_EXPECT_MEMEQ(test, &binding, &snapshot, sizeof(binding));

	memset(&binding, 0, sizeof(binding));
	memset(session_nonce, 0, sizeof(session_nonce));
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_bind_validated_capsule(
				&binding, &capsule_sha256, &signatures_sha256,
				&policy_sha256, 4096, 128, 150, session_nonce),
			-EINVAL);
	KUNIT_EXPECT_FALSE(test, binding.bound);
}

static void xray_otp_plane_policy_test(struct kunit *test)
{
	unsigned int plane;

	KUNIT_EXPECT_EQ(test, XRAY_OTP_REAL_HW_SUPPORTED, 0U);
	for (plane = XRAY_OTP_PLANE_FF_APPEND; plane <= XRAY_OTP_PLANE_VBIOS;
	     ++plane) {
		__u32 ceiling = xray_otp_plane_maximum_supported_stage(plane);

		KUNIT_EXPECT_NE(test, ceiling & XRAY_OTP_EVIDENCE_OBSERVED, 0U);
		KUNIT_EXPECT_EQ(test,
				ceiling & XRAY_OTP_EVIDENCE_EXECUTION_ELIGIBLE,
				0U);
		KUNIT_EXPECT_EQ(
			test, ceiling & XRAY_OTP_EVIDENCE_PHYSICALLY_VALIDATED,
			0U);
	}
	KUNIT_EXPECT_EQ(test,
			xray_otp_plane_maximum_supported_stage(
				XRAY_OTP_PLANE_UNSPECIFIED),
			0U);
}

static void xray_otp_state_success_test(struct kunit *test)
{
	struct xray_otp_policy_ctx ctx;
	const __u32 verdicts = XRAY_OTP_VERDICT_CRYPTOGRAPHIC_VALID |
			       XRAY_OTP_VERDICT_SEMANTIC_CORRECT |
			       XRAY_OTP_VERDICT_INDEPENDENT_APPROVAL |
			       XRAY_OTP_VERDICT_AUTHORIZED |
			       XRAY_OTP_VERDICT_EXECUTION_ELIGIBLE;

	KUNIT_ASSERT_EQ(test, xray_otp_policy_init(&ctx, 1, 2), 0);
	KUNIT_ASSERT_EQ(
		test, xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_LOAD), 0);
	ctx.verdict_bits = verdicts;
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_VERIFY),
			0);
	KUNIT_ASSERT_EQ(
		test,
		xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_PREFLIGHT), 0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&ctx,
						   XRAY_OTP_EVENT_SETUP_BEGIN),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&ctx,
						   XRAY_OTP_EVENT_GROUP_BEGIN),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(
				&ctx, XRAY_OTP_EVENT_ATTEMPT_FLUSHED),
			0);
	KUNIT_ASSERT_TRUE(test, ctx.attempt_consumed);
	KUNIT_ASSERT_EQ(test, ctx.attempts_consumed, 1U);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(
				&ctx, XRAY_OTP_EVENT_COMMAND_BOUNDARY),
			0);
	KUNIT_ASSERT_FALSE(test, ctx.source_proven_low);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&ctx,
						   XRAY_OTP_EVENT_COMMAND_IDLE),
			0);
	KUNIT_ASSERT_EQ(
		test,
		xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_SOURCE_LOW), 0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(
				&ctx, XRAY_OTP_EVENT_VERIFY_OPERATION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&ctx,
						   XRAY_OTP_EVENT_PENDING_COLD),
			0);
	KUNIT_ASSERT_EQ(
		test, xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_COMPLETE),
		0);
	KUNIT_EXPECT_EQ(test, ctx.state, XRAY_OTP_STATE_COMPLETE);
	KUNIT_EXPECT_TRUE(test, ctx.terminal);
}

static void xray_otp_poison_test(struct kunit *test)
{
	struct xray_otp_policy_ctx ctx;

	KUNIT_ASSERT_EQ(test, xray_otp_policy_init(&ctx, 1, 2), 0);
	KUNIT_ASSERT_EQ(
		test, xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_LOAD), 0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_FAULT),
			-ECANCELED);
	KUNIT_EXPECT_EQ(test, ctx.state, XRAY_OTP_STATE_REFUSED);

	KUNIT_ASSERT_EQ(test, xray_otp_policy_init(&ctx, 1, 2), 0);
	ctx.state = XRAY_OTP_STATE_SETUP_DIRTY;
	ctx.setup_started = true;
	KUNIT_EXPECT_EQ(test,
			xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_REMOVE),
			-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, ctx.poisoned);
	KUNIT_EXPECT_EQ(test, ctx.state, XRAY_OTP_STATE_POISONED);
	KUNIT_EXPECT_EQ(test,
			xray_otp_policy_transition(&ctx, XRAY_OTP_EVENT_LOAD),
			-EPERM);
}

static void xray_otp_monotonic_test(struct kunit *test)
{
	KUNIT_EXPECT_TRUE(test,
			  xray_otp_policy_monotonic_u32(0x10, 0x14, 0x04));
	KUNIT_EXPECT_FALSE(test,
			   xray_otp_policy_monotonic_u32(0x10, 0x00, 0x10));
	KUNIT_EXPECT_FALSE(test,
			   xray_otp_policy_monotonic_u32(0x10, 0x18, 0x04));
	KUNIT_EXPECT_FALSE(test, xray_otp_policy_monotonic_u32(0x10, 0x10,
							       0xffffffff));
}

static void xray_otp_uapi_shape_test(struct kunit *test)
{
	/* No row/value fields fit in this fixed execute-group capsule selector. */
	KUNIT_EXPECT_EQ(test, sizeof(struct xray_otp_exec_group), (size_t)40);
	KUNIT_EXPECT_EQ(test, XRAY_OTP_REAL_HW_SUPPORTED, 0U);
}

static struct xray_otp_device_model xray_otp_test_device(void)
{
	struct xray_otp_device_model device = {
		.driver_bound = true,
		.exclusive_owner = true,
		.present = true,
		.runtime_pm_held = true,
		.power_d0 = true,
		.memory_decode = true,
		.bar_resource_claimed = true,
		.bar_mapping_valid = true,
		.domain = 0,
		.bus = 0x21,
		.devfn = 0,
		.vendor = 0x10de,
		.device = 0x20c2,
		.subvendor = 0x10de,
		.subdevice = 0x145f,
		.revision = 0xa1,
		.class_code = { 0x03, 0x02, 0x00 },
		.probe_generation = 11,
		.device_epoch = 22,
		.bar0_start = 0x10000000,
		.bar0_length = 0x1000000,
		.decoded_bar0_start = 0x10000000,
		.mapping_generation = 33,
		.bar0_flags = 0x200,
		.pci_command = 0x2,
	};

	device.physical_path_sha256.bytes[0] = 1;
	device.board_identity_sha256.bytes[0] = 2;
	return device;
}

static int xray_otp_test_prepare_attempt(struct xray_otp_policy_ctx *policy,
					 struct xray_otp_model_ctx *model)
{
	const __u32 verdicts = XRAY_OTP_VERDICT_CRYPTOGRAPHIC_VALID |
			       XRAY_OTP_VERDICT_SEMANTIC_CORRECT |
			       XRAY_OTP_VERDICT_INDEPENDENT_APPROVAL |
			       XRAY_OTP_VERDICT_AUTHORIZED |
			       XRAY_OTP_VERDICT_EXECUTION_ELIGIBLE;
	struct xray_otp_device_model device = xray_otp_test_device();
	int ret;

	/* Independent KUnit fixture; production init rejects same-object reuse. */
	memset(model, 0, sizeof(*model));
	ret = xray_otp_policy_init(policy, device.probe_generation,
				   device.device_epoch);
	if (ret)
		return ret;
	ret = xray_otp_model_init(model, policy, &device, 0x7, 0x2);
	if (ret)
		return ret;
	ret = xray_otp_policy_transition(policy, XRAY_OTP_EVENT_LOAD);
	if (ret)
		return ret;
	policy->verdict_bits = verdicts;
	ret = xray_otp_policy_transition(policy, XRAY_OTP_EVENT_VERIFY);
	if (ret)
		return ret;
	ret = xray_otp_policy_transition(policy, XRAY_OTP_EVENT_PREFLIGHT);
	if (ret)
		return ret;
	ret = xray_otp_policy_transition(policy, XRAY_OTP_EVENT_SETUP_BEGIN);
	if (ret)
		return ret;
	ret = xray_otp_policy_transition(policy, XRAY_OTP_EVENT_GROUP_BEGIN);
	if (ret)
		return ret;
	return xray_otp_policy_transition(policy,
					  XRAY_OTP_EVENT_ATTEMPT_FLUSHED);
}

static void xray_otp_lock_order_test(struct kunit *test)
{
	struct xray_otp_device_model device = xray_otp_test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_init(&policy, device.probe_generation,
					     device.device_epoch),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_init(&model, &policy, &device, 0x7, 0x2),
			0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			-EDEADLK);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_DEVICE),
			-EDEADLK);
	KUNIT_ASSERT_EQ(
		test, xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(
		test, xray_otp_model_unlock(&model, XRAY_OTP_LOCK_TRANSACTION),
		0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_DEVICE), 0);
}

static void xray_otp_fake_command_test(struct kunit *test)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_EXPECT_EQ(test, xray_otp_model_fake_command(&model), 0);
	KUNIT_EXPECT_EQ(test, model.revalidation_count, 2U);
	KUNIT_EXPECT_EQ(test, model.fake_command_count, 1U);
	KUNIT_EXPECT_EQ(test, policy.state, XRAY_OTP_STATE_COMMAND_UNCERTAIN);
	KUNIT_EXPECT_FALSE(test, model.command_window_open);
	KUNIT_EXPECT_EQ(test, xray_otp_model_fake_command(&model), -EPROTO);
}

static void xray_otp_ownership_handoff_test(struct kunit *test)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command_begin(&model), 0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION),
			-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
	KUNIT_EXPECT_EQ(test, model.lock_depth, XRAY_OTP_LOCK_SESSION);
	KUNIT_EXPECT_TRUE(test, model.command_window_open);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION),
			-EUCLEAN);
	KUNIT_EXPECT_EQ(test, model.lock_depth, XRAY_OTP_LOCK_SESSION);
	KUNIT_EXPECT_NE(test, xray_otp_model_fake_command_begin(&model), 0);
	KUNIT_EXPECT_EQ(test, model.fake_command_count, 1U);

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command(&model), 0);
	KUNIT_EXPECT_FALSE(test, model.command_window_open);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION),
			-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
	KUNIT_EXPECT_EQ(test, model.lock_depth, XRAY_OTP_LOCK_SESSION);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION),
			-EUCLEAN);

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command(&model), 0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_COMMAND_IDLE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_SOURCE_LOW),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(
				&policy, XRAY_OTP_EVENT_VERIFY_OPERATION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_PENDING_COLD),
			0);
	KUNIT_ASSERT_EQ(
		test, xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_EXPECT_TRUE(test, model.handoff_started);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION),
			-EPERM);
	model.observed.board_identity_sha256.bytes[0] ^= 1U;
	KUNIT_EXPECT_EQ(
		test, xray_otp_model_unlock(&model, XRAY_OTP_LOCK_TRANSACTION),
		-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
	KUNIT_EXPECT_EQ(test, model.lock_depth, XRAY_OTP_LOCK_TRANSACTION);

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command(&model), 0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_COMMAND_IDLE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_SOURCE_LOW),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(
				&policy, XRAY_OTP_EVENT_VERIFY_OPERATION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_PENDING_COLD),
			0);
	KUNIT_EXPECT_EQ(
		test, xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_EXPECT_EQ(
		test, xray_otp_model_unlock(&model, XRAY_OTP_LOCK_TRANSACTION),
		0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_DEVICE), 0);
	KUNIT_EXPECT_TRUE(test, model.handoff_completed);
	KUNIT_EXPECT_FALSE(test, model.handoff_started);
	KUNIT_EXPECT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			-EPERM);
}

static void xray_otp_handoff_revalidation_test(struct kunit *test)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command(&model), 0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_COMMAND_IDLE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_SOURCE_LOW),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(
				&policy, XRAY_OTP_EVENT_VERIFY_OPERATION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_PENDING_COLD),
			0);
	model.observed.probe_generation++;
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION),
			-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
	KUNIT_EXPECT_TRUE(test, model.poisoned_by_device_change);
	KUNIT_EXPECT_EQ(test, model.lock_depth, XRAY_OTP_LOCK_SESSION);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION),
			-EUCLEAN);

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command_begin(&model), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_power_loss(&model), -EUCLEAN);
	KUNIT_EXPECT_EQ(test, xray_otp_model_revalidate(&model), -EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
}

static void xray_otp_complete_before_handoff_test(struct kunit *test)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command(&model), 0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_COMMAND_IDLE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_SOURCE_LOW),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(
				&policy, XRAY_OTP_EVENT_VERIFY_OPERATION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_PENDING_COLD),
			0);
	/* The policy layer does not own the PCI locks. If a caller declares
	 * COMPLETE before handoff, the owner must retain all locks. */
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_transition(&policy,
						   XRAY_OTP_EVENT_COMPLETE),
			0);
	KUNIT_ASSERT_EQ(
		test, xray_otp_model_device_event(&model, XRAY_OTP_DEVICE_AER),
		-EPERM);
	KUNIT_EXPECT_TRUE(test, model.observed.aer_recovery);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION),
			-EUCLEAN);
	KUNIT_EXPECT_EQ(test, model.lock_depth, XRAY_OTP_LOCK_SESSION);
	KUNIT_EXPECT_FALSE(test, model.handoff_completed);
}

static void xray_otp_policy_device_epoch_binding_test(struct kunit *test)
{
	struct xray_otp_device_model device = xray_otp_test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_init(&policy,
					     device.probe_generation + 1,
					     device.device_epoch),
			0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_init(&model, &policy, &device, 0x7, 0x2),
			-EINVAL);
	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_init(&policy, device.probe_generation,
					     device.device_epoch + 1),
			0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_init(&model, &policy, &device, 0x7, 0x2),
			-EINVAL);

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	policy.probe_generation++;
	KUNIT_EXPECT_EQ(test, xray_otp_model_fake_command_begin(&model),
			-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
	KUNIT_EXPECT_EQ(test, model.fake_command_count, 0U);

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command_begin(&model), 0);
	policy.device_epoch++;
	KUNIT_EXPECT_EQ(test, xray_otp_model_fake_command_end(&model),
			-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
	KUNIT_EXPECT_TRUE(test, model.command_window_open);
}

static void xray_otp_post_command_identity_change_test(struct kunit *test)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command_begin(&model), 0);
	model.observed.board_identity_sha256.bytes[0] ^= 1;
	KUNIT_EXPECT_EQ(test, xray_otp_model_fake_command_end(&model),
			-EUCLEAN);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
	KUNIT_EXPECT_TRUE(test, policy.attempt_consumed);
	KUNIT_EXPECT_TRUE(test, model.command_window_open);
	KUNIT_EXPECT_NE(test, xray_otp_model_fake_command_begin(&model), 0);
}

static void xray_otp_model_reinit_fail_stop_test(struct kunit *test)
{
	struct xray_otp_device_model device = xray_otp_test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 }, before;

	KUNIT_ASSERT_EQ(test, xray_otp_test_prepare_attempt(&policy, &model),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION), 0);
	KUNIT_ASSERT_EQ(test, xray_otp_model_fake_command_begin(&model), 0);
	before = model;
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_init(&model, &policy, &device, 0x7, 0x2),
			-EALREADY);
	KUNIT_EXPECT_EQ(test, memcmp(&model, &before, sizeof(model)), 0);
	KUNIT_EXPECT_TRUE(test, model.command_window_open);

	KUNIT_ASSERT_EQ(
		test, xray_otp_model_device_event(&model, XRAY_OTP_DEVICE_AER),
		-EUCLEAN);
	before = model;
	KUNIT_EXPECT_EQ(test,
			xray_otp_model_init(&model, &policy, &device, 0x7, 0x2),
			-EALREADY);
	KUNIT_EXPECT_EQ(test, memcmp(&model, &before, sizeof(model)), 0);
	KUNIT_EXPECT_TRUE(test, policy.poisoned);
}

static void xray_otp_device_lifecycle_test(struct kunit *test)
{
	struct xray_otp_device_model device = xray_otp_test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };
	unsigned int event;

	for (event = XRAY_OTP_DEVICE_REMOVE;
	     event <= XRAY_OTP_DEVICE_EPOCH_CHANGE; ++event) {
		/* Each iteration is a separate fixture, not a transaction reset. */
		memset(&model, 0, sizeof(model));
		KUNIT_ASSERT_EQ(test,
				xray_otp_policy_init(&policy,
						     device.probe_generation,
						     device.device_epoch),
				0);
		KUNIT_ASSERT_EQ(test,
				xray_otp_model_init(&model, &policy, &device,
						    0x7, 0x2),
				0);
		policy.state = XRAY_OTP_STATE_SETUP_DIRTY;
		policy.setup_started = true;
		KUNIT_EXPECT_EQ(test,
				xray_otp_model_device_event(&model, event),
				-EUCLEAN);
		KUNIT_EXPECT_TRUE(test, policy.poisoned);
		KUNIT_EXPECT_TRUE(test, policy.terminal);
	}
}

static void xray_otp_power_loss_boundaries_test(struct kunit *test)
{
	static const enum xray_otp_session_state dirty_states[] = {
		XRAY_OTP_STATE_SETUP_DIRTY,
		XRAY_OTP_STATE_GROUP_ACTIVE,
		XRAY_OTP_STATE_ATTEMPT_DURABLE,
		XRAY_OTP_STATE_COMMAND_UNCERTAIN,
		XRAY_OTP_STATE_COMMAND_IDLE,
		XRAY_OTP_STATE_SOURCE_LOW,
		XRAY_OTP_STATE_OP_VERIFIED,
		XRAY_OTP_STATE_PENDING_COLD,
	};
	struct xray_otp_device_model device = xray_otp_test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };
	unsigned int index;

	KUNIT_ASSERT_EQ(test,
			xray_otp_policy_init(&policy, device.probe_generation,
					     device.device_epoch),
			0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_model_init(&model, &policy, &device, 0x7, 0x2),
			0);
	KUNIT_EXPECT_EQ(test, xray_otp_model_power_loss(&model), -ECANCELED);
	KUNIT_EXPECT_EQ(test, policy.state, XRAY_OTP_STATE_REFUSED);
	KUNIT_EXPECT_FALSE(test, policy.poisoned);

	for (index = 0; index < ARRAY_SIZE(dirty_states); ++index) {
		memset(&model, 0, sizeof(model));
		KUNIT_ASSERT_EQ(test,
				xray_otp_policy_init(&policy,
						     device.probe_generation,
						     device.device_epoch),
				0);
		KUNIT_ASSERT_EQ(test,
				xray_otp_model_init(&model, &policy, &device,
						    0x7, 0x2),
				0);
		policy.state = dirty_states[index];
		policy.setup_started = true;
		if (dirty_states[index] >= XRAY_OTP_STATE_ATTEMPT_DURABLE) {
			policy.attempt_consumed = true;
			policy.attempts_consumed = 1;
		}
		KUNIT_EXPECT_EQ(test, xray_otp_model_power_loss(&model),
				-EUCLEAN);
		KUNIT_EXPECT_TRUE(test, policy.poisoned);
		KUNIT_EXPECT_TRUE(test, policy.terminal);
		if (dirty_states[index] >= XRAY_OTP_STATE_ATTEMPT_DURABLE)
			KUNIT_EXPECT_TRUE(test, policy.attempt_consumed);
	}
}

static void xray_otp_journal_replay_test(struct kunit *test)
{
	struct xray_otp_journal_ctx ctx = { 0 }, recovered = { 0 };
	__u8 capsule[32] = { 1 };
	__u8 nonce[16] = { 2 };
	__u8 records[4 * XRAY_OTP_JOURNAL_RECORD_BYTES];
	unsigned int event;
	int ret;

	KUNIT_ASSERT_EQ(test,
			xray_otp_journal_init(&ctx, capsule, nonce, 10, 20), 0);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&ctx),
			XRAY_OTP_J_RECOVERY_UNCHECKED);
	for (event = XRAY_OTP_J_SESSION_CREATED;
	     event <= XRAY_OTP_J_SETUP_INTENT; ++event) {
		__u8 *record =
			records + (event - 1) * XRAY_OTP_JOURNAL_RECORD_BYTES;

		KUNIT_ASSERT_EQ(
			test, xray_otp_journal_prepare(&ctx, event, record), 0);
		KUNIT_ASSERT_EQ(test, xray_otp_journal_accept(&ctx, record), 0);
	}
	KUNIT_ASSERT_EQ(
		test, xray_otp_journal_init(&recovered, capsule, nonce, 10, 20),
		0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_journal_replay(&recovered, records,
						sizeof(records), 4),
			0);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&recovered),
			XRAY_OTP_J_RECOVERY_POISON);
	KUNIT_EXPECT_EQ(test,
			xray_otp_journal_prepare(
				&recovered, XRAY_OTP_J_WATCHDOG_ARMED, records),
			-EPERM);
	KUNIT_EXPECT_EQ(
		test, xray_otp_journal_init(&recovered, capsule, nonce, 10, 20),
		-EALREADY);
	memset(&recovered, 0, sizeof(recovered));
	KUNIT_ASSERT_EQ(
		test, xray_otp_journal_init(&recovered, capsule, nonce, 10, 20),
		0);
	ret = xray_otp_journal_replay(&recovered, records, sizeof(records) - 1,
				      0);
	KUNIT_EXPECT_EQ(test, ret, -EBADMSG);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&recovered),
			XRAY_OTP_J_RECOVERY_POISON);
	memset(&recovered, 0, sizeof(recovered));
	KUNIT_ASSERT_EQ(
		test, xray_otp_journal_init(&recovered, capsule, nonce, 10, 20),
		0);
	KUNIT_EXPECT_EQ(test,
			xray_otp_journal_replay(&recovered, records,
						sizeof(records), 5),
			-ESTALE);
	memset(&recovered, 0, sizeof(recovered));
	KUNIT_ASSERT_EQ(
		test, xray_otp_journal_init(&recovered, capsule, nonce, 10, 20),
		0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_journal_prepare(&recovered,
						 XRAY_OTP_J_SESSION_CREATED,
						 records),
			0);
	KUNIT_ASSERT_EQ(test, xray_otp_journal_accept(&recovered, records), 0);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_replay(&recovered, NULL, 0, 0),
			-EPERM);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&recovered),
			XRAY_OTP_J_RECOVERY_POISON);
	/* Independent CRC-correct sequence-zero record, with all-zero identity.
	 * The pre-guard accept path admitted it on a zeroed context. */
	memset(&recovered, 0, sizeof(recovered));
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&recovered),
			XRAY_OTP_J_RECOVERY_POISON);
	memset(records, 0, XRAY_OTP_JOURNAL_RECORD_BYTES);
	memcpy(records, "XRAYJNL1", 8);
	records[8] = 1;
	records[12] = 1;
	records[92] = 0x6a;
	records[93] = 0x60;
	records[94] = 0xdd;
	records[95] = 0xab;
	KUNIT_EXPECT_EQ(test, xray_otp_journal_accept(&recovered, records),
			-EPERM);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&recovered),
			XRAY_OTP_J_RECOVERY_POISON);
	memset(&recovered, 0, sizeof(recovered));
	recovered.next_sequence = 1;
	KUNIT_EXPECT_EQ(test, xray_otp_journal_replay(&recovered, NULL, 0, 0),
			-EPERM);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&recovered),
			XRAY_OTP_J_RECOVERY_POISON);
}

struct xray_otp_kunit_pair_store {
	__u8 records[XRAY_OTP_DURABLE_MODEL_MAX_BYTES];
	size_t length;
	struct xray_otp_journal_anchor_model anchor;
	bool present;
	bool fail_append;
};

static int xray_otp_kunit_pair_load(
	void *opaque, xray_j_u8 *records, size_t capacity, size_t *length,
	struct xray_otp_journal_anchor_model *anchor, bool *present)
{
	struct xray_otp_kunit_pair_store *store = opaque;

	if (store->length > capacity)
		return -E2BIG;
	memcpy(records, store->records, store->length);
	*length = store->length;
	*anchor = store->anchor;
	*present = store->present;
	return 0;
}

static int xray_otp_kunit_pair_append(
	void *opaque, const xray_j_u8 record[XRAY_OTP_JOURNAL_RECORD_BYTES])
{
	struct xray_otp_kunit_pair_store *store = opaque;

	if (store->fail_append)
		return -EIO;
	if (store->length + XRAY_OTP_JOURNAL_RECORD_BYTES >
	    sizeof(store->records))
		return -E2BIG;
	memcpy(store->records + store->length, record,
	       XRAY_OTP_JOURNAL_RECORD_BYTES);
	store->length += XRAY_OTP_JOURNAL_RECORD_BYTES;
	return 0;
}

static int
xray_otp_kunit_pair_anchor(void *opaque,
			   const struct xray_otp_journal_anchor_model *anchor)
{
	struct xray_otp_kunit_pair_store *store = opaque;

	store->anchor = *anchor;
	store->present = true;
	return 0;
}

static void xray_otp_journal_pair_commit_test(struct kunit *test)
{
	static const struct xray_otp_durable_sink_model sink = {
		.load_pair = xray_otp_kunit_pair_load,
		.append_record_flush = xray_otp_kunit_pair_append,
		.write_anchor_flush = xray_otp_kunit_pair_anchor,
	};
	struct xray_otp_kunit_pair_store store = { 0 };
	struct xray_otp_journal_ctx writer = { 0 }, recovered = { 0 };
	__u8 capsule[32] = { 1 }, nonce[16] = { 2 };
	unsigned int event;

	KUNIT_ASSERT_EQ(test,
			xray_otp_journal_init(&writer, capsule, nonce, 10, 20),
			0);
	for (event = XRAY_OTP_J_SESSION_CREATED;
	     event <= XRAY_OTP_J_SOURCE_ASSERTED; ++event)
		KUNIT_ASSERT_EQ(test,
				xray_otp_journal_commit_pair_model(
					&writer, event, &sink, &store,
					event - 1U),
				0);
	store.fail_append = true;
	KUNIT_EXPECT_EQ(test,
			xray_otp_journal_commit_pair_model(
				&writer, XRAY_OTP_J_ATTEMPT_CONSUMED, &sink,
				&store, XRAY_OTP_J_SOURCE_ASSERTED),
			-EIO);
	KUNIT_EXPECT_TRUE(test, writer.invalid);
	KUNIT_EXPECT_EQ(test,
			xray_otp_journal_commit_pair_model(
				&writer, XRAY_OTP_J_ATTEMPT_CONSUMED, &sink,
				&store, XRAY_OTP_J_SOURCE_ASSERTED),
			-EPERM);
	KUNIT_ASSERT_EQ(
		test, xray_otp_journal_init(&recovered, capsule, nonce, 10, 20),
		0);
	KUNIT_ASSERT_EQ(test,
			xray_otp_journal_replay_anchor_model(
				&recovered, store.records, store.length,
				&store.anchor, XRAY_OTP_J_SOURCE_ASSERTED),
			0);
	KUNIT_EXPECT_EQ(test, xray_otp_journal_recovery_state(&recovered),
			XRAY_OTP_J_RECOVERY_POISON);
}

static struct kunit_case xray_otp_policy_cases[] = {
	KUNIT_CASE(xray_otp_capsule_header_test),
	KUNIT_CASE(xray_otp_capsule_hash_test),
	KUNIT_CASE(xray_otp_loaded_bytes_test),
	KUNIT_CASE(xray_otp_capsule_binding_test),
	KUNIT_CASE(xray_otp_plane_policy_test),
	KUNIT_CASE(xray_otp_state_success_test),
	KUNIT_CASE(xray_otp_poison_test),
	KUNIT_CASE(xray_otp_monotonic_test),
	KUNIT_CASE(xray_otp_uapi_shape_test),
	KUNIT_CASE(xray_otp_lock_order_test),
	KUNIT_CASE(xray_otp_fake_command_test),
	KUNIT_CASE(xray_otp_ownership_handoff_test),
	KUNIT_CASE(xray_otp_handoff_revalidation_test),
	KUNIT_CASE(xray_otp_complete_before_handoff_test),
	KUNIT_CASE(xray_otp_policy_device_epoch_binding_test),
	KUNIT_CASE(xray_otp_post_command_identity_change_test),
	KUNIT_CASE(xray_otp_model_reinit_fail_stop_test),
	KUNIT_CASE(xray_otp_device_lifecycle_test),
	KUNIT_CASE(xray_otp_power_loss_boundaries_test),
	KUNIT_CASE(xray_otp_journal_replay_test),
	KUNIT_CASE(xray_otp_journal_pair_commit_test),
	{}
};

static struct kunit_suite xray_otp_policy_suite = {
	.name = "170hx-xray-otp-policy",
	.test_cases = xray_otp_policy_cases,
};

kunit_test_suite(xray_otp_policy_suite);

MODULE_LICENSE("GPL v2");
