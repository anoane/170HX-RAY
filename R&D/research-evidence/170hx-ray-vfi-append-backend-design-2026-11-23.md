# 170HX-RAY GA100 VFI blank-FF append backend: adversarial design review

> **Frozen pre-implementation design record.** The narrow design was later
> implemented as RAY 3.6.1's sealed-v2 experimental userspace append backend and
> host-tested.  Statements below that describe the backend as merely proposed or
> globally absent remain historically accurate for this review, but are superseded
> for current implementation status by
> [`goals_permanent_unlock_planning.md`](./goals_permanent_unlock_planning.md) and
> [`170hx-ray-3.6.1-validation-2026-11-23.md`](./170hx-ray-3.6.1-validation-2026-11-23.md).
> No electrical pulse, fuse transition, held-DSOV0 owner-card execution, or cold
> recovery was demonstrated by the later implementation work.

Date: 2026-11-23 (Europe/Rome)  
Proposed backend profile: `ga100-vfi-ff-append-v1`  
Scope: only appending complete records to verified-blank GA100 main-array FF
rows while a held voltage-fault-injection (VFI) goldilocks window exists.
This design does **not** cover occupied-row mutation, IFF, RIR, FPF, key fuses,
arbitrary physical-image programming, or post-conversion VBIOS work.

No GPU transaction and no OTP write was performed for this review.

## Decision

There is now enough multi-card evidence to implement and hardware-inertly test
a separate BAR0-only VFI append backend. There is **not** enough evidence to
reinterpret any existing sealed manifest as executable or to execute against a
card that has not been named, freshly captured, held in goldilocks, and reviewed
in the same session.

The backend must follow the November 19--22 lab transaction, not combine two
different programming models:

- VFI blank-FF append: `EN_SW_OVERRIDE=1`, `CMD_SENSE`, clear SBFE and WDATA
  security, stage a complete record in `FUSEWDATA`, `CMD_PROGRAM=2`, read back,
  then cold verify. No explicit GPIO19 action appears in this successful path.
- Diagnostic/general physical-image writer: external GPIO19/program-source
  bracket and physical bit delta. Its electrical assumptions remain a separate,
  unqualified backend profile and must not leak into this one.

This distinction is supported by the latest audit
(`research-evidence/ga100-latest-lab-burn-sequence-audit-2026-11-23.md`, SHA-256
`56356401051c640c2243bcf4b0bf35f91da1d23b208074f819a646807b20a8f9`) and
the lab method at
`cmp-wiki/pages/Voltage-glitch_unlock__lab_method_on_a_Pico_2_W/page.md:205-225`.

## Evidence and confidence

| Claim | Confidence | Reason |
|---|---:|---|
| Blank FF rows can be appended with BAR0 controller command 2 while goldilocks is held | 98% for register/command semantics; 90% for broad production repeatability | Seven reported 8 GB cold-persistent results and two 10 GB results; current public `ffmacro.py:221-253`; lab method lines 205-219. Raw ledgers are not all public. |
| An externally asserted GPIO19 is not required by this append path | 93% | The successful visible transaction and multi-card procedure contain no GPIO action. This says nothing about the controller's undocumented internal electrical mechanism. |
| `EN_SW_OVERRIDE=1` must be set and read back before sense/arm | 90% as a conservative execution gate; 60% as a universal silicon necessity | Card G needed it; lab method lines 211-213. Requiring it can safely false-refuse cards where it was not needed. |
| One `CMD_SENSE=3` after EN is set should precede arming | 95% | Goldilocks commonly has EFP 0; sense produces EFP 1 without raising DSOV in successful windows. Some superficially valid windows poison on sense, so sense is also an essential destructive-readiness discriminator. |
| `SBFE=0`, `WDATA_WR_SECURE=0`, then WDATA/address/command 2 is the working arm/program path | 97% | Lab procedure and public implementation agree. The exact internal analog pulse is undocumented. |
| In-session row readback proves feature activation | 0% | Shadows do not re-apply the FF chain. Only a full power-off/cold boot can validate application of the new records. |
| Current RAY v1 sealed manifests can authorize this backend | 0% | They explicitly require `executable=false`, describe the other source/watchdog model, lack a held-window binding, and the older generated set contains the now-falsified PCIe bit-1 clearing operation. |

Source versions inspected:

- `tools/170hx_otp_executor_spec.py`, SHA-256
  `a6b2c9f8d7bf915c124e2e31e6ce33e04e7f2f072bb2860d094e40d8b936d039`;
- guarded public writer
  `discord-export/1518634379604136178/1518692084729511967/media/ffburn-109aeadba86c6bbd.py3`,
  SHA-256 `e15e3071fcac1545ecc70e2bee0ddc83bd0b8271d4674de118efcfcf42d47a38`;
- `portz3r0-pico-ga100vfi-console` commit
  `1c62ac0da6898b5677f1c0b4b5140c892fa174c8` (2026-11-23);
- `dalzyu/pico-ga100vfi` mirror commit
  `8be8296afe2a8a62a9d6ab76f641567f96b0323f` (2026-11-20).

## Exact MMIO alphabet

The live adapter must expose named operations, not generic `read32/write32` to
the command layer. The only writes admitted by this profile are:

| Register | Offset | Allowed values/purpose |
|---|---:|---|
| `EN_SW_OVERRIDE` | `0x00820040` | exactly `1`, once before sense; no routine restore in this held session |
| `FUSECTRL` | `0x00820000` | exactly `1` (read), `2` (program), or `3` (sense); no masked caller-supplied value |
| `FUSEADDR` | `0x00820004` | exact row `0..511` for capture; program targets restricted further to the sealed FF allowlist |
| `OPT_SECURED_BURN_FEATURE_ENABLE` / SBFE shadow | `0x00821108` | exactly `0`, once after a successful sense |
| `OPT_SECURE_FUSE_WDATA_WR_SECURE` | `0x0082048c` | exactly `0`, once after SBFE |
| `FUSEWDATA` | `0x0082000c` | the sealed complete 32-bit record for the currently armed, verified-blank row |

No GPIO, trigger, timing, reset, RWL, RIR, IFF, PLM, arbitrary address, or
arbitrary value write belongs to this profile. In particular, PLMs are
observed, never written. For a blank row the physical delta equals the complete
record, but the backend should write and journal the **complete record**, not
expose a general physical-delta API.

Every planned record must be nonzero, have bit 5 clear, decode as
`data[31:16] | block[15:6] | chain[4:0]`, use an allowed chain (currently 1 or
2), and originate from the exact card's last-record-wins decode. A target row
must be within rows 222--487, below the measured IFF boundary, in the sealed
contiguous allowlist, not quarantined or reserved, and exactly zero in both the
cold baseline and fresh live read.

Controller idle is `state[20:16] == 4` **and command bits `[2:0] == 0**.
Several public implementations test only `value & 3`; that ignores command bit
2 and is not a sufficient idle predicate.

## Poison-first access contract

Poison handling is a transaction invariant, not an ordinary exception path.

1. Before any group of reads, read `FUSECTRL` first.
2. Treat `0xBADFxxxx`, `0xBAD0xxxx`, an invalid state, or an inaccessible
   all-ones controller value as terminal.
3. Read DSOV next. DSOV itself has been observed as `0xBADFxxxx` while
   FUSECTRL looked normal (`cmp-wiki` lab method lines 101-109). Treat that as
   terminal too.
4. For every other register, reject BADF/BAD0 tags and all ones unless the
   field is a PLM whose required valid value is explicitly all ones.
5. The first poison, timeout, bus fault, ambiguous command completion, or
   disappearing device atomically marks the session `QUARANTINED`.
6. After that observation the process must issue **no further GPU MMIO**, not
   even address restoration, EN restoration, GPIO cleanup, a diagnostic read,
   or a second poll. Host-only durable journal writes are allowed.

This corrects two unsafe public patterns: `ffmacro.status()` reads other
registers before acting on poison, and its `finally` paths restore FUSEADDR
after poison. The guarded `ffburn` is closer, but its controller helper also
needs the three-bit command check and a universal stop token shared by every
adapter method.

Python signal/finalizer handlers must never perform MMIO cleanup. A SIGBUS or
process death after command issue is an uncertain irreversible outcome; a new
cold session must resolve it. A narrow kernel ABI is ultimately stronger than
userspace `mmap`, because it can own the PCI device and enforce the alphabet,
stop token, bounded poll and one-command rule in one transaction. A userspace
experimental backend must state that driver rebind/hot-remove and SIGBUS cannot
be made equivalent to kernel ownership.

## Required v2 manifest and authorization

Do not relax `170hx-ray-otp-sealed-manifest-v1`. Introduce a new schema and
backend binding, for example:

```text
schema: 170hx-ray-otp-sealed-manifest-v2
backend_profile: ga100-vfi-ff-append-v1
binding:
  exact BDF, vendor/device/revision/subsystem IDs
  immutable board/serial and VBIOS identity where readable
  cold MAIN[512] and RIR[8] byte hashes
  candidate-plan content hash and tool/executor hashes
live_policy:
  compare rows 0..487 exactly with cold baseline before setup
  capture rows 488..511 but do not require cold equality
  exact goldilocks register predicates
operations:
  contiguous row allowlist, complete records, prefix-safe stage order
  first test-row index, exact expected prefix hashes over rows 0..487
allocation:
  IFF boundary, quarantine and at least 16 blank reserve rows
authorization:
  detached review receipt(s) bound to every item above
```

The cold 512-row image remains essential evidence, but a live goldilocks image
cannot be required to equal it over all 512 rows: the lab repeatedly observes
different IFF rows 488--507. The current `fresh_attestation()` exact-512 match
in `tools/170hx_otp_executor_spec.py:462-488` therefore cannot serve as the
held-window gate. V2 must preserve both images and explicitly compare exactly
rows 0--487.

The existing compiler's append-only recovery records are useful offline
capacity evidence, not permission to auto-recover. A compensating last-record
write after a partial prefix requires a fresh cold capture, a newly generated
plan and a new review. Recovery reserve rows must never be silently promoted
into the active allowlist.

An unkeyed self-hash proves integrity, not authorization. At minimum the live
command must require an interactive TTY and exact entry of BDF, profile ID,
manifest digest, baseline digest, operation count and an irreversible-risk
phrase. Production use should require detached signatures by two independent
reviewers. There must be no `--force`, `--ack-uncertain`, identity wildcard,
automatic BDF selection, or conversion of `executable=false` to true at run
time.

## State machine

### 0. Offline seal

1. Strictly parse JSON with duplicate-key rejection and u32/range checks.
2. Bind one exact BDF/card and one exact profile. Reject multi-card execution.
3. Validate complete cold MAIN and RIR images, active IFF boundary, FF frontier,
   row vacancy, last-record-wins decode, defect-preserving targets, prefix
   order, one-way physical transitions, quarantine and reserve.
4. Require the corrected PCIe interpretation: chain 2 block 39 clears bit 9
   while preserving bit 1 (`0x0782 -> 0x0582`, record `0x058209c2` on cards
   with that old block). Any older plan that emitted `0x058009c2` is rejected.
5. Enforce compute prerequisites before GPC block 8, memory prerequisites
   before FBP block 19, and PCIe last. Offline prefix analysis is structural;
   it must not claim bootability.
6. Seal a new v2 manifest and independent review receipts. Never edit it in
   place.

### 1. Acquire and identify

1. Create an exclusive `0600` journal with `O_EXCL`, fsync it and its parent.
2. Acquire a per-BDF exclusive lock, prove the NVIDIA driver is unbound, map
   only the minimum BAR0 aperture, and verify PCI memory decode and BAR size.
3. Match the live PCI identity to the manifest exactly. Device IDs `20b5` and
   `2080` are not accepted merely because they are GA100-like: this backend is
   admitted only for an identity/state combination explicitly reviewed in the
   manifest. A `2080` all-zero/CRC0 lost state is not goldilocks.
4. Record boot ID, PCI generation/identity, manifest and executable hashes.
5. Refuse if any earlier journal for this card has an unresolved attempt.

### 2. Passive goldilocks gate

Read FUSECTRL first and apply the poison contract. Then require, at minimum:

- controller idle and `DEBUGCTRL=0`;
- DSOV (`0x820084`) exactly 0;
- CRC status exactly `0x55`;
- option privilege mask (`0x8200fc`) exactly `0xffffffff`;
- FPF sentinel `0x824314` readable and not poison/all-ones;
- `EN_SW_OVERRIDE` initially 0 or a manifest-declared canonical state;
- no active IFF/debug mode.

The loader `0x120060=0`, SWIFF `0x820088=0`, IFF control `0x820028=0` and
FUSECTRL PLM all-ones checks in the console are sensible conservative gates,
but their universality is less well established than the lab's five gates.
Keep them as named profile predicates with provenance, not undocumented magic.

The historical “DSOV write-back” is a write/read of `EN_SW_OVERRIDE`
(`0x820040`), not a write to the read-only DSOV status at `0x820084`. To avoid
duplicating the same mutation, the backend's guarded EN raise below supplies
that proof.

### 3. Fresh physical-image gate

With EN still clear, execute two coherent controller reads of all 512 rows and
two RIR reads if the manifest requires RIR preservation. Require:

- the two live passes agree;
- rows 0--487 equal the sealed cold baseline exactly;
- every target row is exactly zero;
- rows 488--511 are retained as a separate live image and satisfy structural
  IFF/suffix checks, but are not forced to equal cold values;
- the target frontier, boundary, quarantine and reserve still match;
- the planner/decode of the live image reproduces expected logical masks.

Any mismatch requires a new capture and plan. Do not “skip already burned” or
resume the old manifest.

### 4. Volatile setup

1. Durably journal `SETUP_INTENT`.
2. Write `EN_SW_OVERRIDE=1` exactly once and read it back as exactly 1.
3. Re-run the poison-first goldilocks gates; DSOV must remain 0 and CRC `0x55`.
4. Issue exactly one `CMD_SENSE=3`; poll FUSECTRL only, with a fixed bounded
   timeout and poison detection. Never retry sense.
5. Re-run every gate. Require EFP/enable-program status 1 and
   disable-program status 0.
6. Write SBFE shadow 0, then WDATA secure 0. Read back both, and require the
   WDATA and controller privilege masks to be open. Re-run all gates.

If setup fails before any program command, stop and require park/cold boot.
Routine EN/address restoration is deliberately absent: after a disturbed
window, additional “cleanup” MMIO can turn a diagnosable failure into poison.

### 5. Per-row irreversible transaction

For each sealed operation, in the sealed order:

1. Read the target with one guarded `CMD_READ`; require exact zero.
2. Revalidate FUSECTRL, DSOV, CRC, EFP, disable-program, SBFE, WDATA security
   and PLMs using poison-first order.
3. Durably append/hash/fsync `ATTEMPT_RESERVED` containing session, BDF,
   manifest digest, operation index, row, complete word, current range hash and
   the one-attempt token. A crash after this record consumes the attempt; it
   does not authorize an automatic retry.
4. Write FUSEADDR, read it back, then write the exact complete word to
   FUSEWDATA.
5. Revalidate the address and all gates. Do not expose a second WDATA write.
6. Durably record `COMMAND_BOUNDARY`, then issue exactly one
   `FUSECTRL=CMD_PROGRAM(2)`.
7. Poll FUSECTRL only to exact idle with a fixed maximum (the public path uses
   up to 10 seconds). Timeout/poison/device loss is uncertain and terminal.
8. Read the same row via one guarded CMD_READ and require it equals the complete
   record exactly. Journal/fsync `ROW_VERIFIED`.
9. Re-read all already programmed rows and the next target before the next
   command. A complete two-pass rows-0--487 verification is mandatory after
   the final row. Requiring a complete pass after every row is stronger but
   has not been lab-qualified and greatly increases controller commands; make
   it a separately measured profile, not an untested default.

The first operation is the test row. After it verifies, require a second exact
TTY approval, bound to the current session/journal head, before proceeding.
Declining or losing the TTY ends this session; later continuation requires a
full power cycle, fresh capture, new plan and new manifest. It is never a
resume of the old baseline.

### 6. Same-session terminal verification

After the last row:

- require controller idle, CRC `0x55`, DSOV 0 and all setup gates intact;
- take two matching rows-0--487 passes equal to the final sealed image over
  that range, retaining the live IFF/suffix separately;
- require RIR unchanged if it can be read without changing mode;
- journal `PROGRAM_PHASE_COMPLETE_PENDING_COLD_VERIFY`.

This is not `SUCCESS`. Do not claim feature activation. Park/revert the glitch
equipment and fully remove host/card power. The executor should not issue a
PEX reset, restore EN, rebind a driver, flash a VBIOS or start a workload.

### 7. Independent cold verifier

A separate read-only command must require evidence of a real card power cycle,
then:

1. match the same exact card identity;
2. require GFW `0xff`, CRC `0x55`, DSOV 1 and an idle normal controller;
3. acquire two equal complete 512-row MAIN images and two equal RIR images;
4. require MAIN equals the sealed final image and RIR equals the sealed
   baseline;
5. fully decode FF/IFF/RIR and require the planner to emit a no-op;
6. only then mark the OTP transaction `COLD_PERSISTENCE_VERIFIED`.

Feature availability, VBIOS migration, driver loading, 80 GB memory tests,
SM stress, Gen4 training and stability are later, separately authorized gates.

## Durable journal and recovery rules

Use the current hash-chained `DurableJournal` ideas, but replace the external
source states with append-profile states:

```text
CREATED -> IDENTITY_BOUND -> GOLDILOCKS_PASSIVE -> LIVE_IMAGE_BOUND
-> EN_LATCHED -> SENSE_ISSUED -> SENSE_VERIFIED -> ARMED
-> [ATTEMPT_RESERVED -> COMMAND_BOUNDARY -> COMMAND_ISSUED
    -> COMMAND_IDLE -> ROW_VERIFIED] x N
-> FINAL_IMAGE_VERIFIED -> PENDING_COLD_VERIFY
-> COLD_PERSISTENCE_VERIFIED
```

`ABORTED` is permitted only before a program command when no outcome is
ambiguous. After `ATTEMPT_RESERVED`, any gap, exception, timeout or malformed
journal is `QUARANTINED` until a cold read resolves it. Journal verification
must prove one attempt and at most one command per row, strict operation order,
immutable BDF/profile/manifest/session, and no terminal event followed by more
activity.

There is no generic cleanup transition and no blind retry. A new session may
use a newly sealed plan derived from cold evidence; it never accepts an
`ack_uncertain` switch. “Already burned” is evidence for the new planner, not a
zero-write shortcut in the old transaction.

## Defects in current components that integration must not inherit

### `tools/170hx_otp_executor_spec.py`

- It correctly rejects duplicate JSON keys, binds complete images, proves
  append-only rows/prefixes, reserves recovery rows and uses an exclusive,
  fsynced, hash-chained journal.
- Its manifest is intentionally non-executable and `verify_manifest()` insists
  on that. A backend must use a new schema; changing the Boolean would destroy
  the original safety contract.
- Its source/watchdog/assert/lower lifecycle models the diagnostic external
  source, not VFI append. It must not be mechanically reused.
- Its fresh exact-512 equality is wrong for a held goldilocks image because
  IFF rows 488--507 legitimately differ.
- Its simulation performs a complete prefix digest after each modeled row;
  the live policy needs a clearly defined rows-0--487 digest and a measured
  tradeoff between full sweeps and additional command exposure.
- Existing hard blockers that universally require an external program source
  are obsolete for this backend only.

### Guarded public `ffburn-...py3`

Good patterns: strict plan regeneration, two 512-row passes, exact BDF,
restricted writes, unbound requirement, exclusive journal, durable intent,
fresh blank check, no retry after an uncertain command, and no failure cleanup
MMIO.

Missing for the proven append transaction: EN raise, sense, arm, rows-0--487
goldilocks comparison policy, cold-verifier state and corrected three-bit idle
test. Its docs say an external supply is required, which belongs to the other
backend profile.

### Current `portz3r0` console at commit `1c62ac0`

The console has useful tests and setup guards, but its live writer
(`host/ga100vfi/console/service.py:699-864`) combines the GPIO19 diagnostic
writer with the VFI window. It clears EN for reads, raises it after arming,
programs a delta, performs GPIO/TRIGGER cleanup in `finally`, and restores EN.
That is not the latest lab append sequence and must not be copied into this
backend. Its `ack_uncertain` path and “ALREADY BURNED” continuation are also
too permissive for a manifest-bound one-attempt executor. The same file's
controller tests use `value & 3` rather than command bits `[2:0]`.

### Current `cmp170hx-ffcalc`

Do not inherit its poison-after-read continuation, finally restoration,
target-only live comparison, `--force`, resume/skip logic, ambiguous PCIe
bit default, or claim that PEX reset verifies application. The detailed
defect table is in the latest lab audit.

## Integration API recommendation

Keep the backend isolated from the large RAY inspection script:

```text
170HX-RAY/otp_vfi_append.py
  compile_v2(candidate, exact_bdf, cold_main, cold_rir) -> sealed manifest
  verify_v2(manifest) -> immutable typed model
  preflight(manifest, exact_bdf, journal) -> read-only/live report
  execute(manifest, receipt, exact_bdf, journal, tty) -> PENDING_COLD_VERIFY
  cold_verify(manifest, journal, exact_bdf, capture) -> verified report
```

The BAR adapter should expose only `read_controller_row`, `set_en_once`,
`sense_once`, `arm_once`, and `program_sealed_row_once`. No caller-supplied MMIO
offset/value API should cross the module boundary. RAY `full-write` should
require an explicit `--backend ga100-vfi-ff-append-v1`; the old readiness path
remains available for v1 manifests and must continue returning `EOPNOTSUPP`.

Recommended CLI split:

```text
170HX-RAY.py otp-compile --candidate ... --bdf ... --cold-main ... --cold-rir ...
170HX-RAY.py full-write --backend ga100-vfi-ff-append-v1 --manifest ... --preflight --bdf ... --journal ...
170HX-RAY.py full-write --backend ga100-vfi-ff-append-v1 --manifest ... --execute --receipt ... --bdf ... --journal ...
170HX-RAY.py otp-cold-verify --manifest ... --journal ... --bdf ... --capture ...
```

## Minimum test matrix before a live command is reachable

1. **Strict artifact tests:** duplicate JSON keys, booleans-as-integers,
   overflows, NaN, wrong schema/backend, stale hashes, symlink/path races,
   candidate mutation, wrong BDF/profile/identity, old `0x058009c2` PCIe record,
   invalid order, nonblank/duplicate/noncontiguous rows, IFF overlap and reserve
   exhaustion.
2. **Exact transaction trace:** prove EN write/read precedes sense; exactly one
   sense; sense precedes SBFE then WDATA-security clears; exact WDATA/address;
   exactly one command 2; per-row readback; no GPIO/TRIGGER/PLM/restore writes.
3. **Poison injection at every MMIO boundary:** BADF, BAD0, all-ones, invalid
   state and DSOV-only poison. Assert the failing access is the final MMIO
   event, including in exception/finally/signal paths.
4. **Window failures:** DSOV 1, CRC 0/44, unreadable FPF, partial PLM,
   DEBUG/RIR/IFF active, EN no-latch, sense poison/timeout, EFP remains 0,
   PROGRAM_DIS 1, arm no-latch and target changes.
5. **Command uncertainty:** process death before/after durable reservation,
   immediately before/after command, effect-without-return, poll timeout,
   readback mismatch and final-image mismatch. Assert no retry and terminal
   quarantine.
6. **Journal faults:** existing file, short write, fsync failure, truncated or
   reordered line, broken hash chain, changed immutable binding, duplicate
   command, terminal-followed-by-event and unresolved prior journal.
7. **Ownership/concurrency:** two processes, driver rebind, hot-remove, BAR
   resize, memory-decode clear, lock loss and SIGBUS containment. A failure must
   never broaden the write alphabet.
8. **Image policy:** exact 0--487 match with expected 488--507 variance passes;
   any 0--487 mismatch fails; two-pass disagreement fails; RIR change fails;
   final planner no-op and exact cold image are required.
9. **Confirmation tests:** non-TTY, wrong BDF/profile/hash/count/phrase,
   declined first-row continuation and dropped TTY all fail closed.
10. **Live nonprogramming refusal:** on the current stock DSOV=1 cards, run
    preflight and prove zero setup/program writes. Only after that should a
    held goldilocks card be considered for an operator-reviewed test row.

Tests should record a complete ordered fake-MMIO trace and compare it to a
literal allowlist; high branch coverage alone does not prove transaction
correctness. Run Python 3.9 and current Python, static analysis, property tests,
and kernel fault/concurrency tests for any eventual ioctl implementation.

## What can and cannot be called GO

- **GO now:** backend design; corrected separation of programming profiles;
  v2 compiler/verifier implementation; fake-controller, poison, journal,
  ownership and live DSOV=1 refusal tests.
- **Conditional GO:** live volatile preflight on one exact held goldilocks card
  after same-session image binding and reviewed manifest.
- **Still NO-GO without a named card/profile and fresh review:** first real
  command 2.
- **Still NO-GO until a full power cycle and exact cold capture:** claiming the
  OTP plan persisted.
- **Still NO-GO until separate feature tests:** claiming 80 GB, SM, PCIe Gen4,
  NVLink, ECC, MIG, media engines, A100 identity/VBIOS or stability.
- **Out of scope:** IFF/RIR/FPF/key-fuse writes, occupied-row changes and the
  diagnostic GPIO19 physical-image backend.

Authorization to work on the problem does not supply the missing irreversible
target decision. The backend can be complete and tested while the first real
OTP pulse remains correctly gated on exact BDF, profile, same-session capture
and final manifest review.
