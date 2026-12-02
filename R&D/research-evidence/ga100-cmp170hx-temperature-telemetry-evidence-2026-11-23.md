# GA100 / CMP 170HX temperature and thermal-telemetry evidence

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Date: 2026-11-23 (Europe/Rome)  
Evidence cutoff: 2026-11-24 (2026-11-24 completion addendum below)  
Scope: GA100 and CMP 170HX temperature sensors, register interfaces, firmware
paths, public-tool behavior, and dated field reports. This report does not make
an OTP, unlock, or board-temperature safety recommendation.

## Result

The GA100 register model is substantially reconstructable, but current public
software does not yet provide a complete or transactionally safe view of it.
The strongest conclusions are:

| Conclusion | Disposition | Confidence |
|---|---|---:|
| `TS_AUTO_CONTROL.AUTO_POLLING` is bit **15**, not bit 17 | Confirmed by every GA100 GPC definition | 100% |
| `matstatman/hbmmon` commit `5973587` clears bit 17 | Confirmed source defect | 100% |
| For the observed word `0x005a8834`, that defect writes `0x00588834`: auto-poll remains enabled and the interval changes from `0x005a` to `0x0058` | Exact arithmetic from the register layout | 100% |
| A correct clear of auto-poll for that word is `0x005a0834` | Exact arithmetic; not a recommendation to write it live | 100% |
| GA100 exposes eight GPC indices and three BJT indices per GPC through the thermal mux | Confirmed architecture definition and PMU code | 99% |
| The public snapshot loop tests only BJT 0 and can miss a GPC whose BJT 0 is disabled but BJT 1 or 2 is enabled | Confirmed code limitation | 100% |
| GA100 has six logical HBM thermal sites, each backed by one selected non-floorswept FBPA from a four-FBPA candidate set | Confirmed header, table, and PMU implementation | 99% for the analyzed firmware family; 80% for exact CMP production deployment |
| `hbmmap.py`'s static physical stack memberships match that six-site table | Confirmed | 99% |
| `hbmmap.py`'s letters are presentation labels, not the firmware's site ordinals | Confirmed ordering mismatch, not a physical-grouping error | 100% |
| Reading `FBPA_DATA` decodes the current latch correctly, but does not itself initiate a fresh HBM temperature transaction | Confirmed architecture behavior | 99% |
| Per-tick public HBM temperatures are guaranteed fresh | **Unresolved**; freshness depends on another firmware poller and timing | 55% |
| “GPC 0 is invalid on every 170HX” | **Not established**; the public report covers three 8-GB cards and tests BJT 0 only | 15% as a universal claim |
| “A 170HX has about ten temperature sensors” | **Unresolved wording**; several distinct logical/physical sensor classes exist, but no ten-sensor inventory accompanies the report | 25% |
| External board I2C temperature devices exist on CMP 170HX | **Unresolved**; generic driver support is not board instantiation evidence | 5% |

No exact-current live four-card thermal capture is claimed here. The root live
test record is intentionally separate so that static/recovered evidence is not
silently promoted to production-card fact.

## Evidence method and boundaries

Evidence is weighted in this order: exact live specimen capture; GA100 register
definition or implementation; reproducible raw GA100 experiment; multiple-card
report; one-card report; cross-architecture implementation; hearsay. A symbol
name or register definition establishes an interface, not that every sensor is
populated on a particular CMP board. The recovered PMU images establish the
behavior of those exact GA100 builds, not a byte-identical match to the
production firmware on the four owner cards.

Path aliases used below:

- `THERM`: `private recovered source (location withheld)`
- `CHIPLET`: `private recovered source (location withheld)`
- `FUSE`: `private recovered source (location withheld)`
- `FBPA`: `private recovered source (location withheld)`
- `FBPA_ADD`: `private recovered source (location withheld)`
- `PMU_DIS`: `research-evidence/ga100-disassembly-register-miner-2026-11-23/inputs/g_c85b6_ga100_riscv.objdump`
- `HBMMON`: `research-sources/matstatman-hbmmon`

## GA100 temperature register inventory

The machine-readable companion is
[`ga100-cmp170hx-temperature-registers-2026-11-23.tsv`](ga100-cmp170hx-temperature-registers-2026-11-23.tsv).

### Aggregate and indexed GPC temperatures

| Register | Address | Fields and interpretation | Access | Evidence |
|---|---:|---|---|---|
| `NV_THERM_TEMP_SENSOR_TSENSE` | `0x00020460` | signed fixed point bits 16:3, 1/32 °C; state 30:29; source 31 | RO | `THERM:2804-2820` |
| `...OFFSET_TSENSE` | `0x00020464` | aggregate temperature with offset | RO | `THERM:2821-2837` |
| `...CONSTANT` | `0x00020468` | software/configuration constant, not a physical sensor | RW | `THERM:2838-2853` |
| `...MAX` | `0x0002046c` | aggregate max | RO | `THERM:2854-2870` |
| `...GPU_MAX` / `...GPU_AVG` | `0x00020470` / `0x00020474` | GPU max / average | RO | `THERM:2871-2900` |
| `...GPU_OFFSET_MAX` / `...AVG` | `0x00020478` / `0x0002047c` | offset max / average | RO | `THERM:2901-2930` |
| `NV_THERM_GPC_TSENSE_INDEX` | `0x000206d4` | BJT index 3:0, legal 0..2; GPC index 19:16, legal 0..7; read-increment 30 | RW selector | `THERM:5030-5039` |
| `...RAW_CODE` | `0x000206ec` | raw ADC bits 13:0; valid 30; source 31 | RO | `THERM:5040-5047` |
| `...GPC_TSENSE_CURR` | `0x000206e0` | signed 14-bit fixed point bits 16:3; valid 30; source 31 | RO | `THERM:5080-5096` |
| `...HS_OFFSET_INDEX` / `...HS_OFFSET` | `0x000206cc` / `0x000206e4` | per-GPC/BJT hotspot-offset selector and storage | RW configuration | `THERM:5097-5117` |
| `...GPC_TSENSE_OFFSET_CURR` | `0x000206e8` | selected sensor plus configured offset | RO | `THERM:5118-5134` |

The header's encoded range is `0x3b00` through `0x12c0` in signed 14-bit
SFP9.5: -40 °C through 150 °C. The decoder in `HBMMON/hbmmap.py:94-103`
correctly checks bit 30, sign-extends bits 16:3, and divides by 32.

Override registers at `0x000206d0`, `0x000206d8`, and `0x000206dc`
(`THERM:5048-5079`) are configuration/injection controls. They are not passive
telemetry and should never be described as temperature reads.

### Snapshot interface

| Register | Address | Meaning | Evidence |
|---|---:|---|---|
| `NV_THERM_TSENSE_GLOBAL_SNAPSHOT` | `0x0002085c` | bit 0 triggers a snapshot | `THERM:5135-5138` |
| `NV_THERM_GPC_TSENSE_INDEX_SNAPSHOT` | `0x00020840` | selected GPC/BJT; same 0..7 / 0..2 bounds | `THERM:5139-5148` |
| `...GPC_TSENSE_CURR_SNAPSHOT` | `0x00020844` | selected calibrated sensor | `THERM:5149-5165` |
| `...OFFSET_CURR_SNAPSHOT` | `0x00020848` | selected sensor plus hotspot offset | `THERM:5166-5182` |
| `...GPU_MAX_SNAPSHOT` | `0x0002084c` | card-wide max, not the selected GPC value | `THERM:5183-5197` |
| `...GPU_AVG_SNAPSHOT` | `0x00020850` | card-wide average, not the selected GPC value | `THERM:5198-5212` |
| `...GPU_OFFSET_MAX_SNAPSHOT` | `0x00020854` | offset card-wide max | `THERM:5213-5227` |
| `...GPU_OFFSET_AVG_SNAPSHOT` | `0x00020858` | offset card-wide average | `THERM:5228-5242` |

`hbmmap.gpc_temps()` reads the selected current value, selected offset current,
GPU max and GPU average, but discards the last three and does not read
`0x20854` or `0x20858` (`HBMMON/hbmmap.py:123-130`). Therefore the public
output is not a complete snapshot record.

There is a high-risk notation collision: thermal `0x00020840` and the community
CTRL/fuse-window address `0x00820840` differ by `0x00800000`. They are not the
same register. Any tool or report that drops leading zeroes or the `0x800000`
distinction can turn a thermal-selector operation into an unrelated control
operation.

### Per-GPC analog controls and the exact bit-15 result

The GPC0..GPC7 blocks use a `0x100` stride. GPC4 is explicit at:

- `TSENSE = 0x0010c484`: raw ADC 13:0, raw-stream enable 16, BJT select
  23:20, powerdown 24, control/calibration/temperature-coefficient sources
  28..30, send/config trigger 31 (`CHIPLET:1097-1119`).
- `TS_ADJ = 0x0010c488`: analog calibration/configuration, not passive
  telemetry (`CHIPLET:1120-1173`).
- `RAWCODE_OVERRIDE = 0x0010c4f0`: injection control (`CHIPLET:1174-1180`).
- `TS_AUTO_CONTROL = 0x0010c4f4`: sample delay 13:0 (initial `0x0834`),
  **auto-poll enable 15:15**, polling interval 31:16 (initial `0x005a`)
  (`CHIPLET:1181-1189`).

The same `AUTO_POLLING 15:15` definition is present for all eight GPCs at
`CHIPLET:245-247,480-482,715-717,950-952,1185-1187,1420-1422,1655-1657,1890-1892`.
This is not an inference from a neighboring architecture.

### Fuse-controlled sensor population

`NV_FUSE_OPT_TS_DIS_MASK` is a 24-bit field at `0x00821004`
(`FUSE:3216-3219`). Recovered GA100 PMU code reads that field, shifts it by
`3 * gpc`, inverts it, and masks with `7` to obtain the enabled BJT mask for a
GPC (`PMU_DIS:20805-20829`). This independently agrees with the register
header's BJT index range 0..2. `NV_FUSE_STATUS_OPT_GPC` at `0x00820c1c`
provides the GPC-disable status (`FUSE:4840-4847`; `PMU_DIS:20793-20803`).

Consequences:

1. GA100 has address space and enable bits for 8 × 3 BJT sensors.
2. A specific device may have fewer enabled sensors.
3. Sampling BJT 0 alone cannot establish whether the GPC has no working
   temperature sensor.

Confidence is 99% for the GA100 architectural interpretation and
specimen-dependent for the actual mask on any owner card.

## HBM temperature path

### Transaction and encoding

`FBPA_ADD:256-304` defines HBM WIR instruction `TEMPERATURE = 0x0f`, channel
selection in bits 11:8, a seven-bit temperature in DATA bits 30:24, and an
invalid flag in bit 31. The documented logical range is 0..127 °C; the maximum
site count is six and the read timeout is 300 ms.

The broadcast I1500 registers are `INSTR=0x009a3cb4`, `MODE=0x009a3cb8`, and
`DATA=0x009a3cbc` (`FBPA:18160-18183`). FBPA0's unicast equivalents are
`0x00903cb4`, `0x00903cb8`, and `0x00903cbc` (`FBPA:36707-36730`); GA100's
FBPA stride is `0x4000`. The test-macro register is `0x00903c9c` for FBPA0,
where value `0x11` deasserts DRAM reset and WRST reset (`FBPA:36637-36648`).

Recovered PMU function `fbHBMSiteTempGet_GV10X` serializes access with a mutex,
computes `base + fbpa * 0x4000`, writes `0x11` to TEST_MACRO, writes `0x0f` to
INSTR, writes `0x08` to MODE, then reads DATA and extracts the high byte
(`PMU_DIS:16781-16839`). Therefore:

- the public high-byte decoder is correct;
- a bare DATA read is a **latch read**, not a fresh temperature conversion;
- freshness requires proof that the FB/PMU firmware has recently polled that
  FBPA; and
- directly reproducing the transaction from a host is an active, serialized
  control operation, not a passive telemetry read.

The complete context qualification is stricter than recognizing an opcode
inside SHADOW_WIR. A conservative latch decoder requires all of the following
from the same FBPA aperture:

- TEST_MACRO satisfies `(raw & ~0x0000000e) == 0x00000011`: the getter writes
  `0x11`, only read-only temperature sideband bits 3:1 may vary, and writable
  debug/WSO fields 6..29 must remain clear;
- INSTR is exactly `0x0000000f`;
- MODE is exactly `0x00000008`; and
- SHADOW_WIR is exactly `0x000000f0`, the value empirically corroborated on
  all four current cards for this latch context, rather than merely satisfying
  an opcode mask. The header defines SHADOW_WIR only as a raw word, so the
  shift/echo interpretation is corroborating evidence, not an official field
  decode.

The I1500 STATUS word exposes `BRIDGE_STATE[4:0]`. The exact state names are
`IDLE` (`0x00`), `WRITE_INSTR`, `WIR_WAIT`, `WIR_UPDATE`, `WRITE_SHIFT`,
`WRITE_UPDATE`, `WRITE_DONE`, `WRITE_WAIT_IDLE`, `WRITE_WAIT_REQ`,
`READ_CAPTURE`, `READ_CAPTURE_WAIT`, `READ_SHIFT`, `READ_DONE`,
`READ_WAIT_IDLE`, `READ_WAIT_REQ`, `WAIT_IDLE`, and `BRANCH` (`0x10`)
(`FBPA:18192-18212,36739-36759`). `IDLE` strengthens the coherence/freshness
assessment, but it is not an architected validity requirement: the recovered
temperature getter reads DATA and checks its invalid bit without polling
STATUS, and a collector reads STATUS after the stateful DATA access, where it
can legitimately observe a racing bridge transition. A non-IDLE state must be
reported and lower confidence; it must not silently be called IDLE or, by
itself, erase an otherwise context-qualified DATA value.

### Official six-site mapping and public labels

The GA100 PMU contains a 24-byte `siteIdxFbpaIdxMapping`. Its symbol is 24 bytes
at `0x10010248` in the integration Falcon build
(`.../pmu/bin/g_c85b6_ga100.nm:3059`, `...readelf:543`) and at
`0x2002e490` in the RISC-V build (`PMU_DIS:17146-17186`). The latter function
accepts a logical site 0..5, checks four candidate FBPAs, and selects the first
non-floorswept one. The constructors store that chosen FBPA for individual and
combined HBM thermal devices (`PMU_DIS:17642-17707`).

The bytes are identical in three independently packaged GA100 PMU images:

```text
00 01 04 05  02 03 08 09  06 07 0a 0b
0e 0f 12 13  0c 0d 16 17  10 11 14 15
```

They occur at integration Falcon image offset `0x58648`, development Falcon
offset `0x4ce14`, and development RISC-V offset `0x2d880`. The exact mapping is:

| Firmware site ordinal | Candidate FBPAs | FBP membership | Public static letter |
|---:|---|---|---|
| 0 | 0, 1, 4, 5 | 0, 2 | A |
| 1 | 2, 3, 8, 9 | 1, 4 | E |
| 2 | 6, 7, 10, 11 | 3, 5 | B |
| 3 | 14, 15, 18, 19 | 7, 9 | C |
| 4 | 12, 13, 22, 23 | 6, 11 | F |
| 5 | 16, 17, 20, 21 | 8, 10 | D |

Thus `HBMMON/hbmmap.py:39-46` has the correct six physical membership sets,
but its display order A,B,C,D,E,F corresponds to firmware site ordinals
0,2,3,5,1,4. Equivalently, firmware ordinal order appears in that display as
A,E,B,C,F,D. The firmware defines ordinals, not A-F names: this is a
noncanonical relabeling, not evidence that the physical membership is wrong.

The newer dynamic `derive_stacks()` groups live FBPAs by HBM `DEVICE_ID`, which
is evidence-driven, but explicitly sorts and chunks dead FBP indices in pairs
because their pairing is “not recoverable at runtime” (`HBMMON/hbmmon.py:187-224`).
That fallback is an assumption, not the authoritative six-site table. The
read-only fallback instead assumes contiguous FBP pairs and labels them `?`
(`HBMMON/hbmmon.py:227-254`). Confidence that either fallback reconstructs an
arbitrary dead topology exactly is only 35% without applying the table and
floorsweep state.

### Authoritative FBPA population rule

`NV_FUSE_STATUS_OPT_FBIO` at `0x00820c14` is the authoritative GA100
24-FBPA disable-status view: bit `n=0` means FBPA `n` is enabled and bit `n=1`
means it is disabled (`FUSE:4824-4831`). The recovered GA100 PMU reads the
24-bit field, inverts it, and tests the bit for each candidate FBPA directly;
there is no divide-by-two or inferred FBP-pair step. A logical HBM site is
enabled/populated when at least one of its four mapped candidate FBPA bits is
clear in STATUS_OPT_FBIO.

This must be kept separate from aperture response. A non-`BADF`, non-all-ones
CFG1 read at `0x00900204 + fbpa*0x4000` establishes only that the BAR aperture
responded. It does not override STATUS_OPT_FBIO and is not proof that the FBPA
is enabled; GA100 floorswept apertures can expose residual or junk CFG words.
Accordingly, schemas need distinct `aperture_responded` and `enabled` fields,
and a usable FBPA observation requires both. Confidence is 100% for the
status-register bit meaning and direct 24-bit test, and 99% for applying the
rule to the six-site table in the analyzed GA100 firmware family.

### Memory telemetry exposed by NVIDIA software

The recovered RM thermal classes include individual `HBM2_SITE` devices and an
`HBM2_COMBINED` device. The combined path builds the six selected sites and is
the permitted memory-temperature channel for SMBPBI/NVML-style consumers:

- `.../therm/dev2x/therm_device_hbm2_site.c:76,118,155,187,207-219`
- `.../therm/dev2x/therm_device_hbm2_combined.c:101,121-132`
- `.../therm/therm_pmu.c:245-303`, especially `:285-295`
- `.../inforom/inforom_bbx_temp.c:242-343`, including the note at `:328-330`
  that a floorswept HBM site can return zero

This is strong GA100 architecture evidence that `nvidia-smi` “Memory Current
Temp” is a combined HBM path, not a per-stack inventory. It does not prove the
exact aggregation operator or VBIOS thermal-object population on every CMP
specimen. Confidence: 95% for the architecture path; 80% for the exact CMP
production configuration.

## Public `hbmmon` audit

Audited commit: `59735878cd99f80be185f3449856bdb09bb56f63`, authored
2026-11-18 17:45:19 +0100, subject `gpc temps`.

### Confirmed bit-17 defect

`HBMMON/hbmmap.py:84-91` defines the right thermal addresses but sets:

```python
TS_AUTO_POLL = 1 << 17
```

`gpc_temps()` then writes `saved & ~TS_AUTO_POLL` before every shot
(`HBMMON/hbmmap.py:106-133`). The kernel-module comment repeats “bit 17” at
`HBMMON/gpcprobe.c:74-80`. The README describes clearing the autopoll bit at
`HBMMON/README.md:99-106` without naming its number.

The GA100 definition is unequivocally bit 15. For the source's observed word:

```text
saved                         0x005a8834
public mask (wrong bit 17)    0x00020000
public written value          0x00588834
correct bit-15 mask           0x00008000
correct mathematical clear    0x005a0834
```

The public operation leaves bit 15 set and changes `POLLING_INTERVAL[31:16]`
from `0x005a` to `0x0058`. Its claimed pause therefore does not occur. The
later restore normally returns the original word, but the intermediate state is
not the state documented by the tool.

### Other confirmed limitations

| Finding | Evidence | Disposition |
|---|---|---|
| No `try/finally` surrounds the save/mutate/snapshot/restore sequence | `HBMMON/hbmmap.py:118-132` | An exception after the first successful write can leave auto-control or the index changed. The outer `OSError` handler at `hbmmon.py:307-319` does not restore it. |
| BJT 0 only | index write `g << 16` at `hbmmap.py:123` | Can miss enabled BJT 1/2; contradicted as a complete GPC-sensor inventory. |
| Snapshot results discarded | `hbmmap.py:125-130` | Only selected current is returned; offset/max/avg are read and thrown away; offset max/avg omitted. |
| HBM frames read from latches on each tick | `hbmmon.py:302-305`; static collector `hbmmap.py:407-422` | Decode is valid; freshness is unproven. |
| Stack temperature is arithmetic mean over decoded FBPA latches | `hbmmon.py:367-371` | This is a UI aggregation, not the firmware's documented HBM-site semantic. |
| Default is active | `README.md:27-47,82-88`; module allowlist `gpcprobe.c:69-100` | It is not zero-write monitoring. `--read-only` is zero-write but omits identity sweep and per-GPC snapshot. |
| Probe enumerates every NVIDIA display-class PCI device | `gpcprobe.c:188-216` | No GA100/device-ID restriction before exposing the BAR mapping. |

The README's statement that all thermal writes are self-restoring is only true
on the normal path. It is false as a transactional guarantee in the presence of
an intermediate read/write error. This is separate from the bit-number defect.

## Dated CMP field evidence

Discord text is treated as a timestamped report, not as authenticated hardware
telemetry. Message IDs and original attachment metadata are retained below.

### Development and release chronology

| UTC timestamp | Channel / message | Author | Evidence | Weight |
|---|---|---|---|---|
| 2026-09-20 19:27:33.235 | `1518695328008638516` / `1551313889332043777` | matstatman | “TPC temp sensors” may exist but may be fused away. JSON `:296398-296410`. | Early hypothesis; superseded by later implementation. |
| 2026-10-02 20:13:12.058 | same / `1555674031175377038` | matstatman | After a week, no GPC-temperature success. JSON `:330013-330025`. Attached MP4 `1555674029363429507`, 16,038,648 bytes, SHA-256 `4fb8b0a0e6baf167aae84ebf74ea96f3258ed5db0e0126e311d004f52f9a21f7`. | Historical negative, not a final result. |
| 2026-10-02 21:46:28.718 | same / `1555697505268793388` | matstatman | Explicitly says hbmmon was not tested on 10-GB cards. JSON `:330644-330654`. | Strong scope boundary. |
| 2026-10-05 20:50:04.564 | general `1518692084729511967` / `1556770474695069718` | matstatman | “like 10 temp sensors.” JSON `:1381844-1381856`. | Vague report; no inventory or raw values. |
| 2026-10-06 20:43:12.262 | clean-room horde `1526999312515727360` / `1557131133240475760` | matstatman | Says the device appears to have many sensors. JSON `:96387-96402`. | Vague contemporaneous exploration. |
| 2026-11-18 16:31:51.904 | clean-room technical `1527286633643380797` / `1572650559855403130` | matstatman | Says the method may help when enabling a new or possibly defective GPC. JSON `:140457-140472`. | Intended use, not validation of defective GPCs. |
| 2026-11-18 17:10:22.905 | development-general / `1572660252896264293` | matstatman | Announces per-GPC temperatures in hbmmon. JSON `:547663-547674`. | Release evidence; source audit controls semantics. |
| 2026-11-20 15:50:20.440 | development-general / `1573364885629313066` | deced (`deced_123`) | A reported 64-GB-unlockable card displays temperatures for five “dies,” not four. JSON `:560912-560925`. Attachment `1573364885419462756`, 70,980-byte JPG, SHA-256 `7da6ec95ebc99a1b89ef8d2d0ea1df052127911b1736e5f5a601ddb54828fab5`. | One-card screenshot; it challenges a naive “one shown box = usable stack” interpretation. |

The 2026-11-20 screenshot visibly identifies device `20c2`, 74/128 SM, GPC
values in G2/G3/G4/G6/G7, blanks in G0/G1/G5, and five HBM-temperature boxes.
It does **not** by itself prove which physical dies, FBPAs, or firmware HBM site
ordinals those boxes represent.

### NVIDIA-SMI and cooling reports

| UTC timestamp | Channel / message | Author | Evidence and boundary |
|---|---|---|---|
| 2026-07-28 04:15:34.847 | general / `1531515439035711650` | Merom Green | 30-minute burn chart attachment `1531515439165866065`, 91,062-byte PNG, SHA-256 `c916655e844452b9f24ab626b50d45fff4618e5b28e5aae5c9d4d825c4aee4a3`. Follow-up `1531517943089856522` at 04:25:31.860 shows the script reading `GPU Current Temp` and `Memory Current Temp` from `nvidia-smi`. This is combined driver telemetry, not raw per-site capture. |
| 2026-08-08 10:20:56.616 | hardware `1534370835220004885` / `1535593652120846356` | robbbbbb7973 | Says memory is about 10 °C hotter and repeats an 85 °C maximum from “my clanker.” The delta is a report; the 85 °C threshold is hearsay and must not be treated as a validated limit. |
| 2026-08-29 05:22:42.539 | testing-general `1518695289278566450` / `1543128744099577937` | xanthe | Requests exact `nvidia-smi` GPU and memory temperature queries. Evidence of available fields, not their physical mapping. |
| 2026-08-30 04:08:55.998 and 04:31:17.387 | hardware / `1543472565706690600`, `1543478191899934771` | Beam | Same reported 10-GB card yields 30/49 °C, later 36/39 °C for GPU/memory; author questions software behavior. One-card observations, no controlled load or raw site data. |
| 2026-09-05 11:34:19.357 | general / `1545758978791702568` | fafinet | Reports that `nvidia-smi` exposes VRAM temperature but not hotspot. Correct as a CLI-field observation; does not prove absence of internal hotspot registers. |
| 2026-09-24 15:39:15.832 | general / `1552705989722112096` | segmond | Reports GPU 52 °C while memory reached 70 °C and recommends fan control from memory temperature. Useful operational anecdote, not a universal transfer function. |

The newer per-GPC work supersedes the September/early-October negative search,
but it does not supersede the exact bit-15 header or remove the one-BJT and
restore-path defects found in the released source.

## Wiki, X-message, and generic-driver evidence

- `cmp-wiki/pages/Hbmmon/page.md:3,7-13,17-46` is a mirror dated
  2026-11-21. It accurately notes the active kernel-module path and public
  caveats, but remains a secondary synthesis and inherits the underlying
  implementation's defects.
- `cmp-wiki/pages/Monitoring/page.md:3,11-41` catalogs the GPU and memory
  signals and community thresholds. Thresholds without a primary device
  specification remain field guidance, not authoritative GA100 limits.
- `x_msgs.txt:19` says temperature drift can move a glitch window. It has no
  author, timestamp, raw series, or controlled test and is retained only as a
  hypothesis.
- Generic RM code supports external I2C temperature IC families including
  TMP411/MAX6649/ADT7461/TMP451 (`.../therm/therm_device.c:294-300` and
  `.../therm/dev2x/therm_device_i2c_tmp411.c`). No CMP 170HX VBIOS board object,
  bus address, or live response was found. This is cross-board capability, not
  evidence that the owner cards contain those devices.
- The CUDA bandwidth sampler in `ga100_diag.cu` uses only NVML
  `NVML_TEMPERATURE_GPU`
  (`170HX-XRAY/diagnostics/ga100_diag.cu:122-125,222`). XRAY's separate
  dedicated temperature census now adds direct field-82 memory temperature,
  TemperatureV, thermal-settings, margin and threshold queries through
  `diagnostics/nvml_temperature.py`. The lightweight bandwidth sample alone is
  not a total inventory, and neither NVML surface validates hbmmon's per-GPC
  or per-site paths.

## Contradictions and corrected interpretations

| Public/community statement | Evidence conflict | Correct current interpretation |
|---|---|---|
| “Pause autopoll by clearing bit 17.” | GA100 defines auto-poll at bit 15 for GPC0..7. | Bit 17 belongs to the polling-interval field. The released code does not pause auto-poll. |
| “All writes are self-restoring.” | No `try/finally`; outer catch does not restore an intermediate successful mutation. | Normal-path restoring only. Transactional restoration is unproven and false for some error points. |
| “Every working GPC exposes a calibrated diode,” based on BJT0 sweep. | Architecture has three BJT indices and a 3-bit mask per GPC. | BJT0 validity is evidence about BJT0 only; enumerate enabled BJT mask or test 0..2. |
| “GPC0 invalid on every card measured” generalized to the SKU. | Three reported 8-GB cards, BJT0 only; 10-GB explicitly untested. | Retain as an author-scope observation, not a universal GA100/CMP fact. |
| Display A-F is the firmware site order. | PMU's ordinal table order is A,E,B,C,F,D under public names. | Static membership is right; letters/order are UI labels. |
| Per-FBPA DATA read obtains a new temperature. | PMU fresh-read function performs TEST_MACRO/INSTR/MODE writes under a mutex first. | DATA contains a decodable latch; age/owner must be established separately. |
| The five HBM boxes in a screenshot mean five usable dies/stacks. | A site selects one candidate FBPA; public UI may aggregate/group latches; reported card is only 64-GB-unlockable. | Temperature visibility and usable capacity/topology are distinct facts. |
| `0x20840` is unambiguous. | Both `0x00020840` thermal and `0x00820840` CTRL/fuse-window notation occur locally. | Always emit eight hexadecimal digits and a named register/domain. |

## Confidence ledger and remaining work

| Claim or interface | Confidence | Reason for score | Needed to raise it |
|---|---:|---|---|
| Aggregate/indexed/snapshot addresses and bit fields | 99% | Direct GA100 definitions plus matching PMU use | Vendor public programming guide or exact-current live decode |
| Auto-poll is bit 15; public bit17 is wrong | 100% | Eight repeated GA100 definitions and exact public source | Nothing material |
| Three BJTs per GPC and fuse-mask grouping | 99% | Header bounds plus independent PMU shift/mask code | Exact-current fuse-mask capture for specimen population |
| Public BJT0 blind spot | 100% | Exact source and architecture | Nothing material |
| Snapshot decoder | 99% | Exact field definition and straightforward arithmetic | Controlled injected/known-temperature test |
| Six HBM sites and mapping table | 99% analyzed builds / 80% exact production | Symbol, code, and identical bytes in three GA100 images | Hash/attestation of running CMP PMU or exact live site-selection trace |
| Static public physical group membership | 99% | Exact equality with table sets | Exact-current STATUS_OPT_FBIO/site capture |
| STATUS_OPT_FBIO direct-FBPA population rule | 100% field/test; 99% six-site application | Direct GA100 24-bit disable-status definition plus recovered PMU invert-and-test loop | Exact-current capture and correlation with the running firmware |
| Strict HBM latch-context gate | 99% for TEST_MACRO/INSTR/MODE; 95% for exact SHADOW_WIR corroboration | Getter writes exact control tuple; SHADOW_WIR is a raw-word definition with four-card empirical `0xf0` agreement | Controlled current-owner transaction trace and official SHADOW_WIR encoding |
| I1500 STATUS state decode | 100% field/enumeration; 70% freshness implication | Complete GA100 enum; getter does not poll STATUS and collector reads it after DATA | Timestamped bridge trace under controlled polling |
| Dynamic dead-pair reconstruction | 35% | Source admits pairing is unavailable and substitutes sort/chunk | Use official site table plus exact floorsweep/liveness data |
| HBM high-byte decode | 99% | Direct GA100 definition and PMU extraction | Controlled thermal response test |
| HBM latch freshness in public loop | 55% | Firmware likely polls, but tool neither initiates nor timestamps transaction | Capture INSTR/MODE/DATA sequence and update cadence under owner firmware |
| NVML/nvidia-smi memory channel is HBM2 combined | 95% architecture / 80% exact CMP | RM device and SMBPBI paths | Dump exact VBIOS thermal objects and correlate live raw sites |
| Universal GPC0 invalidity | 15% | Small BJT0-only sample | Enumerate all three BJTs and TS_DIS mask across many 8/10-GB cards |
| External I2C board sensor presence | 5% | Generic support only | Board schematic/VBIOS object/live I2C identification |

Minimum rigorous future capture:

1. Record `OPT_GPC`, `OPT_TS_DIS_MASK`, aggregate registers, all eight GPCs ×
   three BJTs, and both current and snapshot views with raw words, valid/source
   bits, monotonic timestamps, and no discarded fields.
2. If snapshot control is used, implement guard/restore with `try/finally`,
   read-back verification, a process/device lock, exact bit-15 masking, and a
   before/after audit. Do not run it concurrently with another thermal owner
   without proving arbitration.
3. Record STATUS_OPT_FBIO and all 24 FBPA apertures. Keep aperture response,
   direct per-FBPA fuse-enabled state and context qualification distinct;
   require the strict TEST_MACRO/INSTR/MODE/SHADOW_WIR tuple above before
   decoding DATA. Keep raw FBPA, firmware site ordinal, and UI label as three
   different fields.
4. Correlate NVML GPU/memory values against aggregate GPC and six-site HBM data
   during a controlled thermal ramp. A correlation is not a semantic proof,
   but it can falsify incorrect aggregation assumptions.
5. Preserve exact PCI ID, VBIOS, driver, GSP/PMU identity, fuse state, timestamp,
   and raw register values so a converted `20b5`, stock `20c2`, and glitch-state
   specimen are not conflated.

## Binary and attachment integrity

Relevant exact hashes:

- Integration GA100 PMU image:
  `51aff9cec3f0d7b9428d17d76731647b80bc7d4ce72f41e3eb69fe1c3ddf4ef4`
- Its objdump:
  `afa9bbf0c40deddd6c00196f51cfd4f15f1dbd8f796a829dfdac574e32209495`
- Its symbol table:
  `d522c6116ca5e694e33c07ff0e353f8571c7fdb6247c41106a3096bd91dff8c5`
- Development Falcon image containing the same mapping bytes:
  `58a182345fd385ce0f156a7a64609f1ef96c8e46db49d0b1c09a4fdd459ee7c6`
- Development RISC-V image containing the same mapping bytes:
  `2407761ffa595cf7f681adb92254a4fc68cbc0e7774c3ccba41a22321216a547`

The Discord attachment hashes are listed with their messages above. An
attachment establishes what was posted, not that the displayed labels or
interpretation are correct.

## 2026-11-24 completion addendum: full fixed-context census

The earlier report omitted one distinct hardware-backed endpoint and several
read-only views.  A second complete pass over the GA100 definitions, PMU/RM
implementations, four VBIOS thermal-device tables, current public projects and
the dated Discord export changes the maximum logical census to:

| Hardware-backed logical class | Architectural maximum | What the number means | Confidence |
|---|---:|---|---:|
| Distributed GPC/BJT endpoints | 24 = 8 GPC x 3 BJT | individually selectable endpoints; specimen population is fuse-dependent | 99% |
| Central SYS TSENSE | 1 | central analog sensor and converted provider | 99% functional; 95% distinct analog macro |
| GPU_SCI MINI_TSENSE | 1 | separate SCI-internal sensor configured by the examined ROMs | 99.5% |
| HBM site maxima | 6 | logical site maxima; may aggregate physical die sensors | 99.5% |
| **Maximum logical total** | **32** | not a claim of 32 physical diodes | — |

The eight aggregate provider words, 24 FBPA apertures, indexed/snapshot
readouts, SCI/THERM byte mirrors, statistics accumulators and direct analog
registers are alternate views, aliases, latches, or derived values.  They must
not be added to 32.  Floorsweeping can reduce the live GPC/BJT population; the
four exact-current owner specimens each produced 15 valid endpoints in the
preceding v4 campaign.

### Distinct GPU_SCI MINI_TSENSE

The complete fixed block is nine aligned words at `0x00118b90..0x00118bb0`:
`TS_SM`, `TS_ADJ`, `THRESH`, `FUSECTRL`, `FUSE`, `TEMP_COEFF_NOM`,
`TEMP_COEFF_FINAL`, `TS_ADC`, and `TEMPERATURE`.  The last two are:

- `0x00118bac`: raw ADC `[13:0]`, override value `[29:16]`, override-enable
  bit 31.  Override state is provenance, not validity.
- `0x00118bb0`: signed integer Celsius in `[16:8]`.  Decode
  `u=(raw>>8)&0x1ff`; if `u&0x100`, subtract `0x200`.  The word has no
  architected valid/state/source bit, so a collector must preserve validity as
  unknown rather than manufacturing `true`.

Evidence is the exact register layout (`private recovered source (location withheld)`), the PMU
conversion (`thrmgv10x.c:32-68`), an independent implementation in
`g_c85b6_ga100_riscv.objdump:17065-17140`, and the control-API description
“GPU_SCI internal thermal sensor” (`ctrl2080thermal.h:2791-2798`).  Read-only
BAR0 observation of the nine words has no documented read side effect.

The thermal-device tables in all four examined ROMs contain an active `03 00
00` GPU_SCI provider record alongside one GPU provider, HBM sites 0..5 and an
HBM-combined record.  The relevant table starts are:

- A100 80 GB `92.00.A0.00.03`: ROM offset `0x4722d`;
- CMP 170HX 10-GB comparison ROM: `0x4663d`;
- CMP 170HX `92.00.6D.00.0A`: `0x4683d`; and
- CMP 170HX `92.00.6D.00.01`: `0x4683d`.

Their header is `10 04 03 12` and the active three-byte records are `01 00 00`,
`03 00 00`, `70 00 00` through `70 05 00`, and `71 00 00`.  No active optional
external-I2C classes `0x41..0x46` occur.  This is strong population evidence
for these ROM configurations, not proof about every GA100 board ever built.

### Fixed raw, alias, configuration, and derived contexts

The following words complete safe fixed-address observation.  A read does not
turn an RW register into a new sensor and does not authorize writing it.

| Family | Exact offsets | Classification and bounded decode | Confidence |
|---|---|---|---:|
| SYS TSENSE | `0x20008,0x2000c,0x20010,0x20014,0x2001c,0x200f0,0x200f4` | central raw/config/debug context; `0x20008[13:0]` code, select `[16:15]`, override `[30:17]`; `0x200f4[13:0]` ADC, bit 15 override, bit 16 powered down | 99% fields |
| GPC direct context | `0x10c084/88/f0/f4 + g*0x100`, `g=0..7` | mux/raw ADC, adjustment, raw override, and auto-poll context for the same 24 endpoints | 99–100% |
| Indexed context | `0x206cc,0x206d0,0x206d8,0x206dc,0x206e4` | hotspot/override selectors and values, not extra endpoints | 100% fields |
| Dedicated OVERT | `0x20448` | selectable derived protection maximum; signed SFP9.5 `[30:17]` | 100% fields; 90% live semantics |
| Temperature statistics | `0x20510`, control `0x20514` | byte accumulator and enable/reset context; source, units and window unresolved | 100% fields; 65% semantics |
| SCI SMBus mirror | `0x118b80` | current byte `[7:0]`, signed offset `[15:8]`, selector bit 28; alias, not endpoint | 100% fields; 75% source/units |
| Legacy THERM aliases | `0x20400,0x2044c,0x20450` | byte presentations; `0x2044c` signed unclamped value; GA100 runtime relevance not established | 100% fields; 20–40% runtime relevance |
| Provider configuration | `0x204a0,0x204a4` | central offset and maximum-source/presentation configuration | 100% fields |
| HBM sideband | `0x900000+n*0x4000+0x3c9c`, `n=0..23` | TEST_MACRO context gate `(raw & ~0x0e)==0x11`; only RO sideband `[3:1]` may vary and has no proven Celsius meaning | 99% register/gate; unknown temperature-field conversion |

For every context object, the machine schema should use one of
`physical-endpoint`, `logical-site-maximum`, `mux-view`, `alias`, `latch`,
`aggregate`, `threshold`, `configuration`, or `derived-statistic`.  This is a
contractual guard against reporting every address as a physical sensor.

One safety correction is essential: each unicast `+0x3cbc` I1500 `DATA` port
is read-to-advance.  The main XRAY registry already classifies the 24 unicast
ports and the broadcast port this way and excludes all 25 from ordinary pure
profiles.  A thermal collector that reads `DATA` may consume/advance the WDR
stream even though it executes no `writel()`.  Therefore the earlier v4 label
“pure” established zero explicit writes, not fully passive hardware behavior.
The corrected contract must omit `DATA` by default and expose it only through
an explicitly acknowledged stateful/semantic operation. CFG1 establishes
only aperture response; STATUS_OPT_FBIO establishes direct per-FBPA enablement.
TEST_MACRO, INSTR, MODE, SHWIR, SHWDR and STATUS remain useful context; without an
acknowledged `DATA` observation, per-site Celsius must remain null rather than
being synthesized from a zero placeholder.

For an acknowledged DATA observation, the final context gate is
`(TEST_MACRO & ~0x0000000e) == 0x11`, exact INSTR `0x0f`, exact MODE `0x08`,
and empirically corroborated exact SHWIR `0x000000f0`. STATUS `BRIDGE_STATE`
is decoded by name. IDLE improves
the coherence assessment, while a non-IDLE state is retained as a confidence
downgrade rather than treated as an absolute validity failure because the
firmware getter does not poll STATUS and the later STATUS read can race.

### Discord and public-project reconciliation

The strongest GPC artifact is
`discord-export/.../1527286633643380797/media/gpc-temp-discovery-b4c69c3b23c3c5f1.md`,
forwarded by matstatman in message `1572650547696115814` on 2026-11-18 but
originally timestamped 2026-10-10.  Its register discovery is useful; its
population tables contradict one another, and its bit-17 auto-poll operation
is wrong.  The exact GA100 bit is 15.

The HBM archive
`discord-export/.../1518692084729511967/media/hbmmon-master-690380a41782c566.zip`
was posted by `catcat0458`, message `1557776623091327106`, on 2026-10-08.
The November 20 screenshot interpreted as five HBM stacks is superseded by
Petri Krohn's 2026-11-21 message `1573811843116568597`, which notes that the
older tool likely had the FBP pairing wrong.  The screenshot's support for
five physical stacks is therefore below 10%.

Current `matstatman/gpcprobe` HEAD `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b`
contains no thermal implementation.  Thermal logic is in separate `hbmmon`
HEAD `59735878cd99f80be185f3449856bdb09bb56f63`.  Statements that the ordinary
driver exposes only GPU and memory temperatures describe the public NVML/
`nvidia-smi` surface; they neither expose nor refute internal BAR0 channels.

The VRM is a separate, still-unintegrated class.  Newer VFI code identifies an
MP2888B at PMBus address `0x25` and `READ_TEMPERATURE_1` command `0x8d`, but the
candidate scales `0.125 C/LSB` and `0.1 C/LSB` remain unresolved.  Confidence
is 100% in the command's use, below 30% in a conversion for this board.  It
must remain an optional Pico/I2C raw mode, never silently folded into the GA100
BAR0 census.
