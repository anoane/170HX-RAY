/* SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> */
/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <assert.h>
#include <stddef.h>
#include <stdio.h>

#include "170hx_xray_otp_uapi.h"

_Static_assert(XRAY_OTP_REAL_HW_SUPPORTED == 0U,
	       "contract must not advertise real hardware");
_Static_assert(sizeof(struct xray_otp_sha256) == 32,
	       "SHA-256 ABI size changed");
_Static_assert(sizeof(struct xray_otp_target_identity) == 120,
	       "target identity ABI size changed");
_Static_assert(sizeof(struct xray_otp_caps) == 64,
	       "capability ABI size changed");
_Static_assert(offsetof(struct xray_otp_caps, plane_maximum_supported_stage) ==
		       16,
	       "plane-stage ceiling offset changed");
_Static_assert(
	sizeof(((struct xray_otp_caps *)0)->plane_maximum_supported_stage) ==
		7 * sizeof(__u32),
	"plane-stage ceiling width changed");
_Static_assert(XRAY_OTP_PLANE_VBIOS == 6,
	       "plane enum no longer matches the capability array");
_Static_assert(sizeof(struct xray_otp_load_capsule) == 128,
	       "load-capsule ABI size changed");
_Static_assert(sizeof(struct xray_otp_preflight) == 248,
	       "preflight ABI size changed");
_Static_assert(sizeof(struct xray_otp_exec_group) == 40,
	       "execute-group ABI size changed");
_Static_assert(sizeof(struct xray_otp_query) == 112, "query ABI size changed");
_Static_assert(sizeof(struct xray_otp_attestation) == 72,
	       "attestation ABI size changed");

_Static_assert(offsetof(struct xray_otp_exec_group, group_id) == 8,
	       "group selector offset changed");
_Static_assert(offsetof(struct xray_otp_exec_group, session_nonce) == 16,
	       "session nonce offset changed");
_Static_assert(offsetof(struct xray_otp_exec_group, status) == 32,
	       "execute status offset changed");
_Static_assert(offsetof(struct xray_otp_load_capsule, capsule_fd) == 8,
	       "capsule fd offset changed");
_Static_assert(offsetof(struct xray_otp_load_capsule, capsule_sha256) == 40,
	       "capsule digest offset changed");

int main(void)
{
	struct xray_otp_caps caps = { 0 };

	assert((caps.capabilities & XRAY_OTP_CAP_EXECUTION) == 0);
	assert(XRAY_OTP_LOAD_F_REQUIRED_SEALS == 0x0fU);
	assert(XRAY_OTP_PLANE_RIR != XRAY_OTP_PLANE_FF_APPEND);
	puts("170hx_xray_otp_uapi_abi_test: PASS (execution absent)");
	return 0;
}
