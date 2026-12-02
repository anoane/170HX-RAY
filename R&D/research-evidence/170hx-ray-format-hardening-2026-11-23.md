# 170HX-RAY format hardening — 2026-11-23

## Scope

This pass addresses the concrete parsing and conversion defects found during the
3.3.0 audit. It changes no GPU access, controller, volatile-write, or OTP-write
behavior.

## Reproduced pre-fix defects

- JSON row mappings accepted numeric aliases such as `"1"` and `"0x1"`; the
  later value silently replaced the earlier row.
- indexed text accepted trailing garbage and silently skipped arbitrary lines;
- an embedded `rir_rows.passes: []` reached `passes[0]` and raised `IndexError`;
- objects with multiple recognized row carriers were resolved by branch order;
- ffcalc `option_words` were retained only as source metadata and were not
  restored into a subsequent ffcalc projection;
- a structurally valid Danylo backup with a mismatched MAIN or RIR digest could
  still be imported as that format.

## Implemented behavior

- Literal duplicate JSON keys and duplicate numeric row aliases fail closed.
- Explicit indexed text requires one complete recognized row expression on every
  non-comment line. Auto-detected log text may skip only the five documented
  severity prefixes.
- MAIN/RIR carrier ambiguity fails closed. Portable RAY's intentional redundant
  `passes`/`main_rows` and `rir.passes`/`rir.words` views are accepted only after
  exact consistency checks.
- Empty embedded RIR passes raise `AuditError`.
- A file claiming the recognized Danylo schema/policy must pass its MAIN and RIR
  content digests before import. Structural recognition, content integrity, and
  unrecomputed map-hash claims remain separate fields.
- ffcalc logical `option_words`, including unknown future keys, use an explicit
  internal namespace, survive portable-RAY conversion, and are listed as
  represented or omitted in the conversion loss report. Direct normalized
  register observations still override a carried logical value when available.

## Tests

Both release trees now include `tests/test_formats.py`. Its 12 format tests cover:

- literal and numeric-alias duplicate rejection;
- nested/top-level MAIN and RIR ambiguity;
- portable redundant-view equality and tamper rejection;
- strict indexed text plus narrow auto-log tolerance;
- controlled empty-RIR failure;
- Danylo content-integrity gating for MAIN and RIR;
- malformed ffcalc logical-word rejection;
- ffcalc → portable RAY → ffcalc semantic round-trip, including an unknown key;
- raw and indexed export/import;
- MAIN-row re-import through every one of the eight declared output formats; and
- 200 deterministic generated mappings plus 64 numeric-alias collision cases.

Together with the eight registry/access tests added in the same integrated tree,
the suite reported 20/20 passing under each combination:

| Edition | Python 3.14.8 | Python 3.15.2 |
|---|---:|---:|
| Research | 20 pass | 20 pass |
| Sanitized | 20 pass | 20 pass |

The built-in self-test also passed in all four combinations. Both scripts pass
Python 3.9 grammar parsing and `py_compile`; no real Python 3.9 runtime was
available.

Real retained fixtures were re-opened after the changes:

- xPatrik/CMPGlitch: 266 known rows;
- ga100-fuse-re GPU2: 512 MAIN and eight RIR words; and
- all four Danylo backup stages: 512 MAIN and eight RIR words each, with verified
  content digests.

## Remaining boundary

- The deterministic generated cases are regression/property checks, not an
  exhaustive fuzzer or proof over all byte strings.
- No foreign upstream executable was used as a validator for every emitted
  format.
- Danylo's map hash still cannot be recomputed without the exact source map set.
- Row round-trip does not imply every foreign format can represent all RAY
  metadata or repeated passes; the loss report remains authoritative for those
  omissions.
- Future upstream schema versions remain unsupported until added and tested
  explicitly.
