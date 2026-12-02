# GA100 complete-file audit of `private recovered source (location withheld)`

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-17 (Europe/Rome)  
Scope: the user's attached `Pasted text.txt`, the live `private recovered source (location withheld)` tree, and `private recovered source (location withheld)`  
Safety: static inventory and text analysis only; no firmware was executed and no hardware was touched

## Bottom line

The attachment is an exact transcript of two basename queries, but it is **not an exhaustive GA100 file list**. `find -name` tests only the basename. It therefore omits files such as `private recovered source (location withheld)`, whose parent directory contains `ga100` but whose basename does not.

- Attachment: 1,052 logical records (the final record has no newline), comprising two shell-prompt records and 1,050 unique `./...` paths.
- Current basename query: exactly the same 1,050 paths; zero missing and zero added.
- Those 1,050 paths are 1,017 regular files and 33 directories.
- Full-path query, `find . -ipath '*ga100*'`: 1,618 paths, comprising 1,556 files and 62 directories.
- Therefore the attachment omitted 568 GA100-path entries: **539 files and 29 directories**.
- The archive manifest also contains exactly 1,618 case-insensitive full-path GA100 entries, and all 1,618 exist in the live tree.

This is a material coverage correction: the omitted 539 files include the main GA100 hardware fuse header, option-register offsets, access maps, netlist/microcode images, and headers for PCIe, NVLink, media engines, SMC/MIG-adjacent registers, clocks and topology.

## Reproducible reconciliation

The attachment's two non-path records are:

- logical record 1: `find . -name '*ga100*'`
- logical record 1026: `find . -name '*GA100*'`

The lowercase query currently returns 1,024 paths and the uppercase query returns 26, for 1,050 unique paths combined. Selecting only records beginning `./` avoids accidentally counting either prompt. Direct type checks give 1,017 files plus 33 directories; the contrary 1,016/34 count is not reproducible.

The live extraction is unchanged from the previous completed pass:

| Measurement | Current result |
|---|---:|
| Regular files | 404,103 |
| Directories below root | 52,246 |
| Symlinks | 0 |
| Allocated size (`du -sk`) | 79,506,132 KiB (75.82 GiB) |
| Archive-manifest paths | 456,323 |
| Archive paths absent live | 0 |
| Live paths absent from archive | 26 |

The 26 live-only paths are 21 `.DS_Store` files and five IDA database sidecars under `private recovered source (location withheld)`. Thus this pass confirms **archive-path completeness**, not byte integrity for every archive member. It does not upgrade the earlier 235-file byte comparison into a whole-tree hash verification.

## Full-path GA100 population

The 1,556 files classify as follows. The family counts are mutually exclusive and were assigned from their full paths.

| Family | Files |
|---|---:|
| RM embedded firmware, netlist and package artifacts | 534 |
| GA100 `hwref`/`swref` headers and access maps | 372 |
| RM sources, tests and configuration outside `kernel/inc` | 187 |
| MODS simulation VBIOS/ZBX resources | 108 |
| uProc ACR/SEC2/FBFLCN sources and configuration | 97 |
| Other | 69 |
| PMU sources/configuration/artifacts | 54 |
| MODS diagnostics, tools and floorsweep code | 44 |
| apps (NVML, nvwatch, fabric manager, etc.) | 38 |
| tools (principally pmlsplitter) | 35 |
| GPGPU regression data | 18 |
| **Total** | **1,556** |

Extensions across the full set include 726 `.h`, 266 `.c`, 104 `.rom`, 49 `.bin`, 46 `.ini`, 33 `.out`, 30 each of `.readelf`, `.objdump` and `.nm`, 21 each of `.sections` and `.map`, seven `.gz`, three `.elf`, and smaller text/configuration groups. Magic classification also finds 33 Falcon-style 32-bit ELF files reported by the host `file` utility as unknown machine `0xfffffa1c`, three 64-bit RISC-V ELFs, 70 generic data blobs, and 73 files recognized as option-ROM images. Binary semantics are deliberately deferred to the separate binary/ROM audit.

### Why `dev` and `integ` cannot be collapsed blindly

For full-path GA100 files below the two `private recovered source (location withheld)` trees:

- `integ`: 888 files;
- `dev`: 650 files;
- present at the same relative path in both: 473;
- byte-identical common files: 229;
- byte-different common files: 244;
- `integ`-only: 415;
- `dev`-only: 177;
- GPGPU files outside those two trees: 18.

The 244 byte-different pairs mean one tree is not a safe substitute for the other. Findings must cite which variant was examined.

## Filename-independent content search

`rg -l -i ga100` finds 3,893 searchable text files whose contents mention GA100. Of those, 2,842 do not have `ga100` anywhere in their path. This is a discovery superset, not 2,842 GA100-specific implementations: many files contain chip tables, build profiles, generated lists, or architecture-wide code.

Within the 1,556 full-path GA100 files, broad feature co-hit counts are:

| Search family | Searchable files with a hit |
|---|---:|
| fuse/FPF/IFF/RIR/floorsweep | 602 |
| PCIe/BIF/Gen4 | 279 |
| NVLink/NVLIPT/NVLTLC/NVLDL/NVSwitch | 229 |
| ECC/error correction | 336 |
| MIG/SMC/system pipe | 216 |
| NVDEC/NVJPG/OFA | 312 |
| device ID/VBIOS | 276 |
| clock/NAFLL/P-state/frequency/overclock | 223 |
| HBM/FBPA/FBIO/LTC/L2 | 621 |
| GPC/TPC/SM | 451 |

These are case-insensitive substring co-hits. They prove search coverage, not that each hit defines a GA100 fuse or was semantically reverse-engineered. Opaque binaries are not counted by `rg`.

## Important files missed by the attachment

The most consequential missed family is private recovered source (location withheld). Examples:

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| private recovered source (location withheld) (8,973 lines; SHA-256 `6eeb4a186bbe356c7404dab3acc4c5ec5b9aed097ce984dce87745b8d24b66c3`) | GA100 option/status/control MMIO names, widths, and conventional primary/redundant aliases when emitted | Missing FF descriptor semantics, safe programming order, or proof that a CMP board implements every named feature |
| private recovered source (location withheld) (859 lines; SHA-256 `26d8e3bf3186d94c8215c20d2506da9c7d5170dd294f1224a3d0b80f2891c875`) | Register offsets | Physical fuse meaning beyond names |
| private recovered source (location withheld) (126 lines; SHA-256 `b92d363ff0c7064475680c4b1155556723d84b45b807fb5034edc42e7a55dc4c`) | Software additions in this snapshot | Completeness or silicon validation |
| private recovered source (location withheld) (31 lines; SHA-256 `be578213efaa026eb6454f1875a9e39ebb7d9fcb56559cb3254148020fffc39c`) | The much smaller published surface | That unpublished names are safe or supported |
| `dev_nv_xve*.h`, `private recovered source (location withheld)` | PCIe register model | A fuse-to-Gen4 recipe |
| `dev_nvl*.h`, `nvlinkip_discovery.h` | NVLink register/discovery model | Board routing, PHY presence, straps, firmware policy or a fuse recipe |
| `dev_nvdec*`, `dev_nvjpg*`, `dev_ofa*` | Media-engine register models | That corresponding engines are physically present and usable |
| `dev_smcarb*`, `user_access_map_smc_regranges.h` | SMC-related register/access surfaces | A complete MIG enable sequence |
| `global_access_map*.{bin,h}`, `user_access_map*.{bin,h}` | Access-control artifacts | Human-reviewed meaning of each binary entry |
| `ctxsw_ucode/.../ga100/net/NET[A-D]_*` | Four netlist/header/image families | Safe interchangeability with CMP firmware |
| `tools/pmlsplitter/chips/ga100/*programming_guide.txt` | Performance-monitor programming details | Fuse semantics |

## Newly surfaced fuse fields relevant to requested goals

These fields were missed by the basename transcript. Percentages are confidence in the narrow claim stated, not confidence that burning the field achieves an unlock.

| Narrow claim | Direct local evidence | Certainty | Reasoning and limit |
|---|---|---:|---|
| `FPF_SKU_CONVERSION` exists at `0x8242ec`, 16 bits, direct FPF primary/redundant rows `0xbe/0xbf` bits 15:0 | `private recovered source (location withheld)` | 98% | Exact GA100 header agreement; snapshot provenance is not independently authenticated. No non-header consumer explains encoding. |
| `FPF_TPC_ENABLED_COUNT0/1` exist at `0x8242f0/0x8242f4`, 8 bits each, in rows `0xbe/0xbf` bits 23:16 and 31:24 | `private recovered source (location withheld)` | 98% | Exact names, widths and aliases. Meaning of values and boot interaction remain unconfirmed. |
| `FPF_OVERLOCK_INFO` (header spelling) exists at `0x8242f8`, 4 bits, rows `0xc0/0xc1` bits 3:0 | `private recovered source (location withheld)` | 98% existence; 10% unlock semantics | Exact field definition, but no consumer outside generated headers/rmtest was found. The name alone does not prove overclock enablement or value encoding. |
| `FEATURE_FUSES_OVERRIDE_DISABLE` exists at `0x8203f0`, rows `0x12/0x13` bit 20 | `private recovered source (location withheld)` | 98% existence; 35% boot effect | The name is direct but no GA100 behavioral consumer/sequence was found. Treat as a possible irreversible override lockout, never a guessed prerequisite. |
| `OPENGL_EN` plus `OPENGL_EN_CONTROL` occupy rows `0x06/0x07` bits 18 and 19 | `private recovered source (location withheld)`; `private recovered source (location withheld)` | 96% mapping; 75% high-level semantics | Header and Ampere diagnostic consumer corroborate effective enable reporting, but not a CMP unlock recipe. |
| `NVS_EN`/control occupy row pairs `0x14/0x15` bit 31 and `0x16/0x17` bit 0; GA100 RM reads it as `HAL_FUSE_OPT_NVIDIA_NVS` | `private recovered source (location withheld)`; `private recovered source:771-774` | 97% mapping; 90% RM label | Direct GA100 header and consumer. Product capability and required policy/VBIOS remain untested. |
| `VGX_EN`/control occupy rows `0x16/0x17` bits 19/20; GA100 RM reads it as `HAL_FUSE_OPT_VGX` | `private recovered source (location withheld)`; `private recovered source:766-769` | 97% mapping; 90% RM label | Direct header and consumer; does not establish working vGPU/MIG. |
| `VP8_VP9_DISABLE`/control occupy rows `0x16/0x17` bits 1/2; GA100 RM says the fuse disables both codecs | `private recovered source (location withheld)`; `private recovered source:725-730` | 97% mapping; 90% software interpretation | Direct GA100 consumer, but decode engines also depend on NVDEC floorsweep/status, firmware and physical presence. |
| `NVENC_THROTTLE` exists at `0x820610` and is read by GA100 RM | `private recovered source (location withheld)`; `private recovered source:744-747` | 94% register/consumer; 20% physical location | No conventional alias is emitted here; absent `ga100_f.json`, do not infer a field-fuse location from register order. |
| `NVDEC_DISABLE` (5 bits), `NVENC_DISABLE` (2), `NVJPG_DISABLE` (1) and OFA disable options have option registers and CP/defective companions | `private recovered source (location withheld)` | 98% register existence; 0% physical FF map; 5% end-to-end plan | Names and widths are direct. Most disable/CP fields lack conventional alias macros in this header and need the missing FF descriptor or independent mapping. Defective fields are not interchangeable with disable fields. |

The FPF rows above are **direct primary/redundant FPF physical aliases**, not fuseless-fuse (`FF`) records and not a substitute for the missing FF descriptor. Their existence is not authorization to program them. The recovered FUB range `0xc0`–`0xdd` does not include the SKU/TPC-count rows `0xbe/0xbf`; `FPF_OVERLOCK_INFO` shares `0xc0/0xc1` with spare-field space, but no validated consumer, value encoding or authorized write semantics was recovered. In particular, option-register address order must never be converted into physical fuse order by arithmetic or architectural analogy.

## Additional unlock-surface triage

This table records the strongest filename-independent “something else” findings. `H` means the `integ` GA100 hardware header already linked above. Actionability is intentionally lower than field-existence confidence.

| Surface | Direct GA100 evidence | Certainty | Disposition |
|---|---|---:|---|
| Debug feature override | `DEBUG_FEATURE_SW_OVERRIDE_ENABLE` at `0x820148`, rows 0/1 bit 6 (`H:1028-1033,5391-5397`) | 98% mapping; 35% CMP behavior | Reversible-research lead only; not a permanent performance fuse |
| VGX/NVS branding | GA100 readers in `private recovered source:766-774` and branding consumers; direct aliases listed above | 97% mapping; 90% branding effect; ≤15% useful enablement | Branding cannot create SR-IOV capability, profiles, GSP support or licensing |
| SR-IOV/vGPU | `vgpuConfig.def:179-208` lists A100 IDs as SR-IOV host modes; no `20C1/20C2` entry or single GA100 SR-IOV fuse was found | 90% no-single-fuse conclusion; 95% software/identity dependency | Software/firmware/platform project; `VGX_EN` is insufficient |
| Display | `DISPLAY_DISABLE`, `DISP_HEAD_DISABLE` and `DISPLAY_DEFECTIVE` names exist, but `private recovered source (location withheld)` and `private recovered source:25-56` configure GA100 as `Displayless` | 98% names; 5% functional display unlock | Inventory only; generated names do not imply a usable display engine |
| BAR1/ReBAR | `BAR1_SIZE` at `0x820550`; `private recovered source:1770-1810` and `private recovered source:703-774` assign behavior to VBIOS/XVE/reset repair | 98% register; 10% fuse-route relevance | VBIOS/PCI-host/platform work; no physical alias/FF coordinate |
| HEVC policy | `HEVC_ENC_DISABLE` / `HEVC_DEC_DISABLE`; rows `0x2e/0x2f` bits 29/31; GA100 RM reader `private recovered source:641-649` | 98% mapping; 95% software effect; 20% end-to-end media | Still depends on ordinary engine floorsweep, firmware and physical engines |
| NVDEC high-security gates | `HS_DIS_NVDEC1..4` aliases at `H:6137-6143,6262-6268,7033-7053` | 98% mapping; 20% relation to usable instances | Do not substitute HS gates for `NVDEC_DISABLE` |
| MCHIP | `MCHIP_EN` at `0x820204` and GA100 reader `private recovered source:800-803` | 97% mapping; 5% NVLink relevance | No GA100 consumer binds it to NVLink; old SLI ancestry is not GA100 proof |
| NVLink reset gates | `NVLIPT_RESET_COND_DISABLE` / `NVLIPT_RESET_SEQ_DISABLE` at `0x821100/0x821104` | 98% existence; 5% actionability | Preserve/capture; no physical map or safe sequence |
| Clock/bin/Vmin calibration | `GPC2CLK_CAP`, `ATE_VMIN`, `SRAM_VMIN_BIN`, `SPEEDO0–2` and `CPM0–2/REV` names | 98% existence; ≤5% safe OC use | Hard no-go as experiments; can destabilize voltage/frequency policy |
| GC6 and partial-memory controls | `GC6_NVVDD_OK_THRESHOLD`, `GC6_ISLAND_DISABLE`, `HALF_FBPA_ENABLE`, `HALF_LTC_ENABLE` | 98% existence; 5% unlock value | Power/reliability/topology state; several behavior links are cross-architecture only |
| Row remapper | `ROW_REMAPPER_EN` at `0x82102c`, rows `0x30/0x31` bit 5 | 98% mapping; 5% useful unlock | Preserve as memory-reliability state, not capacity |
| WPR/VPR/SW-VPR | direct aliases for `WPR_ENABLED`, `VPR_ENABLED` and `SW_VPR_ENABLED` | 98% mapping; 0% performance value | Protected-region/security state; explicitly exclude |
| SKU/refurbished metadata | `REFURBISHED` alias plus `SKU_ID` / `INTERNAL_SKU` names | 98% existence; 20–80% reporting/policy meaning | Metadata/policy; inherited non-GA100 consumers cannot establish CMP behavior |

No entry in this table upgrades to a burn candidate merely because a primary/redundant alias is known. Where the only behavioral evidence is GP10x/GV100/Turing ancestry, it remains cross-architecture inference and is not silently assigned GA100 semantics.

## Empty files

Four basename-matched files are zero length:

- three old cuTensor `qFlex_GA100...` regression entries;
- `private recovered source (location withheld)`.

The full-path set adds two zero-length `tools/pmlsplitter/chips/ga100/pmlsplitter_error.txt` files, one in each tree. Their paired location/name makes an intentionally empty “no expected error” golden file plausible, but this is not proven. None is fuse evidence. Zero length alone does not demonstrate extraction truncation; the corresponding archive entries should be size-compared before calling any one expected.

## Coverage and confidence statement

- **100% confidence** in the path-count reconciliation: independent attachment parsing, live basename/full-path queries, and archive-manifest comparison agree exactly.
- **98% confidence** that the live tree is path-complete relative to the recorded archive manifest: all 456,323 manifest paths are present and counts reconcile after the 26 known local artifacts. This is not a whole-tree content hash.
- **95% confidence** in the extension/magic and family inventories: every one of the 1,556 full-path GA100 files was mechanically classified; unusual or proprietary formats may be mislabeled by host `file` magic.
- **No claim** that every byte was manually reverse-engineered. Text files were inventoried and searched; high-value definitions were inspected; binaries/ROMs require the separate format-aware report.
- Recovered/internal source is direct evidence of what this snapshot says, not automatically authoritative evidence of production GA100 silicon or a CMP170HX board. Hardware behavior, undocumented value encodings, safe burn ordering, and cross-architecture analogy remain explicitly unconfirmed unless independently corroborated.

