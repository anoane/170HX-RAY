# Discord priority-channel evidence audit — 2026-11-23

## Scope, timestamp policy, and limits

This audit covers the six channels identified as high priority:

- guild `1520424135245693040`: channels `1527286633643380797`, `1528203247586902150`, and `1571932068181577919`;
- guild `1518634379604136178`: channels `1518692084729511967`, `1518695328008638516`, and `1518695289278566450`.

The export is DiscordChatExporter-style JSON. A channel file has top-level `guild`, `channel`, `dateRange`, `exportedAt`, `messageCount`, and `messages`; message records include immutable Discord `id`, ISO-8601 `timestamp`, optional `timestampEdited`, author, content, references, embeds, and attachments. Attachment URLs in this corpus point to the locally saved media. The large base snapshots were exported on 2026-11-21, while `updates/20261121-*` and `updates/20261122-*` contain later messages through 2026-11-22 23:15 UTC.

Evidence is ordered by the embedded message timestamp, not filesystem mtime or export time. Recency raises the prior probability only; it does not turn a claim, generated answer, screenshot, or unreviewed tool into proof. In particular, several posts explicitly say they were written by an LLM. Those are treated as hypotheses unless backed by raw captures, source code, repeatable tests, or multiple independent cards.

Confidence percentages below are about the proposition stated, not the honesty of an author. They are deliberately lower for single-user reports and screenshots without raw artifacts.

### Path aliases used in citations

- `CR-FUSE`: `discord-export/1520424135245693040/1571932068181577919/CMP 170hx Clean Room Discussion - Text Channels - fuses-and-glitching-for-the-brave [1571932068181577919].json`
- `CR-TECH`: `discord-export/1520424135245693040/1527286633643380797/CMP 170hx Clean Room Discussion - Text Channels - technical-only [1527286633643380797].json`
- `CU-DEV`: `discord-export/1518634379604136178/1518695328008638516/cmpunlocker - General - development-general [1518695328008638516].json`
- `CU-TEST`: `discord-export/1518634379604136178/1518695289278566450/cmpunlocker - General - testing-general [1518695289278566450].json`
- `CR-TECH-U21`: `discord-export/1520424135245693040/1527286633643380797/updates/20261121-222250/CMP 170hx Clean Room Discussion - Text Channels - technical-only [1527286633643380797] (after 2026-11-21).json`
- `CR-FUSE-U21`: `discord-export/1520424135245693040/1571932068181577919/updates/20261121-222625/CMP 170hx Clean Room Discussion - Text Channels - fuses-and-glitching-for-the-brave [1571932068181577919] (after 2026-11-21).json`
- `CU-DEV-U22`: `discord-export/1518634379604136178/1518695328008638516/updates/20261122-232724/cmpunlocker - General - development-general [1518695328008638516] (after 2026-11-22).json`

## Findings relevant to the top-priority goals

### 1. Persistent `DSOV=0`

1. **A read of `DISABLE_SW_OVERRIDE_STATUS` does not itself re-sense the physical fuse.** Zagitta reports direct observation during glitch work; Petri states that `SENSE_CTRL` also did not re-sense DSOV, matching Kate's result. This is the clearest explanation for why `SENSE_CTRL` can restore `ENABLE_FUSE_PROGRAM` while the glitched DSOV latch remains zero. **Confidence: 90% for the current powered/glitched session.** Sources: `CR-FUSE:1916`, message `1572275994755072152`, 2026-11-17 15:43:28 UTC; `CR-FUSE:2128`, message `1572278681122897931`, 2026-11-17 15:54:09 UTC; Kate's own later remark in `CU-DEV`, message `1570921189696610384`, 2026-11-13 21:59:57 UTC.

2. **No priority-channel evidence shows DSOV remaining zero across loss of auxiliary/card power.** Petri explicitly frames persistent DSOV as an unsolved goal, not a result. **Confidence: 99% that the Discord corpus contains no demonstrated cold-power persistence; 5% that a software-only cold-power-persistent method currently exists.** Source: `CR-TECH:148495`, message `1573476663977713806`, 2026-11-20 23:14:30 UTC.

3. **Operationally useful persistence is narrower:** the glitched latch appears to survive the one `SENSE_CTRL` needed to restore EFP, and host reads do not destroy it. This supports a same-power-session workflow for software experiments or burns. It does not establish survival across FLR, secondary-bus reset, GSP reset, or cold boot as separate cases; RAY should record each reset domain independently. **Confidence: 85%.** The public posts repeatedly say not to power-cycle after arming; no raw reset matrix was attached.

4. **Proposed R&D path:** treat persistent DSOV as a reset-domain experiment, not a single Boolean. Capture DSOV, CRC, PLMs, EFP, `RESENSE_DISABLE`, row-0 identity, and fuse-controller state before and after: (a) host reads, (b) `SENSE_CTRL`, (c) FLR, (d) secondary-bus reset/PEX_RST without slot power loss, (e) GSP reset, and (f) true AUX/slot power removal. A result is only “persistent” for the reset classes actually tested. Do not infer cold persistence from `SENSE_CTRL` persistence.

### 2. FF/IFF/RIR boundaries, `S=222`, and `E=511`

1. A 2026-11-17 post relays an LLM-derived model: cell-backed rows 32–221, FF beginning at 222, and IFF bounds decoded from `IFF_RECORD`; it also claims an “eight zero rows” stopping rule. The author asks the community whether this is right. **This post is a question, not validation.** `S=222` is consistent with the raw four-card captures and newer factory-row examples elsewhere in this repository, but the “eight zeros” rule is not established by the Discord evidence. **Confidence: `S=222` as the GA100 FF scan origin 90%; universal FF termination on eight zeros 25%.** Source: `CR-FUSE:1303`, message `1572232279508394005`, 2026-11-17 12:49:46 UTC.

2. A concrete 2026-11-19 capture reports two matching 512-row passes, CRC `0x55`, `IFF_RECORD=0x01fb01e8` (488–507), factory FF rows 222–302, and blanks 303–487. It also contains valid-looking non-chain-1/2 records, including a chain-0 record at row 240. The planner refused to guess. Petri's response is appropriately limited: unknown chain semantics, preserve the records, append after the last occupied row, and do not enable a GPC marked defective. **Confidence: 95% for that card's observed boundaries; 70% for “opaque append is safe” absent an independently reproduced burn log.** Sources: `CR-FUSE:4212`, message `1573074020146876617`, 2026-11-19 20:34:32 UTC; `CR-FUSE:4237`, message `1573088604593463327`, 2026-11-19 21:32:29 UTC.

3. The 512-row physical address space supports an inclusive physical maximum `E=511`; `IFF_RECORD` on the cards cited ends at 507, not 511. These are different concepts. **Confidence: 99% for physical row indices 0–511; 98% for IFF 488–507 on the observed CMP cards; low confidence that 488–507 is universal.** DaLZy explicitly says IFF normally starts at 488 but “weird cards” differ (`CR-FUSE`, messages `1573371363979173930` and `1573371416311504908`, 2026-11-20 16:16 UTC).

4. **Correct RAY model:** `S=222` should be a named architecture hypothesis/default scan origin, not a blind “first free” constant. `E=511` should mean the last physical row only. Derive `IFF_START` and `IFF_LAST` from a validated `IFF_RECORD`; find the actual last occupied FF row by scanning and classifying every row from 222 up to (but not through) the active IFF window. Preserve unknown chains as opaque. Do not stop at a short zero gap.

5. **Row invalidation:** Zagitta reports personally confirming that OR-burning a record to `0xffffffff` makes it inert, and a later rescue report says broken IFF rows were invalidated before valid FF records were appended, producing an 80-GB/126-SM working card. This is valuable but still anecdotal without before/after raw artifacts in the message. **Confidence: 85% that all-ones invalidation works for the tested FF/IFF parser; lower for every placement and failure mode.** Sources: `CR-FUSE:6356`, message `1573369905640767781`, 2026-11-20 16:10:17 UTC; `CR-FUSE:6489`, message `1573370194762531030`; `CR-FUSE:5574`, message `1573315459980337202`, 2026-11-20 12:33:56 UTC.

6. **Bit-5 and invalid-opcode descriptions conflict and must remain unresolved in RAY.** One account models the low field as a five-bit FF chain and says `0x1f` is the invalidated sentinel (`CR-TECH:116516`, message `1566808373511585803`, 2026-11-02). A later 512-row scan argues that a bit-5 canary did not change masks and therefore does not, by itself, validate the proposed parser; it leaves “bit 5 terminates the FF walk” only as a surviving alternative hypothesis (`CR-TECH:135264` and `:135328`, messages `1571826257233182813` and `1571826275402776587`, 2026-11-16). Petri later says IFF opcode `0x3f` (six bits) invalidates a record, while a forwarded earlier post calls `0x1f` the invalid opcode (`CR-TECH:140605` and `:140700`, messages `1572672311952285788` and `1572672727268065311`, 2026-11-18). These statements are not interchangeable: five-bit FF-chain invalidation, a bit-5 FF terminator, and a six-bit IFF opcode are three distinct models. **Confidence: 100% that the public descriptions contradict; insufficient evidence here to select a universal decoder.** A planner must show both candidate parses, use raw before/after hardware behavior to discriminate them, and refuse any burn whose safety depends on choosing one by assumption.

### 3. Glitch search and LLM-directed tuning

1. **There is no universal tuple.** The strongest recent field report says voltage dip, delay, and pulse width varied materially by card. It used CRC values as a search signal and found successful delays well beyond earlier 125-us sweeps, including roughly 330–360 us on hard cards. It reports intermediate CRC values `0x75`/`0x57`, `0x00` as over-glitch in its experiments, and requires DSOV=0, CRC=0x55, open CPLM, intact row 0, and a blank target row in the same frame. Because the long text is relayed from another person/agent rather than accompanied by raw telemetry, the exact “genealogy” interpretation is provisional. **Confidence: 95% that parameters are per-card and multi-dimensional; 70% for the exact CRC-neighborhood heuristic; 50% for any quoted winning tuple on another card.** Source: `CU-DEV:557471`, message `1573260216651218956`, 2026-11-20 08:54:25 UTC.

2. DaLZy's 2026-11-20 announcement says `pico-ga100vfi` gained a multi-parameter adaptive planner and expanded telemetry. That should supersede old single-axis/static recipes after source review. **Confidence: 95% that the feature exists at that dated revision; effectiveness must be established from telemetry.** Source: `CU-DEV:562615`, message `1573421743303954495`, 2026-11-20 19:36:16 UTC.

3. Hard-card reports are consistent with temperature/VRM/board dependence: some cards took 4,000–7,000 attempts, one report says adding dither immediately succeeded after hours of failure, and a later tools repo was published specifically for three difficult cards. NVVDD feedback was reportedly needed where commanded voltage differed by about 50 mV from measured voltage. **Confidence: 75% as operational anecdotes, not controlled experiments.** Sources: `discord-export/1518634379604136178/1518692084729511967/updates/20261122-100219/cmpunlocker - General - general [1518692084729511967] (after 2026-11-21).json:2812`, message `1573844481126695123`, 2026-11-21 23:36:04 UTC; `CU-TEST` update `20261122-100624`, messages `1573866684312457340` and `1573967766002606211`, 2026-11-22.

4. **RAY/telemetry recommendation:** log every attempt as an immutable record containing card identity, board/slot, PMBus baseline and measured voltage, `v_dip`, recovery voltage, delay, pulse width, gap, pulse count, temperature, PEX-reset timing, PCI reachability, DSOV, CRC, all relevant PLMs, row-0 readback, EFP, and recovery action. Search algorithms should never label DSOV=0 alone as Goldilocks.

### 4. Public-tool contradictions and dated bug reports

1. **`cmp170hx-ffcalc`: historical factory-FF omission.** Users state the first release failed to account for factory FF records; a linked issue was said to be fixed five days before 2026-11-21. This establishes a historical bug, not that the 2026-11-17 or current checkout is correct in all respects. **Confidence: 90% historical, current status requires code/test audit.** Sources: `CR-FUSE:8305`, message `1573626016109432873`; `CR-FUSE:8920`, message `1573627484325412876`, 2026-11-21.

2. **`portz3r0/pico-ga100vfi-console`: dated floorsweep-map bug.** After an A100-ID conversion, DaLZy says its TPC/GPC defective map was “completely incorrect” and the maintainer says a fix was in progress. This applies to the 2026-11-21 revision; the repository was updated again on 2026-11-23 and must be diffed before carrying the criticism forward. **Confidence: 95% for the dated revision; unknown for current HEAD.** Sources: `CR-FUSE:11178`, message `1573655541295616050`; `CR-FUSE:11314`, message `1573658733282852986`, 2026-11-21.

3. **PCIe Gen4 disagreement:** a 2026-11-22 user explicitly notes that `ga100-ff-tools` and `ffcalc` select different PCIe4 bits and that ffcalc is internally inconsistent. Another user reports dogfooding `ga100-ff-tools` successfully on three cards. This is useful field evidence for the newer tool, but not enough to bless its entire fuse model. **Confidence: 80% that the two tools disagreed at those revisions; 75% that the `ga100-ff-tools` PCIe plan worked on three cards; exact correct bits still need raw before/after proof.** Sources: `CU-DEV-U22:47`, message `1574038259066081372`; `CU-DEV-U22:72`, message `1574047586048942111`, 2026-11-22.

4. **No universal burn list:** the channel explicitly distinguishes generic planning logic from a universal literal row list. Plans must be generated from the target card's physical image and existing last-wins records. **Confidence: 99%.** Source: `CR-FUSE:2870`, message `1572331138112823389`, 2026-11-17 19:22:35 UTC.

5. **Machine-generated SW-IFF recipes are especially weak evidence.** A 2026-11-17 thread contains a detailed answer explicitly described as “written up by astra,” including claims of 122/108-SM results and specific record lists. Without the claimed logs/raw captures, it must not be promoted to validated hardware truth merely because it is newer or detailed. The initial poster's contradictory readout (noise in 488–507) could equally reflect an active SRAM overlay or a faulty reader. Treat the thread as a set of testable hypotheses.

### 5. A100 conversion and feature status

1. **Device ID and VBIOS:** a user reports burning device ID `20b5`, flashing official A100 PCIe 80-GB VBIOS `92.00.A0.00.03`, initially losing enumeration, then recovering when Above-4G decoding was re-enabled after a BIOS reset. A screenshot later shows `NVIDIA A100 80GB PCIe`, 81,920 MiB, driver 615.71.09. **Confidence: 85% that this conversion worked on that card/platform; 65% that the exact recipe generalizes.** Sources: `CR-FUSE:10819`, message `1573652531224248441`; `CR-FUSE:11003`, message `1573653681474379817`; message `1573657592604008459` and screenshot `media/7938b6bd-3adf-48e3-b7e0-1d0e6d056911-f731c4d990bc2db2.png`, 2026-11-21.

2. A later community answer says the VBIOS must match the effective device ID or the card remains in recovery mode. **Confidence: 85%, but this Discord assertion should still be tied to VBIOS parser/boot evidence in the main research documents.** Source: `discord-export/1520424135245693040/1527286633643380797/updates/20261122-232055/CMP 170hx Clean Room Discussion - Text Channels - technical-only [1527286633643380797] (after 2026-11-22).json:228`, message `1574056890382680177`, 2026-11-22.

3. **A100 VBIOS is not, by itself, an SS0/SS1 unlock.** Zagitta initially called the DEVID+VBIOS result fully unlocked (`CR-TECH:133918`, message `1571281784585322527`, 2026-11-14), corrected that claim the next day because SS0/SS1 still required work (`CR-TECH:134681`, message `1571496987642171493`, 2026-11-15), and then directly reported that both mirrors remained at CMP values after changing DEVIDA+DEVIDB and loading the A100 80-GB VBIOS (`CR-TECH:136497`, message `1571917971914367181`, 2026-11-16). **Confidence: 95% for this tested card.** Conversion planning must therefore keep identity/VBIOS, SS0, and SS1 as separate goals.

4. **ECC:** Zagitta reports native ECC without driver hacks and says injected errors were reported to the OS after opening fault-injection PLMs. This is substantially stronger than an `nvidia-smi` “ECC enabled” screenshot, but no raw injection log is attached. **Confidence: 80% for one tested configuration; exact fuse/IFF requirements remain unconfirmed here.** Source: `CR-TECH-U21:298`, message `1573757419572559984`, 2026-11-21.

5. **NVDEC/NVJPG raw negative supersedes the initial impression:** the 19:02 owner impression was explicitly untested. A later 21:25 raw API archive from the converted `20b5`/80-GiB/126-SM/Gen4-x16 configuration reports NVDEC count zero and every codec unsupported; NVJPG hardware returns `ARCH_MISMATCH` while the CUDA-hybrid path succeeds. The real H.264 decode fails, so a zero-percent `nvidia-smi` engine display is not positive evidence. **Confidence: 95% that baseline media is absent on this card; 10–20% for the superseded initial positive impression.** Sources: message `1573775561543909496`; later message `1573811596495683665`; raw archive `discord-export/1520424135245693040/1571932068181577919/media/nvmedia-test-results-pve1-2026-11-21-e3933d01012650cc.zip`, SHA-256 `cbef5cd0bf7f79db3f5c969ec3936341856af605f684c602b2a03862bc776df2`, 2026-11-21.

6. **MIG/media newer screenshots:** 2026-11-22 screenshots show a terminal creating and destroying MIG slices on a 124-SM card and prose claiming NVDEC/NVJPG/OFA execution. They do not include the underlying patch, fuse plan, raw API logs, hashes or card identity; the same discussion admits these features are absent from public tools. The later date raises review priority but cannot erase the earlier raw negative without card-state/API evidence for a distinct mechanism. **Confidence: MIG create/destroy behavior 60–70%, mechanism 5–10%; NVDEC/NVJPG/OFA claim 15–25%, mechanism below 10%.** Sources: `CU-DEV-U22:2426`, message `1574199051015159958`, attachment `media/image-402515250c10a61d.png`; `CU-DEV-U22:2532`, message `1574199539966017596`, attachment `media/image-4b6b496369343269.png`; admission near export line 2893, 2026-11-22.

7. **Possible 96-GB physical population:** Petri infers from reported active FBP06/FBP11 on stack E that at least one card may have six populated 16-GB HBM stacks. The underlying user warns that the hbmmon mapping may be wrong. This is an important hypothesis, not proof of addressable 96 GB or a typical population. **Confidence: 35%.** Source: `CR-TECH-U21:526`, message `1573811843116568597`, 2026-11-21; referenced uncertainty in base message `1573600324713717860`.

## Newly linked sources requiring source-code audit

Priority is based on date and direct relevance, not assumed correctness:

1. `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools` — published/updated 2026-11-22; difficult-card automation, dither, PMBus/NVVDD work, explicitly described as glitch/read-only. Highest priority for the glitch telemetry pipeline. Discord message `1573967766002606211`; repeated at `CU-DEV-U22:2384`, message `1574175810309595248`.
2. `https://github.com/portz3r0/pico-ga100vfi-console` — active through 2026-11-23. Review current HEAD against the 2026-11-21 floorsweep-map defect before use.
3. `https://github.com/dev-boz/cmp170hx-testsuite` — HBM step test, tensor/SM exactness, weight readback, Xid check, and HBM error mapping; useful for post-plan validation. `CR-FUSE:10423`, message `1573651333196677234`, 2026-11-21.
4. `https://github.com/Zagitta/gpu-unlock/tree/3.0.0-beta` — current software layer mentioned for ECC, lower power states, and OC. Discord claims must be checked against code and hardware results.
5. `https://github.com/matstatman/hbmmon` — useful telemetry, but the 96-GB discussion itself warns that older stack IDs/FBP pairing may be wrong. Never use it as sole memory-topology evidence.
6. `https://github.com/EthanZhangCN/cmp170hx-final-crack` — merely “flagged by my clanker” on 2026-11-18; no validation accompanied the link. Audit adversarially before executing anything. `CU-DEV`, message `1572715286291812434`.
7. `https://github.com/clee/pico-ga100vfi/tree/port/rp2040-kb2040` — an explicitly untested RP2040 port at announcement time.

## What this evidence changes in 170HX-RAY

- Distinguish physical array end (`511`), decoded IFF last, last occupied FF row, and proposed append row. Never overload them as one `E`.
- Make `222` an evidence-tagged GA100 scan origin and validate every row through the per-card IFF boundary. Preserve unknown chains instead of rejecting the entire dump or guessing their semantics.
- Record source date/revision for every decoder field and planner rule. Newer Discord reports can supersede an older claim only after code/raw evidence agrees.
- Goldilocks validation must be conjunctive and same-frame: DSOV, CRC, PLMs, controller idle, row-0 identity/readability, target-row state, and EFP/arming state. DSOV=0 with CRC=0 is not success.
- Add an explicit reset-domain DSOV experiment/report. “Survived SENSE_CTRL” must never be rendered as “persistent.”
- Keep planning and burning separate. A planner should emit unknown-record inventory, free-space proof, exact old/new semantic state, and independently recomputed expected option shadows before it can create an executable plan.
- Attach raw pre/post captures and hashes to every success claim. Screenshots and `nvidia-smi` are supporting evidence, not fuse-map proof.

## Bottom line

The newest Discord material strengthens the same-power-session DSOV latch theory, the per-card three-dimensional glitch-search model, and the need to treat unknown FF chains as opaque. It also supplies credible but still mostly anecdotal evidence for native ECC, a working `20b5` A100 conversion, and MIG/NVDEC/NVJPG. It does **not** demonstrate cold-power-persistent `DSOV=0`, a universal burn list, a universal IFF boundary, a fully validated 96-GB topology, or exact fuse fields for the newly claimed media/MIG features.
