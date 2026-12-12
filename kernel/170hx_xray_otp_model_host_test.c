// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: AGPL-3.0-or-later
/* Executable userspace fault test for the hardware-inert kernel model. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define XRAY_OTP_HOST_TEST 1
#include "170hx_xray_otp_model.h"

int xray_otp_policy_transition(struct xray_otp_policy_ctx *ctx,
			       enum xray_otp_policy_event event)
{
	if (!ctx || ctx->terminal || ctx->poisoned)
		return -EPERM;
	if (event == XRAY_OTP_EVENT_FAULT || event == XRAY_OTP_EVENT_REMOVE) {
		if (ctx->setup_started || ctx->attempt_consumed) {
			ctx->poisoned = true;
			ctx->terminal = true;
			ctx->state = XRAY_OTP_STATE_POISONED;
			return -EUCLEAN;
		}
		ctx->terminal = true;
		ctx->state = event == XRAY_OTP_EVENT_REMOVE ?
				     XRAY_OTP_STATE_REMOVED :
				     XRAY_OTP_STATE_REFUSED;
		return event == XRAY_OTP_EVENT_REMOVE ? -ENODEV : -ECANCELED;
	}
	if (event == XRAY_OTP_EVENT_COMMAND_IDLE &&
	    ctx->state == XRAY_OTP_STATE_COMMAND_UNCERTAIN) {
		ctx->state = XRAY_OTP_STATE_COMMAND_IDLE;
		return 0;
	}
	if (event == XRAY_OTP_EVENT_SOURCE_LOW &&
	    ctx->state == XRAY_OTP_STATE_COMMAND_IDLE) {
		ctx->source_proven_low = true;
		ctx->state = XRAY_OTP_STATE_SOURCE_LOW;
		return 0;
	}
	if (event == XRAY_OTP_EVENT_VERIFY_OPERATION &&
	    ctx->state == XRAY_OTP_STATE_SOURCE_LOW && ctx->source_proven_low) {
		ctx->state = XRAY_OTP_STATE_OP_VERIFIED;
		return 0;
	}
	if (event == XRAY_OTP_EVENT_PENDING_COLD &&
	    ctx->state == XRAY_OTP_STATE_OP_VERIFIED) {
		ctx->state = XRAY_OTP_STATE_PENDING_COLD;
		return 0;
	}
	if (event != XRAY_OTP_EVENT_COMMAND_BOUNDARY ||
	    ctx->state != XRAY_OTP_STATE_ATTEMPT_DURABLE ||
	    !ctx->journal_durable || !ctx->attempt_consumed)
		return -EPROTO;
	ctx->source_proven_low = false;
	ctx->state = XRAY_OTP_STATE_COMMAND_UNCERTAIN;
	return 0;
}

static struct xray_otp_device_model test_device(void)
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

static void prepare_attempt(struct xray_otp_policy_ctx *policy,
			    struct xray_otp_model_ctx *model)
{
	struct xray_otp_device_model device = test_device();

	/* Each call starts an independent fixture, not a second initialization
	 * of the same transaction. */
	memset(model, 0, sizeof(*model));
	memset(policy, 0, sizeof(*policy));
	policy->state = XRAY_OTP_STATE_ATTEMPT_DURABLE;
	policy->setup_started = true;
	policy->attempt_consumed = true;
	policy->attempts_consumed = 1;
	policy->journal_durable = true;
	policy->source_proven_low = true;
	policy->probe_generation = device.probe_generation;
	policy->device_epoch = device.device_epoch;
	assert(xray_otp_model_init(model, policy, &device, 0x7, 0x2) == 0);
	assert(xray_otp_model_lock(model, XRAY_OTP_LOCK_DEVICE) == 0);
	assert(xray_otp_model_lock(model, XRAY_OTP_LOCK_TRANSACTION) == 0);
	assert(xray_otp_model_lock(model, XRAY_OTP_LOCK_SESSION) == 0);
}

static void prepare_pre_command(struct xray_otp_policy_ctx *policy,
				struct xray_otp_model_ctx *model)
{
	struct xray_otp_device_model device = test_device();

	memset(model, 0, sizeof(*model));
	memset(policy, 0, sizeof(*policy));
	policy->state = XRAY_OTP_STATE_PREFLIGHT_OK;
	policy->source_proven_low = true;
	policy->probe_generation = device.probe_generation;
	policy->device_epoch = device.device_epoch;
	assert(xray_otp_model_init(model, policy, &device, 0x7, 0x2) == 0);
	assert(xray_otp_model_lock(model, XRAY_OTP_LOCK_DEVICE) == 0);
	assert(xray_otp_model_lock(model, XRAY_OTP_LOCK_TRANSACTION) == 0);
	assert(xray_otp_model_lock(model, XRAY_OTP_LOCK_SESSION) == 0);
}

static void test_lock_order(void)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };
	struct xray_otp_device_model device = test_device();

	memset(&policy, 0, sizeof(policy));
	policy.probe_generation = device.probe_generation;
	policy.device_epoch = device.device_epoch;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) == 0);
	assert(xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION) ==
	       -EDEADLK);
	assert(xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE) == 0);
	assert(xray_otp_model_lock(&model, XRAY_OTP_LOCK_TRANSACTION) == 0);
	assert(xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_DEVICE) == -EDEADLK);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_TRANSACTION) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_DEVICE) == 0);
}

static void test_policy_device_epoch_binding(void)
{
	struct xray_otp_device_model device = test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	prepare_attempt(&policy, &model);
	policy.probe_generation++;
	assert(xray_otp_model_fake_command_begin(&model) == -EUCLEAN);
	assert(policy.poisoned && policy.terminal);
	assert(model.fake_command_count == 0);

	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command_begin(&model) == 0);
	policy.device_epoch++;
	assert(xray_otp_model_fake_command_end(&model) == -EUCLEAN);
	assert(policy.poisoned && policy.terminal);
	assert(model.fake_command_count == 1 && model.command_window_open);

	memset(&policy, 0, sizeof(policy));
	memset(&model, 0, sizeof(model));
	policy.probe_generation = device.probe_generation + 1;
	policy.device_epoch = device.device_epoch;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) ==
	       -EINVAL);
	policy.probe_generation = device.probe_generation;
	policy.device_epoch++;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) ==
	       -EINVAL);
}

static void test_command_and_post_boundary_change(void)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command(&model) == 0);
	assert(model.revalidation_count == 2);
	assert(model.fake_command_count == 1);
	assert(policy.state == XRAY_OTP_STATE_COMMAND_UNCERTAIN);

	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command_begin(&model) == 0);
	model.observed.probe_generation++;
	assert(xray_otp_model_fake_command_end(&model) == -EUCLEAN);
	assert(policy.poisoned && policy.terminal && policy.attempt_consumed);
	assert(model.command_window_open);
	assert(xray_otp_model_fake_command_begin(&model) != 0);
}

static void test_ownership_handoff_boundaries(void)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	/* A failed attempt to release the owner during an uncertain command
	 * must poison the session without dropping any modeled lock. */
	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command_begin(&model) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(policy.poisoned && policy.terminal);
	assert(model.lock_depth == XRAY_OTP_LOCK_SESSION);
	assert(model.command_window_open);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(model.lock_depth == XRAY_OTP_LOCK_SESSION);
	assert(xray_otp_model_fake_command_begin(&model) != 0);
	assert(model.fake_command_count == 1);

	/* The window can close before idle/source-low/post verification. */
	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command(&model) == 0);
	assert(!model.command_window_open);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(policy.poisoned && model.lock_depth == XRAY_OTP_LOCK_SESSION);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);

	/* A forged pending-cold state without a source-low observation cannot
	 * release ownership, even if the command window was already closed. */
	prepare_attempt(&policy, &model);
	policy.state = XRAY_OTP_STATE_PENDING_COLD;
	policy.source_proven_low = false;
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(policy.poisoned && model.lock_depth == XRAY_OTP_LOCK_SESSION);
	prepare_attempt(&policy, &model);
	policy.state = XRAY_OTP_STATE_PENDING_COLD;
	policy.journal_durable = false;
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(policy.poisoned && model.lock_depth == XRAY_OTP_LOCK_SESSION);
	prepare_attempt(&policy, &model);
	policy.state = XRAY_OTP_STATE_PENDING_COLD;
	policy.attempt_consumed = false;
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(policy.poisoned && model.lock_depth == XRAY_OTP_LOCK_SESSION);

	/* Setup already dirtied the controller even without a command pulse. */
	prepare_pre_command(&policy, &model);
	policy.state = XRAY_OTP_STATE_SETUP_DIRTY;
	policy.setup_started = true;
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(policy.poisoned && model.lock_depth == XRAY_OTP_LOCK_SESSION);

	/* A normal handoff is possible only at the pending-cold boundary. */
	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command(&model) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_COMMAND_IDLE) == 0);
	assert(xray_otp_policy_transition(&policy, XRAY_OTP_EVENT_SOURCE_LOW) ==
	       0);
	assert(xray_otp_policy_transition(
		       &policy, XRAY_OTP_EVENT_VERIFY_OPERATION) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_PENDING_COLD) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_TRANSACTION) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_DEVICE) == 0);
	assert(model.handoff_completed && !model.handoff_started);
	assert(xray_otp_model_lock(&model, XRAY_OTP_LOCK_DEVICE) == -EPERM);
}

static void test_pending_cold_handoff_revalidation(void)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command(&model) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_COMMAND_IDLE) == 0);
	assert(xray_otp_policy_transition(&policy, XRAY_OTP_EVENT_SOURCE_LOW) ==
	       0);
	assert(xray_otp_policy_transition(
		       &policy, XRAY_OTP_EVENT_VERIFY_OPERATION) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_PENDING_COLD) == 0);
	/* A device/epoch change after post-command revalidation but before
	 * owner handoff must not silently release the clean-looking session. */
	model.observed.probe_generation++;
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(policy.poisoned && policy.terminal);
	assert(model.lock_depth == XRAY_OTP_LOCK_SESSION);
	assert(model.poisoned_by_device_change);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);

	/* Each step of a multi-lock handoff must reject a newly stale device. */
	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command(&model) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_COMMAND_IDLE) == 0);
	assert(xray_otp_policy_transition(&policy, XRAY_OTP_EVENT_SOURCE_LOW) ==
	       0);
	assert(xray_otp_policy_transition(
		       &policy, XRAY_OTP_EVENT_VERIFY_OPERATION) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_PENDING_COLD) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) == 0);
	assert(model.handoff_started);
	assert(xray_otp_model_lock(&model, XRAY_OTP_LOCK_SESSION) == -EPERM);
	model.observed.board_identity_sha256.bytes[0] ^= 1U;
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_TRANSACTION) ==
	       -EUCLEAN);
	assert(policy.poisoned && policy.terminal);
	assert(model.lock_depth == XRAY_OTP_LOCK_TRANSACTION);

	/* A stable device snapshot cannot rehabilitate a poisoned session. */
	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command_begin(&model) == 0);
	assert(xray_otp_model_power_loss(&model) == -EUCLEAN);
	assert(xray_otp_model_revalidate(&model) == -EUCLEAN);
	assert(policy.poisoned && model.command_window_open);
}

static void test_complete_before_handoff_cannot_release_owner(void)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command(&model) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_COMMAND_IDLE) == 0);
	assert(xray_otp_policy_transition(&policy, XRAY_OTP_EVENT_SOURCE_LOW) ==
	       0);
	assert(xray_otp_policy_transition(
		       &policy, XRAY_OTP_EVENT_VERIFY_OPERATION) == 0);
	assert(xray_otp_policy_transition(&policy,
					  XRAY_OTP_EVENT_PENDING_COLD) == 0);
	/* The production policy can mark COMPLETE from PENDING_COLD without
	 * consulting this ownership model. Simulate that premature call while
	 * the original transaction still owns all three locks. */
	policy.state = XRAY_OTP_STATE_COMPLETE;
	policy.terminal = true;
	assert(!policy.poisoned && policy.setup_started);
	assert(xray_otp_model_device_event(&model, XRAY_OTP_DEVICE_AER) ==
	       -EPERM);
	assert(model.observed.aer_recovery);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) ==
	       -EUCLEAN);
	assert(model.lock_depth == XRAY_OTP_LOCK_SESSION);
	assert(!model.handoff_completed);

	/* A refusal before setup dirtied the device is still releasable. */
	prepare_pre_command(&policy, &model);
	policy.state = XRAY_OTP_STATE_REFUSED;
	policy.terminal = true;
	assert(!policy.setup_started);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_SESSION) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_TRANSACTION) == 0);
	assert(xray_otp_model_unlock(&model, XRAY_OTP_LOCK_DEVICE) == 0);
}

static void test_failed_journal_flush_and_ambiguous_command(void)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	/* A failed attempt-record flush must never be treated as ATTEMPT_FLUSHED. */
	prepare_pre_command(&policy, &model);
	policy.state = XRAY_OTP_STATE_GROUP_ACTIVE;
	policy.setup_started = true;
	assert(!policy.journal_durable && !policy.attempt_consumed);
	assert(xray_otp_model_fake_command_begin(&model) == -EPROTO);
	assert(model.fake_command_count == 0);
	assert(xray_otp_policy_transition(&policy, XRAY_OTP_EVENT_FAULT) ==
	       -EUCLEAN);
	assert(policy.poisoned && policy.terminal);
	assert(xray_otp_model_fake_command_begin(&model) != 0);
	assert(model.fake_command_count == 0);

	/* Once a command is ambiguous, neither another token nor a retry is legal. */
	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command_begin(&model) == 0);
	assert(policy.state == XRAY_OTP_STATE_COMMAND_UNCERTAIN);
	assert(xray_otp_policy_transition(
		       &policy, XRAY_OTP_EVENT_ATTEMPT_FLUSHED) == -EPROTO);
	assert(model.fake_command_count == 1);
	assert(policy.attempts_consumed == 1);
	assert(xray_otp_model_power_loss(&model) == -EUCLEAN);
	assert(policy.poisoned && policy.terminal);
	assert(xray_otp_model_fake_command_begin(&model) != 0);
	assert(model.fake_command_count == 1);
}

struct invariant_mutator {
	const char *name;
	void (*mutate)(struct xray_otp_device_model *device);
};

#define DEFINE_MUTATOR(name, statement)                                 \
	static void mutate_##name(struct xray_otp_device_model *device) \
	{                                                               \
		statement;                                              \
	}

DEFINE_MUTATOR(domain, device->domain++)
DEFINE_MUTATOR(bus, device->bus++)
DEFINE_MUTATOR(devfn, device->devfn++)
DEFINE_MUTATOR(vendor, device->vendor++)
DEFINE_MUTATOR(device, device->device++)
DEFINE_MUTATOR(subvendor, device->subvendor++)
DEFINE_MUTATOR(subdevice, device->subdevice++)
DEFINE_MUTATOR(revision, device->revision++)
DEFINE_MUTATOR(class_code, device->class_code[0]++)
DEFINE_MUTATOR(physical_path, device->physical_path_sha256.bytes[0] ^= 1)
DEFINE_MUTATOR(board_identity, device->board_identity_sha256.bytes[0] ^= 1)
DEFINE_MUTATOR(generation, device->probe_generation++)
DEFINE_MUTATOR(epoch, device->device_epoch++)
DEFINE_MUTATOR(bar_start, device->bar0_start++)
DEFINE_MUTATOR(bar_length, device->bar0_length++)
DEFINE_MUTATOR(decoded_bar_start, device->decoded_bar0_start++)
DEFINE_MUTATOR(mapping_generation, device->mapping_generation++)
DEFINE_MUTATOR(bar_flags, device->bar0_flags ^= 1)
DEFINE_MUTATOR(pci_command, device->pci_command = 0)
DEFINE_MUTATOR(pci_command_upper, device->pci_command |= 0x10000U)
DEFINE_MUTATOR(bound, device->driver_bound = false)
DEFINE_MUTATOR(exclusive, device->exclusive_owner = false)
DEFINE_MUTATOR(present, device->present = false)
DEFINE_MUTATOR(removing, device->removing = true)
DEFINE_MUTATOR(resetting, device->resetting = true)
DEFINE_MUTATOR(suspended, device->suspended = true)
DEFINE_MUTATOR(aer, device->aer_recovery = true)
DEFINE_MUTATOR(runtime_pm, device->runtime_pm_held = false)
DEFINE_MUTATOR(power_d0, device->power_d0 = false)
DEFINE_MUTATOR(memory_decode, device->memory_decode = false)
DEFINE_MUTATOR(bar_claimed, device->bar_resource_claimed = false)
DEFINE_MUTATOR(bar_mapping, device->bar_mapping_valid = false)

static const struct invariant_mutator invariant_mutators[] = {
	{ "domain", mutate_domain },
	{ "bus", mutate_bus },
	{ "devfn", mutate_devfn },
	{ "vendor", mutate_vendor },
	{ "device", mutate_device },
	{ "subvendor", mutate_subvendor },
	{ "subdevice", mutate_subdevice },
	{ "revision", mutate_revision },
	{ "class", mutate_class_code },
	{ "physical-path", mutate_physical_path },
	{ "board", mutate_board_identity },
	{ "generation", mutate_generation },
	{ "epoch", mutate_epoch },
	{ "bar-start", mutate_bar_start },
	{ "bar-length", mutate_bar_length },
	{ "decoded-bar-start", mutate_decoded_bar_start },
	{ "mapping-generation", mutate_mapping_generation },
	{ "bar-flags", mutate_bar_flags },
	{ "pci-command", mutate_pci_command },
	{ "pci-command-upper", mutate_pci_command_upper },
	{ "bound", mutate_bound },
	{ "exclusive", mutate_exclusive },
	{ "present", mutate_present },
	{ "removing", mutate_removing },
	{ "resetting", mutate_resetting },
	{ "suspended", mutate_suspended },
	{ "aer", mutate_aer },
	{ "runtime-pm", mutate_runtime_pm },
	{ "d0", mutate_power_d0 },
	{ "memory-decode", mutate_memory_decode },
	{ "bar-claimed", mutate_bar_claimed },
	{ "bar-mapping", mutate_bar_mapping },
};

static void require_result(const char *name, const char *phase, int actual,
			   int expected)
{
	if (actual == expected)
		return;
	fprintf(stderr, "%s invariant %s: got %d expected %d\n", phase, name,
		actual, expected);
	abort();
}

static void test_exact_revalidation(void)
{
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };
	size_t index;

	for (index = 0;
	     index < sizeof(invariant_mutators) / sizeof(invariant_mutators[0]);
	     ++index) {
		const struct invariant_mutator *invariant =
			&invariant_mutators[index];

		prepare_pre_command(&policy, &model);
		invariant->mutate(&model.observed);
		require_result(invariant->name, "pre-command",
			       xray_otp_model_revalidate(&model), -ECANCELED);
		assert(policy.state == XRAY_OTP_STATE_REFUSED);
		assert(policy.terminal && !policy.poisoned);

		prepare_attempt(&policy, &model);
		assert(xray_otp_model_fake_command_begin(&model) == 0);
		invariant->mutate(&model.observed);
		require_result(invariant->name, "post-boundary",
			       xray_otp_model_fake_command_end(&model),
			       -EUCLEAN);
		assert(policy.state == XRAY_OTP_STATE_POISONED);
		assert(policy.terminal && policy.poisoned);
		assert(policy.attempt_consumed && model.command_window_open);
	}
}

static void test_lifecycle_and_power_loss(void)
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
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };
	size_t index;
	unsigned int event;

	for (event = XRAY_OTP_DEVICE_REMOVE;
	     event <= XRAY_OTP_DEVICE_EPOCH_CHANGE; ++event) {
		prepare_attempt(&policy, &model);
		assert(xray_otp_model_device_event(&model, event) == -EUCLEAN);
		assert(policy.poisoned && policy.terminal);
	}

	for (index = 0; index < sizeof(dirty_states) / sizeof(dirty_states[0]);
	     ++index) {
		prepare_attempt(&policy, &model);
		policy.state = dirty_states[index];
		policy.setup_started = true;
		policy.attempt_consumed = dirty_states[index] >=
					  XRAY_OTP_STATE_ATTEMPT_DURABLE;
		assert(xray_otp_model_power_loss(&model) == -EUCLEAN);
		assert(policy.poisoned && policy.terminal);
		if (dirty_states[index] >= XRAY_OTP_STATE_ATTEMPT_DURABLE)
			assert(policy.attempt_consumed);
	}

	prepare_attempt(&policy, &model);
	policy.state = XRAY_OTP_STATE_PREFLIGHT_OK;
	policy.setup_started = false;
	policy.attempt_consumed = false;
	assert(xray_otp_model_power_loss(&model) == -ECANCELED);
	assert(policy.state == XRAY_OTP_STATE_REFUSED && !policy.poisoned);
}

static void test_initialization_refusals(void)
{
	struct xray_otp_device_model device = test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 };

	memset(&policy, 0, sizeof(policy));
	policy.probe_generation = device.probe_generation;
	policy.device_epoch = device.device_epoch;
	device.physical_path_sha256.bytes[0] = 0;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) ==
	       -EINVAL);
	device = test_device();
	assert(xray_otp_model_init(&model, &policy, &device, 0x1, 0x2) ==
	       -EINVAL);
	/* A mask that omits PCI COMMAND.MSE would let a stale derived
	 * memory_decode=true hide a raw MSE transition from revalidation. */
	assert(xray_otp_model_init(&model, &policy, &device, 0x0, 0x0) ==
	       -EINVAL);
	assert(xray_otp_model_init(&model, &policy, &device, 0x5, 0x0) ==
	       -EINVAL);
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x0) ==
	       -EINVAL);
	/* PCI COMMAND is a 16-bit register; high bits in a mask, expected
	 * value, or captured word are malformed input. */
	assert(xray_otp_model_init(&model, &policy, &device, 0x10007, 0x2) ==
	       -EINVAL);
	assert(xray_otp_model_init(&model, &policy, &device, 0x10007,
				   0x10002) == -EINVAL);
	device.pci_command |= 0x10000U;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) ==
	       -EINVAL);
	device = test_device();
	device.pci_command = 0;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) ==
	       -EINVAL);
}

static void test_same_object_reinitialization_is_fail_stop(void)
{
	struct xray_otp_device_model device = test_device();
	struct xray_otp_policy_ctx policy;
	struct xray_otp_model_ctx model = { 0 }, before;

	prepare_attempt(&policy, &model);
	assert(xray_otp_model_fake_command_begin(&model) == 0);
	before = model;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) ==
	       -EALREADY);
	assert(memcmp(&model, &before, sizeof(model)) == 0);
	assert(model.command_window_open && model.fake_command_count == 1);

	prepare_attempt(&policy, &model);
	assert(xray_otp_model_device_event(&model, XRAY_OTP_DEVICE_AER) ==
	       -EUCLEAN);
	before = model;
	assert(xray_otp_model_init(&model, &policy, &device, 0x7, 0x2) ==
	       -EALREADY);
	assert(memcmp(&model, &before, sizeof(model)) == 0);
	assert(policy.poisoned && policy.terminal);
}

static void test_capsule_binding_is_immutable(void)
{
	struct xray_otp_capsule_binding binding = { 0 };
	struct xray_otp_capsule_binding snapshot;
	struct xray_otp_sha256 capsule_sha256 = { .bytes = { 1 } };
	struct xray_otp_sha256 signatures_sha256 = { .bytes = { 2 } };
	struct xray_otp_sha256 policy_sha256 = { .bytes = { 3 } };
	__u8 session_nonce[16] = { 4 };

	assert(xray_otp_model_bind_validated_capsule(
		       &binding, &capsule_sha256, &signatures_sha256,
		       &policy_sha256, 4096, 128, 150, session_nonce) == 0);
	assert(binding.bound && binding.capsule_size == 4096);
	assert(binding.signatures_size == 128);
	assert(memcmp(binding.session_nonce, session_nonce,
		      sizeof(session_nonce)) == 0);
	snapshot = binding;
	assert(xray_otp_model_bind_validated_capsule(
		       &binding, &capsule_sha256, &signatures_sha256,
		       &policy_sha256, 4096, 128, 150,
		       session_nonce) == -EALREADY);
	assert(memcmp(&binding, &snapshot, sizeof(binding)) == 0);

	memset(&binding, 0, sizeof(binding));
	memset(session_nonce, 0, sizeof(session_nonce));
	assert(xray_otp_model_bind_validated_capsule(
		       &binding, &capsule_sha256, &signatures_sha256,
		       &policy_sha256, 4096, 128, 150,
		       session_nonce) == -EINVAL);
	assert(!binding.bound);
}

int main(void)
{
	test_lock_order();
	test_command_and_post_boundary_change();
	test_ownership_handoff_boundaries();
	test_pending_cold_handoff_revalidation();
	test_complete_before_handoff_cannot_release_owner();
	test_failed_journal_flush_and_ambiguous_command();
	test_exact_revalidation();
	test_policy_device_epoch_binding();
	test_lifecycle_and_power_loss();
	test_initialization_refusals();
	test_same_object_reinitialization_is_fail_stop();
	test_capsule_binding_is_immutable();
	puts("170hx_xray_otp_model_host_test: PASS (hardware-inert)");
	return 0;
}
