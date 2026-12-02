# Discord topology, floorsweep, media and archive provenance

**Evidence cutoff:** 2026-11-23 (Europe/Rome)  
**Scope:** complete local Discord export, the six priority channels, their downloaded attachments, `x_msgs.txt`, the local `cmp-wiki` mirror, and relevant local source repositories.  
**Purpose:** establish what the available evidence actually supports about GA100/CMP 170HX fuse floorsweeping, the later software/EFI/driver layer, 64/80/96-GiB and SM-count calculations, CMP-versus-A100 firmware paths, media engines, and the provenance of `CMPGlitch.zip` and `ff_message3.txt`.

This is an evidence audit, not a fuse-burn prescription. No hardware operation was performed for this audit.

## Evidence policy

The conclusions below use these grades:

| Grade | Meaning |
|---|---|
| **A — artifact-backed** | Source, patch, dump, executable output, or attachment exists locally and its hash can be checked. This proves what the artifact contains, not automatically that every hardware claim inside it is true. |
| **B — measured report** | A dated first-person hardware report, preferably with screenshot or raw output, but not independently reproduced here. |
| **C — report** | A dated text claim without a reproducible artifact. |
| **D — hypothesis/old claim** | Inference, LLM-generated explanation, or an older claim superseded by newer evidence. |

Newer evidence is weighted more heavily only when it is at least as direct and internally coherent. A newer screenshot does not outrank older reproducible source merely because it is newer. Exact Discord links use:

`https://discord.com/channels/<guild>/<channel>/<message>`

## Bottom line

| Question | Conclusion | Status |
|---|---|---|
| Are the permanent fuse floorsweep and the later software floorsweep the same operation? | No. The permanent target can remove `GPC/TPC ... DISABLE` down to each die's `... DEFECTIVE` masks, while `TPC_RECONFIG`/the GSP-derived layer can still hide additional TPCs. A pre-GSP write to `0x820a40 + 4*gpc` can lift that second layer each boot. | **Confirmed**, A/B |
| Does permanent SM enabling require more than GPC/TPC records? | Yes. xPatrik's single-card record first failed GSP boot after GPC/TPC/FBP changes; completing PES and ROP/L2 records produced 128 SM/80 GiB on that card. | **Confirmed for that card**, A/B |
| On the CMP identity/VBIOS path, do fuse-unlocked SMs enumerate? | They can, but the final count remains constrained by `TPC_RECONFIG`/GSP policy. The strongest multi-card data show native/fuse counts consistently four below the same cards with the RECONFIG override, but that is a property of those samples, not a universal “minus four” rule. | **Confirmed with scope**, A/B |
| Does CMP firmware automatically deliver Gen4 and 80-GiB geometry after fuse changes? | No general proof. On tested CMP cards, the fuses made 16 GT/s capability visible, but CMP DevInit/driver still required 80-GiB geometry programming, Gen4 PHY writes and retraining. | **Confirmed**, A/B |
| Does A100 identity plus matching A100 VBIOS give native 80 GiB and Gen4? | It did on xPatrik's card. It did not make all 128 SMs or full FMA speed native; the recorded card was 124 SM until the pre-GSP RECONFIG override. Another user's card disappeared from the bus after the device-ID/VBIOS transition. | **One-card success; not universal**, A/B |
| What are the 8-GB-card memory ceilings? | For the Hynix/`1585` 8-GiB-per-FBP layout, four usable-disabled/defective FBPs imply 64 GiB, two imply 80 GiB, and zero imply 96 GiB. This is a geometry calculation, not proof that every stack is healthy. 80 GiB has direct reports; 96 GiB was only a candidate in this export. | **Formula confirmed; 96-GiB hardware result unresolved**, A/B/C |
| When is 128 SM possible? | Eight non-defective GPCs, no defective TPCs, consistent PES/ROP support, and removal of any later RECONFIG/GSP floorsweep. One bad TPC gives 126 SM because each TPC contains two SMs. | **Formula confirmed; 128 reported on limited cards**, A/B |
| Are NVDEC and NVJPG unlocked? | A 2026-11-22 screenshot claims five NVDECs with successful decoder-session creation and NVJPG hardware encode/decode. No source, binary, raw log or reproducible mini-bench was attached. This supersedes “known impossible” as a current statement, but remains an unverified report. | **Promising report, unresolved**, B/C |
| Is NVENC unlockable on GA100? | No evidence of a GA100 NVENC engine was found. The newest media screenshot does not claim NVENC. Multiple reports say GA100 has decode hardware but no NVENC. | **No evidence; treat as physically absent**, C plus negative artifact evidence |
| Who supplied `CMPGlitch.zip`? | Discord user `._.patrik`, nickname **xPatrik**, message `1571680867695464580`, 2026-11-16 00:18:39.277 UTC, `#testing-general`. | **Confirmed byte-for-byte**, A |
| Who supplied `ff_message3.txt`? | Discord user `port00`, nickname **RazK**, attached it as `message.txt` in message `1572044176890011789`, 2026-11-17 00:22:18.939 UTC. It asks Samuel Hayden to review an analysis; it is not Samuel's endorsement. | **Confirmed byte-for-byte**, A |

## 1. Two separate compute floorsweep layers

### 1.1 Permanent fuse target versus physical ceiling

The safest supported permanent compute target is each card's own defective topology:

```text
target GPC_DISABLE       = GPC_DEFECTIVE
target TPC_DISABLE[gpc]  = TPC_DEFECTIVE[gpc]
target PES/ROP/L2 maps   = the corresponding defect-preserving values
```

The physical/non-defective SM ceiling is:

```text
SM_physical = 2 * sum(
    8 - popcount(TPC_DEFECTIVE[gpc] & 0xff)
    for gpc in 0..7
    if bit(gpc, GPC_DEFECTIVE) == 0
)
```

Each TPC contributes two SMs. Therefore:

- no defective GPC/TPC: `8 * 8 * 2 = 128` SM;
- one defective TPC: `126` SM;
- two defective TPCs: `124` SM;
- one completely defective eight-TPC GPC: subtract `16` SM before any other TPC defects.

Darkmaniac7 stated the same sum and examples in message `1572231245281239051`, 2026-11-17 12:45:39.519 UTC, thread channel `1571971769001189508`: “126 needs a die with exactly 1 bad TPC, 128 a die with none.” This was a report and derivation, not his own 128-SM result. [Discord](https://discord.com/channels/1518634379604136178/1571971769001189508/1572231245281239051)

Current source corroboration:

- `research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools/tools/vfi_snap.py:182-190` calculates the non-defective ceiling from `GPC_DEFECTIVE` and per-GPC `TPC_DEFECTIVE`, then separately calculates the live count from status registers. Commit `6d6f37dd8a099a73e042ab6e201ee7661845973b`, 2026-11-22.
- `research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py:257-270` preserves the defective masks as the permanent target and emits a separate `sm_with_reconfig_retained` prediction.

### 1.2 The later RECONFIG/GSP layer

The expected count after defect-preserving permanent fuse changes, while retaining the card's existing RECONFIG mask, is:

```text
SM_fuse_native = 2 * sum(
    8 - popcount((TPC_DEFECTIVE[gpc] | TPC_RECONFIG[gpc]) & 0xff)
    for gpc in 0..7
    if bit(gpc, GPC_DEFECTIVE) == 0
)
```

The software/pre-GSP path writes:

```text
0x820a40 + 4*gpc <- 0xff, for gpc = 0..7
```

Artifact evidence:

- `research-sources/Zagitta-gpu-unlock-3.0.0-beta/kernel/gpu_unlock/registers.h:191-193` defines `GU_SM_RECONFIG_OVR(gpc)` as `0x00820a40 + 4*gpc`.
- `.../recipes.c:312-320` writes `0xff` to all eight instances.
- `research-sources/cmpglitch-archive/CMPGlitch/cmpunlocker-a100-minimal/driver/patches/sec2-postbl-plm-ss-cfg.patch:159-168` performs the same writes in the SEC2 POSTBL window.
- `CMPGlitch/cmpunlocker-a100-minimal/README.md:16-21` reports that this changed the author's converted A100 from 124 to 128 SM.

The strongest current multi-card summary is `research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools/README.md:11-18`, commit `6d6f37d` (2026-11-22). Seven 8-GB cards produced native/fuse counts `122, 122, 120, 118, 108, 106, 120`; the same cards' reported ceilings with RECONFIG override were `126, 126, 124, 122, 112, 110, 124`. This is strong evidence that fuse floorsweeping and the volatile layer are separate.

**Important correction to `x_msgs.txt`:** lines 6-9 correctly identify the second layer and the `0x820a40` register family, but line 7 says the “-4” is “consistent across every card.” The seven-card data support a four-SM difference for those seven cards; the mechanism is mask-dependent and should not be encoded as a universal architectural constant. Line 9's two-card 126/108 claim could not be matched byte-for-byte to a Discord message in the export.

Also, `x_msgs.txt:7` is too absolute in saying a defective unit is “dead no matter what you write.” Kater explicitly stated in message `1570194984357990522`, 2026-11-11 21:54:17.083 UTC, that floorsweeping can mechanically set DISABLE to zero regardless of DEFECTIVE, but dummy HBM will not become real hardware. The safe policy remains never to enable known-defective units. [Discord](https://discord.com/channels/1520424135245693040/1527286633643380797/1570194984357990522)

### 1.3 GPC/TPC alone is incomplete

`CMPGlitch/cmp_burn.md:116-151` records a concrete failure and recovery on xPatrik's card:

1. GPC/TPC/FBP-related records were changed.
2. GSP boot failed because PES and ROP/L2 remained inconsistent.
3. PES and ROP/L2 records were added.
4. After a cold boot, the card reportedly reached 128 SM and 80 GiB and passed `memtest_vulkan`.

This is a single-card artifact-backed report, not a universal field map, but it directly contradicts planners that treat only GPC/TPC and FBP as a complete permanent unlock.

### 1.4 A current ffcalc mismatch

The newest local `cmp170hx-ffcalc` checkout is commit `22f117e0f420ef1d4a2be16eac83220006e502fa`, 2026-11-23 10:15:31 +08:00. `ffcalc/analyze.py:85-97` calculates SMs from only the target GPC and TPC masks; it does not include `TPC_RECONFIG`. Its result should therefore be labelled **physical/defect ceiling**, not expected native count after a fuse burn. Danylo Storozhev's 2026-11-21 planner explicitly keeps the two predictions separate (`ga100_ff.py:257-270`).

## 2. CMP identity/VBIOS path

The evidence supports this layered model:

```text
defect-preserving FF records
    -> hardware units become eligible
    -> CMP VBIOS / driver still uses CMP memory geometry and CMP DevInit
    -> driver/EFI work supplies 80-GiB geometry, Gen4 PHY/retrain,
       RECONFIG override, and full-speed selector overrides as needed
```

### Direct 68x report and attached patch

In `#general`:

- `1573177123018121246`, **68x** (`68x0`), 2026-11-20 03:24:14.345 UTC: “PCIe Gen 4, 80GB VRAM, 126 SMs,” with `image.png`. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1573177123018121246)
- `1573178518227918870`, 03:29:46.989 UTC: “plain old 170HX. Using a modified gpu-unlock.” [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1573178518227918870)
- `1573181310866952263`, 03:40:52.806 UTC: attached `gpu-unlock-80gb-gen4.patch`. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1573181310866952263)
- `1573189066386841641`, 04:11:41.866 UTC: confirmed he had still used voltage glitching and burned fuses. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1573189066386841641)

Attachment inventory:

| Attachment | SHA-256 | What it establishes |
|---|---|---|
| `image-ffc27ad473e7d225.png` | `3c62bc188e3b20dfc8d9b98fe4738148f885e2b3ad3401e75b8e8ad829a633f6` | Screenshot visibly shows `NVIDIA Graphics Device`, Gen4 x16 and 80.000 GiB. It does not visibly prove the stated 126-SM count. |
| `gpu-unlock-80gb-gen4-caf5c1713e95c3c2.patch` | `b6729eddf1b5efc9882a186e7fe8d0611704e14b9d10fe75228615651a0b7c12` | Changes the 8-GB geometry from `LMR 0x20b` to `0x28b`, adds Gen4 PHY writes, generation stepping and root-port retraining. Its comments state CMP DevInit skips the A100 Gen4 PL16G initialization. |

The patch is artifact evidence that 68x's CMP path was not “fuses only.” It also explains why the screenshot cannot be used to claim that CMP VBIOS natively supplies Gen4 or 80-GiB addressing.

### Newer multi-card PCIe evidence

Darkmaniac7, `#testing-general`:

- `1573945405677371405`, 2026-11-22 06:17:07.205 UTC: after a cold boot, the burned 8-GB card exposed 16-GT/s capability, but the driver stopped at Gen3; E1 PHY writes plus a retrain produced Gen4 x8 and about 12.2/13.5 GB/s. One of eight E1 attempts hung the server. [Discord](https://discord.com/channels/1518634379604136178/1518695289278566450/1573945405677371405)
- `1573967629566349323`, 07:45:25.793 UTC: with the relevant fuse gates cleared, the card advertises Gen4, but E1 PHY setup and retraining are still required on the CMP path. [Discord](https://discord.com/channels/1518634379604136178/1518695289278566450/1573967629566349323)

Danylo Storozhev's release dated 2026-11-21 reports a later eight-card run: six Gen4 x16 and two Gen4 x8; approximately 25.62/26.38 GB/s at x16 and 12.82/13.21 GB/s at x8; full-buffer comparison and a 60-second simultaneous transfer test passed without new AER/Xid, while long-duration qualification remained pending (`README.txt:88-109`, `PCIE_RUNTIME.txt:81-100`). The package archive is `53859b485a9e72b86c4c16d7504f85aeb3e32d33ce318db5f477a8ae0b22d68c`.

### xPatrik CMP results

- `1570954209644380231`, 2026-11-14 00:11:10.497 UTC: xPatrik reported 128 SM, 80 GiB and Gen4. [Discord](https://discord.com/channels/1518634379604136178/1518695328008638516/1570954209644380231)
- `1571319622911660106`, 2026-11-15 00:23:11.809 UTC: he clarified this was “with unlocker,” and also reported full speed. [Discord](https://discord.com/channels/1518634379604136178/1518695289278566450/1571319622911660106)
- `1571483195247960176`, 2026-11-15 11:13:10.493 UTC: he reported the same headline result on both BIOSes. [Discord](https://discord.com/channels/1518634379604136178/1518695289278566450/1571483195247960176)
- `1573479559758880841`, 2026-11-20 23:26:00.883 UTC: he cautioned that 128 SM was with all overclocks/BIOS overrides and he had not tested without them. [Discord](https://discord.com/channels/1518634379604136178/1518695289278566450/1573479559758880841)

These messages support the result, but contradict any claim that the CMP result was obtained without the later software layer.

## 3. A100 identity and VBIOS path

The one-card `CMPGlitch` record supports:

```text
defect-preserving FF unlock
    -> fuse device ID to 10de:20b5
    -> flash a matching signed A100 80-GB VBIOS
    -> A100 DevInit supplies native 80-GiB geometry and Gen4
    -> A100 GSP may still impose a RECONFIG floorsweep
    -> patched pre-GSP driver/EFI restores eligible extra SMs
    -> speed-select override still required for full FMA rate
```

Artifact-backed details:

- `CMPGlitch/README.md:10-15`: measured 81920 MiB, PCIe Max/Current 4/4 x16, and 26.76/26.67 GB/s on the converted card.
- `CMPGlitch/cmp_a100_conversion.md:11-31`: records A100 ID/VBIOS, native 80 GiB and native Gen4 x16.
- `...:191-208`: records native A100 GSP = 124 SM, patched pre-GSP RECONFIG = 128 SM, full FMA speed still requiring a software override, and ECC as unvalidated.
- `CMPGlitch/cmpunlocker-a100-minimal/README.md:6-38`: source-level description of the same three remaining volatile changes.
- `CMPGlitch/tests.png`, SHA-256 `f7ef403cf539075d6e8431efeda940ab85052adcb52a5053e6aefcd8cedbf569`, is a composite screenshot of the claimed measurements; it is not an independent reproduction.

### Discord chronology corrects an early overclaim

- `1571281784585322527`, Zagitta, 2026-11-14 21:52:50.449 UTC: initially said A100 ID/VBIOS was “fully unlocked without any software.” [Discord](https://discord.com/channels/1520424135245693040/1527286633643380797/1571281784585322527)
- `1571496987642171493`, 2026-11-15 12:07:58.856 UTC: corrected himself as “too hasty,” with SS0/SS1 still outstanding. [Discord](https://discord.com/channels/1520424135245693040/1527286633643380797/1571496987642171493)
- `1571538748770881570`, 14:53:55.485 UTC: reported that IFF for SS0/SS1 worked. [Discord](https://discord.com/channels/1520424135245693040/1527286633643380797/1571538748770881570)
- `1571917971914367181`, 2026-11-16 16:00:49.328 UTC: explicitly said DEVIDA/DEVIDB plus A100 80-GB VBIOS left SS0/SS1 at CMP values. [Discord](https://discord.com/channels/1520424135245693040/1527286633643380797/1571917971914367181)

An earlier in-memory A100 VBIOS test also did not unlock the stock card: Alex1997, message `1571266739184996543`, 2026-11-14 20:53:03.346 UTC. [Discord](https://discord.com/channels/1520424135245693040/1527286633643380797/1571266739184996543)

### Conversion is not proven portable

Kulak0v reported a counterexample:

- `1573652531224248441`, 2026-11-21 10:53:20.494 UTC: fuse-unlocked 74-SM/80-GiB card, then device ID `20b5` and official A100 80-GB VBIOS; card dead on the bus. [Discord](https://discord.com/channels/1520424135245693040/1571932068181577919/1573652531224248441)
- `1573653681474379817`, 10:57:54.735 UTC: said the card had run for hours at 81920 MiB/74 SM under the patched CMP driver and failed only after the identity/VBIOS steps. [Discord](https://discord.com/channels/1520424135245693040/1571932068181577919/1573653681474379817)

Later messages confirm the boot gate but do not explain the failed specimen:

- Zagitta `1574056890382680177`, 2026-11-22 13:40:07.230 UTC: VBIOS must match device ID or the card remains in recovery mode.
- meatsus `1574077355369169008`, 15:01:26.463 UTC: VBIOS is tied to device ID.

Therefore “A100 identity/VBIOS gives Gen4 and 80 GiB” is a demonstrated route on one card, not a universal migration guarantee. Host BAR allocation, complete identity/InfoROM state, ROM image, board differences, and recovery behavior remain part of the unresolved portability boundary.

## 4. Memory calculations: 64, 80 and 96 GiB

For the normal 8-GB Hynix/subsystem-`1585` layout used by the cited tools:

```text
FBP_total = 12
GiB_per_FBP = 8

current_geometry_GiB = 8 * (12 - popcount(FBP_DISABLE & 0xfff))
defect_safe_ceiling_GiB = 8 * (12 - popcount(FBP_DEFECTIVE & 0xfff))
additional_geometry_GiB = 8 * (
    popcount(FBP_DISABLE & 0xfff) - popcount(FBP_DEFECTIVE & 0xfff)
)
```

| Effective disabled/defective FBPs | Geometry ceiling |
|---:|---:|
| 4 | 64 GiB |
| 2 | 80 GiB |
| 0 | 96 GiB |

This computation is implemented in two current artifacts:

- Danylo Storozhev `ga100_ff.py:257-270`: `8 * (12 - fbp.bit_count())`; its 2026-11-21 release refuses a memory target with fewer than two defective FBPs because greater than 80 GiB was outside its validated scope.
- `cmp170hx-ffcalc/ffcalc/analyze.py:68-83`, commit dated 2026-11-23: counts usable FBP and warns when an 8-GB card exceeds the production A100 80-GiB geometry.

The FBP calculation is necessary but not sufficient. `FBPA_DISABLE`, `FBIO_DISABLE`, `ROP_L2_DISABLE`, memory range/geometry programming and actual HBM health must agree. A “96 GiB” arithmetic result is not evidence that twelve real, functioning stacks are present.

### Dated reports

- Kater `1570296587287138405`, 2026-11-12 04:38:01.109 UTC: a 96-GB-eligible card would likely show zero defective FBPs. [Discord](https://discord.com/channels/1518634379604136178/1518695328008638516/1570296587287138405)
- Kater `1570832069419073598`, 2026-11-13 16:05:49.998 UTC: typical site-E defect, rare cards with two stacks missing and therefore 64-GB maximum; CUTE claimed a zero-defect specimen, “take ... with a grain of salt.” [Discord](https://discord.com/channels/1518634379604136178/1518695328008638516/1570832069419073598)
- angrykirc `1571585802159525930`, 2026-11-15 18:00:53.887 UTC: two defective FBPs imply 80 GB. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1571585802159525930)
- Starling `1572863423673536553`, 2026-11-19 06:37:42.593 UTC: 48 dies × 2 GB = 96 GB physically, but his four defective FBPs/sixteen good FBPAs limited his own card to 64 GB. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1572863423673536553)
- domrockt2 `1570218862862143498`, 2026-11-11 23:29:10.162 UTC: explicitly labelled four-card 80-GiB and SM ceilings as estimates, not working unlocks. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1570218862862143498)

**Confirmed:** many 80-GiB reports and artifacts, including seven-card results in the current Darkmaniac7 repository.  
**Unresolved:** no live 96-GiB result with memory testing was found in the export through 2026-11-22.  
**Out of scope for this formula:** Samsung 10-GB cards and subsystem `1586`/32-GB variants; their per-FBP geometry is not the 8-GiB constant assumed above.

## 5. 128-SM evidence and its limits

### Positive reports

- xPatrik `1570954209644380231`, 2026-11-14: 128 SM / 80 GiB / Gen4.
- xPatrik `1571319622911660106`, 2026-11-15: clarified it was with unlocker.
- Zagitta `1571205026456674476`, 2026-11-14 16:47:49.885 UTC: “unlocked fully to 128 SMs,” with screenshot `image-8380cde6bf1c814a.png`, SHA-256 `3dbc958f76b29c705c5c3e07bfa570dc5839d1feb02185cb71d7cd8e2c1ea08e`. The screenshot visibly shows an A100 80-GB identity but does not itself display an SM count. [Discord](https://discord.com/channels/1518634379604136178/1518695289278566450/1571205026456674476)
- `CMPGlitch/cmp_burn.md:150-151` and `tests.png` provide the artifact-backed single-card 128-SM report.

### What may legitimately reduce 128

1. Actual GPC/TPC defects.
2. A retained `TPC_RECONFIG` mask or later GSP policy.
3. Inconsistent PES/ROP/L2 enabling, which can prevent GSP boot rather than merely subtract SMs.
4. The wrong observation point: fuse target, live status, CUDA enumeration and driver policy are different quantities.

The correct planner should report at least three numbers: current live count, native/fuse count with RECONFIG retained, and non-defective ceiling after a valid pre-GSP RECONFIG override. It must not print one “potential SM” number without naming which layer it represents.

## 6. NVENC, NVDEC and NVJPG evidence

### 6.1 Newest report: NVDEC/NVJPG, 2026-11-22

Gnasherrr posted in `#development-general`:

- `1574199051015159958`, 2026-11-22 23:05:00.966 UTC: MIG screenshot `image-402515250c10a61d.png`, SHA-256 `89ccd67eedcb0f4f650836554b68b2fde5b20307af727433d2a09c56bc7c2a40`. [Discord](https://discord.com/channels/1518634379604136178/1518695328008638516/1574199051015159958)
- `1574199078416289906`, 23:05:07.499 UTC: “mig+nvjpg+nvdec cracked it seems.” [Discord](https://discord.com/channels/1518634379604136178/1518695328008638516/1574199078416289906)
- `1574199539966017596`, 23:06:57.541 UTC: attached `image-4b6b496369343269.png`, SHA-256 `fdced92372617ef63e14a92f047c56ca0b25e10d0d088d5e4314635018ef14ac`. [Discord](https://discord.com/channels/1518634379604136178/1518695328008638516/1574199539966017596)
- `1574199552880418998` and `1574199567279325378`: “yup” / “we got them.”
- `1574200166401974365`: said this was not part of Kater's original unlock.
- Lia (`_L_`) `1574201013748113429`, 23:12:48.918 UTC: said public tools covered PCIe/NVLink/SM/memory but not these features.

The second screenshot claims:

- five NVDECs reported by `cuvidGetDecoderCaps`;
- five concurrent 1080p hardware decoder sessions successfully opened with `cuvidCreateDecoder` across H.264, HEVC, VP9, MPEG2 and JPEG;
- `nvjpegCreateEx(NVJPEG_BACKEND_HARDWARE)` returned success;
- a real 64×64 JPEG encode/decode returned success;
- OFA and MIG results as well.

**Evidence boundary:** the complete export contains only the rendered screenshot and short claims. No mini-bench source, executable, command transcript, raw log, fuse plan, host identity or repeat run was attached. Gnasherrr also stated in `1574200529549135873` that an LLM (“neon”) was used. This is a useful measured report, but not a reproducible artifact or independent confirmation.

### 6.2 Earlier A100-conversion report

Kulak0v `1573775561543909496`, 2026-11-21 19:02:13.208 UTC, said NVDEC/NVJPG were “pretty sure” working after A100 identity/VBIOS but were not tested extensively. Attachment `391cbf24-4b8f-49d2-b9aa-1f49d9213484-e15058ef75ea492a.png`, SHA-256 `61a5c38d65716470dc9dd349014e730377470d6c2ae3252c76ae18466bf35631`, only shows A100 identity/80 GiB; it does not prove decoder or JPEG execution. [Discord](https://discord.com/channels/1520424135245693040/1571932068181577919/1573775561543909496)

### 6.3 Public bench does not reproduce the screenshot test

`research-sources/kprinssu-ga100-ff-tools`, commit `594e83ddd336469aea303d466d0c1d2a1edb2d05` (2026-11-20), contains `bench/bench.cu`:

- lines 432-454 call `cuvidGetDecoderCaps`, which checks capability and engine count;
- it does not create decoder sessions or decode frames;
- it has no NVJPEG workload;
- its NVENC path does attempt to open a real encode session.

Consequently this public bench cannot independently validate Gnasherrr's claimed five concurrent decoder sessions or hardware JPEG round trip.

### 6.4 NVENC is a separate negative result

- mrpandagod `1564781366493577297`, 2026-10-27 23:22:30.004 UTC: GA100 lacks NVENC hardware. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1564781366493577297)
- `1564797526085730355`, 2026-10-28 00:26:42.751 UTC: GA100 has hardware decode but no NVENC encoder. [Discord](https://discord.com/channels/1518634379604136178/1518692084729511967/1564797526085730355)
- The 2026-11-22 “cracked” screenshot claims NVDEC and NVJPG, not NVENC.
- The public bench's real-session NVENC probe is designed to return absent on encoder-less GA100/H100 (`bench.cu:315-413`).

No contrary NVENC execution artifact was found. Do not group NVENC with the newer NVDEC/NVJPG claim.

### 6.5 Wiki status is stale after the newest report

The local wiki mirror's `Compute,_data_types_and_missing_features/page.md:242-249` says there is no NVDEC/NVJPG software path, based largely on August evidence plus a 2026-11-16 “still missing” statement. The mirror predates the 2026-11-22 screenshot. Its conclusion is historically accurate for stock/public tools at that time, but it is no longer sufficient to claim the hardware path is impossible. The current wording should be: **stock/public path absent; late private unlock report exists; reproduction pending**.

## 7. `CMPGlitch.zip` provenance

### Exact Discord source

| Field | Value |
|---|---|
| Guild | `1518634379604136178` (`cmpunlocker`) |
| Channel | `1518695289278566450` (`testing-general`) |
| Message | `1571680867695464580` |
| Timestamp | `2026-11-16T00:18:39.277+00:00` |
| Author | username `._.patrik`, nickname **xPatrik** |
| Attachment | `CMPGlitch.zip` → `media/CMPGlitch-cf7d6ba682281385.zip` |
| Size | `3,560,291` bytes |
| SHA-256 | `e395005c6f163ff858d5902b4ce8025ce80b58dc8994f5d3826608f7eced21f5` |
| Canonical link | [Discord message](https://discord.com/channels/1518634379604136178/1518695289278566450/1571680867695464580) |

The root `CMPGlitch.zip` is byte-for-byte identical to the downloaded Discord attachment. xPatrik's message says the archive contains his CMP fuse information, burn data, notes and fuse research, and explicitly warns that the docs/scripts were LLM-generated and tested on only one card.

Important internal hashes:

| File | SHA-256 |
|---|---|
| `CMPGlitch/README.md` | `b0969b2da753e93c25bd58d73a60d985b11774df4063dcdca22a882857e35fd4` |
| `CMPGlitch/cmp_burn.md` | `46431a51e57994f1b61edc779071a879c908ab141268e6590f96a29751d65841` |
| `CMPGlitch/cmp_a100_conversion.md` | `0eb090938739a6cc05ee52d42db27e015a0e24baf59428c7966f95ba0f80f151` |
| `CMPGlitch/cmpunlocker-a100-minimal/README.md` | `92303993caeba1c08cc1686323e778852cce8503122bc22ca0a60edb5e97df2c` |
| `CMPGlitch/tests.png` | `f7ef403cf539075d6e8431efeda940ab85052adcb52a5053e6aefcd8cedbf569` |

The wiki mirror independently records the same attribution, original size and original hash at `cmp-wiki/pages/CMPGlitch_fuse_research_archive/page.md:7-13,31-41`. The wiki-hosted ZIP is a modified publication copy and has a different hash; it must not be confused with the original Discord archive.

## 8. `ff_message3.txt` provenance

Root file:

```text
ff_message3.txt
size:    2,187 bytes
sha256:  7ca85220d8de760b06d53de7d2c8e19d35fd7c5be4d6e2eda7ca6ecaf2d91833
```

It is byte-for-byte identical to:

```text
discord-export/1518634379604136178/1518695289278566450/
  media/message-d867b87614512b1c.txt
```

Exact message context:

| Message | Timestamp UTC | Author | Content |
|---|---|---|---|
| `1572044150252244993` | 2026-11-17 00:22:12.588 | `port00` / **RazK** | “@Samuel Hayden would you agree with this in my case?” |
| `1572044176890011789` | 2026-11-17 00:22:18.939 | `port00` / **RazK** | attached `message.txt` (the exact `ff_message3.txt`) |
| `1572044351012348121` | 2026-11-17 00:23:00.453 | `port00` / **RazK** | asks whether moving `IFF_RECORD.start` back to 488 is possible |

Canonical attachment message: [Discord](https://discord.com/channels/1518634379604136178/1518695289278566450/1572044176890011789).

The attachment incorporates ideas from immediately preceding warnings by Samuel Hayden:

- `1572040202279714958`, 00:06:31.318: blindly using ffcalcs can brick a card;
- `1572040341685534783`, 00:07:04.555: burn only in empty space with a buffer from boot FFs;
- `1572040382600974407`, 00:07:14.310: leave a clear tail for reversions;
- `1572040555687313430`, 00:07:55.577: incorrect values consume later records to correct;
- `1572041469873619067`, 00:11:33.536: reserve room to re-disable bad SMs.

No subsequent message in the export shows Samuel endorsing RazK's attached analysis. Attribution must therefore read: **RazK's proposed analysis/question, informed by Samuel Hayden's preceding safety advice**. It must not be credited to Samuel as a reviewed or approved plan.

## 9. `x_msgs.txt` provenance and reliability

```text
x_msgs.txt
size:    4,073 bytes
sha256:  0e390056f778e16023ce33cf81df9e53f16f041f9cc4ef5575db60371bef3cc4
```

No byte-exact Discord message matching its distinctive text (“Three layers on an A100-converted GA100 die”) was found in the complete local export. Treat it as a local secondary synthesis, not as a primary Discord quotation.

Reliability by claim:

| `x_msgs.txt` claim | Assessment |
|---|---|
| Permanent floorsweep plus a later RECONFIG software layer | Strongly corroborated by source and multi-card data. |
| `0x820a40 + gpc*4 <- 0xff` in the pre-GSP/SEC2 window | Strongly corroborated by two independent local source trees. |
| xPatrik's 124→128 result | Corroborated by the exact CMPGlitch archive. |
| “-4 ... consistent across every card” | Overgeneralized; observed on a seven-card set but not an architectural invariant. |
| Physically defective units “dead no matter what you write” | Safe operational rule, but mechanically imprecise; DISABLE can be set below DEFECTIVE, while missing/dummy/bad hardware remains unusable or dangerous. |
| Two current A100 cards at 126 and 108 | Not traceable to an exact message/artifact in this export; unresolved. |

## 10. Confirmed, contradicted and unresolved conclusions

### Confirmed

1. Permanent defect-preserving floorsweep and volatile RECONFIG/GSP override are separate stages.
2. The `0x820a40 + 4*gpc` register family is used by current public source for the later SM override.
3. A permanent planner must include PES/ROP/L2 consistency, not merely GPC/TPC and FBP.
4. CMP-path 80-GiB and Gen4 results used additional geometry/PHY/retrain software; they were not fuse-only results.
5. xPatrik's A100 path gave native 80 GiB/Gen4 on one card but still needed software for 124→128 and full FMA speed.
6. For the scoped 8-GB layout, `8 * (12 - disabled_or_defective_FBP_count)` gives the geometry ceiling.
7. `CMPGlitch.zip` is xPatrik's Discord attachment; the root copy is exact.
8. `ff_message3.txt` is RazK's Discord attachment/question; it is not a Samuel Hayden-authored or endorsed answer.

### Contradicted or superseded

1. **“A100 ID/VBIOS fully unlocks everything without software.”** Retracted by its original reporter and contradicted by SS0/SS1 and 124→128 evidence.
2. **“The CMP VBIOS automatically gives 80 GiB and Gen4 once fuses are burned.”** Contradicted by the attached 68x patch and later CMP runtime results.
3. **“One SM-potential number is sufficient.”** Contradicted by native-versus-RECONFIG multi-card results.
4. **“Every fully unlocked card is exactly four SMs below fuse budget.”** Too broad; mask/policy dependent.
5. **“NVDEC/NVJPG are definitively unavailable after hardware unlock.”** Superseded by a newer private execution screenshot, although that screenshot is not yet independently reproducible.
6. **“The 2026-11-22 media screenshot proves NVENC.”** False; it does not mention or test NVENC.

### Unresolved

1. A reproducible NVDEC/NVJPG mini-bench source, binary and raw log matching the 2026-11-22 screenshot.
2. Independent confirmation of five simultaneous NVDEC sessions and hardware NVJPEG on another card.
3. A validated 96-GiB 8-GB-card specimen with full memory testing; only geometry eligibility was found.
4. A portable A100 identity/VBIOS migration procedure that explains both xPatrik's success and kulak0v's dead-on-bus failure.
5. Whether a true EFI path can perform the same pre-GSP RECONFIG override without a patched driver on every firmware/driver combination.
6. Whether all seven Darkmaniac7 cards' four-SM differences arise from the same exact `TPC_RECONFIG` mask, or from equivalent later policy; current summaries report the counts but do not publish every raw mask in the cited lines.
7. Any actual GA100 NVENC engine or execution result; none was found.

## 11. Primary local source index

| Evidence | Local path / revision |
|---|---|
| Complete cmpunlocker export | `discord-export/1518634379604136178/` |
| Priority clean-room export | `discord-export/1520424135245693040/` |
| Original CMPGlitch attachment | `discord-export/1518634379604136178/1518695289278566450/media/CMPGlitch-cf7d6ba682281385.zip` |
| Extracted exact CMPGlitch archive | `research-sources/cmpglitch-archive/CMPGlitch/` |
| RazK attachment | `discord-export/1518634379604136178/1518695289278566450/media/message-d867b87614512b1c.txt` |
| 68x patch | `discord-export/1518634379604136178/1518692084729511967/media/gpu-unlock-80gb-gen4-caf5c1713e95c3c2.patch` |
| Darkmaniac7 seven-card evidence | `research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools/`, commit `6d6f37dd8a099a73e042ab6e201ee7661845973b` |
| Current ffcalc | `research-sources/cmp170hx-ffcalc/`, commit `22f117e0f420ef1d4a2be16eac83220006e502fa` |
| Danylo Storozhev release | `research-sources/dstoro-2026-11-21-unlock-tools/`; archive SHA-256 `53859b485a9e72b86c4c16d7504f85aeb3e32d33ce318db5f477a8ae0b22d68c` |
| Zagitta gpu-unlock RECONFIG source | `research-sources/Zagitta-gpu-unlock-3.0.0-beta/` |
| Public media probe | `research-sources/kprinssu-ga100-ff-tools/`, commit `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| Wiki mirror | `cmp-wiki/`; note that its media-status page predates the 2026-11-22 report |
| Unattributed local synthesis | `x_msgs.txt`, SHA-256 `0e390056f778e16023ce33cf81df9e53f16f041f9cc4ef5575db60371bef3cc4` |

