# GA100 firmware DSOV and early-boot static reverse engineering

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-23 (Europe/Rome)  
Method: read-only hashing, container parsing, exact-byte scans, Falcon/RISC-V
disassembly, source-to-binary correlation, and boot-path source tracing.  
Safety boundary: no bundled binary was modified, loaded, emulated against hardware,
flashed, signed, or executed on a GPU.

This is the DSOV/early-policy extension to the complete inventory in
[`ga100-firmware-artifacts-2026-11-23/`](ga100-firmware-artifacts-2026-11-23/README.md),
[`decrypted-firmware-inventory-2026-11-23.md`](decrypted-firmware-inventory-2026-11-23.md),
and [`ga100-binary-rom-audit.md`](ga100-binary-rom-audit.md). Exact evidence anchors
are also tabulated in
[`ga100-firmware-dsov-source-map-2026-11-23.tsv`](ga100-firmware-dsov-source-map-2026-11-23.tsv).

## Bottom line

1. The only named production `DISABLE_SW_OVERRIDE_STATUS` check found in the
   available SEC2 source is a PlayReady precheck dispatched to **GA102 and later**.
   Its pre-GA102 implementation, which includes GA100, is a success-returning stub.
   It is therefore a GA10x security-policy example, not evidence that this same
   check runs on GA100. Confidence: **99% for this source-tree dispatch**, not a
   claim about every NVIDIA ROM or later firmware build.
2. The target CMP 1585 June FWSEC directly reads `CRC_STATUS` at `0x00820070`
   and gates on both CRC fields. An H0 value of 7 provably reaches error `0x28b`,
   `UNCORRECTABLE_ERROR_IN_FUSE_BLOCK`. The same instruction skeleton occurs in
   the March CMP 10-GB and September A100 FWSEC builds. This is a real early fuse
   integrity gate. It is not a fuse-programming path and is not a DSOV check.
3. No direct `0x00820084` DSOV immediate exists in the target FWSEC, target HULK,
   current decrypted Booter, or executable sections of the three RISC-V ELFs.
   The complete bounded artifact-bundle scan also found zero exact DSOV bytes.
   This is a strong exact-literal result but only a **weak-to-moderate semantic
   absence result**: firmware can construct an address, load it from a table, or
   delegate the access to an earlier stage.
4. All four canonical card ROMs contain the same DevInit **condition-table entry
   147**, `<address=0x00820040, mask=1, compare=0>`. The exact schema and handler
   show that this is a read predicate, `(EN_SW_OVERRIDE & 1) == 0`, **not** an
   `EN_SW_OVERRIDE=1` write. Whether any executed script references condition 147,
   and what operation that predicate gates, remain unresolved. Treating the three
   dwords as an address/value/flag write record is a disproven interpretation.
5. In the inspected RM source, GA100 returns an FRTS size of zero, so the GSP
   driver does not re-extract and execute VBIOS FWSEC for FRTS on GA100.
   Authenticated GSP boot still uses Booter Load on SEC2 and then starts GSP.
   The VBIOS FWSEC remains relevant to an earlier VBIOS/DevInit context; the
   exact reset-ROM-to-DevInit handoff is not present in the retained artifacts.
6. No inspected artifact establishes a cold-persistent, non-OTP way to keep
   logical DSOV at zero. The evidence supports neither “VBIOS can make DSOV=0
   persistent” nor “this is impossible.” The correct state is **unconfirmed**.

## Scope, identities, and provenance

The existing bundle manifest remains the canonical all-file inventory: 203
binary/container artifacts, 141 matching analysis companions, and the related
comparisons described in its README. This pass concentrated on stages capable of
consuming early fuse policy.

| Artifact | Format/architecture and role | Exact identity / provenance |
|---|---|---|
| Target CMP 1585 ROM | 1,044,480-byte full SPI image; two copies of a legacy x86 PCI image beginning at `0x5e00` and `0x65e00`; BIT tables and V2 Falcon modules | SHA-256 `789e8f8d4c70dc9eb114c9fdcef6ed2d00aedf15a1eca522519de02042818723`; cmp.wiki target file; VBIOS `92.00.6D.00.0A`, internal BIT date `06/16/21`, legacy image string `04/07/22` |
| CMP 1586 corroborator | Same full-SPI form; target FWSEC/HULK containers byte-identical | SHA-256 `573a3f6862c5ff56fd3250e9d432fa33484ebdfd0c8a888de8f57c3cb871abac`; Discord message `1544692792909893733`, uploaded 2026-09-02 12:57:40 UTC |
| CMP 10-GB comparison | Same full-SPI form; different March FWSEC | SHA-256 `35e21b121848ab5293f9a98786e40f40c038824a6712adbbd239f4a1f169e099`; message `1555199403600642118`, uploaded 2026-10-01 12:47:12 UTC |
| A100 80-GB comparison | 1,048,576-byte full SPI image; different FWSEC/HULK builds | SHA-256 `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`; message `1570398088672051290`, uploaded 2026-11-12 11:21:20 UTC |
| Target June FWSEC secure plaintext | Raw Falcon secure-code slice, decoded as Falcon/fuc5; 46,080 bytes | SHA-256 `54a5e3ddc50f2c809b2b28901a2f532c61f84368f742c59aadb1dca60e09f108`; descriptor-bounded public-debug-key decryption; build 2021-06-03 |
| Target HULK secure plaintext | Raw Falcon secure-code slice; 13,824 bytes | SHA-256 `f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004`; descriptor-bounded public-debug-key decryption |
| Current Booter secure plaintext | Raw Falcon secure-code slice; 34,304 bytes | SHA-256 `0a1f5bda54da70d51bd552319f55ddbff3c40acdbfa524bb241d8d04bb86f0e8`; decrypted bytes and posted disassembly reproduce each other; message `1564159067931279480`, uploaded 2026-10-26 06:09:42 UTC |
| Target LS-UDE / DevInit engine | VBIOS Falcon-table application ID `0x08` (`LS_UDE`), target ID 1; V1 descriptor at ROM `0x3401c`; uncompressed Falcon/fuc5 IMEM `0x3404c..0x413cf` and DMEM `0x413d0..0x43eaf` | Descriptor plus 65,124-byte stored image SHA-256 `7a5b9b0d2177a8676abe3cf6e21fca87ad124125bb43ea7d6d2351f9777f9a19`; 54,148-byte IMEM SHA-256 `7b30aca9fd83958ea50b989961a5e9c4dd13938ed3b80b71828594e5f08cc3f5`; directly parsed from the target ROM |
| Internal Falcon `.out` set | 33 ELF32 files, machine `0xfa1c`; generated companions identify `elf32-falcon` | Exact hashes are in `FILE_MANIFEST.tsv`; development/integration implementation evidence, not owner-card production firmware |
| GSP integration ELF | ELF64 little-endian RISC-V, static, soft-float, debug/not stripped, entry `0x200681a0` | 699,600 bytes; SHA-256 `499271666910ee2545d8c3295d0567114cdf714eb2f37da677772f11e49dbed7` |
| GSP development ELF | ELF64 little-endian RISC-V, static, soft-float, debug/not stripped, entry `0x20069c5c` | 691,984 bytes; SHA-256 `b94d1671016cbce21152337021f7bc51ef89eec068db0ae8aa4a1b3624af414a` |
| PMU development ELF | ELF64 little-endian RISC-V, static, soft-float, debug/not stripped, entry `0x20090c7c` | 15,032,640 bytes; SHA-256 `2dbaffaabbf2c7c4625065d13eaf283b5e19d6c2273fa0ec2c6e7505905ebfcb` |

The V2 FWSEC/HULK descriptors bound the secure region at container-relative
`0x43c`. Only that AES-aligned secure region was decrypted; descriptor, nonsecure
code, and data stayed unchanged. Public-debug-key plaintext identity is **99%**
confident. It is not evidence that a production-signed module contains identical
plaintext. There is no compression layer in the retained FWSEC/HULK secure slices.
The current Booter has distinct nonsecure, encrypted secure, and data segments;
its associated 384-byte RSA signature is public signature material whose
association was not cryptographically reverified. The production Booter secure
region remains encrypted.

## Reproducible tooling and scan semantics

- [`tools/ga100_firmware_register_scan.py`](../tools/ga100_firmware_register_scan.py)
  is a standard-library, read-only scanner. It defaults to `SHF_EXECINSTR` sections
  for ELF and scans the whole file for raw/container formats. Exact little-endian
  dword hits are candidates, not automatic code references.
- Falcon raw slices were decoded with `envydis` from official envytools commit
  `f102b82381f3f11cee113d16374c87091db039d9`, using
  `envydis -n -m falcon -V fuc5 -F crypt -i FILE`. The locally built decoder hash
  was `68b9af6a49c54ac6c71667d9112bbbc1ca93162610925a0071ecf17c27f64058`.
- An official envytools `nvbios` build was also used. Its hash was
  `0f3e63642fb383ed03748a309617a2bb1836c86a4eda56b822751bcc59118da7`.
  It identifies the PCI/BIT headers and VBIOS identity, but this old parser does
  not know GA100 and emits later-table/OOB errors. No conclusion below depends on
  its unsupported later-table decode.
- Every scan was static. No binary from an archive was executed.

The bounded bundle command examined 470 retained files and reported:

| Exact constant | Hits | Interpretation |
|---|---:|---|
| `FUSECTRL` `0x00820000` | 4 | Raw GSP image/sign-container candidates; corresponding ELF executable-section scan has zero, so none is promoted to code |
| `ENABLE_FUSE_PROGRAM_STATUS` `0x00820078` | 0 | Exact-byte absence only |
| `DISABLE_FUSE_PROGRAM_STATUS` `0x0082007c` | 0 | Exact-byte absence only |
| `DISABLE_SW_OVERRIDE_STATUS` `0x00820084` | 0 | Exact-byte absence only |
| `IFF_RECORD` `0x00820050` | 0 | Exact-byte absence only |
| `IFF_SW_FUSING` `0x00820088` | 0 | Exact-byte absence only |
| `RESENSE_DISABLE` `0x00821058` | 0 | Exact-byte absence only |
| `EN_SW_OVERRIDE` `0x00820040` | 184 | Predominantly simulator ROM data; eight validated hits are condition-entry addresses in the two PCI-image copies of each of four card ROMs |
| `CRC_STATUS` `0x00820070` | 85 | Many raw-ROM candidates; target FWSEC hit independently validated as an instruction |

All 36 ELF files seen by this command had zero known-register dword hits in
executable sections. Falcon immediates and dynamically constructed addresses need
not appear as aligned ELF-section dwords, so this cannot establish semantic absence.

## What DSOV means in the available implementation

The GA100 hardware header maps:

- `EN_SW_OVERRIDE` to `0x00820040`, RW, bit 0;
- `IFF_RECORD` to `0x00820050`, RW, start and last fields;
- `CRC_STATUS` to `0x00820070`, read-only;
- `DISABLE_SW_OVERRIDE_STATUS` to `0x00820084`, read-only, bit 0;
- `IFF_SW_FUSING` to `0x00820088`, RW, bit 0.

These are register-interface facts, not a statement that a particular firmware
stage accesses each register.

The explicit SEC2 function at
`private recovered source (location withheld)` checks DSOV only when the SEC2
Falcon is in production mode. It reads `NV_FUSE_DISABLE_SW_OVERRIDE_STATUS` and
returns `FLCN_ERR_HS_CHK_SW_FUSING_ALLOWED_ON_PROD` if bit 0 is not one. Its caller
at `private recovered source (location withheld)` places it in the PlayReady
high-security precheck.

The controlling dispatch is decisive for this tree:

```text
sec2.def:988-998
  CHECK_DISABLE_SW_OVERRIDE_FUSE_ON_PROD_HS
  STUB_RETURNS => FLCN_OK
  _GA10X       => [ GA102_and_later ]
  _STUB        => [ ALL, -GA102_and_later ]
```

GA100 precedes GA102 and is therefore in the stub set. Confidence is **99%** that
this named function is not a GA100 DSOV consumer in this source build. Confidence
is **0%** that this proves no proprietary boot ROM, DevInit ucode, production-only
module, or later source revision consumes DSOV on GA100.

## Target FWSEC: direct fuse-integrity control flow

At secure-plaintext file/code offset `0x3e87`, the target June FWSEC contains:

```text
00003e87: da 70 00 82 00      mov   r10, 0x00820070
00003e8c: 7e 23 10 00         lcall 0x1023
00003e90: c4 a9 07            and   r9, r10, 0x7
00003e93: b3 99 07 9b 08      bra    r9 == 7, 0x472e
00003e98: c7 a9 44            extr   r9, r10, bits 6:4
00003e9b: b3 9d 07 61 08      bra    r9 != 7, 0x46fc
00003ea0: 3e 2e 4b 00         lbra   0x4b2e
...
0000472e: 41 8b 02            mov    r1, 0x28b
00004731: 3e 19 4a 00         lbra   0x4a19
```

The literal begins one byte into the `mov`, at file offset `0x3e88`. The GA100
header defines CRC values 4 = not present, 5 = present/no errors, 6 =
present/corrected errors, and 7 = present/uncorrected errors for both H0 and H1.
The ucode postcode header defines `0x28b` as
`NV_UCODE_ERR_UNCORRECTABLE_ERROR_IN_FUSE_BLOCK`.

The direct H0 result is **99%** confident: H0 value 7 reaches the named error.
The target disassembler does not recover a valid basic-block boundary at the
H1==7 long-branch destination `0x4b2e`; forcing decode there starts with an unknown
instruction and then apparent table/data. Therefore this report does not invent a
precise H1 target. Independent GA100 RM source classifies either H0==7 or H1==7 as
an uncorrectable fuse condition, raising the semantic H1 conclusion to **95%**.

The semantic instruction skeleton repeats in two independent comparison builds:

| FWSEC | CRC instruction | H0-error target | Error load |
|---|---:|---:|---:|
| target CMP 1585, June | `0x3e87` | `0x472e` | `0x28b` |
| CMP 10-GB, March | `0x3e87` | `0x470e` | `0x28b` |
| A100, September | `0x40f9` | `0x4967` | `0x28b` |

The opcodes and field tests match, while branch displacements differ. Calling the
entire byte sequence “identical” would be wrong. Confidence that this is common
GA100 FWSEC fuse-integrity logic is **98%**.

### Direct target-FWSEC fuse-block operands

The following is a complete census of direct `mov rN, 0x82xxxx` operands in the
target secure slice for the bounded `0x820000..0x825fff` range. Offsets identify
the instruction start, not necessarily a read or write. Addresses can also be
data, comparison constants, or dispatch-table entries.

```text
0x820070: 0x3e87
0x8200d0: 0x260c,0x261b,0x2ab9,0x2ac5
0x8200dc: 0x2627,0x2633,0x2ace,0x2ada
0x820228: 0x5dda
0x820258: 0x033e
0x82033c: 0x2d9f
0x8203f4: 0x2b51
0x820434: 0x3af8
0x8204bc: 0x23c8,0x64c8
0x8204d8: 0x64b9
0x8204f4: 0x23b8
0x820584: 0x2b2d,0x2b60,0x2ba6,0x3bf8,0x3d7b
0x820684: 0x4a75
0x8206f4: 0x5d3d
0x820788: 0x70e6
0x82078c: 0x70d3
0x820790: 0x70c6
0x820794: 0x70b9
0x820798: 0x70ac
0x82079c: 0x709f
0x820800: 0x6b38
0x820804: 0x61f9
0x820814: 0x712c,0x729e
0x820818: 0x7138
0x82081c: 0x61bb,0x6463,0x69be,0x6fc4
0x820824: 0x703c
0x820838: 0x61c5,0x6fcb
0x820858: 0x61ca
0x8208b8: 0x6fd4
0x820938: 0x6814,0x7290
0x8209bc: 0x6321,0x6fe9
0x8209fc: 0x6fee
0x820a40: 0x66bd
0x820b90: 0x7085
0x820b94: 0x7092
0x820c14: 0x269b,0x5bf7,0x5e2c
0x820c1c: 0x621b
0x820d38: 0x26b2,0x5be6,0x67e2,0x7164
0x820db8: 0x2daa
0x820e18: 0xae0c
0x822800: 0x701d
0x822820: 0x7022
0x823800: 0x49ae
0x823804: 0x2b91,0x2b9d
0x823808: 0x2b6f,0x2b88
0x82380c: 0x2ae3,0x2af4
0x823810: 0x2afd,0x2b0d
0x823824: 0x2511,0x251f,0x2b3c,0x2b48
0x823828: 0x5e03
0x82382c: 0x2b16,0x2b24
0x824254: 0x03c2
0x8242fc: 0x7ed7
0x825800: 0x0349
```

Selected header-identified operands include ECC enable (`0x820228`), GFW revision
(`0x820258`), privileged-security enable (`0x820434`), device-ID software-override
disable (`0x820584`), NVLink disable (`0x820684`), TPC-per-GPC reconfiguration
(`0x820788..0x82079c`, `0x820b90..0x820b94`), FBPA/FBIO/FBP/NVDEC controls, and
feature-override ECC/readout registers (`0x823800..0x82382c`). The device-ID and
NVLink operands are followed by the same read-like helper used by the validated
CRC path and are then masked/tested. Confidence that target FWSEC consumes those
logical status fields is **95%**; the higher-level policy outcome still requires
full call-graph recovery.

Neither `0x820040` nor `0x820084`, `0x820050`, `0x820088`, or `0x821058` occurs as
a direct immediate in this census. That does not exclude table-driven or computed
access.

## HULK, Booter, and RISC-V results

Target HULK has direct operands for ucode revision/identity and other fuse fields,
including `0x820258`, `0x82025c..0x820274`, `0x8204d8`, `0x82056c`, `0x8206f4`,
`0x824254`, and `0x825800`. It has no direct DSOV or EN_SW immediate.

The current Booter has direct operands `0x820344`, `0x820348`, `0x820434`,
`0x820c14`, `0x820d38`, and `0x824310`. It has no direct DSOV or EN_SW immediate.
Values beginning with `0x82` outside the bounded register range also occur as
ordinary constants; they were not mislabeled as MMIO.

The target ROM's unencrypted LS-UDE IMEM was independently bounded by its V1
descriptor and decoded as Falcon/fuc5. Its 54,148-byte IMEM contains no exact
little-endian DSOV, EN_SW, IFF-record, IFF-software-fusing, CRC-status, or
resense-disable dword. This is expected for an interpreter that consumes register
addresses from DevInit tables. Confidence is **100%** for exact-literal absence and
only **25%** for semantic absence.

Executable-section scans of both GSP ELFs and the PMU ELF found no exact known
register immediates. A whole-file PMU scan found DSOV bytes at:

- file `0x963d1a` in `.debug_info`;
- file `0xd8857c` and `0xd885c3` in `.debug_loc`.

The bytes are operands in DWARF expressions and are not executable references.
Confidence: **99%** for section classification. This corrects the tempting but
wrong conclusion that a raw whole-ELF DSOV hit proves PMU code reads DSOV.

## VBIOS DevInit EN_SW condition entry

Each canonical card ROM has its first PCI image at absolute `0x5e00`, `PCIR` at
image-relative `0x70`, image length `0x6200`, code type 0, and final-image flag
`0x80`. A second byte-identical PCI image copy begins at `0x65e00`. The PCI IDs are:

| ROM | PCI vendor:device |
|---|---|
| target CMP 1585 | `10de:20c2` |
| CMP 1586 | `10de:20c2` |
| CMP 10-GB | `10de:2082` |
| A100 80-GB | `10de:20b5` |

The BIT header is at image-relative `0xb0`. BIT token `I`, version 1, points to
`0x18d` and has 36 bytes. All four ROMs contain the same 18 little-endian words:

```text
03ae 0000 0000 03b2 0000 0b1a 03b2 0000 0b1a
0000 035a 596d 0000 0000 5fb5 0000 0000 0000
```

The documented 15-word `BIT_DATA_NVINIT_PTRS_V1` layout decodes the important
tail as:

- `DevinitTablesPtr = 0x035a`;
- `DevinitTablesSize = 0x596d`;
- `BootScriptsPtr = 0` and `BootScriptsSize = 0`;
- `NvlinkConfigDataPtr = 0x5fb5`.

The final six bytes exceed the documented 30-byte form and remain reserved or
unknown. The DevInit table therefore spans image-relative `[0x35a, 0x5cc7)`.

The target ROM's BIT `p` token leads to the Falcon application table at absolute
`0xc154`. Application ID `0x08` is `LS_UDE`; its V1 descriptor is at `0x3401c`.
The descriptor identifies uncompressed Falcon IMEM at `0x3404c` (size `0xd384`),
DMEM at `0x413d0` (size `0x2ae0`), and an application-interface table at
`0x41408`. Its first interface-ID-1 entry points to the 56-byte
`FLCN_APPIF_DEVENG` structure at `0x42bcc`. That structure decodes as:

```text
version/size       = 1 / 0x38
tablesPhysBase     = 0x1ae0
tablesVirtBase     = 0x035a
scriptPhysBase     = 0x7500
scriptVirtBase     = 0
scriptVirtEntry    = 0
condition table    = 0x03b2
data-arrays table  = 0x0b1a
```

This independent deployed-module metadata agrees with BIT I: the tables begin at
image-relative `0x35a`. The source definition of `FLCN_APPIF_DEVENG` explicitly
names `tablesPhysBase`, `tablesVirtBase`, `condTblVirtBase`, and
`dataTblVirtBase`. Thus the interval `[0x3b2,0xb1a)` is the condition table. Its
size is `0x768`, exactly 158 records of 12 bytes.

The same application-interface decode on the 1586, CMP 10-GB, and A100 ROMs gives
the same virtual table base `0x35a`, condition base `0x3b2`, and data-array base
`0xb1a`. The three CMP ROMs have byte-identical LS-UDE IMEM
(`7b30aca9fd83958ea50b989961a5e9c4dd13938ed3b80b71828594e5f08cc3f5`);
A100 has a different IMEM build, while retaining those table
bounds. This is independent cross-image corroboration of the record boundary, not
evidence that condition 147 is selected.

The source-backed record schema is `CONDITION_ENTRY_FMT "3d"`:

```c
struct CONDITION_ENTRY {
    uint32_t condAddress;
    uint32_t condMask;
    uint32_t condCompare;
};
```

The handler reads the register, ANDs it with `condMask`, and clears the current
condition flag if the result differs from `condCompare`. At condition-table index
147, image-relative `0xa96`, all four images contain:

```text
40 00 82 00  01 00 00 00  00 00 00 00
```

This is exactly `<condAddress=0x00820040, condMask=1, condCompare=0>` and occurs at
absolute `0x6896`; the duplicate PCI image repeats it at `0x66896`. It means:

```text
condition 147 succeeds iff (read32(EN_SW_OVERRIDE) & 1) == 0
```

The bytes, index, schema, and read-predicate semantics are each **99-100%**
confident. The prior address/value/flag interpretation is wrong. In particular,
the superficially matching 12-byte `IN_CMD_RWR` command structure belongs to an
nvflash/PMU command interface; it does not override the exact BIT condition-table
boundary, record count, `CONDITION_ENTRY` schema, and condition handler.

What remains unresolved is which executed DevInit opcode or compiled path, if any,
selects condition ID 147, and what subsequent operation it gates. A dormant table
entry is possible. In all four ROMs the classic InitScript table begins with the
zero `SCRIPT_TERMINATE` entry, BIT reports zero boot-script pointer/size, and the
first PCI-image bytes contain no direct `INIT_CONDITION ('u'), 0x93` sequence.
Those facts rule out the simplest classic-script reference, but not a compiled,
indirect, or externally supplied selector. Confidence that condition 147 is
evaluated on every boot is therefore only **20%**; confidence that the tuple writes
EN_SW or proves a live value of one is **0%**. Its identical presence in CMP 8-GB,
CMP 10-GB, and A100 ROMs also makes
it useless as a product discriminator. Static disassembly of the target LS-UDE
IMEM found no direct DSOV, EN_SW, IFF-record, IFF-software-fusing, or resense-disable
literal; generic table-driven access is the expected mechanism and prevents this
absence from proving the condition is unused.

## Bounded boot-chain reconstruction

The available evidence supports this partial ordering:

```text
GPU reset / immutable early logic        (not present; ordering unresolved)
  -> VBIOS / DevInit context             (BIT-I tables and target FWSEC present)
  -> host RM authenticated-GSP setup
       GA100: FRTS size = 0, so this path skips VBIOS-FWSEC extraction/execution
       Booter Load executes on SEC2 with mailbox1 = WPR metadata page
  -> Booter authenticates/boots GSP-RM in WPR2
  -> GSP RISC-V starts
```

Source anchors:

- `kernel_gsp.h:517-546` returns FRTS size zero for GA100 and marks FWSEC-FRTS
  execution unsupported for GA100.
- `kernel_gsp.c:1283-1314` gates VBIOS extraction and FWSEC parsing on a nonzero
  FRTS size.
- `kernel_gsp.c:1316-1325` states Booter Load/Reload/Unload lifecycle roles.
- `kernel_gsp_secboot_tu102.c:60-88` runs Booter Load on the SEC2 Falcon and passes
  the WPR metadata address in 4-KiB-page units via mailbox1.
- `kernel_gsp_tu102.c:502-521` takes the Booter Load path for authenticated GSP.

This proves an RM/GSP boot path for the inspected source tree, not the full power-on
root of trust. It also prevents a specific wrong inference: absence of DSOV in the
current Booter does not prove VBIOS FWSEC/DevInit never consumed it, and presence of
FWSEC in the ROM does not mean the GA100 GSP driver later re-runs it for FRTS.

The GA100 GSP source does read `NV_FUSE_OPT_SECURE_GSP_DEBUG_DIS` to select debug
mode. That is a separate security fuse, not DSOV.

## Persistent-DSOV implications

The current evidence supports the following statements:

| Statement | Confidence | Reason |
|---|---:|---|
| DSOV status is exposed as read-only bit 0 at `0x820084` | 99% | GA100 hardware definition |
| The named SEC2 production DSOV check is GA10x/GA102+, not GA100, in this tree | 99% | explicit HAL dispatch and stub |
| Target FWSEC performs early fuse CRC integrity checks | 98% | target disassembly, field definitions, two independent builds |
| Target FWSEC directly consumes device-ID override-disable and NVLink-disable fields | 95% | direct addresses followed by read-like helper and masks/tests |
| Target/current FWSEC, HULK, and Booter have no direct DSOV immediate | 100% exact-literal result; 45% semantic absence | computed/table-driven access remains possible |
| VBIOS condition 147 tests `(EN_SW & 1) == 0` | 100% bytes/index; 99% semantics | exact condition-table bounds, 12-byte schema, and read/AND/compare handler |
| Condition 147 is evaluated on every boot | 20% | table membership is proved; classic script table terminates immediately and no direct `u,0x93` occurs, while compiled/indirect selection remains possible |
| The former “EN_SW=1 write tuple” makes DSOV=0 persistent | 0% | tuple is a read predicate, not a write; no persistence mechanism follows from it |
| A non-OTP cold-persistent DSOV mechanism exists | **unconfirmed** | neither positive nor impossibility evidence |

The strongest next read-only work is to recover the DevInit opcode or compiled
call path that selects condition ID 147 and identify the operation gated by it,
establish immutable-ROM/DevInit/FWSEC ordering, and characterize reset domains for
software-IFF SRAM. A valid persistence claim needs observations across a
fundamental reset before any mutable signed stage can replay state. Late
Booter/GSP changes cannot be assumed to retroactively alter earlier policy
decisions.

## Why emulation was deferred

Falcon instruction decoding is sufficient for anchored static facts, but faithful
execution requires the exact IMEM base/entry, DMEM image and relocations, BAR0/MMIO
side effects, privilege state, signatures/authentication state, mailbox contents,
and reset-time register values. The unresolved branch into mixed code/table data at
`0x4b2e` is an additional warning against pretending a linear raw-slice decode is a
complete program model.

No controlled emulator was run because those prerequisites are not established.
Executing a raw secure slice from offset zero with synthetic zeroed MMIO would
produce attractive but false reachability results. Emulation becomes appropriate
only after the container descriptor and entry state are reconstructed and MMIO is
modeled as an explicit, side-effect-free harness. This is a methodological blocker,
not a hardware-access blocker.

## Corrections to preserve

- Do not transfer March CMP 10-GB raw FWSEC offsets to the target June build.
- Do not call the CRC sequence byte-identical across builds; its semantic skeleton
  matches, while branch displacements and destinations differ.
- Do not report PMU whole-ELF DSOV bytes as code; all three are DWARF metadata.
- Do not apply the GA10x PlayReady DSOV check to GA100; the HAL dispatch explicitly
  stubs pre-GA102.
- Do not infer live `EN_SW_OVERRIDE=1` from the ROM tuple.
- Do not describe the ROM tuple as an EN_SW write: it is condition entry 147,
  testing `(EN_SW_OVERRIDE & 1) == 0`.
- Do not infer “no DSOV consumer exists” from a direct-immediate scan.
- Do not infer that GA100 RM re-runs VBIOS FWSEC for FRTS; its dispatched FRTS size
  is zero in the inspected source.

All uncertainty labels above are deliberate. None of these static results authorizes
fuse writes, ROM flashing, or runtime microcode replacement.
