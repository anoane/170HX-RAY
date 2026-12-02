// SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
// SPDX-License-Identifier: AGPL-3.0-or-later
/* Userspace ABI probe for the hardware-inert capsule structs. */
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

#include "170hx_xray_otp_policy.h"

_Static_assert(sizeof(struct xray_otp_capsule_header_v1) == 144,
	       "capsule header ABI drift");
_Static_assert(sizeof(struct xray_otp_capsule_section_v1) == 56,
	       "capsule section ABI drift");
_Static_assert(offsetof(struct xray_otp_capsule_header_v1, capsule_sha256) ==
		       80,
	       "capsule digest offset drift");
_Static_assert(offsetof(struct xray_otp_capsule_header_v1, policy_sha256) ==
		       112,
	       "policy digest offset drift");
_Static_assert(offsetof(struct xray_otp_capsule_section_v1, offset) == 8,
	       "section offset field drift");
_Static_assert(offsetof(struct xray_otp_capsule_section_v1, length) == 16,
	       "section length field drift");
_Static_assert(offsetof(struct xray_otp_capsule_section_v1, sha256) == 24,
	       "section digest field drift");

int main(void)
{
	printf("{\"header_size\":%zu,\"section_size\":%zu,"
	       "\"capsule_sha256_offset\":%zu,\"policy_sha256_offset\":%zu,"
	       "\"section_offset_offset\":%zu,\"section_length_offset\":%zu,"
	       "\"section_sha256_offset\":%zu}\n",
	       sizeof(struct xray_otp_capsule_header_v1),
	       sizeof(struct xray_otp_capsule_section_v1),
	       offsetof(struct xray_otp_capsule_header_v1, capsule_sha256),
	       offsetof(struct xray_otp_capsule_header_v1, policy_sha256),
	       offsetof(struct xray_otp_capsule_section_v1, offset),
	       offsetof(struct xray_otp_capsule_section_v1, length),
	       offsetof(struct xray_otp_capsule_section_v1, sha256));
	return 0;
}
