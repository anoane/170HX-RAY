# Adversarial audit of `Consensus-Protocol/cmp170hx` wiki

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


**Audit date:** 2026-11-17 (Europe/Rome)  
**Live wiki:** <https://github.com/Consensus-Protocol/cmp170hx/wiki>  
**Git remote:** <https://github.com/Consensus-Protocol/cmp170hx.wiki.git>  
**Local evidence copy:** [`../research-sources/Consensus-Protocol-cmp170hx-wiki`](../research-sources/Consensus-Protocol-cmp170hx-wiki)  
**Pinned HEAD:** `2b7e527ab047704d09d8e43be89e42a662a515fe`  
**Pinned tree:** `19d3d43e118f0446b90359bc89b25ccfa0439c60`

## Bottom line

This wiki is a valuable **pre-VFI historical synthesis**, especially for the volatile `cmpunlocker` work, the PCIe capacitor modification, board identification, old BAR0 observations, VBIOS experiments, and the May 2026 15-card option-register survey. It is not a current state-of-the-art source for permanent GA100 fuse modification.

Its own corpus ends at 2026-07-28. The decisive voltage-fault-injection work was published on 2026-11-10. Consequently, the wiki's conclusions that permanent fuse writing, extra SMs, PCIe Gen3/Gen4, NVLink, ECC research, and device-ID conversion were closed or had no lever are historical conclusions, not current ones. Kate's later GA100 work directly demonstrates arbitrary FF programming, 80-GiB 8-GB cards, roughly 120--126 usable SMs on typical specimens and functional higher PCIe generations. It shows `NV12` topology between two modified 8-GB cards and reports that the bridge works, but the blog provides no trained-link traffic or bandwidth measurement. It does not demonstrate an ECC-enable recipe or end-to-end ECC. The later source still does **not** establish a safe universal payload for this owner's cards.

The wiki is also internally inconsistent after partial post-freeze edits. The strongest example is [`Frontier-Status-Board`](https://github.com/Consensus-Protocol/cmp170hx/wiki/Frontier-Status-Board): its opening and row 49 say Gen2 was merged to `master` on 2026-07-29, while its later detail still says Gen2 is absent from `master`. [`Home`](https://github.com/Consensus-Protocol/cmp170hx/wiki) and [`Hardware-PCIe-Subsystem`](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-PCIe-Subsystem) retain the old branch-only status. Page prose therefore must not be promoted merely because the wiki labels unmarked prose “confirmed.”

Recommended classification in the main source index:

> **Mutable secondary source; July 2026 corpus freeze; partially updated through 2026-07-30; LLM-assisted synthesis; tiny physical sample; no authority for November 2026 VFI/permanent-fuse status or for a card-specific burn plan.**

## Repository pin, inventory, and history

The wiki was cloned on the audit date. `master` matched `origin/master`. There were 13 reachable commits, no tags, and `git fsck --full --no-reflogs --unreachable` reported no unreachable objects. The checkout contains 56 Markdown files and 28,996 Markdown lines: 55 content pages plus `_Sidebar.md`.

Content-page inventory by section:

| Section | Count | Pages |
|---|---:|---|
| Appendix | 4 | Artifacts, External Sources, Methodology, Register Index |
| Frontier | 7 | 80GB, ECC, NVLink, Open Questions, P2P, PCIe Gen3/Gen4, Status Board |
| Hardware | 10 | Board/Variants, Fuses/OTP, GA100 Silicon, Memory, NVLink Hardware, Overview, PCIe, Power, Thermals, VBIOS |
| History | 4 | Clean Room/Provenance, Dead Ends, Timeline, Tool Lineage |
| Operations | 6 | Cooling, LLM Inference, Performance, Physical Mods, Power/PSU, Tuning |
| Procedures | 7 | Driver Versions, Install, Multi-GPU, Recovery, Troubleshooting, Uninstall, Verify |
| Start | 6 | Glossary, How to Read, Identify, Quick Start, Risks, What Is This Card |
| Unlock | 10 | Compute, Driver Patches, Falcon/Booter, How It Works, Memory, Overview, PCIe Gen2, PLMs, ROP, Register Reference |
| Root | 1 | Home |

The complete file list, current hashes, line counts, and per-file last commits are reproducible from the pinned clone:

```bash
for f in *.md; do
    lines=$(wc -l < "$f" | tr -d ' ')
    hash=$(shasum -a 256 "$f" | cut -d' ' -f1)
    meta=$(git log -1 --format='%h|%aI|%s' -- "$f")
    printf '%s|%s|%s|%s\n' "$f" "$lines" "$hash" "$meta"
done | sort
```

Reachable history:

| Commit | Authored | Change |
|---|---|---|
| `837a563` | 2026-07-28 | Initial Home page |
| `2f01d1d` | 2026-07-28 | Publish 55 pages plus sidebar |
| `e851b7b` | 2026-07-29 | Correct capacitor voltage rating from 16 V to 6.3 V |
| `ab2000c` | 2026-07-30 | Add four-card Gen2-x16 field report and images |
| `0b99947` | 2026-07-30 | Repair image links |
| `256ea29` | 2026-07-30 | Temporary alert test |
| `96cd905` | 2026-07-30 | Convert 555 admonitions to GitHub alerts |
| `83067cb` | 2026-07-30 | Mark Gen2 as shipped and add P2P report |
| `ea3ed71` | 2026-07-30 | Remove 113 “Superseded” blocks |
| `175ae1a` | 2026-07-30 | Add repair-shop cap-mod route |
| `e5c57b4` | 2026-07-30 | Reframe cap-mod risk |
| `4140c53` | 2026-07-30 | Drop Gen2-x16 rarity note |
| `2b7e527` | 2026-07-30 | Refer to Gen2 as shipped behavior rather than a branch |

This history matters: the publication was not a single immutable snapshot. Broad edits such as removing 113 blocks and mechanical conversions touched many pages, while semantic status fixes changed only some occurrences. That is how mutually exclusive statements remain at HEAD.

Key page digests at the pin:

| Page | SHA-256 |
|---|---|
| `Home.md` | `125c926d2f23d071c8a44cd79c8f68edd24cf270e691b4a9914b276fc82eff14` |
| `Frontier-Status-Board.md` | `b3bbca7947d0f1f1471a15dd492977ea8fdcdc74b6f993450de7118bd7caa539` |
| `Hardware-Fuses-And-OTP.md` | `4fe176edcbdeac5bfb5c2b59260c647d6b9f8bb0dfdb6cea2a9b61a5963dd52a` |
| `Hardware-Board-And-Variants.md` | `0c538127e63ff9a3e3b8d9902dcf4da6999913e0b4477ce0c369a6707ae257fe` |
| `Hardware-PCIe-Subsystem.md` | `8225c080ce2f70ed37eb1d71af9bbe1a68b51fae2a4626c4305ca397b5671f02` |
| `Hardware-NVLink-Hardware.md` | `261fa1d4006090820ebc1766648da9281580d1ac9b3f9117e83980db9a46ddc5` |
| `Hardware-VBIOS.md` | `605c90f9af7815b6399aea45ba1efa0fc9d52c68122ff65b08f0c6a9d76076c8` |
| `Appendix-Methodology.md` | `cbb73fe4b38cb60681b0a7b6a52bff871619f13cf2708521948ff61e82afb18f` |

## Provenance and trust limits

[`Appendix-Methodology`](https://github.com/Consensus-Protocol/cmp170hx/wiki/Appendix-Methodology) is unusually candid and should travel with every citation from this wiki:

- The corpus is frozen at 2026-07-28 00:01 UTC and excludes later developments.
- It synthesizes 26,123 chat messages, 1,121 attachments, 17 branch refs, two deleted gists, and external references.
- Passes 1 and 2 were performed by language-model agents. The authors explicitly warn that the later cross-check may not have caught every error.
- The physical 170HX sample behind the main 120-register survey is two cards, both 10-GB `0x2082` specimens.
- No 8-GB card underwent the full survey; 8-GB values are single probes or inferences.
- Hardware, electrical, thermal, and performance claims are field reports rather than controlled studies.

This is not a reason to discard the wiki. It is a reason to keep its evidence class intact. Source-derived `cmpunlocker` constants are generally much stronger than its board inferences, fuse semantics, and “closed forever” conclusions.

There is also a provenance tension worth recording. [`Appendix-External-Sources`](https://github.com/Consensus-Protocol/cmp170hx/wiki/Appendix-External-Sources) says leaked material was excluded, while [`Hardware-Board-And-Variants`](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-Board-And-Variants) says its designator matching and several component claims come from a leaked A100 electrical schematic. This may reflect different meanings of the excluded 2022 breach corpus versus a separately circulated schematic, but the wiki does not resolve that distinction. Treat schematic-derived claims as secondary and independently verify them before board work.

## Key pages and how far to trust them

| Page | Useful contribution | Principal limitation |
|---|---|---|
| [Status Board](https://github.com/Consensus-Protocol/cmp170hx/wiki/Frontier-Status-Board) | Compact July capability snapshot | Internally contradictory after partial Gen2 update; wholly stale for VFI |
| [Fuses and OTP](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-Fuses-And-OTP) | Old option/control/status readings, BADF context, 10-GB comparison cohort | No raw FF reconstruction; two 10-GB cards only; permanent-write conclusions superseded |
| [Board and Variants](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-Board-And-Variants) | Board IDs, cap mod, BARs, power and population leads | Strong claims from field reports/schematic; HBM and NVLink population unresolved |
| [PCIe Subsystem](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-PCIe-Subsystem) | Separates width from generation; records old register experiments | Still says Gen2 branch-only and Gen3/4 unreached |
| [Power Delivery](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-Power-Delivery) | EPS topology, rails, MP86957 lead | “500 W” is unvalidated extrapolation |
| [NVLink Hardware](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-NVLink-Hardware) | Edge fingers, old masks, competing population evidence | “No path” and “never worked” superseded; no U11 procedure |
| [VBIOS](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-VBIOS) | ROM layout, MAC-boundary experiments, offsets, recovery observations | Secondary reverse engineering; signed-ROM identity route developed later |
| [80 GB](https://github.com/Consensus-Protocol/cmp170hx/wiki/Frontier-80GB) | Strong warning against capacity-only validation and aliasing | Concerns 10-GB runtime geometry, not 8-GB permanent topology |
| [PCIe Gen3/Gen4](https://github.com/Consensus-Protocol/cmp170hx/wiki/Frontier-PCIe-Gen3-Gen4) | Historical failed attempts; identifies relevant option words | End state superseded by VFI and later field reports |
| [NVLink Frontier](https://github.com/Consensus-Protocol/cmp170hx/wiki/Frontier-NVLink) | Historical hypotheses and negative experiments | Functional `NV12` later demonstrated |
| [ECC Frontier](https://github.com/Consensus-Protocol/cmp170hx/wiki/Frontier-ECC) | Old ECC readouts and failed feature-override attempts | `ECC_EN`/control identities are now known and VFI changes the research posture; no validated permanent or volatile enable route exists |
| [Methodology](https://github.com/Consensus-Protocol/cmp170hx/wiki/Appendix-Methodology) | Corpus boundaries and limitations | Cross-check was not comprehensive and pages drifted after it |
| [External Sources](https://github.com/Consensus-Protocol/cmp170hx/wiki/Appendix-External-Sources) | Helpful source defects and bibliography | Its trust labels are the wiki author's judgments, not independent validation |
| [Clean Room/Provenance](https://github.com/Consensus-Protocol/cmp170hx/wiki/History-Clean-Room-And-Provenance) | Records uncertainties around older exploit lineage | Does not validate permanent fuse work and predates it |

## Claims worth carrying forward

The following are useful in the runbook if they retain their narrow scope.

| Claim | Audit confidence | Scope and reasoning |
|---|---:|---|
| Width and link generation are independent | 99% | Electrical lane population and negotiated generation are separate mechanisms; both the wiki's captures and later results agree. |
| 24 missing AC-coupling capacitors restore lanes 4--15 | 96% | Multiple board reports and images; owner already observes x16. This does not establish a particular link generation. |
| Known cap specification: 0402, 220 nF, X7R, at least 6.3 V; Taiyo Yuden `MAASJ105SB7224KFCA01` reported working | 92% | Corrected in git history and followed by a four-card field report. Component identity should still be checked against procurement data. |
| `FUSE_PCIE_LANE_DISABLE`, `CTRL_OPT_PCIE_LANE`, and `STATUS_OPT_PCIE_LANE` were zero on two surveyed 10-GB cards | 90% for those cards; 0% for the owner's unmeasured card | Good corroboration that the surveyed cards' x4 state was board-side. Never substitute this for the owner's capture. |
| BAR0/BAR1/BAR3 are 16/64/32 MiB in the reported CMP configuration; BAR1 is not practically resizable there | 94% | Straightforward PCI enumeration observation. Recheck after identity/VBIOS changes because those can alter BAR policy. |
| The external power input is one EPS 8-pin, not a PCIe 8-pin | 97% | Physical/keying observation and safety-critical. The exact adapter and PSU-side wiring must still be verified. |
| MP86957 70-A stages are present | 85% | Plausible board identification; verify markings/datasheet on the actual revision. |
| Adding missing VRM phases is not an unlock prerequisite | 85% | No evidence links phase count to fuse topology. The separate “stock VRM can handle ~500 W” estimate is only 20% and should not be repeated as a validated rating. |
| `STATUS_OPT_FBPA` is `0x00820c18`; `STATUS_OPT_FBIO` is `0x00820c14` | 99% | Direct GA100 header confirms both addresses. This is a useful correction to older tables. |
| `MAGIC_D[25]` is the Gen4 disable field | 97% field identity; 5% as a complete Gen4 recipe | Direct GA100 header and RM consumer plus later functional evidence support the bit. Other firmware, equalization, root-port, and board prerequisites remain. |
| `NVLINK_DISABLE` is three bits, while a distinct `PERLINK_DISABLE` is twelve bits | 99% register identity | Direct header. The three-bit field must not be described as twelve individual links; the physical FF location of the per-link field remains unconfirmed. |
| The May survey's option/control/status values are context-sensitive and BADF sentinels must be classified | 95% | Useful acquisition-tool requirement. Driver-bound versus cold/unbound state must be recorded. |
| The `80` branch's reported capacity was not proof of distinct usable memory | 95% | Strong validation lesson: use address-sensitive, no-fold testing, not allocation or a repeated byte pattern. |
| ROM edits within the reported MAC-verified range failed boot, while a later signed-ROM route need not forge that MAC | 80% | The wiki's byte-flip experiments support the boundary. Later identity conversion plus an authentic signed A100 ROM is a different path, not a MAC forgery. |

## Superseded, contradictory, or unsafe claims

| Wiki claim or implication | Current assessment | Confidence |
|---|---|---:|
| Production fuse programming is closed and nothing needs a fuse write | **Superseded.** VFI can produce a state in which FF programming is possible. The complete safe executor remains unpublished/incomplete. | 99% |
| `0x820078` and `0x82007c` are programming registers that “drive” OTP | **Misnamed.** Direct GA100 headers call them read-only enable/disable programming **status** registers. They are observations, not command ports. `FUSECTRL`, `FUSEADDR`, and `FUSEWDATA` are the programming interface. | 99% |
| Gen3/Gen4 have no mechanism and no card has trained above Gen2 | **Historically true at the freeze, false as current status.** Later permanent FF changes and runtime/firmware steps produced higher generations; Kate states Gen3/4 are functional. | 97% family-level; owner-card outcome unknown |
| More than 70 SMs is closed because floorsweep is OTP | **Superseded.** FF-backed disable masks can be replaced. Targets must preserve per-die `DEFECTIVE` masks and close GPC/TPC/PES topology. | 99% mechanism; per-card count 0% before capture |
| No real silicon defects exist because selected `DEFECTIVE` reads are zero | **Unsupported and dangerous.** Later 8-GB evidence shows nonzero per-card FBP/TPC/GPC defects. A zero in one domain does not prove all domains healthy. | 99% rejection |
| Every 170HX is a fully healthy GA100 and every restriction is only segmentation | **Overbroad.** GA100 has both segmentation and yield repair. Later results are explicitly die-lottery dependent. | 95% rejection |
| NVLink is impossible/no lever exists | **Superseded as an impossibility claim.** Kate's two modified 8-GB cards report `NV12` topology and working bridge hardware; a separate later report describes a trained-link test without a public number or explicit card variant. Fuse clearing was only one prerequisite; U11 handling and a ROM check also mattered. Exact public implementation is incomplete. | 98% reported topology; 60% eight-GB trained traffic; 0% safe owner procedure |
| NVLink support parts “lean depopulated” as a general board conclusion | **Partly corroborated, still revision-specific.** Later work identifies U11 as missing, but the older wiki's broader lists contain conflicting schematic/inspection claims. | 70% generic; higher only after checking this board |
| ECC is permanently closed/no lever | **Too strong as a research-possibility claim.** `ECC_EN` and its control are identified conventional fields, and VFI/FF results make permanent-state research conceivable. Kate's ECC/MIG/NVDEC table is explicitly marked untested; no validated permanent or volatile enable recipe, sense sequence, initialization or correction test is public. | 99% field identity; 0% validated enable recipe; 5% complete ECC outcome |
| Device ID is closed by `DEVID_SW_OVR_DIS` | **Only true for the ordinary software-override route.** Permanent FF-backed device-ID replacement has later been reported. It remains a separate, high-risk identity/VBIOS project. | 95% distinction |
| `DEVIDB = DEVIDA + 0x40` is a universal rule and predicts `0x2102` on 8-GB cards | **Do not use.** The wiki itself records an 8-GB reading that conflicts with the prediction. Later captures/maps must control. | 15% universal claim |
| The 8-GB package is definitely 96 GB/six stacks or definitely five stacks | **Unresolved in this source.** The page presents incompatible accounts and arithmetic that does not reconcile cleanly with masks. | 25% for either physical-population assertion |
| The 10-GB runtime 80-GB failure limits the 8-GB permanent target | **Category error.** Different SKU, HBM population, and mechanism. Retain only the validation lessons. | 99% |
| The wiki's status board is current | **False.** It declares a July freeze and predates November VFI. | 100% |

## Direct GA100-source cross-check

The completed GA100 header/source extraction is stronger than the wiki for register identity and field width. Relevant anchors in private recovered source (location withheld) and the associated RM file are:

| Question | Direct evidence | Effect on wiki claim |
|---|---|---|
| Fuse-controller command/state machine | `private recovered source (location withheld)` | Confirms READ/WRITE/SENSE_CTRL commands and write-program states. It does not provide a safe programming sequence. |
| EFP/DFP observations | `private recovered source (location withheld)`, conventional aliases `:5349-5362` | Confirms `0x820078/7c` are status registers and row-0/1 aliases, not standalone permission or command registers. |
| ECC conventional bit | `private recovered source (location withheld)`, physical aliases `:6028-6041` | Confirms `ECC_EN` and a separate control bit; does not prove operational ECC. |
| GPC/FBP/FBPA/FBIO widths | `private recovered source (location withheld)` | Confirms logical masks; does not map them to safe FF append rows by itself. |
| PCIe boot gates | `private recovered source (location withheld)` | Confirms the two one-bit fields. |
| Gen4 bit | `private recovered source (location withheld)`; `fusega100.c:452-456` | Confirms `MAGIC_D[25]`; surrounding bits are reserved in the exposed header and must not be copied wholesale. |
| NVLink group fields | `private recovered source (location withheld)` | Confirms three-bit disable and defective fields. Zero `DEFECTIVE` in this domain does not prove a defect-free GPU. |
| Per-link NVLink field | `private recovered source (location withheld)`, control/status `:4624-4627`, `:4803-4806` | Confirms a separate 12-bit path missing from the wiki's “three groups solve everything” simplification. |
| FBPA versus FBIO status addresses | `private recovered source (location withheld)`, `:4824-4831` | Confirms the wiki's address correction. |
| NVLink status width | `private recovered source (location withheld)` | Confirms a 16-bit effective status view, another reason not to equate the three-bit option with the entire link state. |

The direct source does **not** close the physical FF chain map, current append frontier, IFF boundary, per-card defects, RIR effects, redundancy/parity rules, or safe ordering. The wiki supplies none of those missing prerequisites either.

## VBIOS-specific assessment

[`Hardware-VBIOS`](https://github.com/Consensus-Protocol/cmp170hx/wiki/Hardware-VBIOS) is one of the wiki's more useful reverse-engineering pages, but its claims need separation:

- High-value historical observations: 1,044,480-byte production images; BAR0 `NV_PROM` aperture at `+0x300000`; reported ROM ranges; CH341A recovery practice; per-SKU VBIOS versions; capacity and PCIe tables lying inside a verified boot range in tested images.
- Plausible but secondary: the exact Davies-Meyer/AES-KDF construction, csecret indices, and the precise MAC range for every image. These should be anchored to preserved ROMs, parser output, and byte-flip logs before being treated as primary.
- Overstated phrasing: bytes outside the identified MAC range may be unauthenticated by that mechanism, but “freely modifiable” does not mean that edits take effect, that `nvflash` accepts them, or that another firmware policy does not reject them.
- Not contradicted by later conversion: changing FF-backed identity and flashing an authentic NVIDIA-signed A100 ROM avoids forging the existing CMP MAC. It does not show that arbitrary in-range edits are possible.
- Unsafe for this owner's card: no A100 ROM should be selected from the wiki's prose alone. Exact board/HBM/identity compatibility, a hardware recovery path, and verified readback are mandatory.

Confidence scores:

| VBIOS proposition | Confidence |
|---|---:|
| ROM size and `NV_PROM` aperture on reported cards | 95% |
| Reported tested-image MAC boundary | 85% |
| Exact cryptographic construction/key-slot attribution | 70% without reproducing the parser/experiment |
| In-range arbitrary edit boots | 0% |
| Outside-range edit is necessarily effective | 10% |
| Authentic signed A100 ROM can be a separate post-identity route | 85% family-level, not owner-card approval |

## Board, HBM, and NVLink integration guidance

Carry these board facts into the runbook as **inspection tasks**, not assumptions:

1. Preserve the cap-mod specification and width/generation separation.
2. Record actual board revision, ASIC marking, HBM markings, VBIOS hash, and board part number.
3. Photograph U11 and every proposed NVLink population point on this exact revision. The old wiki's resistor list is not a universal bill of materials.
4. Treat U11 bridging as power-domain work. Kate warns that bridge use can tie 3.3-V rails between GPUs; the exact public protection/regulation design is absent. A successful report is not a safety qualification.
5. Do not infer physical HBM stack count from a reported capacity or FF mask alone. The wiki's five-versus-six-stack accounts conflict.
6. Do not use the “500 W capable” VRM estimate as an operating limit. It was not validated, and it is unrelated to enabling topology.

## Proposed integration into the canonical research set

### Add to the source inventory

Add the pinned clone and this audit:

- `research-sources/Consensus-Protocol-cmp170hx-wiki` at `2b7e527ab047704d09d8e43be89e42a662a515fe`.
- `research-evidence/consensus-protocol-wiki-audit-2026-11-17.md`.

Suggested trust note:

> July 2026 LLM-assisted synthesis of chat, old unlock source, field reports, and deleted gists. Useful for pre-VFI history, board/cap-mod evidence, and old option-register observations. Two 10-GB cards underpin the main fuse survey; no 8-GB card received the full survey. Partial July 30 edits left internal contradictions. Never use as a current VFI/fuse-programming authority or card-specific payload source.

### Integrate narrowly

- Cap-mod part/value, the separation of lane width from generation, and observed x16 results.
- EPS connector warning, BAR aperture observations, and board-revision identifiers.
- The corrected FBPA/FBIO status addresses.
- Context/BADF guidance for acquisition tooling.
- The two-card 10-GB option-register values, always labelled as that exact cohort.
- Historical 10-GB 80-GB failure modes as validation requirements: tagged address-dependent data, no-fold testing, cache invalidation, multiple CUDA contexts, repeated cold boots, and sustained load.
- VBIOS recovery and MAC-boundary observations as secondary evidence.

### Quarantine from any burn planner

- Every raw GPC/FBP/FBPA/FBIO/TPC mask quoted from the wiki.
- The `DEVIDB = DEVIDA + 0x40` prediction for the 8-GB SKU.
- Any inference that `DEFECTIVE=0` in one domain permits clearing all disables.
- Any claim that all 8-GB cards have the same HBM population or 80-GiB health.
- The old “closed/no lever” conclusions for FF programming, Gen4, NVLink, ECC, or identity.
- Whole-register `MAGIC_D` targets and all neighboring reserved bits.
- The old recommendation to try `CTRL_OPT_NVLINK` on an expendable card without a complete state capture and reversible validation plan.
- Any VBIOS image choice based only on a model/version label.

## Certainty ledger for the source itself

| Proposition | Certainty | Reason |
|---|---:|---|
| The audited revision and tree are exactly pinned | 100% | Local git object IDs and clean origin tracking. |
| The source corpus ends at 2026-07-28 | 100% | Explicit methodology and status-page statements. |
| The wiki was partially edited through 2026-07-30 | 100% | Reachable git history. |
| LLM agents produced the first two synthesis passes | 100% | Explicit methodology disclosure. |
| Main 170HX survey contains two 10-GB cards and no full 8-GB survey | 100% | Repeated explicit limitation. |
| Unmarked wiki prose can be trusted as internally consistent | 0% | Direct Gen2 contradictions at HEAD. |
| Wiki is useful for old source-derived `cmpunlocker` constants | 90% | Its stated strongest method; still verify pinned implementation. |
| Wiki is useful for July hardware leads and field-report discovery | 80% | Rich corpus, but tiny samples and unresolved conflicts. |
| Wiki is authoritative for November VFI/permanent-fuse status | 0% | Predates the technique and is directly superseded. |
| Wiki values can be copied to the owner's 8-GB card | 0% | Wrong cohort, no specimen binding, no physical FF state. |
| Wiki provides a complete or safe fuse-write sequence | 0% | No FF frontier, physical plan, dependency ordering, or VFI programming state machine. |

## Final decision

Keep the wiki. Pin it. Cite it for what it actually witnessed. Do not let its polished prose or self-assigned confidence override its July 2026 boundary, LLM-assisted construction, two-card 10-GB sample, internal drift, or the November primary evidence.

For the current project, its best contributions are board/cap-mod details, historical runtime-unlock behavior, old option-register observations, VBIOS experiment leads, and validation pitfalls. Its permanent-fuse conclusions and all per-card topology payload implications must remain quarantined.
