# `pico-ga100vfi-console` latest burn-backend audit

Date: 2026-11-23 (Europe/Rome)  
Scope: current upstream `portz3r0/pico-ga100vfi-console`, current upstream
`dalzyu/pico-ga100vfi`, and their suitability as a source for RAY's proposed
`ga100-vfi-ff-append-v1` backend. This was a source/test audit only. No GPU or
OTP transaction was executed.

## Freshness and exact source binding

Both repositories were fast-forwarded from their upstream `main` branches
before review.

| Source | HEAD | Commit time | Relevant interpretation |
|---|---|---|---|
| `portz3r0/pico-ga100vfi-console` | `1c62ac0da6898b5677f1c0b4b5140c892fa174c8` | 2026-11-23 23:31:12 +11:00 | The latest commits improve UI placement and card identity, but the burn core dates primarily from 2026-11-21. |
| `dalzyu/pico-ga100vfi` | `8be8296afe2a8a62a9d6ab76f641567f96b0323f` | 2026-11-20 19:29:30Z | Glitch/classification base; it does not contain the console's guarded burn backend. |

Reviewed source hashes:

- console `host/ga100vfi/console/service.py`:
  `39732d0a3f0252ab37d30191efacb10664b528daae38aec1497490fc980d777b`
- console `host/ga100vfi/fusedump.py`:
  `faec007c5e83f27976cd25abcfa23d3c867fd81bf7b4e21b234fa8d161d66e6a`
- console `host/tests/test_program_sequence.py`:
  `c7a3bc8f3202c841468161e5c9a53ef1df61a6f6936ae37d2cb3be84a372b90f`
- console `host/tests/test_burn_window.py`:
  `98bd6abae8602c263ef0c92ffec45fdc97aede6860202a0b9ca189b287abe914`
- both repositories' identical `host/ga100vfi/classify.py`:
  `f96f8136ee6545f7a3ecdd03c62c54bc98f6f11d9f192848e43fe188cd7bf0c6`

The controlling evidence remains the newer November 22 multi-card cold-boot
lab series summarized in
`research-evidence/ga100-latest-lab-burn-sequence-audit-2026-11-23.md`.
The console burn core and the dalzyu classifier predate that evidence. A newer
repository HEAD does not make its older transaction logic newer evidence.

## Verdict

**Do not transplant or execute this burn backend as-is.** It contains several
good safety components, but it is not equivalent to the latest proven blank-FF
append sequence and violates multiple fail-closed requirements. In particular,
it has no poison-first/no-further-access state machine, does not bind or compare
the complete physical image, makes GPU GPIO19 mandatory, and can continue a
multi-record campaign after a row fault.

It is useful as a design/reference source for locking, consent, placement,
journaling, and fake-controller tests. It is not an execution oracle.

## Exact transaction comparison

| Requirement from latest lab evidence | Current console behavior | Finding |
|---|---|---|
| Read `FUSECTRL` first; on `0xBADFxxxx`, `0xBAD0xxxx`, all-ones, I/O error, or an uncertain command, stop every BAR0 access | `burn_window()` reads DSOV, CRC, loader and masks before `FUSECTRL` (`service.py:626-648`). `_fusectrl_idle()` repeatedly reads for up to two seconds with no poison predicate (`651-658`). `finally` then writes GPIO/trigger/EN even after command failure (`827-864`). | **Critical mismatch.** A poisoned command can cause many more reads and writes. |
| Set and read back `EN_SW_OVERRIDE=1` before SENSE, then re-prove the window | `burn_execute()` calls `arm_window()`/SENSE first, clears EN for a target read, and only then sets EN=1 (`790-825`). The in-process campaign happens to call the older classifier first, which writes EN, but the standalone path does not guarantee this and the backend has no explicit pre-SENSE invariant. | **Ordering mismatch.** Make EN-before-SENSE explicit and tested in the append backend. |
| Prove DSOV=0, CRC=0x55, open masks, readable FPF sentinel, and working DSOV/EN writeback at execution time | `burn_window()` omits the FPF sentinel and DSOV writeback (`626-648`). The 120-second arm token uses a four-read approximation (`2077-2100`); execution does not repeat all five classification checks. | **Incomplete gate.** |
| SENSE once, then re-prove every window condition | `arm_window()` senses only if EFP is not already 1 and re-runs its incomplete window check (`729-761`). | Good no-retry shape, but incomplete predicates and no poison transition. |
| Clear and verify SBFE and secure-WDATA gates | It writes `WDATA_SECURE=0` and `SBFE=0`, then checks only `FUSEWDATA_PLM` (`750-761`). | **Partial.** Add direct readbacks plus poison checks after every access. |
| Compare live rows 0-487 against the card-specific cold baseline; tolerate state-specific IFF rows 488-507; require targets blank | Placement scans only rows 222-487 (`906-963`), and the burn checks only the target row against caller-supplied `old` (`795-815`). Default dumps stop at 487; no execution binding covers rows 488-511. | **Critical missing same-session image binding.** |
| Program a complete 32-bit record into a blank FF row | It writes `delta = value & ~current` (`815-834`). For a proved-zero row the delta equals the complete record, but the API permits arbitrary monotonic `old` values and calls this generally safe. | Restrict the new backend to `current==0` (or exact already-burned record) and stage the full manifest word. |
| BAR0-only FF append; no external/GPU GPIO action is evidenced as necessary | Console requires and toggles GPU GPIO register `0xD65C` plus trigger `0xD604` around every command (`153-156`, `699-715`, `784-840`). | **Unsupported mandatory dependency.** Keep this out of the lab-evidenced FF-append profile; if retained at all, isolate it as a separately qualified diagnostic backend. |
| Stop at the first row fault; never automatically retry an uncertain program | The campaign loops over all remaining records after ABORT/VERIFY FAIL (`1766-1793`). It then launches fresh glitches until all rows succeed (`1655-1665`, `1791-1824`). `ack_uncertain=true` bypasses the unresolved-journal refusal (`779-783`, `1895-1899`). | **Critical mismatch.** An append executor must stop the entire run on the first non-success and have no acknowledgement/force path that retries an uncertain command. |
| Verify the complete required image, not merely touched rows | `burn_image_verify()` reads only the list of burned rows twice (`718-726`); a single-row campaign does not even call this multi-row check (`1794-1810`). | **Misnamed/incomplete verification.** It is target-row verification, not whole-image verification. |
| Full power-off/cold boot, two equal 512-row captures, re-decode, no-op replan, then feature tests | Documentation asks the operator to cold boot, but the executor has no durable lifecycle state or cold-capture attestation. | **Not implemented.** |

## Additional critical observations

### The inherited classifier is not poison-safe

The current dalzyu and console copies of `classify.py` are byte-identical. The
function reads DSOV and an FPF address, writes `DSOV_SET=1`, then reads other
registers (`classify.py:80-92`). It never reads `FUSECTRL` first and never
recognizes `BADF`/`BAD0`. The console campaign calls this classifier immediately
after a generic BAR0-ID read (`service.py:1748-1764`). Therefore a poisoned
glitch state can receive further reads and an EN/DSOV write before the burn
backend is reached.

RAY must not reuse this classifier. Its first post-glitch access must be the
fuse-controller poison sentinel, with a terminal no-further-access transition.

### Read/dump code also fails poison-closed

`fusedump.Bar.read_row()` reads `FUSECTRL`, derives a new command word from
whatever it returned, and writes it back (`fusedump.py:290-297`). It has no
`BADF`/`BAD0`/all-ones predicate. The row sweep catches timeouts, continues up
to ten times, then restores FUSEADDR and EN (`394-423`). The layout scanner
silently ignores row timeouts (`service.py:946-955`). A poison or bus failure
can therefore be mistaken for an incomplete/blank layout and can still receive
cleanup writes.

This machinery is unsuitable for a pre-burn physical-image attestation.

### Identity is improved but not execution-bound

The November 23 code correctly requires sysfs vendor `0x10de` and device
`20c2`, `2082`, or `20b5` before mapping BAR0 (`fusedump.py:217-252`), and
`burn_execute()` refuses a bound driver (`service.py:773-778`). Those are good
gates. They do not bind a manifest to a unique card serial, PCI revision,
complete cold-image digest, held-session image digest, tool hash, and selected
profile. The serial cache is keyed only by BDF (`service.py:173-174,227-252`)
and is not consulted by `burn_execute()`.

### Journal is a useful primitive, not sufficient recovery proof

`journal_append()` flushes and `fsync()`s a `command_may_be_issued` event before
raising EN (`service.py:666-675,817-825`). This ordering is worth reusing.
However, uncertainty is tracked as one global boolean derived from event names,
not a manifest/card/session/row state machine (`678-696`), torn JSON lines are
ignored, and `ack_uncertain` permits execution to continue. RAY needs an
O_EXCL-created, hash-chained or otherwise integrity-bound journal whose
uncertain state can only transition through a fresh cold capture and newly
reviewed prefix plan—not an override flag.

## Test status at current HEAD

`python3 -m compileall -q host` passes, but the repository's bundled
self-running adversarial scripts are not green at current HEAD:

- `test_burn_window.py`, `test_program_sequence.py`, and `test_verify6.py`
  abort with `TypeError` because `burn_execute()` now requires `bdf`, while the
  older tests still call the former signature.
- `test_verify8.py` aborts with a missing `result` key after the newer identity
  gate changes the path.
- `test_task17.py` reports 8/13 passing; five arm-gate tests fail because their
  fakes were not updated for hard sysfs target resolution.
- `pytest` is not installed in this local Python, but these failures occur in
  the repositories' own direct `main()` runners and do not depend on pytest.

The source therefore cannot currently substantiate its own advertised test
coverage. This is independent of the deeper transaction mismatches above.

## Components worth reusing conceptually

The following are useful inputs to a clean-room RAY implementation after
rewriting them around RAY's manifest and poison state machine:

1. exact sysfs vendor/device validation and bound-driver refusal;
2. exclusive per-card locking and short-lived explicit arm consent;
3. monotonicity/old-value checks and an append-zone recovery reserve;
4. FF decode, last-record-wins collision analysis, and partial-landing hazard
   enumeration;
5. an fsync before the first potentially latching operation;
6. one-command/no-retry semantics in the normal per-row success path;
7. immediate row readback and a second independent pass; and
8. same-process hand-off from a held Pico glitch window.

Do not reuse the GPIO bracket, inherited classifier, dump controller, journal
override, campaign continuation policy, or claims that touched-row checks are a
whole-image verification.

## Required RAY backend shape

The evidence supports a separate `ga100-vfi-ff-append-v1` profile with this
strict order:

1. bind exact BDF, unique card identity, cold 512-row digest, manifest hash,
   tool hash, and selected unlock profile;
2. gain exclusive unbound ownership and map only that validated GA100;
3. read `FUSECTRL` first; any poison/error/all-ones result enters a terminal
   state in which no read, cleanup write, GPIO write, or restore is attempted;
4. take two agreeing held-session physical images; require rows 0-487 to match
   the approved cold image except exactly enumerated already-burned prefix
   records, and handle 488-507 only under a documented state-specific rule;
5. set/read EN=1, issue at most one SENSE, then re-run every poison/window/FPF/
   writeback gate;
6. clear and read back SBFE/secure-WDATA, with poison checks between accesses;
7. require the next target row to read exactly zero (or exactly the intended
   already-burned record), fsync an identity-bound intent, stage the complete
   record, issue exactly one command 2, and never retry;
8. stop the whole plan on the first anomaly; otherwise read back the row and
   re-read the complete required image twice;
9. split the first test row from the remainder behind a new manual review; and
10. park without claiming feature success, fully power off, capture two equal
    512-row images, re-decode, require a no-op replan, then perform profile-
    specific cold functional/stability validation.

This audit earns a **reference-source GO** for selected design primitives and a
**NO-GO for direct code reuse or live execution**.
