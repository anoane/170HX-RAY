<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 5 IFF SET_FIELD suffix admission, 12 December 2026

## Reproduced gap

The hardware-inert IFF decoder accepted a physical suffix containing the
one-word command `0x0000003e`, an active `SET_FIELD` with an invalid zero-width
field specification. It set `structurally_valid=false` on the decoded record
but still returned `representable=true`. The preserving prefix planner then
returned `plannable=true` for a synthetic SS0 `WRITE_DW` prefix placed before
that malformed command. This is a false offline planning result, not a
physical device observation.

A second synthetic suffix used `0x000000be`, a structurally valid one-bit
`SET_FIELD` whose space/offset had no named target policy. The prefix planner
also returned `plannable=true`, because its final-target-state replay modeled
`WRITE_DW` and `MODIFY_DW` but silently skipped the later `SET_FIELD` effect.
It could not prove that the suffix leaves the requested SS0 register alone.

## Corrected boundary

[`xray_storage_planes.py`](../../xray_storage_planes.py) now marks
`SET_FIELD` structurally valid only when width is 1–6 bits and the selected
field fits inside one dword. A malformed record remains visible in the
read-only decoded details, while `decode_iff_suffix()` returns
`representable=false`; typed planners consequently refuse it. A structurally
valid active `SET_FIELD` with unresolved target mapping remains decodable but
blocks preserving prefix and exact retarget planning until the target effect
is mapped. No IFF command, address, raw-row writer, allocator or hardware
executor was added.

The [regression](../../tests/test_storage_planes.py) covers zero width,
cross-dword width and valid-but-unmapped suffix cases. Before the fix, the
zero-width case produced a false plannable prefix. After the fix, the 22
storage-plane tests pass; the 148-test focused set covering storage planes,
native v2 plans, volatile A/B semantics and the experimental VFI manifest
also passes. Ruff `E4/E7/E9/F` passes on the touched source and
`E7/E9/F` on the test file; the latter's existing conditional-import E402
is outside this change. `git diff --check` passes.

## Remaining limit

This conservative refusal may reject a real suffix whose `SET_FIELD` affects
an unrelated target; a physical descriptor and named space/offset semantics
are needed to prove noninterference. A valid decode, a complete-image digest
and a passing synthetic replay still cannot qualify an irreversible IFF
operation. The live OTP path remains disabled with `EOPNOTSUPP`.
