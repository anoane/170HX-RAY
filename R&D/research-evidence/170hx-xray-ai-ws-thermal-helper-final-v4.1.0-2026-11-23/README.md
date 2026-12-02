# Four-card final fixed-helper thermal validation

Capture date: 2026-11-23 23:44–23:46 CET  
Host: `ai-ws`, Linux `6.12.116+deb13-amd64`, NVIDIA driver `615.71.09`  
Targets: four driver-bound CMP 170HX devices, all PCI ID `10de:20c2`

## Disposition

This is the final exact-current validation of XRAY's dedicated
`170hx_xray_therm` fixed-operation helper and direct ctypes NVML census on the
four owner cards. Both the standalone collector and diagnostics orchestrator
passed in pure and semantic modes. The semantic run was explicitly authorized,
the cards were at 0% reported GPU utilization, and the helper was loaded with
`allow_bound_snapshot=1`.

This run did not access a fuse controller, issue an OTP command, reset a GPU,
unbind a driver, flash firmware, or initiate an HBM IEEE1500 transaction. The
temporary helper was unloaded at the end. GDM and the inference service were
not changed. The before/after Xid files are empty.

## Exact helper and source identity

| Item | Identity |
|---|---|
| thermal helper source | `83c45041f40a6c3733716cd4a2e99751657d16e93b7b7e2294d27054a36b35a8` |
| thermal UAPI | `b01168f5ae0f87c4fb6905ac26ba0bafb0a4ebb7b63315d6578ee723abe7ba48` |
| thermal Makefile | `de65d3980e0fbe29ffb0d8eb41480927a828cc41cd92b275a54aae29c2029a8c` |
| loaded/rebuilt module | `eb1ce6045b22069acde74aac6e01854f1352b10c12b4f7d0387f51ec6224710e` |
| helper version / ABI | `1.0.0` / native LP64 ABI 1, 1,432-byte capture |
| `temperature_probe.py` | `91a2bb7d7e7b6f9c04808854495c7b820a4430241e202351114f9ec645bbcc28` |
| `xray_therm.py` | `b37c779d2793a1d8393c9f4344eb8c54509807a6cd4e00e08622f623d6296c7b` |
| `nvml_temperature.py` | `8ff9f99cf4d290c8fdf0466ce748f072bbf4681536d165dfc1c925a67fe7152d` |
| `run_diagnostics.py` | `d180ea95a2a1babc78e558580b9fc57c8ca819fdade5bffc2370785a3c2793ce` |

The forced Kbuild reproduced the loaded module hash exactly. The C ABI test
passed. Each JSON report embeds all three runtime Python component hashes;
dynamic sibling modules were compiled from the same byte buffers that were
hashed.

## Physical endpoint census

GA100 has 24 addressable GPC/BJT endpoints (8 GPCs × 3 BJTs). These cards each
have 15 valid endpoints: every one of five non-floorswept GPCs has all three
BJTs. `OPT_TS_DIS_MASK=0` and the independently read `STATUS_OPT_GPC` masks
predict exactly the 15 observed endpoints on every card.

| BDF | `STATUS_OPT_GPC` | enabled GPCs | valid BJTs | semantic GPC/BJT range |
|---|---:|---|---:|---:|
| `0000:01:00.0` | `0x23` | 2, 3, 4, 6, 7 | 15 | 30.875–32.4375 °C |
| `0000:41:00.0` | `0x49` | 1, 2, 4, 5, 7 | 15 | 32.5625–33.96875 °C |
| `0000:82:00.0` | `0x15` | 1, 3, 5, 6, 7 | 15 | 30.3125–31.5625 °C |
| `0000:c1:00.0` | `0x85` | 1, 3, 4, 5, 6 | 15 | 29.875–31.0625 °C |

The eight aggregate registers per card are configuration or derived provider,
offset, maximum, and average channels. They are not eight additional physical
sensors.

## HBM sites and views

The architecture defines six HBM thermal-site ordinals. This 64-GiB topology
has live firmware ordinals 0, 2, 3 and 5; ordinals 1 and 4 are absent. XRAY's
sequential A--F presentation calls the live set `A`, `C`, `D`, `F`; public
`hbmmap`'s historical presentation calls the same memberships `A`, `B`, `C`,
`D`. Firmware defines ordinals and candidate-FBPA membership, not letters, so
neither presentation scheme is physical authority.
Twenty-four FBPA apertures were inspected, of which 16 were live and had a
temperature-qualified current latch context. Four alias views per live site
produce those 16 values; they do not establish 16 physical sensors.

Erratum: an earlier version of this interpretive README called the XRAY letters
“canonical” and described the absent set only by those letters. The raw JSON
was not changed. This wording correction records the authoritative firmware
ordinals and memberships and the two different display-label schemes.

Observed qualified latch values were 44–48 °C. The collector required live
`INSTR=0x0f`, `MODE=0x08`, and SHWIR opcode `0x0f`. It did not trigger a fresh
HBM transaction, so the report proves current latch contents and context—not
latch age, freshness, or firmware ownership. The seven FBPA fields are
sequential/non-atomic reads.

## Direct NVML census

The direct query surface succeeded on every BDF. Field 82 returned combined
memory temperature; it is not a per-site inventory. During the retained passes
GPU temperature was 31/33/31/31 °C for `01/41/82/c1`, while field 82 was
47/48/48/47 °C in the pure pass and 47/48/48/45 °C in the later semantic pass.

- `TemperatureV(GPU)` succeeded on all four.
- `TemperatureV(GPU_MAX)` returned `NVML_ERROR_NOT_SUPPORTED`.
- `ThermalSettings(ALL)` returned one GPU-internal/GPU-target slot per card.
- Legacy thresholds returned shutdown 98, slowdown 95, memory maximum 95, and
  GPU maximum 85 °C.
- Acoustic/GPS thresholds and margin temperature were unsupported.
- Field 308 returned per-field `NVML_ERROR_INVALID_ARGUMENT`.
- Unsupported and failed values remain null with exact return codes; none are
  converted to zero.

## Transaction proof

Pure capture issued 206 MMIO reads and zero MMIO writes per card. Semantic
capture issued exactly 345 reads and 26 writes per card:

1. one write to global snapshot trigger `0x0002085c`;
2. 24 writes to selector `0x00020840`, one for every GPC/BJT pair; and
3. one mandatory selector-restore write to `0x00020840`.

All four semantic journals report trigger self-clear, snapshot completion,
entry/exit selector equality, no selector race, unchanged autopoll words,
unchanged HBM sentinels, and exact agreement between population masks and valid
endpoints. `TS_AUTO_CONTROL` was never written. The helper exposes no generic
MMIO operation.

Both top-level diagnostic artifacts finished `completed`, their temperature
component is `pass`, all four target BDFs are verified, and their strict
validator error arrays are empty.

## Artifact map and boundaries

- `pure-all.json` and `semantic-all.json`: standalone fixed-helper captures.
- `diagnostics-pure.json` and `diagnostics-semantic.json`: orchestrator captures
  with independent schema, workload, source-hash, NVML, topology, restoration,
  and write-surface validation.
- `kernel-build-runtime.txt`: forced reproducible Kbuild, ABI test, helper
  parameter, module/source hashes, load log, and Xid check.
- `environment.txt` and `final-state-and-unload.txt`: exact host/card state and
  cleanup.
- `SHA256SUMS`: complete artifact identity; empty stderr/Xid files are retained
  intentionally.

This evidence is exact for these four `20c2` cards in this session. It does not
establish a universal CMP population, a post-conversion `20b5`, a held-glitch
`2080`, external board-sensor presence, arithmetic INT4/INT8 throughput, HBM
latch freshness, or any fuse-write/OTP safety property.
