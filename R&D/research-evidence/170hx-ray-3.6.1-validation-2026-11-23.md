# 170HX-RAY 3.6.1 controlling validation

Date: 2026-11-23 (Europe/Rome)  
Target: four installed CMP 170HX devices on `ai-ws`  
Target kernel: Linux `6.12.116+deb13-amd64`  
Boot ID: `7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`

## Decision

RAY 3.6.1 is **GO for the exact-current four-card `10de:20c2`
observation surface**: passive inventory, allowlisted BAR reads, real MAIN/RIR
controller transactions, all declared export/import formats, full-dump sealing,
offline plan-model generation, and exact bundle verification.

The sealed v2 blank-FF append implementation is **GO at host-test and manifest
validation level only**. It has a real userspace transaction state machine, so
the old release-wide statement “the backend is absent” is false. No retained
run invoked that hardware backend, authorized a pulse, or produced a receipt.

Live converted `20b5`, held-glitch `2080`, electrical OTP qualification, cold
persistence, VBIOS migration, and post-unlock feature stability are **not
demonstrated**. Operator authorization cannot create an absent hardware state,
an instrumented kernel, a Pico-held glitch, or an electrical qualification.

## Frozen implementation identities

| Component | Version / ABI | SHA-256 |
|---|---|---|
| research `170HX-RAY.py` | 3.6.1 | `25c88f47f3793cd95e959c67871d603e6de887dd80df0167032ba4a27ab97dca` |
| shareable `170HX-RAY.py` | 3.6.1 | `2a0423dbc0f44333f4386610977690bd01fbb6da107660c800a81f9cbc3e0b87` |
| observation helper | 3.6.1 | `c7e43f4f5ee445089ee405eeea7dff40c700a28fecea44c35bc29554997a4690` |
| observation UAPI | ABI 5 | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| target-built helper | exact target kernel | `6246744f971defdcbd498d3db13b229298003823d29f5b95d6290b00e1cefb9e` |
| experimental append backend | sealed v2 | `dc146ed3373ff2ede1cfdc464e2f3ec4f53d1fb165409a9b4af073d4d9e0fe81` |
| candidate planner | 0.3.0 | `1c8f2fbf66bb057cbc07cb8808b539ff7f35ea8aaa684f24f8a2dfae8ccf1ce5` |
| v2 manifest compiler | 0.3.1 | `1a6741f5035752e2df0aecd63d4c1a773bb559da13f2bbdfc62c79fd9125159e` |
| legacy inert state-machine oracle | 0.1.0 | `a6b2c9f8d7bf915c124e2e31e6ce33e04e7f2f072bb2860d094e40d8b936d039` |
| public-plan reproduction harness | 0.1.1 | `569c6883cba790574c4df889f88aa1a880052417251b5ad466670421958fe05d` |

The candidate-planner hash in the table above is intentionally checked again in
the release manifests. Normal and shareable helper, UAPI, append backend, and
common tests are byte-identical. Their main Python files differ only where the
shareable edition generalizes provenance labels and disables workspace-specific
implicit source discovery.

## Runtime test matrix

| Suite | CPython 3.9 | CPython 3.14 | CPython 3.15 |
|---|---:|---:|---:|
| research package | 130/130 | 130/130 | 130/130 |
| shareable package | 128/128 | 128/128 | 128/128 |
| workspace companion tools | 72/72 | 72/72 | 72/72 |

Python 3.9 ran in the official `python:3.9` container rather than being inferred
from grammar parsing. It exposed one real incompatibility in the offline public
planner reproduction: a retained third-party source calls `int.bit_count()`.
Harness 0.1.1 now performs a Python-3.9-only, in-memory AST substitution to an
equivalent helper after authenticating the unchanged source bytes. The source
snapshot was not modified. The regenerated reproduction artifact is SHA-256
`b2f7d2b6f0a54a3e47340414eaafd87d161c924d11212073f2c2babd59b9bc42`.

Additional final gates:

- both built-in self-tests: `PASS`, 27/27 checks;
- both registry audits: `PASS`, exact Python/kernel safe-address equality;
- both full-dump verifiers: `valid=true`, zero errors, identical output;
- full-dump `SHA256SUMS`: all 249 entries pass;
- every one of 24 v2 manifests passes compiler/runtime-policy verification;
- v2 manifest-set `SHA256SUMS`: pass;
- shareable-tree binary-safe prohibited-provenance scan: zero matches;
- normal/shareable helper, UAPI, backend, planner, compiler and inert-oracle
  parity: byte-identical where parity is required.

## Exact-current live observation

The controlling acquisition is
[`170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/`](170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/README.md).
It contains three observation levels, twelve specimens, 248 indexed artifacts
and 249 manifest entries.

| Observation | Cards | Direct reads | Controller reads | Operational helper writes | OTP/program commands |
|---|---:|---:|---:|---:|---:|
| passive | 4 | 0 | 0 | 0 | 0 |
| BAR `all-safe`, three passes | 4 | 13,080 | 0 | 0 | 0 |
| semantic MAIN/RIR | 4 | 13,080 | 4,160 | 8,336 | 0 |

`completion.status` is `COMPLETE`; requested failures and fabricated rows are
zero. The sixteen unavailable records are exactly the MAIN/RIR projections for
passive and BAR specimens, which have no controller-row evidence. The semantic
specimens contain two agreeing complete MAIN passes and two agreeing complete
RIR passes per card, exact idle `FUSECTRL=0xe0040000`, checked restoration and
zero OTP commands.

The bundle exports:

- 201 JSON files, including native RAY, ffcalc, xPatrik, GA100-fuse-re and
  Danylo projections plus captures, bindings and every plan/apply/readiness
  result;
- 16 JSONL files;
- 16 indexed text files;
- 16 raw little-endian u32 binaries; and
- all four built-in planning levels (`compare`, `evidence-only`,
  `cross-checked-theory`, `public-model`) for all twelve specimens.

The controlling index is
`4078f8fa0e08944289dd7073e5b55b334f5dd968b04296f50164313e40491b46`;
the manifest is
`7399c5ddc24fcaa6fa3b4265282e633f1fb2612fa825fb33917e3bf6af355f92`.
The preceding v3.6.0 attempt is retained because it failed closed before any
controller transaction when six stable optional graphics-runtime `BADF`
availability values were too broadly classified as read errors. Version 3.6.1
narrows the exception to those six catalogued optional registers; required,
controller, sentinel and unexpected `BADF` values still fail.

After the successful capture the helper was unloaded. All four cards remained
`20c2`, unbound, runtime-active and protected by
`driver_override=170hx-ray-observe-lock`; the boot did not change. A later
static-build rerun confirmed the module remained absent and the four identities
and overrides were unchanged.

## Exact-current helper hardening

The exact 3.6.1 source—not only the earlier version-string predecessor—passed
on `ai-ws`:

- GCC 14 Kbuild, `W=1 KCFLAGS=-Werror`;
- sparse `C=2`, endian checks, `W=1`, warnings fatal;
- Clang/LLVM 19 Kbuild, `W=1 KCFLAGS=-Werror`;
- GCC Kbuild with `KCFLAGS='-Werror -fanalyzer'`; and
- the native LP64 ABI/ioctl layout oracle.

The logs are under the live evidence directory's `static-analysis/` subfolder.
GCC and sparse reproduce target module SHA-256
`6246744f971defdcbd498d3db13b229298003823d29f5b95d6290b00e1cefb9e`.
Clang and analyzer builds have expected toolchain/flag-dependent module hashes.

KASAN, KCSAN, lockdep/prove-locking, fault injection and KUnit are absent from
the running kernel configuration. A module flag cannot add those runtimes to an
already booted kernel. No reboot was performed. Therefore this validation does
not call those dynamic-instrumentation surfaces passed. The prior bounded
330,000-read/refusal/lifecycle/KFENCE campaign remains useful historical
evidence, but is not relabelled as KASAN/KCSAN/lockdep.

## Planning and experimental execution boundary

The controlling candidate is
[`170hx-ray-specimen-plans-exact-current-level3-native-v3.6.1-r2-2026-11-23.json`](170hx-ray-specimen-plans-exact-current-level3-native-v3.6.1-r2-2026-11-23.json),
SHA-256
`95552f739b016f17cc65146462bd6ceee9b10d01032dd42777afb68d5452e4a6`.
It contains four cards times ten research profiles. It is non-executable
research evidence.

The v2 compiler admits only six profiles and produced four cards times six = 24
sealed manifests. Each says `execution_eligible=true`,
`execution_authorized=false`, and `hardware_backend_invoked=false`. The
userspace backend independently reconstructs target changes; binds exact BDF,
identity, source, candidate, profile, MAIN/RIR and implementation hashes;
requires a fresh two-pass held-DSOV0 capture; rejects non-monotonic or occupied
rows; requires exact gate/controller state; journals every attempt; never
retries a pulse; reattests ownership immediately before each row; verifies two
complete images after each row; and requires native post-cold and physical-power
attestation before closure.

Those gates are implemented and adversarially host-tested. They are not an
electrical pulse/timing qualification, a live held-state test, or permission to
execute a manifest. No receipt exists and no backend run was attempted.

The current public-plan reproduction proves a material contradiction: retained
public planners produce chain 2/block 39 `0x0580`, while the isolated/current
model produces `0x0582`. The former clears both bits 9 and 1; the latter clears
bit 9 while preserving bit 1. Public output is preserved as a reproduced model,
not promoted to the controlling plan.

## Earliest persistent DSOV bypass

The completed firmware/ROM/source scan found no earlier fuse or policy predicate
that skips DSOV population. This result is **GO as a bounded negative audit**,
not proof that undocumented reset RTL or immutable ROM cannot contain one.

- confidence that the retained corpus contains no established earlier skip:
  **92%**;
- confidence that no undocumented GA100 mechanism exists globally: **45%**;
- confidence that these four stock images can cold-persist `DSOV=0` without a
  new glitch or valid OTP repair: **0–5%**.

The only directly supported persistent route remains changing what the
conventional fuse plane senses, not bypassing DSOV population. The current
cards' occupied RIR state does not provide the two independently usable repairs
needed to force both DSOV aliases to zero. `RESENSE_DISABLE` remains a low-priority
targeted hypothesis after the negative source/capture evidence; it is not an
identified skip.

## Evidence status by requested promotion

| Surface | Final status | What is established / missing |
|---|---|---|
| exact-current Level 1/2/3 on four stock `20c2` cards | **GO** | Real 3.6.1 capture, restoration, repetition and post-state |
| full dump and every declared format/planning level | **GO** | Sealed 249-entry bundle; cross-import tests and both verifiers pass |
| offline decoders and covered conversions | **GO for declared formats** | Strict parsing and real-fixture round trips; does not prove every field meaning |
| every register/field semantic | **bounded/conditional** | Registry provenance is complete for the declared catalog; hundreds of meanings remain uncertain |
| empirical `S=222,E=511` | **GO only as explicit empirical binding** | Reproduces the four captures; no official universal GA100 descriptor was found |
| public and new fuse plans | **GO as non-authoritative research models** | Ten-profile candidate and faithful/corrected comparisons; not burn authority |
| v2 executor implementation | **GO at host-test level** | 130/128 package suites plus 24 verified manifests; no live backend invocation |
| live converted `20b5` read/capture | **external specimen prerequisite unmet** | Static support exists; no converted card was present |
| live held-glitch `2080` read/capture | **external specimen prerequisite unmet** | Held-DSOV0 contract exists; no Pico-held specimen was present |
| KASAN/KCSAN/lockdep Level-3 stress | **instrumented-boot prerequisite unmet** | Exact static matrix and ordinary live campaign pass; current kernel lacks runtimes |
| electrical OTP pulse and cold recovery | **electrical/held-state prerequisites unmet** | Narrow backend exists but was not invoked; no timing/source qualification or receipt |
| A100 VBIOS migration and unlocked feature stability | **post-conversion prerequisite unmet** | No converted/cold-persistent specimen exists to test |

The distinction above is deliberate. “GO” is attached to an observed or tested
surface, not granted globally by authorization or by the existence of code.
