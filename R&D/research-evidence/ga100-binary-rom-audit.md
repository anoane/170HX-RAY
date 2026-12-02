# GA100 / CMP 170HX binary, ROM, and firmware audit

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


**Audit date:** 2026-11-17  
**Scope root:** `private recovered source (location withheld)` plus directly referenced GA100 fuse-source artifacts  
**Method:** static inspection only. No firmware, ROM, microcode, MODS binary, or GPU-facing program was executed.

## Executive result

This pass found useful evidence, but it did **not** find a hidden, ready-to-use CMP 170HX fuse map or a retail 170HX VBIOS.

The strongest binary-side findings are:

1. The two GA100 fuse blobs are complete, parseable Falcon containers, not visibly truncated files. `fub_ga100.bin` is a GFW-v2 image and `frb_ga100.bin` is a legacy-v2 image. Their headers account for every byte in each file.
2. The matching source tree shows that the GA100 FUB path writes a **row-bounded field-programmable fuse (FPF) range intended for spare-fuse use** through `FUSEADDR`/`FUSEWDATA`/`FUSECTRL`, then resenses FPF. Its row-only range also admits co-located `FPF_OVERLOCK_INFO` bits, without decoding or authorizing them. It is not evidence of an arbitrary fuseless-fuse (FF) row writer. Whether the checked-in source produced the exact checked-in blob is not proven by a reproducible-build hash.
3. All 104 GA100-path `.rom` files are MODS simulation/emulation/FPGA resources. Every one has a structurally valid PCI image, PCIR record, legacy checksum, and BIT table, but none advertises CMP 170HX device ID `10de:20c1` or `10de:20c2`. They are **not board-retail flash candidates** unless independent board-specific provenance and signature compatibility are established. Structural validity is not flash compatibility.
4. The `integ` and `dev` firmware trees are different snapshots/builds, not mirrors. Of 133 overlapping binary-like paths, only 45 are byte-identical; 88 differ. A difference between these trees is not, by itself, extraction truncation.
5. Three GA100 RISC-V ELFs can be parsed and disassembled with current LLVM. Thirty-three Falcon `.out` files use NVIDIA's Falcon ELF machine value `0xfa1c`; `file(1)` reports these as an unknown architecture, and generic LLVM cannot disassemble them. Thirty vendor-generated `elf32-falcon` `.objdump` listings are available and look structurally complete.
6. The generated listings expose SEC2 anti-rollback fuse reads, PMU fuse-backed configuration reads, and HBM-training code, but no named FF-row programmer, no CMP topology-fuse map, and no named SBFE/GPIO19/secure-WDATA operation. This is a lexical/symbol finding only; stripped or numeric-only logic could still exist.
7. Some `file(1)` labels are false positives: six custom firmware descriptor blobs are reported as PA-RISC COFF; a GSP signature blob is reported as a GTA audio index; and a GSPRM image is reported as a curses screen. File magic alone must not drive any flashing or execution decision.

## Evidence-status vocabulary

The following terms are deliberately not interchangeable:

| Status | Meaning in this report |
|---|---|
| **Inventoried** | Path, size/type class, and count were recorded. |
| **Triaged** | Magic/header/strings or companion metadata were inspected enough to classify the artifact's likely role. |
| **Disassembled** | Machine code was decoded either by current LLVM (RISC-V) or by a checked-in vendor-generated Falcon listing. |
| **Semantically understood** | A bounded behavior was supported by code, symbols, register definitions, and control flow. It does not mean the whole firmware was understood. |
| **Opaque** | Encryption, stripping, unsupported ISA, proprietary packaging, or missing build provenance prevents meaningful semantic recovery in this pass. |

## Coverage and hard limits

`private recovered source (location withheld)` is approximately 76 GiB and contains 404,103 regular files. It is not credible to claim that every byte of every unrelated CUDA, compiler, test, and documentation artifact was manually reverse engineered. This audit used a reproducible relevance boundary:

- every regular file whose **full path** contains `ga100`, case-insensitive: **1,556 files**;
- every GA100-path `.rom`, `.bin`, `.out`, `.elf`, `.objdump`, `.readelf`, `.nm`, `.map`, `.sections`, `.zbx`, `.hulk`, and compressed artifact;
- generic non-GA100 source reached from the GA100 fuse loader/accessor paths;
- workspace-wide targeted searches for fuse programming, FPF/FF, IFF/RIR, SBFE, GPIO19, secure WDATA, device IDs, Falcon, RISC-V, SEC2, PMU, FBFalcon, GSP, and VBIOS structures.

The separate basename-only count is 1,017 files; it is smaller because many relevant files have generic names beneath a `ga100/` directory. Counts in this report use the full-path definition.

### Extension inventory of the 1,556 GA100-path files

| Extension/class | Count |
|---|---:|
| `.h` | 726 |
| `.c` | 266 |
| `.rom` | 104 |
| `.bin` | 49 |
| `.ini` | 46 |
| `.out` | 33 |
| `.readelf` | 30 |
| `.objdump` | 30 |
| `.nm` | 30 |
| `.cfg` | 29 |
| `.cpp` | 23 |
| `.sections` | 21 |
| `.map` | 21 |
| no extension | 18 |
| `.txt` | 18 |
| `.sh` | 18 |
| `.ga100` | 15 |
| `.spc` | 9 |
| `.pl` | 9 |
| `.json` | 8 |
| `.dat` | 8 |
| `.gz` | 7 |
| `.mk` | 6 |
| `.zbx` | 4 |
| `.spec` | 4 |
| `.py` | 4 |
| `.hulk` | 3 |
| `.elf` | 3 |
| all smaller classes combined | 14 |

The important binary/reverse-engineering boundary is therefore 104 ROMs, 49 raw/custom binary blobs, 33 Falcon ELFs, 3 RISC-V ELFs, 4 ZIP-based simulator packages, and 3 test-license blobs. All were inventoried; semantic depth differs by class as documented below.

### `file(1)` magic triage

The largest reported classes were 723 C-source files, 387 ASCII-text files, 70 generic `data` files, 70 long C-source files, and 44 INI files. Binary-specific results were:

- 33 ELF32 files with unknown machine `0xfffffa1c`: NVIDIA Falcon ELFs;
- 3 ELF64 little-endian RISC-V executables;
- 73 PCI-ROM images directly recognized at offset zero;
- 31 ROM resource containers for which the PCI image starts later in the file and `file(1)` often says only `data`;
- 6 apparent “MS Windows COFF PA-RISC” files that are companion firmware descriptors, not PA-RISC programs;
- 1 apparent “GTA audio index” that is a GSP signature blob;
- 1 apparent “SVr2 curses screen image” that is a GSPRM firmware image;
- 4 ZIP archives with `.zbx` extension, all simulation/emulation resource packages.

These false positives are expected when short proprietary headers happen to match broad magic rules. Classification used path, companion filenames, headers, and references from source—not `file(1)` alone.

### Zero-length and apparent-missing-file check

Only six GA100-path regular files are zero length:

- three old cuTensor qFlex regression-data placeholders;
- `private recovered source (location withheld)`;
- `dev/.../tools/pmlsplitter/chips/ga100/pmlsplitter_error.txt`;
- `private recovered source (location withheld)`.

None is a ROM, firmware image, descriptor, fuse map, or generated disassembly.

There are 33 Falcon `.out` files. Eighteen have a same-stem `.objdump`; fifteen do not, mostly production/package variants for which no listing is shipped. That is an **absent companion artifact**, not proof that the `.out` itself is truncated. All 30 present `.objdump` files contain a format declaration, at least one “Disassembly of section” marker, a final newline, and no embedded NUL; their lengths range from 3,223 to 105,330 lines. They are structurally complete-looking, but source-archive provenance was not independently re-acquired and verified in this pass.

## Toolchain and representative commands

Installed static-analysis tools used:

- `file` 5.41;
- Homebrew LLVM `llvm-readelf`, `llvm-objdump`, `llvm-readobj`, and `llvm-nm` 23.1.1;
- Apple LLVM `objdump` 21.0.0;
- `shasum` 6.02;
- OpenSSL 4.1.0;
- `strings`, `xxd`, and `hexdump` from macOS.

Not installed or not usable from PATH: Ghidra, radare2/rizin, binwalk, a Falcon-capable current GNU/LLVM disassembler, and an NVIDIA Falcon decompiler. CUDA `nvdisasm` binaries exist elsewhere in the tree, but `nvdisasm` decodes GPU SASS, not Falcon firmware; using it here would be a category error.

Representative read-only commands:

```sh
find private recovered source -type f -print | awk 'tolower($0) ~ /ga100/'
file -- <GA100-path-files>
shasum -a 256 <artifact>
/opt/homebrew/opt/llvm/bin/llvm-readelf -h -l -S <riscv-elf>
/opt/homebrew/opt/llvm/bin/llvm-objdump -d <riscv-elf>
rg -n -i -g '*.objdump' -g '*.nm' -g '*.map' -g '*.readelf' -g '*.sections' \
  'SBFE|GPIO.?19|OPT_SECURE_FUSE_WDATA|00821108|821108|82048c|FUSEWDATA' private recovered source
```

The ROM results below came from a read-only parser that searched each resource for a valid `55 aa` PCI-ROM header, treated the PCIR pointer as relative to that image base, bounded every record against file length, checked the PCIR image length and code type, computed the legacy image checksum, found the BIT signature `ff b8 42 49 54 00`, and bounded each BIT token payload. It did not modify a ROM or claim to validate an NVIDIA signature.

## Development versus integration snapshot comparison

For GA100-path files in the binary-like set (`rom`, `bin`, `out`, `elf`, `objdump`, `readelf`, `nm`, `map`, `sections`, `gz`, `zbx`, `hulk`), paths were normalized below `private recovered source (location withheld)` and `private recovered source (location withheld)`:

- `dev`: **153** artifacts;
- `integ`: **182** artifacts;
- normalized overlap: **133** artifacts;
- dev-only: **20**;
- integ-only: **49**.

Of the 133 overlapping paths:

- **45** are byte-identical;
- **4** have the same size but different content;
- **84** differ in size.

| Extension | Identical | Same size, different bytes | Different size | Dev-only | Integ-only |
|---|---:|---:|---:|---:|---:|
| `.bin` | 1 | 2 | 11 | 5 | 16 |
| `.elf` | 0 | 0 | 1 | 1 | 0 |
| `.gz` | 0 | 0 | 2 | 3 | 0 |
| `.hulk` | 0 | 0 | 0 | 0 | 3 |
| `.map` | 1 | 0 | 7 | 0 | 5 |
| `.nm` | 1 | 0 | 10 | 3 | 5 |
| `.objdump` | 1 | 0 | 10 | 3 | 5 |
| `.out` | 6 | 0 | 7 | 2 | 5 |
| `.readelf` | 1 | 0 | 10 | 3 | 5 |
| `.rom` | 33 | 0 | 19 | 0 | 0 |
| `.sections` | 1 | 2 | 5 | 0 | 5 |
| `.zbx` | 0 | 0 | 2 | 0 | 0 |

Notable dev-only content includes additional ACR GA100 load/fmodel-load bundles, ctxsw network images NETA/NETB/NETD, and a large PMU RISC-V ELF/bundle. Notable integ-only content includes FUB/FRB, APM and GSP-RM ACR variants, nouveau SEC2, a GSPRM image, PMU/SEC2 measurement blobs, SEC2 APM/emu/encrypted GA10x-on-GA100 variants, and three HULK test-license files.

**Interpretation:** these are different build/release snapshots. A file existing on one side only, or changing size between sides, does not establish failed extraction. Confidence: **100%** for byte/hash comparison; **98%** for the snapshot interpretation.

## Complete GA100 `.bin` class inventory

All 49 GA100-path `.bin` artifacts were inventoried and classified by source references, location, filename, companion metadata, and magic:

| Functional class | Count | Triage status |
|---|---:|---|
| GA100 fuse binaries: FUB + FRB | 2 | Containers parsed; bounded source semantics recovered for FUB |
| Register access maps: global/user, dev+integ | 4 | Sized/hashed; data-table semantics not fully decoded |
| FECS/GPCCS ctxsw network images and measurements | 7 | Classified; opaque machine/data payloads |
| FBFalcon GA100-HBM images/descriptors, dev+integ | 4 | Companion listings/symbols triaged; HBM-init role confirmed |
| GSP RISC-V image/descriptor/signature sets, dev+integ | 6 | Companion ELF disassembled; raw signed-package details only partly decoded |
| GSPRM minimal image/descriptor | 2 | Classified; custom image opaque |
| PMU Falcon/RISC-V images, descriptors, measurement | 7 | Falcon listings and RISC-V ELF available; only fuse-relevant symbols triaged |
| SEC2 base/APM/RISC-V/emu/nouveau/encrypted images, descriptors, measurement | 17 | Falcon listings triaged; two explicitly encrypted payloads opaque |
| **Total** | **49** | |

The six descriptor blobs that `file(1)` labels PA-RISC COFF are included above as descriptors. The two SEC2 paths containing `image_*_encrypted.bin` remain opaque without keys and format-specific tooling. The three `.hulk` files are under `private recovered source (location withheld)`; they are test-license artifacts, not fuse maps. The four `.zbx` files are `ga100_simhbm.zbx` / `ga100_emuhbm.zbx` in dev and integ simulator-resource directories.

## FUB and FRB: exact container analysis

### Hashes and sizes

| Artifact | Size | SHA-256 |
|---|---:|---|
| `private recovered source (location withheld)` | 5,332 bytes | `72a0c26c9e3598218375d1129477859697bb70078c41fd16cf3caf2a85fc748a` |
| `private recovered source (location withheld)` | 4,792 bytes | `275c8f10ae84b82e31ad1bf206173269b26d7343631c998c004b81e28e74176b` |

### FUB (`fub_ga100.bin`)

The first word is `0x003c0201`, which the checked-in `FalconUCode::ParseBinaryGfwHeader` logic decodes as flags `1`, descriptor version `2`, descriptor size `0x3c` (60 bytes). The remaining descriptor fields give:

- stored size: 5,272 bytes;
- uncompressed size: 5,272 bytes;
- IMEM size: `0x1300` = 4,864 bytes;
- DMEM offset: `0x1300`;
- DMEM size: `0x198` = 408 bytes;
- secure IMEM start: `0x300`;
- secure IMEM size: `0x1000`.

The length identity is exact:

```text
60-byte descriptor + 4,864-byte IMEM + 408-byte DMEM = 5,332 bytes
```

There is no unexplained tail and no missing byte implied by the container. `FalconUCode::ParseBinaryGfwV2` at `private recovered source (location withheld)` independently documents the layout and bounds check.

### FRB (`frb_ga100.bin`)

FRB uses the legacy-v2 descriptor selected explicitly by the GA100 loader. Decoded fields are:

- version: 2;
- header: `0x20` = 32 bytes;
- IMEM size: `0x1100` = 4,352 bytes;
- DMEM size: `0x198` = 408 bytes;
- secure IMEM start: `0x300`;
- secure IMEM extent: `0xe00`.

Again the length is exact:

```text
32-byte descriptor + 4,352-byte IMEM + 408-byte DMEM = 4,792 bytes
```

### Entropy and similarity

Measured Shannon entropy in bits/byte:

| Region | FUB | FRB |
|---|---:|---:|
| Whole file | 7.8039 | 7.8063 |
| IMEM | 7.8249 | 7.8102 |
| DMEM | 7.3685 | 7.3642 |

High entropy is consistent with densely packed Falcon code/data and is **not sufficient to call these images encrypted**. Strings are mostly random-looking and not semantically useful. Same-position IMEM equality is only 26.75%; the blobs have a 130-byte common prefix and 96-byte common suffix, while same-position DMEM equality is 5.88%. They are distinct programs, not renamed duplicates.

### Loader behavior

`private recovered source (location withheld)` selects FUB as GFW-vx and FRB as legacy-v2. `ga100gpu.cpp:609-654`:

- runs the image on the SEC Falcon;
- resets other Falcons first;
- initializes mailbox 0 to `0xab`;
- waits up to 5,000 ms for halt;
- requires mailbox-0 progress `0x0000000f` and mailbox-1 error `0`.

This explains how MODS recognizes binary completion. It does **not** establish that arbitrary callers can run the binary on a production CMP card or that a successful mailbox result unlocks FF programming.

### What the GA100 FUB source actually supports

The checked-in GA100 FUB source is unusually informative:

- `private recovered source (location withheld)` triggers `DEBUGCTRL` FPF resense and waits for completion;
- lines 327-339 clear `FUSEADDR` and `FUSEWDATA`;
- lines 347-416 implement the actual write flow: reject zero data, enforce an allowed address range, require a raised FUSECTRL PLM, write `FUSEADDR`, write `FUSEWDATA`, issue `FUSECTRL_CMD_WRITE`, and poll for idle;
- `private recovered source (location withheld)` says current FUB use cases are limited to spare fuses and sets the range from FPF spare-fuse-0 primary alias through spare-fuse-16 redundant alias;
- the GA100 hardware header resolves those endpoint rows to `0xc0` and `0xdd`.

The primitive enforces that **row-address range**, not a per-field/per-bit allowlist. The header-spelled `FPF_OVERLOCK_INFO[3:0]` shares rows `0xc0/0xc1`, while `FPF_SKU_CONVERSION` and `FPF_TPC_ENABLED_COUNT0/1` occupy the excluded rows `0xbe/0xbf`. The documented intent is a bounded FPF spare-fuse flow, but “spare bits only” would overstate the source check. The overlap neither decodes `OVERLOCK_INFO` nor establishes a safe, authorized or public path to change it.

This is strong evidence for a **row-bounded FPF writer intended for spare-fuse use cases**. It is not a general FF-row writer and it does not contain the CMP 170HX FF topology map.

Important provenance limitation: no reproducible build, linker map, signing manifest, or source-to-blob hash was found that proves the exact `fub_ga100.bin` was built from exactly this source revision and configuration. The conclusion is therefore:

- source behavior: **97% confidence**;
- exact blob has identical behavior: **65% confidence**;
- blob is a general arbitrary-FF writer: **not supported; at most 5% confidence**.

## ROM / VBIOS resource audit

### Population and provenance

There are 104 GA100-path `.rom` files:

- 52 under `private recovered source (location withheld)`;
- 52 under `private recovered source (location withheld)`;
- 71 unique SHA-256 values because the two snapshots are not fully identical.

Every path is a MODS simulator/emulator/FPGA resource and filenames explicitly use `sim`, `emu`, or `fpga`. This provenance is decisive: these are test-platform ROMs, not recovered retail CMP 170HX board images.

Thirty-one start with an `NVGI` resource/container header; their embedded PCI image begins later. Seventy-three start directly with `55 aa`. A representative wrapped resource is:

```text
private recovered source (location withheld)
size:    231,424 bytes
SHA-256: 4c505dcb457cc45b3030cd993e39906d47162b7645549c6875b6c005d2bc86cd
PCI image base: 0x5c00
BIT offset relative to image: 0xb0
```

The dev copy has SHA-256 `049304ce671ee9e53a6c917cdb5d7000dd5ab904be6dfd2079b9d5cfa1e0cfce`, another direct example of snapshot divergence.

### PCIR results for all 104 files

Every file contains exactly one bounded, structurally valid legacy PCI image and PCIR record:

| Field/result | Count |
|---|---:|
| Valid PCIR parse | 104 |
| Parse failure / out-of-bounds structure | 0 |
| Vendor/device `10de:20bf` | 80 |
| Vendor/device `10de:2294` | 12 |
| Vendor/device `10de:233f` | 12 |
| CMP ID `10de:20c1` | 0 |
| CMP ID `10de:20c2` | 0 |
| Code type 0, last-image indicator `0x80` | 104 |
| Header size agrees with PCIR image length | 104 |
| Image fits in containing file | 104 |
| Legacy image checksum modulo 256 equals zero | 104 |

Image-base distribution:

- offset `0`: 73;
- offset `0x5c00` (23,552): 19;
- offset `0x5400` (21,504): 10;
- offset `0x200` (512): 2.

The PCIR pointer relative to image base is `0x170` (368) for 85 images and `0x70` (112) for 19. PCIR-declared image lengths are:

- 14,336 bytes: 10;
- 14,848 bytes: 21;
- 15,872 bytes: 30;
- 16,384 bytes: 27;
- 16,896 bytes: 12;
- 56,832 bytes: 4.

### BIT results for all 104 files

Every image has a BIT signature `ff b8 42 49 54 00`, BIT BCD version `0x0100`, 12-byte BIT header, 6-byte token header, valid BIT header checksum, and in-file token payloads.

- 85 images contain 17 tokens: `2 B C D I M N P S T U V x d p u i`;
- 19 images contain 16 tokens, omitting `S`: `2 B C D I M N P T U V x d p u i`;
- all 1,749 token payload ranges are in bounds;
- malformed/boundedness failures: 0.

### Flashing classification

The 104 files are **non-board retail flash candidates unless proven otherwise**. Confidence: **99%** based on location, naming, device IDs, and simulator-resource packaging. Even a checksum-clean, fully parseable simulator VBIOS may omit board power tables, GPIO/I2C topology, HBM board configuration, straps, signatures, or production policy expected by a physical CMP 170HX.

No artifact in this ROM set supports changing a CMP card to A100 merely by flashing. The audit confirms structural integrity only, not NVIDIA signature acceptance, board wiring compatibility, PCIe initialization safety, HBM safety, or device-ID authorization.

## ELF, generated-disassembly, and symbol audit

### RISC-V ELFs

The three actual RISC-V ELFs are:

| Artifact | Size | SHA-256 |
|---|---:|---|
| integ GSP `g_gsp_ga100_riscv.elf` | 699,600 | `499271666910ee2545d8c3295d0567114cdf714eb2f37da677772f11e49dbed7` |
| dev GSP `g_gsp_ga100_riscv.elf` | 691,984 | `b94d1671016cbce21152337021f7bc51ef89eec068db0ae8aa4a1b3624af414a` |
| dev PMU `g_c85b6_ga100_riscv.elf` | 15,032,640 | `2dbaffaabbf2c7c4625065d13eaf283b5e19d6c2273fa0ec2c6e7505905ebfcb` |

Current `llvm-readelf` and `llvm-objdump` parse/disassemble them. The integ GSP ELF is ELF64 little-endian RISC-V, entry `0x200681a0`, 26 program headers, and 57 section headers. It retains symbols and DWARF-related sections. Current LLVM decodes `_start` and a call to `appMain`, confirming that the file is not merely a mislabeled data blob.

Targeted symbol/string searches found no obvious GA100 FF programmer or CMP topology map in these ELFs. This does not exclude inlined, stripped, numeric-only, compressed, or inaccessible code/data.

### Falcon ELFs

All 33 `.out` files are ELF32 with machine value `0xfa1c`. Generic `file(1)` calls this an unknown architecture, but checked-in generated listings identify the target as `elf32-falcon`. Current LLVM can read portions of the ELF container but reports no supported disassembly target. The authoritative static decode available in this workspace is therefore the vendor-generated `.objdump`, supplemented by `.nm`, `.map`, `.readelf`, and `.sections` artifacts.

A representative SEC2 file is:

```text
private recovered source (location withheld)
SHA-256: 48e4c4153fddabdfcdf9e14806802e149c669c401381c6d98705b25ce975f6ae
entry: 0x3000
program headers: 5
section headers: 73
```

The dev SEC2 build differs: SHA-256 `6a205b21b48add12f8f62c1608e67305d060e555053d5a65c261b534d7c58e76`.

### Fuse-relevant generated symbols

The integ SEC2 symbol table contains:

```text
_sec2CheckFuseRevocationHS
_sec2GetHWFuseVersionHS_TU10X
_sec2GetHWFpfVersionHS_GA100
_sec2CheckFuseRevocationAgainstHWFpfVersionHS_GA100
_sec2GetSWFuseVersionHS_GA100
```

At `g_sec2uc_ga100.objdump:1432-1456`, `_sec2GetHWFpfVersionHS_GA100` reads BAR0 address `0x824248`, masks to the low byte, and iterates over the result. `private recovered source (location withheld)` identifies `0x00824248` as `NV_FUSE_OPT_FPF_UCODE_SEC2_REV`. This is strong evidence for **anti-rollback/version reading**, not topology-fuse writing.

The PMU symbol `_constructFuse` is only four bytes and disassembles as clear return register / return (`g_c85b6_ga100.objdump:6809-6814`). `_s_vfeVarReadFuse` and related VFE functions read fuse-backed configuration variables. They do not expose a burn sequence in the generated symbol set.

FBFalcon symbols are dominated by HBM initialization/training. No checked-in generated binary listing reveals a CMP FF row descriptor, a `ga100_f.json` equivalent, or a complete map from HBM/SM/PCIe/NVLink/ECC/MIG/NVDEC fields to physical burn rows.

### Exact negative lexical scan

Across all GA100-path generated `.objdump`, `.nm`, `.map`, `.readelf`, and `.sections` files, a case-insensitive search for:

```text
SBFE
GPIO19 / GPIO_19 / GPIO 19
OPT_SECURE_FUSE_WDATA
FUSEWDATA
0x00821108 / 821108
0x0082048c / 82048c
```

returned **zero hits**.

This statement has **100% confidence as a lexical result for the scanned text artifacts** and **low confidence as a semantic absence claim**. Register addresses may be constructed rather than materialized; symbols may be stripped; images may be encrypted; and the relevant path may exist only in host MODS code rather than firmware.

For comparison, the source tree does contain the relevant GA100 facts:

- `private recovered source (location withheld)`: `NV_FUSE_OPT_SECURED_BURN_FEATURE_ENABLE` at `0x00821108`;
- `private recovered source (location withheld)`: primary row 0 bit 30 and redundant row 1 bit 30;
- `private recovered source (location withheld)` and `6597-6603`: secure WDATA opt register `0x0082048c`, primary row `0x14` bit 15 and redundant row `0x15` bit 15;
- `private recovered source (location withheld)`: fuse-enable GPIO number 19;
- `private recovered source (location withheld)`: compares desired rows to cached rows, burns only `0 -> 1` bits, asserts the fuse-enable GPIO before writes, writes row/data/command, polls idle, deasserts GPIO, marks cache dirty, and verifies;
- `private recovered source (location withheld)`: SW-IFF write/readback flow;
- `gp10x_fuse.cpp:119-131`: generic/pre-Ampere ancestry checks both secure FUSECTRL and secure FUSEWDATA opt state. This last item is cross-generation implementation evidence, not proof that a particular GA100 production path behaves identically.

## What is and is not semantically understood

| Artifact/class | Inventoried | Triaged | Disassembled | Semantically understood |
|---|---:|---:|---:|---|
| 104 sim/emu ROM resources | 104/104 | 104/104 | n/a | PCI/PCIR/BIT structure only; payload policy not fully decoded |
| FUB/FRB containers | 2/2 | 2/2 | No local Falcon decoder for raw blobs | Header/load protocol; bounded FUB source behavior; FRB algorithm remains opaque |
| Falcon `.out` | 33/33 | 33/33 | 30 via vendor listings | Only selected fuse/HBM/security functions |
| RISC-V `.elf` | 3/3 | 3/3 | 3 with LLVM | Entry/control and targeted symbols only |
| Custom `.bin` descriptors/images | 49/49 | 49/49 | Companion-dependent | Role classified; most payloads not fully decoded |
| Explicit encrypted SEC2 payloads | 2/2 | 2/2 | 0 | Opaque without key/format support |
| Access-map binaries | 4/4 | 4/4 | n/a | Not decoded into named register policy in this pass |
| HULK license blobs | 3/3 | 3/3 | n/a | Test-license role only |
| ZBX packages | 4/4 | 4/4 | n/a | ZIP/package role; contents are simulator resources |

The principal unreviewed boundary is **deep semantic analysis of unrelated firmware functions and generic non-GA100 binaries**. The principal opaque boundary is **encrypted/stripped Falcon payloads and proprietary descriptors without a current decoder**. Neither boundary can honestly be converted into a “no hidden fuse logic exists” claim.

## Confidence ledger

| Claim | Confidence | Reason |
|---|---:|---|
| Full-path GA100 inventory contains 1,556 regular files | 100% | Direct filesystem enumeration with stated predicate |
| All 104 GA100 ROM resources have bounded PCIR/BIT structures and valid legacy checksum | 99% | Independent parser over every file; 1% reserved for parser implementation error |
| These 104 ROMs are sim/emu resources, not known retail CMP board ROMs | 99% | Directory provenance, naming, packaging, and non-CMP device IDs all agree |
| No ROM PCIR advertises `20c1` or `20c2` | 100% | Exhaustive field parse of all 104 PCIR records |
| FUB/FRB files are container-complete, not truncated at their declared boundary | 100% | Header sizes sum exactly to file sizes |
| Checked-in GA100 FUB source documents spare-fuse use, enforces FPF rows `0xc0–0xdd` and performs resense | 97% | Direct source/header evidence; the primitive's row-only check also admits co-located `FPF_OVERLOCK_INFO` bits |
| Exact FUB blob implements exactly that checked-in source | 65% | Loader/profile alignment, but no reproducible-build hash or signed build manifest |
| FUB is a general arbitrary FF row writer | 5% | Contrary to checked-in range/comment evidence; binary not fully disassembled |
| Dev and integ are distinct build snapshots | 98% | Large, internally consistent size/hash/content divergence |
| All present generated Falcon objdumps are structurally complete-looking | 98% | Format/section/final-newline/NUL checks; no source archive revalidation |
| SEC2 GA100 function reads FPF SEC2 revision at `0x824248` | 99% | Address visible in disassembly and exact GA100 header mapping |
| Generated listings contain no lexical SBFE/GPIO19/secure-WDATA hit | 100% | Exhaustive targeted text scan over stated extensions |
| No hidden implementation of those operations exists anywhere in firmware | 10% | Negative symbols cannot exclude stripped, numeric-only, encrypted, or inlined logic |
| No complete CMP FF topology map was recovered from binary artifacts | 95% | Exhaustive relevant artifact/name/symbol scan; opaque boundary remains |

## Consequences for the CMP 170HX research runbook

The binary evidence supports the following conservative statements:

1. Do not describe `fub_ga100.bin` as an arbitrary FF burner. The recoverable source describes a row-bounded FPF flow intended for spare-fuse use; its row-only check also admits co-located `FPF_OVERLOCK_INFO` bits, whose semantics and safe/public access remain unproven.
2. Do not treat any `private recovered source (location withheld)` file as a retail flash candidate. The correct runbook status is **sim/emu-only, structurally parsed, physical-board compatibility unconfirmed and unsafe to assume**.
3. Do not infer extraction failure from dev/integ differences or absent production `.objdump` companions. The two trees are different snapshots.
4. Keep SBFE, GPIO19, and secure WDATA evidence attributed to source/header paths. They were not corroborated by named generated-firmware symbols in this pass.
5. Keep the FF field-to-row map, redundancy/parity/ECC rules, device-specific existing burn state, and safe ordering classified as **unconfirmed**. Nothing in the audited binary set closes those gaps.
6. A successful glitch or permissive register read would not, by itself, validate a proposed fuse image. The missing information is semantic and device-specific, not merely write access.
7. Any tooling plan should distinguish five operations that the recovered code keeps separate: physical FF burn, FPF update through FUB, volatile software-IFF load, OTP RIR update, and resense/reset. Conflating them is a high-confidence error.

## Reproduction notes

Hashes in this report are SHA-256 over the raw files. No artifact was rewritten before hashing. ROM offsets are decimal/hex offsets into the containing resource; PCIR offsets are interpreted relative to the embedded PCI image base. A “valid checksum” means the legacy PCI image byte sum modulo 256 is zero; it does not mean a cryptographic signature was verified.

This report intentionally does not provide a burn image, fuse-write command sequence, or recommendation to flash a simulator ROM. The irreversible-write prerequisites—complete field map, live-device baseline, redundancy rules, power/voltage conditions, and verified recovery path—remain unproven.
