# 170HX-RAY read/dump layout-v3 implementation — 2026-11-23

## Result

The Stage-4 gap audit was implemented in the normal 170HX-RAY tree.  The
implementation snapshot evaluated here is SHA-256
`17791c5ba9c186a3537459d7d17367ef9a7cdc74d5662fdac46bc2ca8df991dc`.
This report is an implementation/test record, not a claim that an unavailable
live `2080` glitch specimen was tested.

## Exact changes

- The access model now has the original six ordinal levels plus an isolated
  Level-2G branch.  `glitch-read` sits between pure BAR observation and
  semantic controller observation in the authority ordering while preserving
  the historical meaning of “Level-3” MAIN/RIR evidence (`170HX-RAY.py:96`).
- `glitch-read` is a literal zero-RAY-device-write contract.  It requires
  `--no-driver-queries`, performs allowlisted pure `READ32` snapshots only,
  never invokes MAIN/RIR, and refuses to qualify unless repeated reads prove:
  `2080` identity, `DSOV=0`, EN_SW inactive, IFF software fusing inactive,
  RWL inactive, coherent passes, and `FUSECTRL.CMD[1:0]=0/STATE=4`.  The
  qualifier is at `qualify_zero_write_glitch_observation` (`:2806`).  Its
  output explicitly denies OTP eligibility, glitch causality, and persistence.
- Ordinary `full-dump --max-access semantic-read` still captures only
  `passive`, `bar-read`, and `semantic-read`.  A transient glitch capture is
  isolated with `--max-access glitch-read` or `--level glitch-read`; combining
  it with another explicit level is refused (`_full_dump_requested_levels`,
  `:12682`).  This prevents earlier controller writes from contaminating the
  zero-write claim.
- Every supported GA100 read identity is selectable.  Default ordinary scope
  remains `20c2`; `--all-targets`, or an exact `--bdf` without an explicit
  device filter, widens only to the hard allowlist `20c2/20b5/2080`.  A device
  ID outside that set is refused before access.
- Every live capture now carries a complete disposition of the retained
  register catalog (`unknown_register_census`, `:2741`).  At this snapshot the
  catalog has 1,091 entries: 1,066 pure-read entries, including 83 with field
  decodes and 983 raw-word-only entries, plus 25 stateful/unsafe entries that
  are enumerated but not read.  Uncatalogued offsets are explicitly outside
  scope; no arbitrary BAR sweep is performed.
- Full-dump is layout version 3.  Each observation and every derivative now
  lives below `levels/<level>/`; imported sources use
  `levels/imported-NNN/`.  Semantic verification checks the specimen-to-level
  binding and rejects a referenced specimen artifact outside its level-local
  directory.
- MAIN gained a native sparse-safe RAY JSONL transport.  MAIN now attempts nine
  profiles: native JSON, native JSONL, indexed text, raw u32le, ffcalc JSON,
  xPatrik JSON, ga100-fuse-re JSON, Danylo-shaped projection JSON, and Danylo
  JSONL.  Existing completeness and unsafe-projection gates remain unchanged.
- RIR retains JSON/JSONL/text/raw transport.  Register snapshots now export
  JSON, JSONL, text, and repeated `<u32 address,u32 value>` binary records.
  Observation bundles export JSON, JSONL, text, and repeated
  `<u32 card_index,u32 address,u32 value>` records.  Each non-executable plan
  exports JSON, one-record JSONL, text summary, and canonical-JSON bytes in a
  `.bin`; the latter is explicitly metadata, not opcodes.
- The README documents the risk model, exact target-selection behavior,
  isolated glitch capture, layout-v3 tree, all transports, unknown-census
  semantics, and examples.

## Functional verification

The complete normal-tree offline suite passed:

```text
python3 -m unittest discover -s 170HX-RAY/tests -p 'test_*.py' -v
Ran 152 tests in 12.914s
OK
```

The new focused test source has SHA-256
`e92151675cb6e1eeafee4c1083682f97fbc0711b9266836fc3d23a77abc31923`.
It independently checks the positive phenotype, DSOV failure, identity
failure, mandatory driver-query exclusion, glitch-level isolation, catalog
accounting, all-target discovery, and exact-BDF selection.  Existing tests now
also create a real layout-v3 bundle, re-import every MAIN/RIR format, require
the four plan transports, require the four register transports, verify every
file mode/hash, and reject semantic or cross-format tampering.

The retained layout-v2 four-card bundle is also replayed and remains valid;
layout-v3 generation did not break verification of the previous sealed format.

`170HX-RAY.py self-test` also returned `PASS`, and `py_compile` succeeded.

## Evidence boundary and remaining work

- The implementation is functionally tested with synthetic qualification
  vectors and retained locked-controller artifacts.  It has not observed a
  live `2080`/DSOV=0 window, so live phenotype stability is still unvalidated.
- `2080` identity and `DSOV=0` are necessary qualification inputs here, not
  proof that voltage glitching caused the state or that fuse programming is
  safe.
- Literal zero-write means RAY issues no device-MMIO/config/runtime-PM write.
  The mode therefore requires driver queries off.  Opening the helper and
  taking a non-waking software reference are host-kernel bookkeeping and do
  not expand the device write alphabet.
- MAIN/RIR cannot be obtained under the zero-write contract because their
  reads require `FUSEADDR`, `CMD_READ`, and RWL writes.  That evidence belongs
  to separately labelled `semantic-read` and cannot be merged into one
  purported zero-write transient window.
- “All unknowns” means every retained candidate receives a read or a reason it
  was not read.  It does not mean reading all BAR0 addresses.  Arbitrary reads
  remain unsafe because an unknown offset may be read-to-clear, FIFO,
  indexed-data, or otherwise stateful.
- The sanitized edition and release identity were intentionally not changed in
  this implementation slice; they must be regenerated only after the shared
  normal tree freezes.
