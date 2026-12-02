# Adversarial audit of `ahnguyen17/ga100-fuse-re`

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-17 (Europe/Rome)

Scope: every tracked file and every reachable Git commit in the repository, the two open GitHub
issues, the linked Kate VFI publication, and cross-checks against the recovered NVIDIA GA100/MODS
sources in `private recovered source (location withheld)`. No command was issued to GPU hardware. The hardware-facing dump
tool was reviewed statically only.

## Bottom line

This repository is useful as a **two-card raw-data snapshot and research diary**, but it is not a
safe fuse-map or programming authority. Its strongest assets are the 512-row/RIR JSON capture, the
145-row decoded CSV, the arithmetic correction for the RIR word, and the observation that the
Hynix card's FBP disable mask contains two disable-only bits. Its prose mixes those observations
with anonymous AI-generated material, missing local files, unarchived instrument logs, stale
claims, and claims that have since been disproved or narrowed.

The decisive corrections are:

1. The GA100 FF layout is `chain[4:0]`, **type bit 5**, `block[15:6]`, `data[31:16]`; it is not
   `chain[5:0]`. The repository's 145 sampled records happen to decode the same because bit 5 is
   zero in every sampled FF record.
2. Rows 222--331 are not the complete FF pool. They contain the occupied records in these two
   captures (in fact only through row 292/295). The recovered implementation proves that FF grows
   upward and IFF backward inside one descriptor-defined shared interval. These captures have zero
   rows through 487 and their first live IFF command at row 488, so row 487 is presently blank
   shared capacity for these images—not a universally typed FF or IFF row and not automatically a
   safe append slot. The exact descriptor bounds are unavailable because `ga100_f.json` is absent.
3. The repository's “three redundant expanded masks” are now identified by the published
   differential map as three **different fields**: FBIO disable at chain-1 bits 83--106, FBPA
   disable at 107--130, and ROP/L2 disable at 319--342. They happen to carry the same expanded
   mask on these cards. They are not three unexplained copies.
4. The `0x0923 -> 0x8fa7` arithmetic is correct, but it is not a SKU-wide recipe. It only reaches
   a block-39 physical row whose address is an OTP superset of the existing RIR address. Upstream
   issue #1 supplies a 20c2 negative case where block 39 is at row 294 and is unreachable.
5. Row 18 bit 8 is not functionally unknown: NVIDIA's GA100 header maps it to the primary alias of
   `OPT_GLOBAL_POISON_DIS`, with redundant row 19 bit 8 and control bits 9. Redirecting the RIR
   record discards a known poison-related repair; its complete downstream effect still requires
   the primary/redundant/control sense rule.
6. `ga100-ff-decode-report.md` incorrectly treats `0x820580` as
   `OPT_DISABLE_GEN3_SPEED`. NVIDIA's GA100 header puts `OPT_DISABLE_GEN3_SPEED` at `0x820250`;
   `0x820580` is `OPT_PCIE_BOOT_GEN3_DISABLE`.
7. `tools/fuse_rir_dump.py` contains no `CMD_WRITE` and no FUSEWDATA write, so it is non-burning
   as written. It is not “read-only by construction” in the ordinary operational sense: it opens
   `/dev/mem` read/write, mutates FUSEADDR/FUSECTRL/DEBUGCTRL, does not require controller idle
   before its first mutation, does not restore FUSEADDR/FUSECTRL, and cannot guarantee cleanup
   after process/host failure.
8. The FF append `0x420004c1` is exactly the replacement for **FBP disable only** (`0x852 ->
   0x840`). It is not a complete 80-GiB transaction. A card-specific plan also needs the FBIO,
   FBPA, ROP/L2 and any topology-dependent GPC/TPC/PES records, geometry changes, defect
   preservation, reset/replay verification, and exhaustive memory testing.

## Repository pin and inventory

- URL: <https://github.com/ahnguyen17/ga100-fuse-re>
- Audited commit: `74dfb1666e35d87c9460c99c8d209330700a5aee`
- Commit date: 2026-11-13T13:23:16-08:00
- Root tree: `3a1769672a83a634493ef0e5a26a49c3ab054653`
- Local clone: `research-sources/ga100-fuse-re`
- History: five reachable commits, one remote branch (`origin/main`), no tags, no releases, no
  submodules, no unreachable Git objects, no binary release assets.
- Tracked files: 17; approximately 124 KiB excluding `.git`.
- There is no `LICENSE`, CI definition, test suite, release, or machine-readable provenance
  manifest.

| Class | Files | Audit note |
|---|---|---|
| Current summaries | `README.md`, `FINDINGS.md`, `FINDINGS-NOV12-CORROBORATION.md`, `FIELD-DATA-GEN2-AUG-SEP.md` | Chronological diary; older false claims remain in place and later addenda do not make every cross-file statement current. |
| Raw capture | `artifacts/ga100-fuse-dump-2026-10-02.json` | Two 512-row main-array dumps plus two eight-row RIR dumps. Strongest local evidence, but no signed acquisition log or same-session option-register capture. |
| Derived table | `artifacts/ga100-ff-instructions-both-skus.csv` | Exactly matches the 145 nonzero rows selected from 222--331 in the JSON. |
| Decoder | `artifacts/ga100-ff-decode-analyze.py` | Syntax-valid but not reproducible as checked in: hard-coded `<specimen-workdir>/fuse_dump_results.json`, writes five absent outputs, and uses the wrong six-bit-chain statement. |
| Hardware tool | `tools/fuse_rir_dump.py` | No burn opcode/data write, but mutates fuse-controller MMIO and has unsafe state/cleanup assumptions. Do not run it as a production collector. |
| Analysis memos | `ga100-ff-decode-report.md`, `vram-sweep.md`, `fbp-append-80gb-path.md`, `rir-dump-verification.md`, `rir-burn-readiness-gates.md` | Useful cautions mixed with stale or superseded conclusions. Several cited scripts/results are absent. |
| Anonymous external material | four `external-*` / `fuse-bypass-*` Markdown files | Relayed AI answers with omitted sources. Treat as leads, never corroboration. The two “independent” RIR explanations appear to come from the same ecosystem and are not independent primary evidence. |

Key SHA-256 values:

- raw JSON: `39c5ff9541ed2575dbcfd898a18e85d3a9459a89ceb868d76dab908985e03216`
- decoded CSV: `5ebe102b03bfda866aa18715073a05560524234145fa54b08b176e944aed1a14`
- decoder: `54135f0633f0e5b871545557ca62c85e78f815865cc21eb034805c396b72bbe1`
- dump tool: `e6181c5d006232aef01a230cd122d55bcfa66a452cec65f18ccd269db5ab190`
- current findings: `a1ad45f702e758714dd8122e60b3ffda280c04b30c7d79279c37dbacd06cbda6`
- November corroboration: `571687b6634ff640ca482cafedfe4159f88c7e6bb38bd040b3c8952320444884`

The repository has two open issues that are not present in the clone and materially change its
interpretation:

- [Issue #1: per-die RIR reachability negative case](https://github.com/ahnguyen17/ga100-fuse-re/issues/1)
- [Issue #2: request for missing duplicate-target/append evidence](https://github.com/ahnguyen17/ga100-fuse-re/issues/2)

No maintainer reply or commit resolves either issue at the audited HEAD.

## Evidence hierarchy used for confidence scores

The percentages below are engineering confidence, not statistical probabilities.

- 99--100: exact arithmetic or directly stated by recovered GA100 NVIDIA source and consistent
  with the capture.
- 90--98: multiple independent observations, or a differential FF map plus a successful
  hardware result, but no official GA100 fuse descriptor.
- 70--89: credible single-source empirical mapping or narrative measurement without the raw log.
- 40--69: plausible inference with confounders or missing primary artifacts.
- 1--39: weak hypothesis, architecture transplant, or overbroad negative claim.
- 0: contradicted by primary evidence.

Primary cross-check files include:

- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- [Kate's executed GA100 VFI report](https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/)

## Reproduction and consistency tests

All tests were offline.

| Test | Result |
|---|---|
| Parse both JSON cards | Pass: exactly 512 main rows (0--511) and eight RIR rows each. |
| Reconcile CSV to JSON | Pass: all 145 CSV records exactly equal their source physical rows and re-encode under the correct 5/1/10/16 split. |
| Python syntax | Pass for both Python files. |
| Run checked-in decoder as documented | Fail: `FileNotFoundError` for `<specimen-workdir>/fuse_dump_results.json`. |
| Recreate the decoder's missing generated artifacts | Pass after changing only its hard-coded input/output paths to a temporary directory. It produced `scores.json` (522 lines, SHA-256 `4f2658c434c295bcd46e87bc6377177d77d8787a45ff209e015bcc4e7b09a2d2`), `instructions.json` (1,165 lines, `7b90455b21a826ce450d4ee04d54c1f2b5c9933bf75135f94e089dc5aee4a9b5`), `decoded-map.md` (78 lines, `01423ae0f4f6b4eeff55535c3d6e5a42aa465f3d370bee56786fa3e6ad4cd286`), and `field-matches.json` (61 lines, `4f41cbc657bb6ba258844688676647050962d1a83c458fe1bbd10587f54e3721`). The regenerated `instructions.csv` exactly matches the tracked CSV (`5ebe102b...`). These outputs reproduce the author's heuristic; they do not validate it. In particular, the 88.04 score ties the selected six-bit-chain model with a truncated seven-bit-offset model. |
| Recreate cited `vram_sweep.py`/results verbatim | Impossible from the repository: neither the script nor result JSON is tracked or present in history. An independent exhaustive sweep of all 2,048 OTP-reachable supersets of the captured `0x0923` entry, replaying source rows 222--487 in ascending order, produced zero changes and zero orphanings for logical `(chain 1, block 19)`; physical row 280 had zero reachable targets. This result is conditional on that row interval and the NVIDIA replay semantics. The proposed `0x8fa7` instead removes `(chain 2, block 39)` while leaving block 47 at `0x0059`. |
| FBP append arithmetic | Pass: `0x420004c1` = chain 1, block 19, data `0x4200`; bits 3--14 decode `0x840`, versus old `0x4290 -> 0x852`. |
| RIR arithmetic | Pass: `0x0923 OR 0x8684 = 0x8fa7`; newly set record bits are `[2,7,9,10,15]`; address is 9193 = row 287 bit 9. The circulated six-bit list yields `0x3de7` = row 123 bit 25. |
| Captured occupied FF frontier | GPU2: 71 nonzero records, last row 292, next contiguous blank 293. GPU3: 74, last 295, next 296. |
| Captured FF/IFF transition | First non-all-one row with type bit 5 set is row 488 on both cards; rows 332--487 are all zero. |
| Hardware-facing execution | Not run. Static audit only. |

“Lossless re-encode of 145 records” is not semantic validation by itself: any non-overlapping
bit partition can be decoded and reassembled losslessly. The recovered NVIDIA encoder, not that
round trip or the repository's 88-point heuristic, establishes the layout.

## Record/controller claims

| Claim or field | Correct interpretation | Confidence | Sources and score reasoning |
|---|---|---:|---|
| Main macro size | 512 x 32-bit rows | 99% | GA100 factory creates a 512-row accessor; FUSEADDR is nine bits; both captures contain rows 0--511. One point withheld because the public header describes addressability, not macro physical design. |
| FF data | word bits 31--16 | 100% | Exact NVIDIA `FFRecord` masks/encoder plus all captured records. |
| FF block offset | word bits 15--6, 10 bits | 100% | Exact NVIDIA `offsetMask=0xffc0`, `offsetLsb=6`. |
| FF/IFF type | word bit 5; 0=FF | 100% | Exact NVIDIA `typeBit=5`; decoder stops at first valid set type bit. |
| FF chain ID | word bits 4--0, not 5--0 | 100% | Exact NVIDIA `chainIdMask=0x1f`. The repository statement is wrong even though its sample values are unaffected. |
| Null record | chain 0 | 99% | NVIDIA encoder explicitly defines and skips it. |
| Invalid FF record | chain `0x1f`; physical all-one row also ignored | 99% | NVIDIA encoder explicit. Repository decoder does not implement this general case. |
| Replay precedence | ascending physical replay; later same chain/block replaces earlier | 99% | NVIDIA decoder assignment order and encoder reverse-search, plus Kate's executed replacement burn. |
| FF start at row 222 on this family | Likely correct | 96% | Both captures and Kate agree; missing `ga100_f.json` prevents an official descriptor check. |
| “FF pool rows 222--331” | False as pool boundary; true only as the repository's arbitrary scan window | 5% / 100% | The captures contain occupied FF only through 292/295, blanks through 487 and IFF from 488; Kate reports the wider FF range. |
| Exact last allocatable FF row on an arbitrary image | Unresolved without that image, descriptor and reserve/collision proof | 0% portable endpoint; 100% retained row state | FF grows upward and IFF backward in a shared interval. The retained images show row 487 zero and the first live IFF at 488, but that does not make 487 a universal endpoint or safe allocation. |
| IFF suffix starts at row 488 in these captures | Correct for these images | 100% | Raw rows and type bit. This is not proof every GA100 image starts IFF there. |
| RIR macro size | Eight 32-bit rows / sixteen 16-bit entries on GA100 | 99% | NVIDIA `private recovered source::GetNumFuseRows(GA100)=8`, raw captures, and poison helper. |
| GA100 RIR entry layout | bits 15--2 linear absolute bit address, bit1 data, bit0 enable | 99% | NVIDIA GA100 poison-record construction says this explicitly. Do not substitute the older generic scrambled `private recovered source`. |
| `0xffff` RIR entry | Invalidated/spent | 98% | NVIDIA invalidation routine writes exactly `0xffff`; all-one entries are not reusable under OTP. |
| Hynix RIR inventory in supplied capture | Fifteen `0xffff`, one `0x0923` | 100% | Direct raw JSON. Do not generalize to every 8GB card without a per-card read. |
| Samsung RIR inventory in supplied capture | Sixteen zero entries | 100% | Direct raw JSON. Do not generalize to every 10GB card. |
| `0x0923` target | row 18 bit 8, force 1, enabled | 100% | Exact linear decode and raw substituted value. |
| Functional identity of row18 bit8 | Primary alias of `OPT_GLOBAL_POISON_DIS`; row19 bit8 is redundant; bits9 are controls | 99% | Explicit GA100 `private recovered source (location withheld)` aliases and NVIDIA `private recovered source (location withheld)` poison comment. Full sense-combine behavior is separate. |
| `0x0923 -> 0x8fa7` arithmetic | Correct | 100% | Exact bit arithmetic. This validates a target word, not a programming procedure or universal applicability. |
| Universal 8GB use of `0x8fa7` | False | 0% | Physical FF row placement varies. Issue #1 gives block39 at unreachable row294 on another 20c2. |
| FUSECTRL/ADDR/RDATA/WDATA/DEBUG addresses | `0x820000/04/08/0c/60` | 100% | GA100 hardware header. |
| Dump tool cannot intentionally burn as checked in | Correct: no WDATA or CMD_WRITE code path | 98% | Static audit. Two points withheld for arbitrary MMIO risk and lack of a capability sandbox. |
| Dump tool is operationally “read-only by construction” | Overstated | 20% | It performs controller and DEBUGCTRL writes through `/dev/mem` O_RDWR and lacks robust preflight/restore/concurrency handling. |
| `fuse_rir_dump.py --help` is safe/help-only | False | 0% | There is no argument parser or `sys.argv` handling. `--help` is ignored and normal `main()` runs: it probes both hard-coded BDFs, and if a device is present opens `/dev/mem` O_RDWR and writes FUSEADDR, FUSECTRL, and DEBUGCTRL; it then overwrites `~/fuse_dump_results.json` even if both probes fail. This was established statically; the command was deliberately not executed on hardware. |

## Logical fuse/option field audit

These are **logical FF chain positions**, not physical row numbers. Physical row placement and the
append frontier are per die.

| Field | Best current GA100 location | Confidence | Evidence and limitation |
|---|---|---:|---|
| `OPT_FBIO_DISABLE` | chain 1 bits 83--106 (24 bits) | 95% | Kate differential map; repository capture decodes `0xc0330c`/`0x000c30`, matching effective-mask narratives. No official descriptor. |
| `OPT_FBPA_DISABLE` | chain 1 bits 107--130 (24 bits) | 95% | Same evidence. It is a distinct field, not an unexplained duplicate. |
| `OPT_GPC_DISABLE` | chain 1 bits 131--138 (8 bits) | 97% | Two-card raw correlation (`0x23`), Kate map, and correct header width. |
| `OPT_TPC_GPC0..7_DISABLE` | chain 1 bits `187+8i .. 194+8i` | 93% | Kate differential map and successful compute unlock context; repository itself does not provide same-session TPC shadows. |
| `OPT_PES_DISABLE` | chain 1 bits 251--274 (24 bits) | 91% | Kate differential map; no official descriptor or field intervention in this repo. |
| `OPT_FBP_DISABLE` | chain 1 bits 307--318 (12 bits), beginning block19 bit3 | 98% | Raw two-card correlation, Kate differential map, and executed replacement from `0x852` to `0x840`. |
| `OPT_ROP_L2_DISABLE` | chain 1 bits 319--342 (24 bits) | 95% | Kate map plus raw expanded-mask value. Distinct consumer from FBIO/FBPA. |
| `OPT_NVLINK_DISABLE` | chain 1 bits 368--370 (3 bits) | 94% | Kate map and GA100 header width. This is three IOCTRL-group disables, not twelve individual link bits. Functional NVLink also needs board/ROM work. |
| `OPT_SYS_PIPE_DISABLE` | chain 1 bits 372--379 (8 bits) | 88% | Kate map and plausible MIG relationship; MIG was not specifically tested in the publication. |
| `OPT_PCIE_DEVIDA` | chain 2 bits 593--608 (blocks37--38) | 98% | Exact 20c2/2082 extraction in two captures and Kate map. |
| `OPT_PCIE_DEVIDB` | chain 2 bits 609--624 (blocks38--39) | 96% | Exact extraction (20c2 on both captures) and Kate map; fewer differentiating samples. |
| `OPT_DISABLE_GEN3_SPEED` field | chain 2 block39, exact bit unresolved between bit1 and bit9 | 87% field / 35% exact bit | Kate explicitly leaves the bit unresolved. Removing the entire block is broader than clearing one field. Repository assertions that the whole block is safe are unsupported. |
| `OPT_PCIE_MAGIC_BITS_D[25]` (Gen4 disable) | chain 2 block47 bit3 | 97% | Kate differential map/hardware outcome plus GA100 header identifying option bit25 as Gen4 disable. |
| `OPT_PCIE_BOOT_GEN23_DISABLE` | chain 2 block49 bit6 | 96% | Kate map and header. |
| `OPT_PCIE_BOOT_GEN3_DISABLE` | chain 2 block49 bit7 | 96% | Kate map and header. Do not confuse its option address `0x820580` with `OPT_DISABLE_GEN3_SPEED` at `0x820250`. |
| `OPT_FBP_DEFECTIVE` conventional source | primary row26 bits27--16, redundant row27 bits27--16 | 100% | Explicit GA100 header and raw values `0x840`/`0x024`. |
| ECC conventional source | rows6/7 bit28, control bit29 | 99% | Explicit GA100 header. The repository does not reconstruct this field or its downstream feature gates. |
| `OPT_SW_SMC_DISABLE` conventional source | rows14/15 bit11, control bit12 | 99% | Explicit GA100 header. This is a MIG-related candidate, not proof that clearing it alone enables MIG. |
| Chain 1 name “TOP_FS” | Descriptive hypothesis | 65% | Field contents are overwhelmingly floorsweep-related, but no GA100 descriptor supplies the name. |
| Chain 2 name “CHIPLET_LOGIC” | Descriptive hypothesis | 45% | Mixed identity/PCIe/config fields fit the label, but it is anonymous-source terminology. |
| Chains 10/25/26 are “RAMREPAIR” and contain RIR records | Unsupported/likely conflated | 15% | RIR is a separate eight-row macro. No authoritative mapping ties these FF chains to RIR. Do-not-modify may be prudent, but the semantic claim is not established. |
| “Hynix has only chains 1/2” | True only for the one supplied Hynix capture | 100% local / 0% SKU-wide | Issue #1 reports a Hynix-family 20c2 with chains 17/13/8. |

## Unlock-related claims

| Claim | Confidence | Reasoning |
|---|---:|---|
| `0x420004c1` changes the supplied Hynix FBP disable field `0x852 -> 0x840` | 100% | Exact record and field arithmetic; reproduced offline. |
| That one word is a complete 80-GiB recipe | 0% | It changes only FBP disable. The repository itself later calls it incomplete; Kate's map identifies separate FBIO/FBPA/ROP-L2 fields and her process tailors all disable records. |
| The supplied card has two disable-only FBPs (1,4) versus defective FBPs (6,11) | 93% | Disable value is strongly mapped and defective aliases are official. “Defective” is a factory classification, not physical proof of total cell death. |
| Capacity arithmetic 64 + four 4-GiB FBPAs = 80 GiB | 100% | Exact arithmetic, conditional on 4 GiB per live FBPA and successful training. |
| This exact unburned card will operate as a reliable 80-GiB device | 60% | Other 8GB cards have succeeded, but this card was never burned in the repository and no full retained-pattern/thermal/workload evidence exists for it. |
| “80 GiB confirmed” in the October repo | 45% at publication; 90% family-level after Kate | The October repository had only a paper model, so “confirmed” was overstated at that date. Kate later demonstrated 80-GiB cards and full-memory tests, but per-die defects remain decisive. |
| `CFG1=0x02779000`, `LMR=0x28b`, target bytes `0x1400000000` is a coherent 80-GiB declaration | 92% | LMR arithmetic and known A100/CMP configurations agree. It is necessary configuration, not evidence that channels are enabled or healthy. |
| Three `0xc0330c` fields are merely redundant/derived copies | 20% | They are separately mapped FBIO, FBPA, and ROP/L2 fields. Equality follows topology expansion; each consumer should be planned explicitly. |
| RIR cannot directly retarget chain1/block19 from this card's `0x0923` slot | 96% | Reachability arithmetic makes row280 unreachable; the absent `vram_sweep.py` weakens reproducibility but the core criterion is independently checkable. |
| “RIR-for-VRAM definitively dead” in every indirect sense | 25% | The direct known FBP target is closed. Unknown enable/security fields and multi-step paths were not exhaustively mapped; the repo itself concedes this caveat. |
| No volatile path can ever exist | 20% | Available paths were not demonstrated, but a universal negative is not established. Internal SW-IFF exists, albeit currently unsafe/blocked. |
| Gen2 timing behavior is portable to other systems | 30% | It is explicitly a single Haswell-EP rig field report; useful platform evidence, not a GA100 invariant. |
| “Kate burned and unlocked 9 of 10 cards” | 35% | Kate's footnote says that, among ten 8-GB specimens examined, nine *appeared capable* of a functional 80-GB configuration and one appeared limited to 64 GB. The article visibly documents two example devices and does not provide per-card burn/readback/cold-cycle logs for all nine. The 9/10 capability observation is credible at 75%; the stronger claim that nine were each irreversibly burned and validated is not established. |

## Material errors, unsupported assumptions, and internal conflicts

1. `README.md`, `FINDINGS.md`, the decoder, and its report decode `word[5:0]` as a six-bit chain.
   This consumes bit 5 as chain data. NVIDIA's selected GA100 encoder instead defines a five-bit
   `chain[4:0]` plus an independent FF/IFF type bit at bit 5, exactly matching Kate's published
   5/1/10/16 format. The error is latent in the 145-row sample only because every sampled FF
   record has type bit 5 clear.
2. The README links `artifacts/fbp-append-96gb-path.md`, which does not exist; the tracked file is
   `fbp-append-80gb-path.md`. Its title and early body still say 96 GB before later corrections.
3. `FINDINGS.md` says the RIR substitution's function is open. The recovered GA100 header now
   identifies it as `OPT_GLOBAL_POISON_DIS` primary.
4. `ga100-ff-decode-report.md` promotes the wrong Gen3 option address (`0x820580`). The primary
   GA100 header resolves the supposed discrepancy in favor of `0x820250`.
5. The raw artifacts contain no same-session option-shadow dump, controller transcript, cold-cycle
   comparison, gpcprobe raw log, VBIOS identity, or acquisition hash manifest. The anchors rely in
   part on narrative values.
6. The repository calls raw row18/row19 a “twin” comparison. They are primary/redundant aliases for
   many conventional fuses, not generic interchangeable twins; option sense/control semantics
   matter.
7. The claim that block39 relocation is “confirmed safe” overreaches. Last-writer collision is
   confirmed structurally, but deletion of all five set data bits, the default of an absent block,
   poison-repair loss, and per-die reachability are separate questions.
8. The anonymous “all 42 measured dies” safety claim has no dataset, identities, hashes, or logs.
   Issue #1 gives a counterexample to universal reachability.
9. The external “verbatim” files are AI responses with their citations deliberately omitted.
   Rephrasing from the same community is not independent corroboration.
10. The 88/100 layout score is a bespoke heuristic, not a confidence value. It even ties a
    truncated-offset model. NVIDIA source now makes this model-selection exercise obsolete.
11. The capture-specific scan drops zero/all-one rows and fixes 222--331; it cannot safely find a
    general FF frontier, IFF boundary, null record, or invalidation.
12. The repository has no support for IFF instruction lengths/opcodes, chain-`0x1f` invalidation,
    full-range bounds, conventional primary/redundant sense, or partial-program recovery.
13. `rir-dump-verification.md` cites absent `ff-offline-decoding.md` and absent raw console files.
    `ga100-ff-decode-report.md` cites absent `scores.json`, `instructions.json`, `decoded-map.md`,
    and `field-matches.json`. Those four decoder products are mechanically regenerable as recorded
    above, but are still missing provenance artifacts at HEAD. `vram-sweep.md` cites absent
    `vram_sweep.py` and result JSON, which cannot be recovered verbatim from this Git history.
14. `FIELD-DATA-GEN2-AUG-SEP.md` cites off-repository local pages and raw measurements not included
    in the audit source. Those claims cannot be independently reproduced from this repository.
15. `FINDINGS-NOV12-CORROBORATION.md` acknowledges that all memory/topology fields are needed but
    leaves the older files saying the three non-FBP masks have unknown consumers. HEAD is not
    internally synchronized.
16. Samsung FBIO/FBPA/ROP values are variously written as `0x00c0300c`, `0x0c30`, and
    `0x000c30`. The correct extraction from the checked-in FF image at the published locations is
    `0x000c30`; the raw gpcprobe log needed to explain the other value is absent.
17. “Dead silicon” is too strong for a defective fuse. Preserve the defect mask and call it a
    factory defect classification unless independent functional diagnostics establish the physical
    failure mode.
18. Burn readiness is contradictory at HEAD. `README.md`, `rir-burn-readiness-gates.md`,
    `vram-sweep.md`, and the FBP append memo retain an overall **NO-GO** or cite missing analog-burn
    evidence; `FINDINGS-NOV12-CORROBORATION.md` says that gate is superseded and that the remaining
    risk is merely executional. The narrow analog-existence gate is indeed superseded by recovered
    NVIDIA same-macro write code and Kate's related GA100 burns. The overall per-card burn remains
    **NO-GO from this repository alone** until the exact card's append frontier, payload set,
    dependencies, controller transaction, replay/readback, cold-cycle behavior, and physical defect
    health are established. “Analog evidence exists” is not the same proposition as “this payload
    is complete and safe.”

## Architecture-transplant hazards

1. **Maxwell-format versus GA10x/Hopper format:** `private recovered source` selects
   `private recovered source` for GA100. Do not use GA10x's split chain-ID/data layout or
   Hopper's format merely because both are Ampere-or-later code in the tree.
2. **GA100 RIR versus older RIR:** GA100 poison code uses the linear 14-bit address format. The
   generic `private recovered source` implements an older TSMC scrambled address arrangement and is deliberately
   not supplied by `private recovered source`. Transplanting it would program the wrong bits.
3. **Logical FF location versus physical row:** chain/bit mappings may be common across GA100,
   while occupied physical rows vary by die and repair content. An RIR retarget is therefore
   physical-placement-specific even when its logical target is common.
4. **Per-die floorsweep:** every proposed disable value must preserve that die's defective GPC,
   TPC, PES, FBP, FBPA, FBIO, ROP/L2 and other dependent domains. Never copy a record set from the
   repository's card.
5. **SKU memory density:** 8GB-Hynix and 10GB-Samsung cards use different effective bytes per FBPA
   and different healthy topology. Equal active-partition counts do not imply equal capacity.
6. **Board dependencies:** PCIe width/gen and NVLink require board modifications and firmware/ROM
   behavior in addition to option words. A fuse-table success is not an end-to-end feature proof.
7. **Stepping dependence:** poison-RIR behavior and feature handling can vary by GA100 subrevision.
   Bind PCI identity, chip revision/subrevision, VBIOS and raw rows before interpreting it.
8. **Option versus status/control:** an OPT address, CTRL alias, STATUS alias, FEATURE override and
   conventional fuse alias are different objects. The repository sometimes collapses them into a
   single “shadow” concept.
9. **Platform timing:** the Gen2 watcher result belongs to one C612/Haswell-EP boot sequence and
   cannot set glitch or retrain timing for another board.

## Required evidence to preserve or request

Already preserved locally:

- full Git clone at the audited hash;
- this audit;
- checked-in raw JSON and CSV, with hashes above;
- recovered NVIDIA source used for primary cross-checks.

Save next, without operating the target card merely to fill archive gaps:

1. GitHub issue #1 and #2 as API JSON including body, author, timestamps, comments and state. The
   web pages are material evidence outside Git history.
2. A dated HTML/PDF or WARC snapshot of Kate's blog and the exact `ga100vfi` commit used for the
   field table/result claims.
3. The author's missing `ff-offline-decoding.md`, `scores.json`, `instructions.json`,
   `decoded-map.md`, `field-matches.json`, `vram_sweep.py`, `vram_sweep_results.json`,
   `verify_poison` script/output, and the original raw console logs.
4. The same-session gpcprobe register log that is claimed to anchor each field, including both
   `0x820250` and `0x820580`, and the 2026-11-12 floorsweep dump mentioned as “archived at the rig.”
5. For every future user card, a separate immutable evidence package: two matching cold raw
   512-row reads, all eight RIR rows, full option/control/status captures, PCI config, chip
   revision, VBIOS hash, existing FF frontier/IFF boundary, and per-domain defect masks. Do not
   substitute this repository's card data.
6. For any claimed successful burn, preserve exact before/after physical rows, append row,
   FUSEWDATA delta, controller transitions/errors, option/status results before and after a true
   cold cycle, and workload/memory integrity logs. A final `nvidia-smi` screenshot is insufficient.

## Integration guidance for the main research corpus

- Treat the checked-in raw JSON/CSV as a useful **sample dataset**, not the user's baseline.
- Import the RIR arithmetic erratum and the field correlations, but replace the FF-format sentence,
  row-range statement, Gen3 address statement, poison-field uncertainty, mask-copy description,
  and universal RIR recipe with the corrections above.
- Keep explicit labels on every statement: official GA100 source, executed GA100 observation,
  per-card raw observation, cross-architecture analogy, anonymous report, or unresolved inference.
- Do not cite this repository's anonymous AI text as an independent source.
- Do not use `tools/fuse_rir_dump.py` or `ga100-ff-decode-analyze.py` unchanged in the production
  tooling plan.

