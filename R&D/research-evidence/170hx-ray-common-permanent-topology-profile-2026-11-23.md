# 170HX-RAY combined permanent-topology profile

Date: 2026-11-23  
Scope: offline planner/compiler/runtime-policy validation; no device or OTP access.

## Result

The candidate planner, v2 manifest compiler and independently implemented runtime
policy now agree on one combined profile,
`ray-common-permanent-topology`. It expresses the common irreversible foundation
for both the eventual A100-identity route and the retain-CMP route without mixing
PCIe, NVLink, device-ID or VBIOS changes into the topology transaction.

The exact stage order is:

1. `memory-and-shared-prerequisites`: `OPT_FBIO_DISABLE`,
   `OPT_FBPA_DISABLE`, `OPT_ROP_L2_DISABLE`;
2. `compute-prerequisites`: `OPT_TPC_GPC0_DISABLE` through
   `OPT_TPC_GPC7_DISABLE`, then `OPT_PES_DISABLE`;
3. `memory-activation`: `OPT_FBP_DISABLE`; and
4. `compute-activation`: `OPT_GPC_DISABLE`.

That ordering keeps the shared ROP/L2 dependency ahead of both activation
boundaries, the FBIO/FBPA companions ahead of FBP, and every TPC/PES prerequisite
ahead of GPC. The compiler's canonical stage ranks and the runtime's independent
exact tuple both reject a reordered stage list.

For exact-current specimen `0000:01:00.0`, a freshly generated candidate compiled
to ten append-only physical operations. Compiler verification, independent runtime
validation, and deterministic transaction-trace generation passed for both
`public-direct-compat` and `evidence-led-guarded`; no execution path was entered.

## Dual-path correction

The A100 branch previously described an A100 80-GiB ROM unconditionally. That was
wrong for a generic planner whose defect-preserving HBM target can be 64, 80 or
96 GiB. The step now requires an authentic signed `20b5` PCIe ROM whose HBM
density, topology and exact capacity match the calculated specimen target. If no
such ROM is independently proven, the branch stops. It must never silently install
an 80-GiB ROM for a 64- or 96-GiB topology.

## Validation

Focused compiler, runtime-backend and topology suites passed 89/89 tests, including:

- compiler/runtime field-set and stage-order equality;
- fail-closed stage reorder;
- one-way/append-only reconstruction;
- explicit transaction-strategy authorization binding; and
- capacity-matched ROM gating in the dual-path model.

Python bytecode compilation also passed. Source hashes at this implementation
freeze were:

```text
tools/170hx_vfi_append_manifest.py  a9ab98e7a72ba47948e661e8e4eb8eeb24d846ad1f2cd621c88520bb68557220
tools/170hx_candidate_plan.py        3bc055611e6c406e9265147973f6555f9e077b58d8427f4cf4ba9e1ccc651746
170HX-RAY/otp_vfi_append.py          37e3755a88d85a715265cd9dae0fff9256fb3527d6d7eaa214627319a179c1bd
```

The previously checked-in multi-megabyte candidate was intentionally not treated
as current after this source change. Its embedded planner hash and profile set are
stale; final release generation must recreate the candidate, manifestations and
hash inventory from the frozen post-rename source.

## Evidence boundary

The profile proves exact policy agreement and deterministic offline construction.
It does not prove an official GA100 physical descriptor, electrical programming
conditions, bootability, health of clear-defect units, cold persistence, or feature
sufficiency. Every compiled manifest remains unauthorized until the separately
specified held-state, review, ownership, electrical and cold-evidence gates are met.

