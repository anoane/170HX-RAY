# 170HX-RAY stale-artifact and claim-boundary adversarial audit

Date: 2026-11-23 (Europe/Rome)  
Scope: active RAY code and documentation, committed candidate and staged-manifest
artifacts, release indexes, the research runbook, and the current evidence boundary
for `20c2`, `20b5`, `2080`, numeric FF/IFF bounds, and OTP execution.

This was a read-only audit of the implementation and retained artifacts. The only
repository mutation made by the audit is this report. The main agent was updating
the release concurrently, so source hashes can change after the observations below;
the file names, semantic defects, commands, and required release checks remain the
controlling findings.

## Executive decision

The current source contains a substantially safer experimental v2 blank-FF append
backend and correctly rejects the obsolete PCIe record. The release set is not yet
coherent enough to call final:

1. the two committed candidate JSON files and the 40-file staged v1 manifest set
   predate the corrected Gen3 coordinate;
2. the committed-artifact adversarial regression fails against the current planner;
3. normal v2 result documents inherit false global safety metadata unless the v2
   dispatcher overrides it;
4. the sanitized executable, READMEs, release manifests, evidence index, and latest
   runbook status must be frozen together after synchronization; and
5. absent hardware states and absent official descriptor data cannot truthfully be
   promoted to GO by operator authorization.

Accordingly:

| Surface | Audit status |
|---|---|
| current PCIe bit-9 code and v2 rejection gates | **GO for offline logic** |
| old candidate/staged-manifest artifacts as historical evidence | **GO only after explicit supersession/quarantine labeling** |
| old candidate/staged-manifest artifacts as current execution input | **NO-GO** |
| current release as one internally coherent 3.5.0 normal/sanitized set | **BLOCKED pending the fixes and reruns below** |
| live `20b5`, live `2080`, official numeric `S/E`, or local electrical OTP proof | **not established** |

## 1. Superseded PCIe operation remains in committed artifacts

### Correct calculation

The GA100 FF record encoding used by the project is:

```text
record = (data16 << 16) | (block10 << 6) | chain5
```

For chain 2, block 39, starting logical data `0x0782`, the evidenced Gen3 change
clears bit 9 and preserves bit 1:

```text
0x0782 & ~(1 << 9) = 0x0582
(0x0582 << 16) | (39 << 6) | 2 = 0x058209c2
```

The obsolete operation used `0x0580`, which clears both bit 9 and bit 1, and
therefore encoded `0x058009c2`.

Current code is internally consistent on this point:

- `tools/170hx_candidate_plan.py:172-181` maps
  `OPT_DISABLE_GEN3_SPEED` to chain 2/block 39/bit 9 and records the dated
  isolated experiment;
- `tools/170hx_candidate_plan.py:540-546` requires the RAY catalog to agree;
- `tools/170hx_vfi_append_manifest.py:142-157` rejects `0x058009c2`, requires an
  exact bit-9-only transition, and preserves bit 1;
- `170HX-RAY/otp_vfi_append.py:418-466` independently repeats those checks; and
- `170HX-RAY/README.md:840-843` documents the corrected record.

### Retained stale files

Both committed candidate artifacts still contain the obsolete value:

| Artifact | Obsolete token occurrences | Bound planner SHA-256 |
|---|---:|---|
| `research-evidence/170hx-ray-specimen-plans-2026-11-23.json` | 40 | `2aaabe61e5cda08eefea08d8500e78efdfcad955c40e7407c92a4fdd37049682` |
| `research-evidence/170hx-ray-specimen-plans-exact-current-level3-2026-11-23.json` | 40 | `2aaabe61e5cda08eefea08d8500e78efdfcad955c40e7407c92a4fdd37049682` |

An exact-current example proposes row 296 as:

```text
logical_block_old       0x0782
logical_block_new       0x0580
proposed_physical_word  0x058009c2
changed fields          candidate bit 1 + candidate bit 9
```

The staged directory
`research-evidence/170hx-ray-otp-manifests-exact-current-2026-11-23/manifests/`
contains 40 schema-v1 manifests. Twenty files contain one obsolete program
operation apiece. The affected profile classes are the four per-card instances
of each of:

- `specimen-pcie-gen4-isolated`;
- `specimen-pcie-gen4-a100-exact`;
- `public-corrected-cmpglitch-intent`;
- `public-corrected-dstoro-intent`; and
- `ray-best-evidence-a100-conversion`.

The v1 set is non-executable and the current v2 verifier refuses its schema, so it
is not an immediate live-write path. It is nevertheless unsafe to present it as
the current semantic planning set.

### Reproduced regression failure

The following command was run during this audit:

```sh
python3 -m unittest -v tools.tests.test_candidate_planner_adversarial
```

Result: 10 tests passed and
`test_committed_artifact_is_current_and_passes_independent_oracle` failed with
94 errors. The first error was `planner source binding`; the remaining errors
include the corrected PCIe model and derived prefix/image differences. The test
explicitly loads the historical/cross-date committed artifact at
`tools/tests/test_candidate_planner_adversarial.py:32-34,1645-1648`.

A newly generated temporary candidate was checked separately and contained zero
`0x058009c2` tokens, 40 `0x058209c2` tokens, and exactly one changed field
(`OPT_DISABLE_GEN3_SPEED`) for each isolated per-card operation. That proves the
current generator logic is corrected; it does not repair the committed files or
their stale implementation bindings.

### Required disposition

Do all of the following, in order:

1. preserve the old files byte-for-byte under an explicitly historical or
   superseded label;
2. add a prominent supersession document beside the old directory and remove it
   from every controlling/current index row;
3. regenerate the candidate after the final normal/sanitized source freeze;
4. compile only the v2 profiles that the independent compiler accepts;
5. never convert the 40 old v1 files in place or merely replace their hashes; and
6. rerun both candidate suites and require the committed-artifact test to pass.

## 2. v2 outputs inherit contradictory safety metadata

At the audit snapshot, `170HX-RAY/170HX-RAY.py:3012-3043` constructed every
output with this global safety statement:

```text
has_live_write_primitive = false
otp_execution_supported = false
forbidden_programming_actions includes FUSEWDATA write and FUSECTRL.CMD_WRITE
```

The v2 dispatcher at `170HX-RAY/170HX-RAY.py:9763-9867` starts with
`base_document("full-write")` and did not override those fields, even though the
selected backend deliberately writes `FUSEWDATA` and issues `CMD_PROGRAM=2` after
all gates. This creates an internally false result for offline validation,
preflight, refusal, and—most importantly—an actual v2 attempt.

The schema command separately reports the narrower truth at
`170HX-RAY/170HX-RAY.py:4154-4169,4222-4230`: legacy v1 is refusal-only while
sealed v2 blank-FF append is implemented. The two output surfaces must agree.

Recommended correction:

- keep `base_document` conservative for observation, plan, apply, and legacy-v1;
- in `_command_vfi_append_full_write`, replace the inherited safety object with a
  v2-specific declaration before any output is emitted;
- state that a manifest-only narrow OTP primitive exists, generic MMIO/FPF/IFF/
  RIR/GPIO/timing/retry primitives do not, and distinguish requested, invoked,
  issued-command, and persistence-verified states; and
- add assertions for these fields to offline-v2, preflight-refusal, fake-success,
  poison, and quarantine tests.

The built-in goal planner had a related stale blocker saying the OTP executor was
unsupported for the whole release. The correct replacement is narrower: built-in
plan-v1 output is non-executable and is not a separately compiled, reviewed v2
manifest. This wording was already being corrected during the audit.

## 3. Normal and sanitized release drift

At the initial audit snapshot:

- normal Python reported 3.5.0 and contained the v2 dispatcher;
- sanitized Python reported 3.4.0 and exposed only unconditional legacy
  `EOPNOTSUPP` behavior;
- normal README had the v2 lifecycle while sanitized README did not; and
- both `RELEASE_HASHES.md` files still identified a 3.4.0 release.

The primary agent synchronized some of these files while this audit was running.
The release must therefore be validated from the final bytes, not from any hash
listed in this report or in the old manifests.

Required final parity checks:

```sh
cmp 170HX-RAY/otp_vfi_append.py 170HX-RAY-SANITIZED/otp_vfi_append.py
python3 -m unittest discover -s 170HX-RAY/tests -p 'test_*.py' -v
python3 -m unittest discover -s 170HX-RAY-SANITIZED/tests -p 'test_*.py' -v
python3 -m unittest discover -s tools/tests -p 'test_*.py' -v
```

Then compare normal/sanitized semantics after removing only intentional source
attribution differences. A case-insensitive, binary-inclusive prohibited-source
scan of the complete sanitized tree must return zero. Only after those checks
should both release hash manifests be regenerated.

## 4. `EOPNOTSUPP` and “backend absent” classification

Not every old `EOPNOTSUPP` statement is wrong. The correct classification is:

### Valid historical or legacy-v1 statements

- dated 3.3.0/3.4.0 readiness artifacts;
- `170hx-ray-otp-sealed-manifest-v1` dispatch;
- the old inert transaction-specification compiler/simulator; and
- `20b5` MAIN/RIR default refusal unless the helper is deliberately loaded with
  `allow_a100_controller=1`.

These should remain immutable evidence with clear dates and supersession labels.

### Stale if presented as current 3.5.0-wide behavior

- `research-evidence/README.md:66-68,99,116,152` identifies RAY 3.4.0 as current,
  says the backend is absent, and says permanent execution is unavailable without
  distinguishing the new experimental v2 path;
- `170HX-RAY/RELEASE_HASHES.md:1-32` and the sanitized counterpart identify 3.4.0
  and pin obsolete source hashes;
- `CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md:2950,3112-3114,3289,3538,3727,
  3768,4016` contains several once-correct release-wide “no backend” conclusions;
  and
- the old final release audit at
  `research-evidence/170hx-ray-final-release-audit-2026-11-23.md:20,124-143`
  correctly describes its freeze but is no longer the controlling 3.5.0 release
  decision.

Do not rewrite dated raw evidence. Add one new controlling 3.5.0 addendum that
explicitly supersedes status conclusions while preserving the facts those older
files measured.

## 5. Numeric `S/E` and executor bounds

The current research model correctly distinguishes:

- architecture facts: `S` and `E` are descriptor inputs to the FF/IFF machinery;
- empirical owner-card observation: `S=222`, active IFF boundary `B=488`, and a
  complete addressable controller image through row 511; and
- the unresolved fact: the official GA100 descriptor that assigns numeric `S/E`
  is absent.

Evidence is stated coherently in `170HX-RAY/170HX-RAY.py:7207-7245` and
`tools/170hx_candidate_plan.py:2222-2235`.

The experimental backend nevertheless hard-codes:

```text
FF_FIRST = 222
FF_LAST = 487
COMPARE_LAST = 487
```

at `170HX-RAY/otp_vfi_append.py:38-41`. It also checks the exact specimen's
measured `iff_boundary`, complete 512-row image, blank targets, prefixes, and
reserve rows. That makes the bounds a deliberately scoped experimental profile;
it does not turn `S=222,E=511` into an official GA100 descriptor fact.

Correct release language:

- **GO:** exact four-card empirical layout model and exact-image enforcement for
  the tested `20c2` images;
- **conditional:** the v2 append profile that explicitly declares those empirical
  bounds and refuses any mismatch; and
- **not confirmed:** universal or official numeric bounds for every GA100 revision.

The compiler should seal the empirical-bound provenance and confidence directly
into each manifest, rather than allowing the constants to appear descriptor-
authoritative. A future official descriptor mismatch must invalidate the profile,
not be silently normalized.

## 6. `20b5` and `2080` claims

Current code properly narrows irreversible execution to an exact-current `20c2`:

- `170HX-RAY/otp_vfi_append.py:43-46` separates three observation identities from
  the sole execution identity;
- `170HX-RAY/otp_vfi_append.py:568-595` verifies `20c2` at entry and permits a
  sealed post-cold identity expectation; and
- the README explicitly states that no live `20b5`/`2080` specimen was validated.

The observation helper statically discovers `20b5`, `20c2`, and `2080`. It has a
separate default-off controller gate for `20b5`, but not for `2080`
(`170HX-RAY/kernel/170hx_ray.c:974-977,1246-1252`). Therefore:

- allowlisted metadata/BAR-read and offline fixture coverage may be GO as static
  behavior;
- a real `20b5` or `2080` controller transaction remains unvalidated until that
  physical identity exists and is captured; and
- the release should state explicitly that `2080` controller access is currently
  allowed by the helper's general unbound-controller policy despite lacking a
  specimen-level validation run.

Authorization does not synthesize either PCI identity. Relabeling those live paths
GO before a genuine specimen capture would be a false hardware claim.

## 7. Planner authority and executable scope

The following boundaries are coherent in the current code and should remain:

- built-in `plan` emits no physical operations and is never write authority;
- the companion candidate planner emits full, non-executable research images;
- v2 compilation performs independent last-record-wins, field, defect, stage,
  image, provenance, PCIe, and reserve replay;
- profiles containing unexplained `WHOLE_WORD_EMPIRICAL` changes are rejected by
  v2 even when retained for comparison; and
- passing v2 proves internal consistency under the sealed empirical model, not
  official field authority, electrical safety, feature sufficiency, or stability.

The phrase in `tools/170hx_vfi_append_manifest.py:509-513` that “confidence comes
from the November multi-card BAR0 append results” should identify those as external
reported lab results and retain the raw-ledger limitation. Otherwise it can be
misread as a result produced on the four owner cards, for which no local OTP pulse
was performed.

## 8. Documentation and index corrections

The controlling release documentation should make these distinctions visible
without requiring a reader to infer chronology:

1. Add a top-level “current release” pointer to one 3.5.0 status document.
2. Label the old two candidate JSONs and 40 staged v1 manifests superseded due to
   the Gen3 bit-1/bit-9 correction.
3. Replace `research-evidence/README.md` current rows with regenerated artifacts;
   keep dated 3.3/3.4 rows under an explicit historical heading.
4. Add the v2 backend, compiler, tests, manifests, candidate, reports, and exact
   hashes to both release manifests.
5. Explain in `full-write --help` that a noncanonical `--sysfs-root` is usable for
   tests/preflight only; execute mode enforces the real canonical sysfs/state/boot
   paths.
6. Preserve the statement that a self-hash is integrity evidence, not a signature
   against hostile local root.

## 9. Mandatory final release gate

The release should not be called coherent until all of these pass from final
bytes:

- zero executable/current occurrences of `0x058009c2` outside explicit rejection
  tests and historical/supersession prose;
- the committed candidate adversarial test passes;
- every v2 manifest verifies with the final backend/compiler hashes;
- all accepted profiles reproduce their exact target fields and all rejected
  composite profiles remain rejected for the recorded reason;
- v2 output safety metadata reports its narrow primitive truthfully;
- normal and sanitized test matrices pass, with standalone sanitized operation;
- current release hashes match every listed file;
- the evidence index and latest runbook addendum name one controlling artifact set;
- no claim of live `20b5`, live `2080`, official numeric `S/E`, local electrical
  qualification, cold persistence, or feature stability appears without a matching
  real artifact; and
- no OTP command is run merely to make the documentation status say GO.

## Final conclusion

The correct way to move a former NO-GO is to close its stated prerequisite and
bind the resulting evidence, not to change its label. This audit supports GO for
the corrected offline PCIe calculation, exact-current `20c2` observations, strict
format/full-dump machinery, and host-only v2 state-machine tests. It supports an
experimental, tightly scoped v2 executor existing in code. It does not establish
a real owner-card OTP transaction, cold persistence, live converted identity,
universal descriptor bounds, or post-unlock functional stability.
