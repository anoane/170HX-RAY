# 170HX-XRAY thermal-v5 four-card evidence

> **Historical intermediate capture — superseded decoder contract.** The raw
> registers, transaction journals, source identities, Xid window and cleanup
> evidence in this directory remain immutable and useful. Its v5 decoder,
> however, treated a responding CFG1 aperture as HBM population and accepted
> an opcode-masked SHADOW_WIR without the complete TEST_MACRO context. Those
> are not authoritative population/validity rules. The corrected schema-v6
> successor uses `NV_FUSE_STATUS_OPT_FBIO` at `0x00820c14` as a direct 24-FBPA
> disable mask, keeps aperture response separate from enablement, and applies
> the strict TEST_MACRO/INSTR/MODE/SHADOW_WIR gate. Do not cite this bundle's
> HBM populated-site labels or Celsius acceptance as the final thermal result.

This directory is the exact 2026-11-24 capture from `ai-ws` for the four
driver-bound CMP 170HX devices at `0000:01:00.0`, `0000:41:00.0`,
`0000:82:00.0`, and `0000:c1:00.0`.  All four were device ID `0x20c2`,
64 GiB, PCIe Gen2 x16, idle at zero reported GPU/memory utilization.  The
Linux kernel was `6.12.116+deb13-amd64`.

The module is thermal helper 1.2.1, native-LP64 ABI 2.  The collector is
1.4.0 with schema `170hx-xray-ga100-temperature-census-v5`; the strict
orchestrator is 1.6.0.  The source files beside the captures are the exact
files used.  The module was built on `ai-ws`; its SHA-256 is
`4b8c917e61cae920b6a200d99ad06c4f512b86a10c88b041b4e898e28ef727da`.

## Transactions and validation

| Capture | Per-card MMIO journal | Result |
|---|---|---|
| initial pure | 261 reads, 0 writes, HBM DATA mask `0x00000000` | all four pass |
| semantic snapshot, no HBM DATA | 390 reads, 26 allowlisted writes, one trigger poll, DATA mask `0x00000000` | all four pass; 15/15 live GPC/BJT endpoints match population masks |
| explicitly acknowledged stateful HBM DATA + semantic snapshot | 414 reads, 26 allowlisted writes, one trigger poll, DATA mask `0x00ffffff` | all four pass; all 24 FBPA DATA ports journaled |
| final pure, after stateful observation | 261 reads, 0 writes, HBM DATA mask `0x00000000` | all four pass |

Under the then-current v5 contract, every strict-orchestrator wrapper reports
`completed`, no component failures,
an empty validation-error list, exact BDF-set verification, and verified
temporary-work cleanup.  Every selector was restored, TS_AUTO and sentinels
were unchanged, and the GPC/BJT population observed from the snapshot matched
`STATUS_OPT_GPC` and `OPT_TS_DIS_MASK` on every card.  `READINCR` was clear on
these specimens, so the skip mask was zero; the collector would otherwise
omit the dependent views and reduce the expected read count.

Before and after the run, all four cards remained 64 GiB, Gen2 x16, idle, with
0 MiB allocated.  The cumulative `NVRM: Xid` count was zero before and zero
after.  The module was unloaded and `/dev/170hx_xray_therm` was absent at the
end.  No reboot, driver unbind, reset, fuse access, OTP operation, or HBM write
was performed.

The stateful run is intentionally not called passive: each `+0x3cbc` FBPA
DATA read advances the IEEE1500 read stream.  It was separately acknowledged,
and the final pure capture demonstrated that the ordinary zero-write profile
still passed afterward.  The 26 semantic writes are exactly one snapshot
trigger, 24 snapshot selectors, and one selector restoration; no TS_AUTO or
HBM register is written.

## Provisional logical-endpoint decode (superseded for HBM population/validity)

The architectural maximum is **32 hardware-backed logical endpoints**, not a
claim of 32 physical diodes: 24 selectable GPC/BJT endpoints, one central SYS
TSENSE, one distinct GPU_SCI MINI_TSENSE, and six logical HBM-site maxima.
These four 64-GiB specimens each exposed 15 valid GPC/BJT endpoints (five
enabled GPCs x three BJTs). The v5 decoder also classified four HBM sites as
populated and B/E as unpopulated, but that classification was derived from
CFG1 aperture response rather than the authoritative STATUS_OPT_FBIO mask.
The table is retained to describe exactly what v5 emitted; its HBM labels and
Celsius acceptance are not final conclusions.

| BDF | NVML GPU / memory C | SYS TSENSE C | GPU_SCI C | enabled GPCs (15 BJTs) | live BJT range C | HBM site maxima C (`-` unpopulated) |
|---|---:|---:|---:|---|---:|---|
| `0000:01:00.0` | 32 / 47 | 31.53125 | 32 | 2, 3, 4, 6, 7 | 30.9375–32.4375 | A45 B- C47 D45 E- F46 |
| `0000:41:00.0` | 33 / 48 | 33.4375 | 35 | 1, 2, 4, 5, 7 | 32.59375–34.09375 | A47 B- C46 D47/48 E- F46 |
| `0000:82:00.0` | 31 / 47 | 30.03125 | 32 | 1, 3, 5, 6, 7 | 30.34375–31.6875 | A47 B- C47 D45 E- F46 |
| `0000:c1:00.0` | 31 / 47 | 30.375 | 31 | 1, 3, 4, 5, 6 | 29.8125–31.09375 | A45 B- C44 D46 E- F44 |

GPU_SCI exposes a signed temperature payload but no architected valid/state
bit, so those values are preserved as observed payloads rather than asserted
fresh measurements.  HBM values are logical site views and can aggregate
physical die sensors. In addition, a final HBM decode must require the direct
per-FBPA STATUS_OPT_FBIO bit to be clear and the strict context tuple:
`(TEST_MACRO & ~0x0000000e) == 0x11` (only read-only sideband bits 3:1 may
vary), INSTR `0x0f`, MODE `0x08`, and empirically corroborated SHADOW_WIR
exactly `0x000000f0`. STATUS bridge state is reported by name;
non-IDLE lowers coherence confidence but is not an absolute validity veto
because it is read after DATA and can race. The complete raw contexts, exact
per-BJT values, NVML return codes, threshold queries, and unsupported fields
remain preserved in the JSON files.

## Files

- `temperature-v5-pure-all-four.json`: initial fully passive fixed capture.
- `temperature-v5-semantic-no-hbm-all-four.json`: one global snapshot and the
  complete 8 x 3 GPC/BJT walk, without reading HBM DATA.
- `temperature-v5-semantic-stateful-hbm-all-four.json`: the separately
  acknowledged snapshot plus all 24 read-to-advance HBM DATA observations.
- `temperature-v5-post-stateful-pure-all-four.json`: final passive regression
  capture.
- `orchestrator-*.json`: independent strict validation wrappers for the first
  three profiles.
- `170hx_xray_therm.ko` and adjacent sources: exact helper build and inputs.
- `temperature_probe.py`, `xray_therm.py`, `nvml_temperature.py`, and
  `run_diagnostics.py`: exact userspace inputs.

Use `sha256sum -c SHA256SUMS` from this directory to verify the bundle.
