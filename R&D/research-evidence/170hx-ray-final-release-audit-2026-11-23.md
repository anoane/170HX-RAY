# 170HX-RAY final consistency and release audit

> **Frozen historical 3.4.x audit.** This document preserves the evidence and
> decisions at that release boundary; it is not the current release matrix.
> RAY 3.6.1 subsequently completed an exact-current four-card Level-3/full-dump
> campaign and added a host-tested sealed-v2 experimental append backend.  Use
> [`170hx-ray-3.6.1-validation-2026-11-23.md`](./170hx-ray-3.6.1-validation-2026-11-23.md)
> and the controlling section of the runbook for current claims.  There is still
> no live `20b5`/held-`2080` specimen, electrical OTP pulse, or cold-persistence
> result.

Date: 2026-11-23 (Europe/Rome)  
Scope: current normal/shareable sources, exact-current `20c2` evidence,
full-dump bundles, candidate planner 0.2.0, public-plan reproduction and the
hardware-inert OTP transaction specification.

## Release decision

| Area | Decision | Exact boundary |
|---|---|---|
| Normal/shareable offline code and tests | **GO** | Python 3.14 and 3.15; Python 3.9 syntax only, because no 3.9 runtime was available |
| Exact-current `20c2` Level 1/2 | **GO** | Four installed cards and the recorded host/kernel/helper configuration |
| Exact-current `20c2` Level 3 | **GO** | Exclusive, unbound, `core` profile; two complete MAIN/RIR transactions per card, checked restoration, zero OTP commands |
| Final full-dump packaging and verification | **GO** | The two sealed bundles and hashes below; SHA-256 establishes self-consistency, not signed acquisition authenticity |
| Candidate planner 0.2.0 | **GO for offline research** | Same-capture and historical/cross-date artifacts remain `executable=false` and are not burn authority |
| Live `20b5` and live glitch-state `2080` | **NO-GO / unavailable specimen** | Static identity gates are tested; no real specimen was captured |
| Helper 3.4.1 Level-2 hardening/stress | **GO within tested surface** | GCC/sparse/Clang/analyzer checks, 330,000 live allowlisted reads, refusal/lifecycle gates and bounded KFENCE exercise passed |
| KASAN/KCSAN/lockdep and Level-3 controller fault/race stress | **NO-GO / unavailable** | The booted kernel disables those facilities; userspace sanitizers, KFENCE and bound-controller refusal do not substitute for them |
| Electrical programming, volatile execution and OTP execution | **NO-GO** | No qualified program source/timing, production write ABI, cold recovery or post-unlock stability proof exists |

Exact-current Level 3 being GO does not promote physical coordinates, feature
semantics, `S=222`, `E=511`, a proposed target image or an electrical procedure
to authoritative status.

## Frozen source identities

| Item | SHA-256 |
|---|---|
| normal `170HX-RAY.py` | `8c9c40f4766ea0d82093f8b51312952272a0fd8c6878aa4b0f5a90acce6d35ac` |
| shareable `170HX-RAY.py` | `4b9326e50d47ff47c594ab3189c0d5b653d48a677d19b03b4d2f8404480153d0` |
| common kernel helper 3.4.1 | `6a501eef2537b4f07fa87322e45547d80f27a726e8b5f7d1446f99a32ad5c3d2` |
| exact Linux helper module | `ce787f50fb347ff4971172e6b69e0d37f0173e90d7cecf62a65163df98ae8c2e` |
| common UAPI | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| full-dump regression test, both editions | `89390f41032c7491f5dfd6ca8f57c5b3cd2563597d553f99fe9ca6c19a1e2573` |
| identity-attestation test, both editions | `2b5601b24ab37b27ddec605cf7230475af58e0c47ca966330519bdb7e1c30202` |
| candidate planner 0.2.0 | `2aaabe61e5cda08eefea08d8500e78efdfcad955c40e7407c92a4fdd37049682` |
| OTP specification compiler/simulator | `a6b2c9f8d7bf915c124e2e31e6ce33e04e7f2f072bb2860d094e40d8b936d039` |
| common OTP C state-machine specification | `b77ade9530a8f84c80a182bbb4f74adcf8b61abbd2171c106d27aeff57531d97` |
| common OTP C host test | `724068075dd6d1e4ead26514dacad696612064b68c86f073e0d47a8a6c458e7c` |
| common OTP safety document | `b2f71a41fbca965de919c36cf41ad7c499e8f69f1700a66d1cde53e2f492e171` |
| OTP specification test | `d5d9f2673d910df3222902ede0b1f930765ceb9e494fbb023f12987cc2a2bea1` |

## Test matrix

All commands used `PYTHONDONTWRITEBYTECODE=1` for the release rerun.

| Suite | Python 3.14 | Python 3.15 |
|---|---:|---:|
| normal package | 52/52 PASS | 52/52 PASS |
| shareable package | 50/50 PASS | 50/50 PASS |
| all `tools/tests` | 63/63 PASS | 63/63 PASS |
| built-in self-test, normal/shareable | PASS, 27 checks each | PASS, 27 checks each |
| registry audit, normal/shareable | PASS | PASS |

The 63 tool tests include 11 historical/cross-date candidate-plan oracles, nine
same-capture candidate-plan oracles, 12 public-plan reproduction tests, 15 OTP
specification tests, eight public-source-audit tests and three early-DSOV
candidate-scan tests, plus five canonical layout-v2 bundle oracles. Both core
files also parse with Python's 3.9 grammar.

Byte/hash parity passed for the normal/shareable kernel helper, UAPI, OTP C
specification/test, OTP documentation, format tests, full-dump tests,
identity-attestation tests and registry tests. A runtime semantic comparison
also matched version, ABI, schema,
all 1,066 safe offsets, the provenance-normalized 1,091-entry registry, logical
field catalog, risk levels, dump formats and planning models. The complete
shareable tree passed a case-insensitive binary-inclusive prohibited-provenance
scan and contains no generated bytecode or compiled module.

## Full-dump evidence

Both editions independently verified both local bundles with no digest, file
set, symlink or mode error. Direct `shasum -a 256 -c SHA256SUMS` verification
also passed every entry.

| Bundle | Index SHA-256 | `SHA256SUMS` SHA-256 | Manifest entries | Result |
|---|---|---|---:|---|
| `release-final-v2-bound-all-safe` | `dbd65c89f3e1fcb9441ea204caa79985a865e8afe86b11a8b6e3bad6fa464b55` | `4558ab71982431bb313e1be3f4d7f9572e0c9619d341fcbc354c4131539a0c06` | 100 | `COMPLETE`; 8 specimens, 99 artifacts, zero fabricated rows, operational writes or programming commands |
| `release-final-v2-unbound-core` | `1f30cfb0b7d81935c61d9621116bfa09c675a46ee9cc63d5e5604f0565996643` | `5f1fdfd57598a047b22602b84bbef904aa0db4a22ea36bfd02e6c1979b6634f2` | 249 | `COMPLETE`; 12 specimens, 248 artifacts, 8,336 operational MMIO writes, zero programming/OTP commands |

The bound bundle contains passive and Level-2 products. The unbound bundle
contains passive, Level-2 and successful Level-3 products for all four cards.
Its semantic capture reports 4,160 controller READ commands and 8,336 helper
operational MMIO writes. These are the address/command/RWL state changes required
to read MAIN/RIR; they are not programming writes and are no longer mislabeled as
zero at bundle level.
Its optional `unavailable` records correctly describe MAIN/RIR products that
cannot exist for passive/Level-2 specimens; they are not fabricated as zero and
are not required failures. Bundle directories are mode `0700` and files `0600`.

The retained external verification reports are:

- bound: `84543743aa6f917f6f9687149b81f0bd7bc09df003c885ce31664ffd71d96ccc`;
- unbound: `e67af2f21d0272ab7f09a354ae660c94fc985c933133734fc457515b04ea9110`.

The earlier `release-final-*`, `final-*`, `exact-final-*` and unqualified bundle
directories are retained as superseded acquisition iterations. Only
`release-final-v2-*` layout version 2 is the canonical release binding.

The independent release-bundle oracle
([report](./170hx-ray-full-dump-layout-v2-validation-2026-11-23.md), test
SHA-256 `ac808577cfd3f5eeca1d2b5487c6dba15f93ce488051611c232dfa60bc00455b`)
re-imports all 64 MAIN exports and 32 RIR exports, validates all 48 plan-model
instances, runs both normal/shareable verifiers and checks the operational
counters. `ffcalc` and `xpatrik` are intentional FF/IFF projections of rows
222..511; all other MAIN formats retain all 512 rows.

## Planner and reproduction artifacts

| Artifact | SHA-256 | Boundary |
|---|---|---|
| historical/cross-date four-card candidates | `4fc7f9766a66049e0d8c82bf637de1dd8f4a3bc81d75826598b867c728934985` | explicit cross-date/same-die limitation |
| exact-current same-capture Level-3 candidates | `d2a163eed2f9f341ba97d19ba329ebe95850afc8b6b4d0c244169273b39f5f1f` | canonical layout-v2 Level-3 capture `81cb860a...`; still non-executable |
| public-plan reproduction | `2952c09ce2853cae72cc75131cd8421d9faf2b4a87127a728a2675c78c9d895b` | offline comparison only |

The public-plan artifact and its committed test had drifted after the historical
candidate artifact was regenerated. The audit regenerated the reproduction from
the pinned inputs and changed the oracle through obsolete `ea4d1126...` and
`a38441ce...` bindings to final `4fc7f976...`. Fresh and retained documents now
match after removing only `generated_utc`, and all 12 reproduction tests pass
on both interpreters.

## OTP specification boundary

The Python and C components model sealed manifests, review receipts, monotonic
transitions, nonblank-target refusal, one-attempt tokens, timeout quarantine,
journal recovery and negative compile gates. They deliberately expose no device
writer. Their passing tests establish state-machine behavior only. They do not
establish a CMP 170HX electrical source, qualified timing, privilege lowering,
reset/resense lifecycle, interruption recovery on silicon or an executable OTP
payload.

The exact-current staging set contains 40 fresh-byte-attested, non-executable
manifests (ten profiles per card). All hardware-inert simulations and journal
verifications completed: 328 modeled commands are paired exactly with 328
durable one-attempt tokens. The set's `SHA256SUMS` is
`b7bf60eeb2778fa6a442b10999a81c70e1c47e59f158b77f90ef7976ccc4af83`
and its README is
`76b40f0b360074c4bf8fb9e4ac17e087501486e8faef3a5277ded7b63cb160c0`.
This closes retained-input staging and simulation only: all 40 manifests remain
`executable=false`, the backend is absent and 24 distinct hard blocker strings
remain.

## Kernel-helper hardening boundary

The final helper passed GCC, sparse, Clang, clang-analyzer and exhaustive
cppcheck checks. A bounded live campaign completed 330,000 successful Level-2
reads across release, userspace ASan/UBSan and userspace TSan harnesses, plus 25
load/read/refuse/unload cycles. Bound-controller refusal, capability, identity,
malformed-request and exclusive-open gates passed; KFENCE reported no bug or
zombie and the kernel-log delta was clean. The controlling report is
[`170hx-ray-kernel-hardening-2026-11-23.md`](./170hx-ray-kernel-hardening-2026-11-23.md),
SHA-256 `f5eebc0b48c92281c6a39dde3e425fce44c784c3feddd8113f6cd71f3cf1dfa9`.
The booted kernel had KASAN, KCSAN and lockdep disabled, so those checks remain
not run; no successful controller transaction occurred in this stress campaign.

## Remaining uncertainties

- The official GA100 physical fuse descriptor and authoritative numeric `S/E`
  remain unavailable. `S=222` and `E=511` are empirical/model bounds.
- Exact-current `20c2` controller reads do not validate controller writes.
- `20b5`, `2080`, voltage-glitch, VBIOS migration, cold boot and post-unlock
  functional specimens were not available to this audit.
- KASAN/KCSAN/lockdep and Level-3 controller hot-remove, signal, timeout and
  driver-race campaigns were not run. Level-2 runtime/lifecycle stress and
  bound-controller refusal were run as described above.
- A candidate plan matching all offline oracles remains research evidence, not
  an authoritative fuse-burn plan.

