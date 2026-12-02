# GA100 earliest-DSOV predicate re-audit addendum

Audit date: 2026-11-23 (Europe/Rome)  
Scope: exact-current RAY 3.5.0 captures, independently repeated by the later
RAY 3.6.1 four-card capture; the retained GA100 firmware bundle,
canonical CMP/A100 ROMs, recovered source/disassembly, and the Discord export
through 2026-11-22.  
Method: read-only parsing, hashing, exact-byte scanning, Falcon disassembly, and
bounded arithmetic. No GPU, firmware, flash, or OTP state was changed.

## Direct answer

**No earlier persistent fuse or policy predicate that skips DSOV population has
been identified.** The audit is **GO as a bounded negative result**; the proposed
mechanism remains unconfirmed, and this is not a proof of impossibility.

- Confidence that the retained corpus contains no established skip mechanism:
  **92%**.
- Confidence that no undocumented GA100 mechanism exists: **45%**.
- Confidence that a cold-persistent `DSOV=0` state can currently be produced on
  these four 8-GB cards without either a new glitch or a valid OTP repair:
  **0-5%**.

The confidence split matters. The exact reset/fuse RTL and immutable first-stage
ROM are absent, and computed/table-loaded MMIO accesses need not contain the
literal DSOV address. A bounded negative result cannot close those spaces.

The directly evidenced persistent mechanism remains repair of both conventional
DSOV aliases with two suitable RIR records. That changes what hardware senses; it
does not skip DSOV population. The four owner 8-GB images do not have two usable
RIR records, and their occupied `0x0923` record cannot be changed monotonically
into either required force-zero repair.

## What the exact-current 3.5.0 evidence adds

The later exact-current 3.6.1 campaign again found all four cards at
`DISABLE_SW_OVERRIDE_STATUS=1`, with identical two-pass MAIN/RIR images, exact
controller restoration, and zero OTP commands. It adds no earlier skip edge and
does not change the confidence split below; its controlling bundle is
[`170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/`](170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/README.md).

The earlier report used certified 3.4-era physical evidence. The replacement
campaign captured each card twice with RAY 3.5.0 and helper ABI 5. Every one of
the eight native transactions reports:

```text
DISABLE_SW_OVERRIDE_STATUS = 0x00000001
EN_SW_OVERRIDE             = 0x00000000
BYPASS_FUSES_STATUS        = 0x00000000
ENABLE_FUSE_PROGRAM_STATUS = 0x00000001
DISABLE_FUSE_PROGRAM_STATUS= 0x00000000
CRC_STATUS                 = 0x00000055
IFF_RECORD                 = 0x01fb01e8  (rows 488..507)
RIR pass hash              = 2553d2cf...172928
```

Both MAIN passes and both RIR passes agree within each capture; A/B sessions
agree per card; entry equals exit; and all transactions contain zero OTP
commands. The complete evidence and hashes are in
[`170hx-ray-ai-ws-level3-v3.5.0-2026-11-23/`](170hx-ray-ai-ws-level3-v3.5.0-2026-11-23/README.md).

Running the independent early-DSOV analyzer over each card's new A capture
produced the same output hash on all four cards:

```text
09b8a31170281460f6026cb64376c70fdb87c87d7900abb9225133ef772ac70c
```

This is expected because the relevant RIR and physical-IFF suffix are identical
on the four cards. It independently reconfirms:

- `0x0923` has exactly 2,048 OTP-monotonic superwords;
- neither conventional DSOV bit address 5 nor 37 is reachable;
- its already-one data bit cannot become the force-zero value;
- owner row 502 remains a bitwise subset of an encoded physical-IFF write to
  `EN_SW_OVERRIDE`.

The final observation is still only an arithmetic lead. It would assert the live
`EN_SW_OVERRIDE` control, not make `DISABLE_SW_OVERRIDE_STATUS` zero, and the
FUSE-aperture target, privilege, execution order, stream integrity, and cold
result are all unproved.

## Fresh firmware and ROM checks

The standard-library scanner was rerun over the complete retained bundle. It
covered 470 files with zero scanner errors: 434 raw/container files and 36 ELFs
whose scan was restricted to executable sections. Exact little-endian hit counts
were unchanged:

| Register literal | Hits |
|---|---:|
| `CRC_STATUS` (`0x00820070`) | 85 |
| `EN_SW_OVERRIDE` (`0x00820040`) | 184 |
| `FUSECTRL` (`0x00820000`) | 4 |
| `DISABLE_SW_OVERRIDE_STATUS` (`0x00820084`) | 0 |
| `ENABLE_FUSE_PROGRAM_STATUS` (`0x00820078`) | 0 |
| `DISABLE_FUSE_PROGRAM_STATUS` (`0x0082007c`) | 0 |
| `IFF_RECORD` (`0x00820050`) | 0 |
| `IFF_SW_FUSING` (`0x00820088`) | 0 |
| `RESENSE_DISABLE` (`0x00821058`) | 0 |

The generated scan hashes to
`7cfb63e15ad73d393c1e9f7c712ade30b94195ce66e4a8b36898c302f03a396f`;
the scanner hashes to
`02e6e566b3dcd244939d7400ee9df89b7930c0579834ff54b16b00ba0e303467`.
These are exact-byte results, not semantic-absence proof.

Fresh `envydis` passes over the target CMP FWSEC plaintext, target HULK
plaintext, and current Booter plaintext again found no direct DSOV or EN_SW
operand. The target FWSEC still has the independently validated direct
`CRC_STATUS` load at secure-code offset `0x3e87`; the other direct
`0x008200xx` operands are ordinary option/security fields already inventoried in
the main firmware report. HULK and Booter expose no direct DSOV/EN_SW literal.

The four canonical ROM condition tables were reparsed directly. Each table is
1,896 bytes, has SHA-256
`038e12f49852fb9e4596cb81d3e054ab2d005f5fe7784b545f4e72f0b1083095`,
and has the same index-147 bytes:

```text
40 00 82 00  01 00 00 00  00 00 00 00
```

The source-backed schema makes this `(read32(EN_SW_OVERRIDE) & 1) == 0`.
It is a predicate, not a write, and complete-table identity across CMP 1585,
CMP 1586, CMP 10-GB, and A100 rules it out as a product discriminator. Its
selector and gated action remain unresolved; confidence that it participates in
the target boot is only **20%**, and confidence that it creates persistence is
**5%**.

## Date-weighted community cross-check

The newest retained priority-channel material does not supply the missing
mechanism:

- Discord message `1573476663977713806`, 2026-11-20 23:14 UTC, explicitly says
  *if* persistent DSOV could be found, the stack could be tested in software.
  It is a research request, not a result.
- Message `1573276571618250753`, 2026-11-20 09:59 UTC, says second-hand that
  SBFE may flip without DSOV. It provides no raw reading or reset result and
  concerns a separable programming gate, not persistent DSOV.
- The 2026-11-19 statement that a "hardware mod" keeps an unlock persistent
  (`1572951678489985185`) is generic conversation immediately contrasting the
  temporary software unlock with permanent hardware/fuse modification. It does
  not identify a DSOV-skip fuse, register, or experiment.
- No later retained message through the export's 2026-11-22 update answers the
  persistent-DSOV request. The newer difficult-card tooling instead makes the
  mutating `EN_SW_OVERRIDE` check opt-in, which improves experiments but adds no
  persistence mechanism.

These messages have lower evidentiary weight than the native captures, ROM
bytes, and source-derived register model. Their dates are nevertheless recorded
because they are newer than several early public theories.

## Candidate closure

| Candidate | Re-audit result | Confidence |
|---|---|---:|
| Burn a still-earlier conventional "skip" fuse | None identified; obvious bypass/control, resense-disable, and secured-burn bits are already one while DSOV remains one | 92% bounded negative; 45% global absence |
| RIR repair of both DSOV aliases | Real architecture route, but not a skip; unusable from the owner `0x0923` shape | 100% arithmetic on these captures |
| DevInit condition 147 | Read predicate only; not a writer or product discriminator | 99-100% semantics/bytes |
| Debug-feature bit 6 | Proved direct consumer writes generic PCIe-magic bit 21; same path exists in A100 | 97% direct path; 5% useful-DSOV hypothesis |
| Physical IFF writes `EN_SW_OVERRIDE` before consumers | Arithmetic encoding exists; target legality/order and usefulness unproved; cannot make DSOV status zero | 8% useful outcome; 0% established safe |
| Late FWSEC/HULK/Booter/GSP repair | No authenticated-stage hook found, and these stages are after initial fuse sense | 88% bounded negative; 45% global absence |
| Non-OTP retention across true slot/AUX loss | No evidence | 0-5% |

## Why no raw-slice emulation was promoted

Falcon and RISC-V bytes can be executed only after inventing several missing
inputs: immutable-ROM entry/handoff, IMEM/DMEM placement and relocation, signature
and privilege state, mailbox values, MMIO responses, reset domains, and side
effects. Starting a secure slice at offset zero against zero-filled synthetic
MMIO would answer a model we invented, not GA100 reachability. The bounded RIR/IFF
enumeration is complete for its bitwise claims; full boot emulation is not
defensible with the retained state.

## Evidence-producing next steps

The shortest paths that could change this verdict are evidence tasks, not blind
fuse experiments:

1. recover the immutable reset/fuse-stage implementation or a cycle-accurate
   trace that orders DSOV latching against physical-IFF execution;
2. recover the selector and gated operation for condition 147;
3. capture a Goldilocks frame and test one reset domain at a time (SEC2/GSP,
   FLR, secondary-bus/PEX, warm reboot, then actual slot/AUX loss), preserving
   same-frame DSOV, CRC, row-0, controller, IFF, PLM, identity, and rail evidence;
4. obtain a disposable specimen or a verified hardware model before qualifying
   physical-IFF access to the FUSE aperture; and
5. treat a specimen with two genuinely blank RIR entries as the separate direct
   repair route, not evidence for a hidden skip predicate.

Until one of those produces reproducible evidence, "glitch once, burn an earlier
fuse, then have later boots skip DSOV population" remains **unknown and
unsupported**.

## Reproducibility

```sh
python3 -m unittest tools.tests.test_ga100_early_dsov_candidate_scan
python3 tools/ga100_early_dsov_candidate_scan.py research-evidence/170hx-ray-ai-ws-level3-v3.5.0-2026-11-23/01-level3-a.json --output /tmp/ga100-early-dsov-v35-01.json
python3 tools/ga100_firmware_register_scan.py --include-empty research-evidence/ga100-firmware-artifacts-2026-11-23 > /tmp/ga100-firmware-register-scan-addendum.json
```

The analyzer unit suite passed 3/3. Analyzer SHA-256:
`cac874ef3253e66f8cbf09b1c1b9d2eec0255bba191fc174a9eeb3c173ee0c7f`.

This addendum supplements, rather than replaces,
[`ga100-dsov-earliest-persistent-bypass-2026-11-23.md`](ga100-dsov-earliest-persistent-bypass-2026-11-23.md),
[`ga100-early-dsov-bypass-audit-2026-11-23.md`](ga100-early-dsov-bypass-audit-2026-11-23.md),
and
[`ga100-firmware-dsov-boot-chain-re-2026-11-23.md`](ga100-firmware-dsov-boot-chain-re-2026-11-23.md).
