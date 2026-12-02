# 170HX-RAY read/dump-level gap audit — 2026-11-23

## Scope and conclusion

This is a source audit of the normal and sanitized 170HX-RAY trees.  It did
not access a GPU, load a module, or mutate either implementation tree.

The line references below are bound to this audit snapshot:

- normal Python SHA-256
  `87112d0b787b69c0f067739269132927ce58758006a2ef9e09e237be4bedd7c0`;
- kernel SHA-256
  `c7e43f4f5ee445089ee405eeea7dff40c700a28fecea44c35bc29554997a4690`;
- UAPI SHA-256
  `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74`;
  and
- sanitized Python SHA-256
  `2a0423dbc0f44333f4386610977690bd01fbb6da107660c800a81f9cbc3e0b87`.

The precise normal-Python anchors are: access/format constants at lines
94–113; register profiles and selection at 1156–1180; helper response/dump at
1914 and 2114; live capture at 4103; format schema at 6057; conversion at
7083; RIR/MAIN/planner/specimen bundle stages at 11117, 11225, 11325, and
11400; semantic bundle verification at 11539; file-set verification at 11961;
full-dump orchestration at 12148; and CLI construction at 13604.  Kernel
anchors are the allowlist at line 112 and `ray_preflight`, `ray_read_one`,
`ray_restore`, `ray_critical_unchanged`, `ray_run_dump`, and `ray_ioctl_dump`
at lines 575, 614, 637, 673, 698, and 915 respectively.

The current implementation has a strong foundation: strict target identity
attestation, an allowlisted pure-read MMIO surface, an atomic two-pass
MAIN/RIR helper, entry/exit restoration checks, eight MAIN export profiles,
four RIR transports, private bundle permissions, a complete manifest, and an
independent semantic re-import verifier.  Those parts are real and tested.

It does **not yet** implement the newly requested contract.  In particular:

1. there is no explicit glitched-state observation level or phenotype gate;
2. “all-safe” covers all *catalogued pure-read* addresses, not every unknown
   MMIO address and not the 25 stateful read-to-advance ports;
3. the bundle stores the raw capture per observation level but puts exports
   and plans in a global specimen namespace, so the requested level-local
   directory layout is only indirectly represented;
4. MAIN has eight output profiles but no native RAY JSONL profile, register
   snapshots have no standalone JSONL/binary transports, and plan artifacts
   are JSON-only;
5. full-dump never executes the specimen candidate planner: it only hashes and
   binds it, while its four internal planning models deliberately contain zero
   physical operations;
6. “all targets” acknowledges a sequential controller attempt; it does not
   select all `20c2`/`20b5`/`2080` devices; and
7. functional parity of the two Python editions is not presently established
   after the in-progress topology work, although their kernel/UAPI and the
   read/dump regression test sources are currently identical.

Therefore the requested Stage-4 result is **NO-GO today**, but it has a clear,
bounded implementation path.  The safe interpretation of “dump all unknown
fields” must be: enumerate every candidate and either read it under an
evidenced access contract or emit an explicit non-read record explaining why.
An arbitrary BAR sweep cannot honestly be called safe.

## Audited implementation surfaces

The useful source anchors are function or constant names so they remain valid
as the file is edited:

| Surface | Current source anchor | Present behavior |
|---|---|---|
| Access ladder | `170HX-RAY.py:ACCESS_LEVELS`, `canonical_access_mode`, `access_at_least` | `passive`, `bar-read`, `semantic-read`, offline `plan`, named `volatile-write`, experimental narrow `otp-write` |
| Full-dump levels | `FULL_DUMP_OBSERVATION_LEVELS` | Only `passive`, `bar-read`, `semantic-read` |
| Device scope | `DEFAULT_DEVICE_IDS`, `GA100_READ_TARGET_DEVICE_IDS`, `command_live` | Default discovery is `20c2`; read attestation accepts `20b5`, `20c2`, `2080` |
| Register registry | `CURATED_REGISTERS`, `SAFE_READ_REGISTERS`, `REGISTER_PROFILES` | Kernel/Python allowlisted reads; no generic MMIO read or write |
| Ordinary capture | `capture_card`, `command_live` | Repeated stable register reads plus optional query-only driver metadata |
| Atomic rows | `RayHelperDevice.dump`, `attach_atomic_helper_dumps` | Two coherent MAIN passes, then two RIR passes, with restoration and context gates |
| Kernel transaction | `ray_preflight`, `ray_read_one`, `ray_restore`, `ray_critical_unchanged`, `ray_run_dump` in `kernel/170hx_ray.c` | Only `FUSEADDR`, `FUSECTRL.CMD_READ`, and masked `DEBUGCTRL.RWL` writes; no programming surface |
| Format import | `load_row_passes`, `load_rir_words` | Strict JSON/JSONL/indexed-text and explicitly selected raw little-endian input |
| Format export | `command_convert_dump`, `DUMP_OUTPUT_FORMATS` | Eight MAIN formats with completeness/unsafe-projection gates |
| Bundle orchestration | `command_full_dump`, `_full_dump_process_observation` | Captures every level up to a ceiling, exports per specimen, runs four zero-operation planning models |
| Bundle verification | `verify_full_dump_bundle`, `_verify_full_dump_semantics` | File-set, modes, hashes, counters, cross-format rows, RIR pairing, and inert plan lifecycle |
| Helper identity | `RayHelperDevice`, `ray_attest_card_identity` | Full-domain BDF plus vendor/device/subsystem/revision/generation binding |

### Current measured registry and transport inventory

At the audit snapshot, importing the normal implementation produced:

| Item | Count/value |
|---|---:|
| Catalogued unique MMIO addresses | 1,091 |
| Catalogued `pure_read` addresses | 1,066 |
| Catalogued `read_to_advance` addresses excluded from ordinary capture | 25 |
| Safe registers with decoded fields | 83 |
| Safe raw-word-only registers | 983 |
| Entries lacking interpretation-confidence metadata | 461 |
| Entries lacking identity-confidence metadata | 0 |
| Entries enabled for planning | 0 |
| `core` profile | 209 |
| `fuse-reference` profile | 250 |
| `shadow-full` profile | 874 |
| `hbm-static` profile | 322 |
| `hbm-i1500-latches` profile | 442 |
| `all-safe` profile | 1,066 |
| MAIN output formats | 8 |
| RIR pass transports | 4 |

The 25 excluded addresses are the global and 24 FBPA `I1500_DATA` ports.  A
read advances hidden state, so their exclusion is substantive, not a naming
omission.

## Requirement-by-requirement status

| Requested capability | Current status | Exact limitation |
|---|---|---|
| Zero-programming glitched-state read/dump level | Missing | `2080` is an accepted identity and controller snapshots include DSOV-related status, but no access level requires or certifies a glitch phenotype |
| Safe unknown-field dump at lower levels | Partial | `all-safe` acquires raw values for 983 field-undecoded safe entries, but they are not emitted as a first-class unknown census |
| All unknown fields at higher read levels | Missing as stated | No arbitrary scan exists; 25 stateful ports remain excluded; undiscovered offsets are necessarily absent |
| Separate output folder per level | Partial | Raw level captures are separate observations; derived exports/plans live in global `specimens/specimen-NNN` directories and require index traversal to recover the level |
| All JSON/JSONL/text/raw formats | Partial | MAIN has RAY JSON, text, raw, four public JSONs, and one public JSONL; no RAY JSONL. RIR has JSON/JSONL/text/raw. Registers and plans lack standalone JSONL/raw formats |
| All planning levels | Partial/misleading name | Four internal models are produced, but all are deliberately zero-operation evidence plans; candidate planner sources are hash-bound and never executed |
| Every 170HX/A100 present | Manual only | Caller must repeat `--device`; default is only `20c2` |
| One exact card | Implemented | Repeatable canonical `--bdf`, but the BDF is checked only after the device-ID filter |
| `20b5` bar reads | Implemented conditionally | Explicit device selection required; exact helper identity attestation applies |
| `20b5` MAIN/RIR | Experimental gate only | Kernel module must be loaded with `allow_a100_controller=1`; no converted specimen validation exists |
| `2080` reads | Identity accepted | No special phenotype semantics or retained live specimen test |
| Restoration and fail-closed behavior | Strong for existing helper | Address/RWL restoration, stable critical snapshots, sequence stop, poison-on-unclean failure, and bundle replay exist |
| Normal/sanitized parity | Partial | Kernel/UAPI and read/dump tests match; current Python functional parity is not established |

## What “glitched-state read” must mean

### It must be a state-qualified observation, not a new write authority

The recommended access name is `glitch-read`, ordered after
`semantic-read` and before offline `plan`.  It must make these claims only:

- zero OTP program commands;
- zero `FUSEWDATA` writes;
- zero `FUSECTRL.CMD_WRITE` commands;
- no fuse timing, program-source/GPIO, resense, software-IFF load, GPU reset,
  or EN_SW mutation;
- optionally, the same operational read writes already used by
  `semantic-read`: `FUSEADDR`, `FUSECTRL.CMD_READ`, and masked
  `DEBUGCTRL.RWL` with exact restoration; and
- a complete, stable entry/exit phenotype recorded for one transient window.

This distinction is essential.  A controller row read is zero-*programming*
but not zero-MMIO-write.  If the user requires literally zero MMIO writes, the
only honest glitched-state mode is `glitch-bar-read`, which can acquire
allowlisted shadows/status but cannot obtain MAIN or RIR rows.  The CLI/schema
should expose both facts rather than call both “read-only” without qualifiers:

```text
glitch-read
  programming_writes = 0
  operational_read_writes = FUSEADDR/CMD_READ/RWL only
  main_rir_requested = true

glitch-read --zero-operational-writes
  programming_writes = 0
  operational_read_writes = 0
  main_rir_requested = false
```

### Required phenotype document

The capture should add a stable object such as:

```json
{
  "state_qualification": {
    "requested": "glitched",
    "status": "qualified_transient_phenotype",
    "identity_device": "0x2080",
    "identity_is_supporting_not_sufficient": true,
    "entry": {
      "dsov": 0,
      "en_sw_override": 0,
      "iff_sw_fusing": 0,
      "fusectrl": "0xe0040000",
      "crc_status": "0x00000055",
      "efp": 1,
      "dfp": 0,
      "bypass": 0,
      "debugctrl": 0,
      "privilege_masks": {}
    },
    "exit": {},
    "stable_fields": [],
    "changed_fields": [],
    "otp_eligibility_claimed": false,
    "persistence_claimed": false
  }
}
```

The exact EFP/DFP/bypass interpretation must remain evidence-labelled; DSOV=0
alone is not success and `2080` alone is not success.  Every value must be
sampled at both transaction boundaries.  The helper already captures the
necessary core words; the new contract is primarily stricter validation,
schema, and tests.

### EN_SW and controller-view handling

Current MAIN certification deliberately requires `EN_SW_OVERRIDE[0]=0` and
`IFF_SW_FUSING[0]=0`.  That is correct for claiming a locked-controller view.
The new level must preserve this behavior:

- if both controls are inactive and stable, MAIN can be labelled
  `locked_controller_main` under the existing scope caveat;
- if EN_SW is active, do not call the result physical and do not silently
  compare it with an EN_SW-inactive baseline;
- an optional separately named `software_redirected` acquisition would need a
  new helper flag and output view, but it must remain disqualified from OTP
  baseline/planning authority; and
- RIR and MAIN must never be paired across unlike EN_SW/DSOV/controller
  contexts.

### Time-sensitive ordering

`full-dump --max-access semantic-read` currently captures passive, then
bar-read, then semantic-read.  Repeating three passes over 1,066 offsets on
four cards before entering the highest level is unsuitable for a transient
glitch window.  Add:

```text
--level glitch-read             # acquire only this level
--levels glitch-read,bar-read   # explicit order
--stop-on-state-change          # mandatory for glitch-read
```

The glitch transaction itself should take one atomic pre-snapshot, all allowed
ordinary reads, MAIN, RIR, a second ordinary-read pass, and an exit snapshot.
If the phenotype changes, mark the entire level non-authoritative rather than
salvaging subsets as one coherent specimen.

## Unknown-field acquisition contract

### Why an arbitrary BAR scan is not safe

An unknown address can be write-only, read-to-clear, read-to-advance, a FIFO,
an indexed data port, power-management state, or an unmapped aperture.  The
fact that an instruction in a decrypted binary references an address proves
identity evidence, not read safety.  Therefore no access level should grow a
generic `read32(any_offset)` ioctl or sweep every aligned BAR address.

“All unknown fields” should be implemented as **complete disposition**, not
unqualified reads:

1. every discovered candidate address appears in the output;
2. each has an access class and evidence provenance;
3. every `pure_read` candidate is acquired at an allowed level;
4. every stateful candidate is acquired only by a dedicated bounded sequence;
5. every unsafe/unclassified candidate is explicitly recorded as not read;
6. no missing value is synthesized as zero.

### Proposed classes and level mapping

| Class | Meaning | Lowest live level | Behavior |
|---|---|---|---|
| `metadata_only` | No direct MMIO | passive | sysfs/NVML/query evidence only |
| `pure_read_decoded` | Address and fields known, pure read evidenced | bar-read | repeated read and stability policy |
| `pure_read_raw_only` | Address known, semantics incomplete, pure read evidenced | bar-read | raw u32 plus identity/access confidence; never planner-enabled |
| `pure_read_candidate` | Binary/source address candidate, read effect not yet proven | none | list with `not_read_access_unproven` |
| `read_to_advance` | Indexed/FIFO data port | forensic/glitch level only | dedicated finite transaction with cursor/control entry/exit state |
| `read_to_clear` | Destructive observation | none by default | require a feature-specific protocol and explicit acknowledgement |
| `write_only_or_programming` | No meaningful safe read | never | inventory only |
| `unmapped_or_range_only` | Address conjecture/range | never | inventory only |

Add explicit profiles:

```text
unknown-safe       = every catalogued pure_read_raw_only address
unknown-stateful   = only predefined state-machine readers, no generic reads
all-dispositions   = every discovered candidate, including not-read entries
```

`all-safe` can remain the union of all catalogued pure reads.  It should gain a
coverage manifest that says, for example, “1,066 read / 25 excluded stateful /
N binary candidates pending classification,” so “all” is measurable.

### Stateful I1500 ports

The 25 existing `I1500_DATA` entries should not simply be moved into the
kernel READ32 allowlist.  If later supported, define one ioctl/state machine
that:

1. attests exact device identity and D0/BAR state;
2. snapshots every cursor/control register needed to define the port;
3. refuses an unknown/non-idle controller state;
4. reads a fixed caller-independent maximum count;
5. checks progress and bounds on every word;
6. restores cursor/control state only where restoration semantics are proven;
7. records every operational write/read;
8. re-snapshots and rejects any drift; and
9. poisons the helper instance on timeout or failed restoration.

Until those semantics are recovered, the correct output is 25 explicit
`not_read_stateful` records.

## Target selection redesign

### Current behavior

`command_live` first filters discovered cards by `args.device` or the default
`20c2`, then applies `--bdf`.  Consequences:

- `--bdf <20b5-card>` without `--device 0x20b5` reports it absent/disallowed;
- `--all-targets` does not widen identity discovery;
- the caller must repeat `--device 0x20b5 --device 0x20c2 --device 0x2080` to
  select every GA100 identity; and
- `--all-targets` only acknowledges sequential controller access and its
  stop-after-first-uncertified policy.

### Required CLI

Add a scope independent of the controller acknowledgement:

```text
--scope default-cmp        # current 20c2 default
--scope all-ga100          # 20b5, 20c2, 2080
--device ID                # repeatable explicit allowlist
--bdf DDDD:BB:DD.F         # repeatable exact selection
--all-targets              # only the existing multi-card controller acknowledgement
```

Selection order must be:

1. discover supported NVIDIA GA100 identities;
2. if exact BDFs are present, resolve them first and validate each identity
   against the broad read-target set;
3. otherwise apply `--scope`/`--device`;
4. report discovered, selected, excluded, and reason for every card; and
5. sort deterministically by numeric full-domain BDF.

`20b5` MAIN/RIR must retain the separate kernel load-time capability.  `2080`
must not automatically imply a qualified glitch phenotype.  A multi-card
semantic/glitch sequence must retain the existing stop after the first
uncertified transaction.

## Output and format redesign

### Current strengths to preserve

The existing conversion layer correctly:

- keeps unknown rows unknown;
- refuses full-image formats for incomplete MAIN;
- requires explicit FF bounds for FF-only public formats;
- requires explicit acknowledgement for burner-shaped projections;
- requires certified same-specimen MAIN/RIR for the combined Danylo-shaped
  projection;
- emits loss reports for metadata-bearing formats; and
- re-imports every exported row representation during bundle verification.

These gates should not be weakened merely to make every filename appear.

### Proposed layout-v3 directory tree

Use identity- and level-readable paths rather than global specimen ordinals:

```text
index.json
SHA256SUMS
levels/
  00-passive/
    cards/0000_01_00_0/
      capture.ray.json
      capture.ray.jsonl
      metadata.json
      planning/<model>/...
  01-bar-read/
    cards/0000_01_00_0/
      capture.ray.json
      registers/registers.json
      registers/registers.jsonl
      registers/registers-indexed.txt
      registers/registers-u32le.bin
      registers/dispositions.jsonl
      planning/<model>/...
  02-semantic-read/
    cards/0000_01_00_0/
      main/pass-001/<all applicable MAIN formats>
      main/pass-002/<all applicable MAIN formats>
      rir/pass-001/<all RIR formats>
      rir/pass-002/<all RIR formats>
      planning/<model>/...
  03-glitch-read/
    cards/0000_01_00_0/
      state-qualification.json
      state-delta.json
      ...same applicable exports...
inputs/
bindings/
```

Each artifact index entry must include `level`, `BDF`, `pass`, `format`, source
hash, row view, EN_SW/DSOV context hash, and loss classification.  A format
that cannot be emitted must have an `unavailable.json` record in that same
level/card folder; do not create a fake payload.

### Format additions

Add these native formats:

- `ray-jsonl`: one header record, one identity/context record, row records,
  RIR records, register records, and a terminal integrity record;
- `register-json`: name/address/value/status/access/provenance records;
- `register-jsonl`: the same, one record per address;
- `register-indexed-text`: explicit `0xADDRESS 0xVALUE STATUS NAME` lines;
- `register-u32le`: a versioned binary header plus sorted
  `(address,value,status)` records—not a bare value vector;
- `plan-jsonl`: header, evidence, stage, operation, invariant, and terminal
  digest records;
- `proposed-main-u32le.bin`: only when a plan has a complete 512-row proposed
  image and every operation/invariant passed; and
- `append-records-u32le.bin`: only when the plan explicitly represents a
  complete ordered append record vector.  It must carry a sibling JSON
  manifest because raw words alone have no row/BDF/context authority.

Public MAIN formats remain the existing `ffcalc-json`, `xpatrik-json`,
`ga100-fuse-re-json`, `dstoro-projection-json`, and `dstoro-jsonl`.  Their
compatibility and known semantic losses must stay explicit.

### Full export policy

Introduce an explicit preset rather than silently changing the safe default:

```text
--export-set safe     # native lossless formats only
--export-set all      # all native plus acknowledged public projections
--include-unsafe-projections
--fuseless-start S --fuseless-end E
```

`--export-set all` must fail as incomplete if an applicable format cannot be
emitted.  Non-applicable formats at passive/bar levels are recorded as
`not_applicable_no_main_rows`, not as failures and not as zero-filled images.

## Planning inside full-dump

The current four `PLANNING_MODELS` are useful evidence narratives, but their
plans contain `operations_total == 0`.  `_full_dump_bindings` explicitly marks
candidate planner sources `executed: false`, and the safety boundary says the
candidate planner is never executed.  Thus “all planning levels” currently
does not mean specimen fuse candidates.

Implement two separate namespaces:

1. `planning/assessments/` for the existing zero-operation internal models;
2. `planning/candidates/` for an explicitly selected, offline-only specimen
   planner.

The candidate planner runner must:

- execute only a local regular file whose SHA-256 is recorded;
- run with a scrubbed environment, no network, no device files, no inherited
  file descriptors, and a timeout/resource limit;
- receive only the copied capture and explicit parameters;
- write only inside a new private temporary directory;
- record argv, source hash, input hash, stdout/stderr hashes, exit status, and
  produced artifact hashes;
- validate the output schema independently before packaging;
- keep public-faithful, corrected, new-best-evidence, comparison, and recovery
  models distinct; and
- never convert an offline plan into execution authority.

For each candidate model emit JSON, JSONL, proposed complete image binary when
available, append-record binary when available, and per-prefix complete images
where the planner claims prefix safety.  Any missing physical capture,
uncertain density, topology inconsistency, unknown row, insufficient gap, or
identity mismatch must produce a refused plan rather than a partial binary.

## Bundle schema and verification changes

Layout v3 should add:

```json
{
  "request": {
    "levels": [],
    "scope": "all-ga100",
    "export_set": "all",
    "writes_requested": false
  },
  "level_observations": [],
  "card_state_fingerprints": [],
  "unknown_disposition_summary": {},
  "format_matrix": [],
  "planning_matrix": [],
  "operational_effects": {},
  "completion": {}
}
```

The verifier must reject:

- a level path whose index metadata names another level;
- duplicate `(level,BDF,pass,format)` tuples;
- a BDF/device identity that changes between a capture and an export;
- unlike DSOV/EN_SW/IFF/controller context hashes combined as one specimen;
- a glitch-read artifact without a complete stable phenotype;
- a claimed zero-operational-write artifact containing helper commands;
- an unlisted candidate address or a candidate with no disposition;
- a `not_read` candidate carrying a value;
- an acquired candidate whose access class does not permit the level;
- raw/JSON/JSONL/text row or register representations that differ;
- a plan binary that differs from the independently replayed JSON plan;
- a public projection emitted without its acknowledgement/bounds/pairing;
- nonzero OTP program commands anywhere in a read/dump bundle;
- missing restoration/context counters;
- symlinks, path traversal, duplicate JSON keys, incorrect modes, stale sizes,
  manifest mismatches, or unindexed files; and
- a re-sealed but semantically inconsistent bundle.

The existing verifier already covers most of the final bullet and cross-format
row equality; layout v3 must extend, not replace, those checks.

## Concrete implementation sequence

1. **Freeze schemas and terminology.** Define `glitch-read` as
   zero-programming, state-qualified observation; define the literal
   zero-operational-write variant separately.
2. **Refactor scope selection.** Add `--scope`, resolve exact BDF before the
   narrow default filter, and add deterministic selection evidence.
3. **Add unknown dispositions.** Separate safe raw-only, stateful, unsafe, and
   unclassified candidates; add `unknown-safe` and `all-dispositions` profiles.
4. **Add glitched-state validation.** Extend userspace first using existing
   entry/exit snapshots.  Bump helper ABI only if new flags/snapshots or a
   stateful sequence are actually needed.
5. **Create layout v3.** Put every derived artifact under its level/BDF path,
   with explicit not-applicable/unavailable records.
6. **Add native transports.** RAY JSONL, register JSON/JSONL/text/binary, and
   plan JSONL/binary with sibling provenance.
7. **Integrate the offline candidate planner.** Keep it sandboxed, hash-bound,
   non-executable, and independently replayed.
8. **Extend semantic verification.** Add context fingerprints, unknown
   disposition coverage, plan/binary replay, and level-local path checks.
9. **Synchronize sanitized edition mechanically.** Port behavior while
   replacing only prohibited provenance text; run identical functional tests.
10. **Run offline fault injection, then hardware tests.** First synthetic and
    retained artifacts; then current `20c2`; only later actual `2080` and
    `20b5` specimens when available.

## Required test matrix

### Offline unit/property tests

- Every access name maps to exactly one risk rank and one write alphabet.
- `glitch-read` permits no programming primitive under any flag combination.
- Literal zero-operational-write mode refuses MAIN/RIR.
- Positive phenotype: stable DSOV=0, clean CRC, idle controller, EN_SW/IFF
  inactive, complete privilege/gate vector.
- Negative phenotype vectors: DSOV=1, DSOV changes, CRC dirty, controller not
  exact idle, EN_SW active, IFF pulse active, privilege change, identity change,
  missing field, malformed status, and mixed MAIN/RIR context.
- Each unknown candidate receives exactly one disposition.
- `pure_read_raw_only` values are never planner inputs.
- `read_to_advance` never appears in an ordinary READ32 allowlist.
- Missing/failed/unsafe candidates never become zero.
- Default scope selects only `20c2`; all-GA100 scope selects
  `20b5`/`20c2`/`2080`; exact `20b5` BDF works without an extra redundant
  device flag; unsupported identities fail closed.
- Multi-card ordering is deterministic and stops after the first uncertified
  controller transaction.
- Every native/public MAIN format re-imports to the exact source rows.
- Every RIR format re-imports to the exact source words.
- Every register format re-imports to exact `(address,value,status)` records.
- Every plan JSON/JSONL/binary representation independently replays to the
  same complete image and prefix sequence.
- Sparse inputs remain sparse; full-image outputs refuse them.
- Public formats require bounds, acknowledgement, and same-specimen RIR where
  applicable.
- Layout-v3 verification rejects re-sealed semantic tampering, not only hash
  mismatches.

### Kernel/helper fault injection

- Signal before first row, during MAIN, during RIR, and during cleanup.
- Timeout before and after command issuance.
- Failed FUSEADDR readback.
- Failed RWL setup and failed RWL restoration.
- CRC, EN_SW, IFF_RECORD, IFF_SW_FUSING, DSOV, privilege, identity, PCI BAR,
  D0, or driver ownership changes at every boundary.
- Impossible kernel counters and malformed ABI replies.
- Helper poison persists after an unclean transaction until reload.
- No ioctl path reaches FUSEWDATA, CMD_WRITE, timing, program-source, resense,
  software-IFF load, or generic writel.
- `20b5` controller remains off by default and advertises capability only when
  explicitly enabled.

### Live qualification, when specimens exist

- Current `20c2`: all safe profiles, exact BDF and all-card scope, two/three
  repeated captures, MAIN/RIR equality, restoration, and every transport.
- Glitched `2080`: positive and deliberately missed timing windows; phenotype
  drift during acquisition; compare raw-safe registers with the same card's
  cold baseline without merging unlike views.
- Converted `20b5`: bar-read first; controller only with the explicit module
  gate, unbound card, complete recovery plan, and no assumption that `20b5`
  identity establishes HBM density.
- Bound-driver request: explicitly exploratory and non-certifying.  Current
  userspace certification requires `driver_bound_at_entry == false`, so
  `--allow-bound-controller` cannot produce an authoritative semantic-read
  specimen and should be labelled accordingly.

### Normal/sanitized parity gate

Run the entire functional suite independently against both entry points, then
compare after normalizing only allowed provenance strings:

- CLI commands/options/defaults;
- constants, register addresses/access classes, profiles, formats, schemas;
- parser/decoder/converter/planner results on a shared corpus;
- bundle bytes except explicitly provenance-bearing fields;
- kernel/UAPI source hashes and built module ABI;
- every failure status and error class; and
- an automated forbidden-provenance-token scan of the sanitized tree.

At this audit snapshot, `kernel/170hx_ray.c`, `kernel/170hx_ray_uapi.h`, and the
read/dump regression test files compared byte-for-byte.  The Python editions
did not: the normal tree contains newly added topology-normalization functions
not yet present in the sanitized copy, in addition to the expected provenance
redaction differences.  Release parity must therefore remain NO-GO until the
final mechanical sync and dual-edition test run.

## Specific current behaviors that should not be mistaken for bugs

- Public burner-shaped exports being off by default is a safety gate, not an
  omission.  A new all-formats preset should make the acknowledgement
  explicit, not remove it.
- Full-image formats refusing sparse MAIN is correct.
- RIR following MAIN only after a certified MAIN transaction is correct.
- Stopping a multi-card sequence after the first uncertified controller
  transaction is correct.
- Excluding stateful data ports from `all-safe` is correct.
- Rejecting EN_SW-active MAIN as a locked/physical view is correct.
- `20b5` controller access being disabled by default is correct until a real
  converted specimen is qualified.
- A bundle can be internally consistent without being authentic; the current
  unkeyed SHA-256 manifest is integrity/self-consistency, not signer identity.

## Final disposition

| Area | Disposition after audit |
|---|---|
| Existing Level-0/1/2 observation | GO for its declared scope |
| Existing strict import/export round trips | GO for covered formats and gates |
| Existing layout-v2 bundle integrity/semantic replay | GO for its declared schema |
| Explicit glitched-state level | NO-GO; design above required |
| Safe unknown raw census | Conditional GO through `all-safe`; first-class disposition output missing |
| “All unknown MMIO reads” | NO-GO as unsafe/undefined; replace with complete disposition coverage |
| Per-level folders containing all applicable formats/plans | NO-GO; layout-v3 required |
| All native/public JSON/JSONL/text/binary representations | NO-GO; transport additions required |
| All-GA100 automatic discovery | NO-GO; explicit repeated device IDs currently required |
| Exact-BDF selection | GO only when the BDF's device ID is also in the active discovery filter |
| Candidate fuse plans inside full-dump | NO-GO; current binding is non-executing and internal plans have zero operations |
| Normal/sanitized functional parity | NO-GO during current in-progress divergence |

The implementation should preserve the current conservative rule: exhaustive
means exhaustive accounting of what was read, what was not read, and why.  It
must never mean “touch every address and hope reads are harmless.”
