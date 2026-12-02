# GA100 firmware EN_SW and register-constant mining (2026-11-23)

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


## Status and scope

This is a read-only Stage-5 evidence report.  It does **not** prescribe or
perform OTP programming, voltage glitching, firmware replacement, or any
other irreversible action.

The main result is that simple little-endian dword scans materially
under-count fuse-register references:

- GA100 Falcon code synthesizes indexed register addresses as a quarter
  address such as `0x20820e`, adds an index, then shifts left by two;
- GA100 RISC-V code synthesizes 32-bit addresses with `lui` plus a signed
  `addi`;
- LS-UDE uses BAR0-window addresses (`0x14000000 + register`) rather than the
  bare register number.

Those three patterns recover real, header-corroborated register references.
They do **not**, by themselves, establish what every surrounding routine does.

The second result is negative but important: none of the target CMP 1585
FWSEC, HULK, or bounded LS-UDE IMEM images contains a proved direct
DSOV/`DISABLE_SW_OVERRIDE_STATUS` decision or an EN_SW write path.  EN_SW,
DSOV, IFF, and RIR therefore must not be collapsed into one concept.

Classification used below:

- **Verified**: byte/instruction evidence plus an exact GA100 descriptor or
  independently matching implementation.
- **Inference**: the bytes and control flow are real, but a hardware-internal
  effect is inferred from names, call sites, or repeated architecture
  patterns.
- **Unknown**: the available artifacts do not prove the claim.

## Reproducibility ledger

| Artifact | SHA-256 | Relevant bounds / role |
|---|---|---|
| `ga100-firmware-artifacts-2026-11-23/rom-slices/cmp1585-fwsec/secure.decrypted.bin` | `54a5e3ddc50f2c809b2b28901a2f532c61f84368f742c59aadb1dca60e09f108` | 46,080-byte target Falcon/fuc5 FWSEC secure code |
| `ga100-firmware-artifacts-2026-11-23/rom-slices/cmp1585-hulk/secure.decrypted.bin` | `f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004` | 13,824-byte target Falcon/fuc5 HULK secure code |
| `.../rom-slices/cmp10gb-fwsec/secure.decrypted.bin` | `ea17decb645981723ac73d26cb75dec1f2a04ea58ee3a0b61ce4109faaeb34a5` | March-build comparison FWSEC; offsets are not transferable to target |
| `.../rom-slices/a100-fwsec/secure.decrypted.bin` | `9a7e7ede58750b3d70e662cc750009b1203c042ba998ec133461e5889f79bc46` | A100 comparison FWSEC |
| `.../rom-slices/a100-hulk/secure.decrypted.bin` | `c4d9a2f23a50ec41ffc57f65dce564c9cc906d562260f2b1cc5a0d2682385934` | A100 comparison HULK |
| `ga100-firmware-artifacts-2026-11-23/card-roms/cmp170hx-1585-92.00.6D.00.0A.rom` | `789e8f8d4c70dc9eb114c9fdcef6ed2d00aedf15a1eca522519de02042818723` | target VBIOS; LS-UDE IMEM at ROM `0x3404c`, size `0xd384` |
| extracted target LS-UDE IMEM | `7b30aca9fd83958ea50b989961a5e9c4dd13938ed3b80b71828594e5f08cc3f5` | 54,148-byte Falcon/fuc5 code; offsets below are IMEM-relative |
| `ga100-firmware-artifacts-2026-11-23/public-rop/extracted/handoff_ROP/TOOLS/booter/booter_ga100_current.decrypted.bin` | `0a1f5bda54da70d51bd552319f55ddbff3c40acdbfa524bb241d8d04bb86f0e8` | 34,304-byte current GA100 Booter comparison image |
| `.../pmu/bin/g_c85b6_ga100_riscv.elf` | `2dbaffaabbf2c7c4625065d13eaf283b5e19d6c2273fa0ec2c6e7505905ebfcb` | development/integration PMU ELF with symbols; not asserted to be deployed on the card |
| `private recovered source (location withheld)` | `6eeb4a186bbe356c7404dab3acc4c5ec5b9aed097ce984dce87745b8d24b66c3` | GA100 register-name/field corroboration |
| `private recovered source (location withheld)` | `158f957f805d0a9af4e9e536e9c7c30f7e8737d73cef9337b1aae667a19f5344` | conventional Ampere HW/SW-IFF sequences |
| `private recovered source (location withheld)` | `e087f79a46543a1268324034fc983879abe9a7b2b714ae55d9a4fef0765d2e63` | generic direct OPT override, raw read, and resense sequences |
| `private recovered source (location withheld)` | `4418726ce0b62cd53478c357513bbd6b9796efb2bef2a0eedf83837a1a71300f` | separate FPF override/read/resense sequence |

The Falcon disassemblies were produced with `envydis -m falcon -V fuc5`
(`-F crypt` for the decrypted secure slices).  The `envydis` binary used for
this pass has SHA-256
`68b9af6a49c54ac6c71667d9112bbbc1ca93162610925a0071ecf17c27f64058`.
RISC-V evidence comes from the sibling checked-in `objdump` and was checked
against the ELF.

The source links used to name registers are:

- private recovered source (location withheld), notably EN_SW at lines 102-107, IFF_RECORD at 108-115, DSOV status at 191-194, and IFF_SW_FUSING at 195-200;
- private recovered source (location withheld), especially lines 112-165 and 168-239;
- private recovered source (location withheld), especially lines 108-168 and 207-252;
- private recovered source (location withheld), especially lines 96-115, 138-153, 183-187, and 212-225.

These are private-development artifacts and remain in the non-sanitized
evidence tree.  No conclusion in this report should be silently moved into a
sanitized/public tree without rewriting provenance.

## Corpus coverage and boundary

The manifest-backed exact-immediate pass covers 470 retained files, including
all 203 binary/container files and their analysis companions in the bounded
GA100 inventory, four canonical card ROMs, extracted secure slices, Booter
artifacts, 33 Falcon ELFs, and three principal RISC-V ELFs.  Its direct results
remain as previously recorded: zero exact `0x820084`, `0x820050`, `0x820088`,
or `0x821058` dwords, while raw/container hits for `0x820040` are dominated by
ROM condition-table data.  This report does not relabel raw-file bytes as
instructions.

For the deeper pass, every retained textual `.objdump`/analysis companion was
searched for:

- direct `0x820000..0x825fff` Falcon immediates;
- Falcon quarter-address candidates and their adjacent dataflow;
- RISC-V linker-resolved `lui`/signed-`addi` results in the same aperture;
- target LS-UDE BAR0-window references;
- named and numeric DSOV/EN_SW/IFF/RIR strings.

The production-relevance boundary remains strict: target CMP FWSEC/HULK and
the descriptor-bounded LS-UDE are target evidence; A100/CMP-10GB are
cross-build evidence; symbol-rich SEC2/PMU/FBFalcon/ACR/GSP files are
development/integration evidence only.  Opaque production-secure modules and
missing production GSP content cannot be semantically scanned.  Consequently,
“corpus exhaustive” here means all retained readable/decrypted bytes and
companions were searched, not that all code ever executed by a card is
present.

### Non-target Falcon implementation cross-checks

The following representative direct hits were recovered by the corpus-wide
`.objdump` pass.  They are useful for validating the register map and mining
patterns, but they must not be cited as proof that the target production image
executes the same routine.

| Exact objdump artifact (SHA-256) | Direct instruction contexts | Header-corroborated constants | Status |
|---|---|---|---|
| development SEC2 `g_sec2uc_ga100.objdump` (`1265d60b353f3208e682358d6e842ea5b4965583360c2ac875e333f108ec26b6`) | `0x048f mvi a10,0x820434`; `0x092b ...0x820640`; `0x0941 ...0x820644`; `0x0952 ...0x82074c`; `0x0c06` and `0x5056 ...0x820184`; `0x0c30 ...0x824248` | PRIV_SEC_EN; secure PMU/NVDEC/GSP debug-disable; SEC2 ucode revision and FPF SEC2 revision | verified instructions in this artifact; production relevance unknown |
| development FBFalcon `g_fbfalconuc_ga100-hbm.objdump` (`559d56c7c7ed138643bdcb77c7c61bd389af1ead8717405199ece830496a32fd`) | `0x0fb7 mvi a10,0x820434`; `0x2e0b ...0x820c14`; `0x2e27 ...0x820c00` | PRIV_SEC_EN; STATUS_OPT_FBIO; STATUS_OPT_HALF_FBPA | verified in this artifact |
| integration SEC2-APM `g_sec2uc_ga100_apm.objdump` (`0f1decba02a858b4416cdcd8d2813e548519f37c1c6a46b532c554f1e072a305`) | `0x02bb mvi a10,0x82067c`; `0x0e08 ...0x820d38`; `0x0e1a ...0x820c14`; `0x10ee ...0x82063c`; `0x110a ...0x820344`; `0x1120 ...0x820348`; `0x140b ...0x8204d8` | VPR_ENABLED; STATUS FBP/FBIO; secure SEC-engine debug-disable; PDI_0/PDI_1; PCIE_DEVIDA | verified in this artifact |
| integration ACR SEC2 APM `g_acruc_ga100_ahesasc_apm.objdump` (`4f3ab44ee2afc2d27af8577676b535caa2ce88ac3860d086d97cf41c178182cd`) | contiguous `mvi a10` series at `0x39f0,0x39fb,...,0x3b45`, values `0x824190,0x824194,...,0x8241fc` | FPF PMU ucode versions 5..16 followed by FPF GSP ucode versions 1..16 | verified table-like direct instruction series; purpose inferred as version handling |
| development Falcon PMU `g_c85b6_ga100.objdump` (`6fe30f6239a3a455042f019688a800bef018bb38b23e1817bd6feac9ef3402c1`) | `0x26e0 ...0x820568`; `0x420a ...0x820c1c`; `0x43e8/43f1/43fa ...0x820c24`; `0x440a/4413 ...0x820d68`; `0x4423 ...0x820c28`; `0x893b ...0x820c14`; `0xb3cf ...0x821004` | GC6 island disable; GPC/NVDEC/NVENC/SEC/FBIO status; TS disable mask | verified in this artifact; independently agrees with the RISC-V PMU below |

The corpus contains many duplicated variants of those generated images.  The
table gives exact representative hashes and offsets rather than pretending
duplicate build copies are independent corroboration.  The corpus-wide
RISC-V resolved-address search returned only the PMU pairs tabulated later;
the inventoried GSP objdumps had no pair resolved into this aperture.

## Target FWSEC: direct register constants

All offsets in this section are instruction offsets in the target FWSEC image
whose SHA-256 begins `54a5e3dd...`.  A line such as `mov r10,0x820070` is a
verified code reference to the address; the action performed by the callee is
only named when surrounding code or a descriptor establishes it.

| Register | GA100 descriptor name | FWSEC instruction offsets | Evidence class |
|---:|---|---|---|
| `0x820070` | `NV_FUSE_CRC_STATUS` | `0x3e87` | verified direct literal |
| `0x8200d0` | `NV_FUSE_TPC_FLOORSWEEP_PRIV_LEVEL_MASK` | `0x260c`, `0x261b`, `0x2ab9`, `0x2ac5` | verified direct literal |
| `0x8200dc` | `NV_FUSE_FLOORSWEEP_PRIV_LEVEL_MASK` | `0x2627`, `0x2633`, `0x2ace`, `0x2ada` | verified direct literal |
| `0x820228` | `NV_FUSE_OPT_ECC_EN` | `0x5dda` | verified direct literal |
| `0x820258` | `NV_FUSE_OPT_FUSE_UCODE_GFW_REV` | `0x033e` | verified direct literal |
| `0x82033c` | `NV_FUSE_OPT_SUBREVISION` | `0x2d9f` | verified direct literal |
| `0x8203f4` | `NV_FUSE_OPT_INTERNAL_SKU` | `0x2b51` | verified direct literal |
| `0x820434` | `NV_FUSE_OPT_PRIV_SEC_EN` | `0x3af8` | verified direct literal |
| `0x8204bc` | `NV_FUSE_OPT_SLT_REV` | `0x23c8`, `0x64c8` | verified direct literal |
| `0x8204d8` | `NV_FUSE_OPT_PCIE_DEVIDA` | `0x64b9` | verified direct literal |
| `0x8204f4` | `NV_FUSE_OPT_FT_DONE` | `0x23b8` | verified direct literal |
| `0x820584` | `NV_FUSE_OPT_DEVID_SW_OVERRIDE_DIS` | `0x2b2d`, `0x2b60`, `0x2ba6`, `0x3bf8`, `0x3d7b` | verified direct literal |
| `0x820684` | `NV_FUSE_OPT_NVLINK_DISABLE` | `0x4a75` | verified direct literal |
| `0x8206f4` | `NV_FUSE_OPT_SW_VPR_ENABLED` | `0x5d3d` | verified direct literal |
| `0x820788..0x82079c`, `0x820b94`, `0x820b90` | TPC GPC0..7 `RECONFIG` aliases | `0x70e6`, `0x70d3`, `0x70c6`, `0x70b9`, `0x70ac`, `0x709f`, `0x7092`, `0x7085` | verified direct literals |
| `0x820800`, `0x820804`, `0x820814`, `0x820818`, `0x82081c`, `0x820824`, `0x820938` | `CTRL_OPT_HALF_FBPA`, DISPLAY, FBIO, FBPA, GPC, NVDEC, FBP | `0x6b38`; `0x61f9`; `0x712c/0x729e`; `0x7138`; `0x61bb/0x6463/0x69be/0x6fc4`; `0x703c`; `0x6814/0x7290` | verified direct literals |
| `0x820838`, `0x8208b8` | first TPC-control address and exclusive loop end | `0x6fcb`, `0x6fd4` | verified range bounds; see below |
| `0x8209bc`, `0x8209fc` | first PES-control address and exclusive loop end | `0x6321/0x6fe9`, `0x6fee` | verified range bounds; see below |
| `0x820a40` | `RECONFIG_OVERRIDE_OPT_TPC_GPC(0)` | `0x66bd` | verified direct literal; indexed use through `0x672a` |
| `0x820c14`, `0x820c1c`, `0x820d38`, `0x820db8` | `STATUS_OPT_FBIO`, GPC, FBP, NVLINK | `0x269b/0x5bf7/0x5e2c`; `0x621b`; `0x26b2/0x5be6/0x67e2/0x7164`; `0x2daa` | verified direct literals |
| `0x820e18` | `NV_FUSE_OPT_IST_DISABLE` | `0xae0c` | verified direct literal |
| `0x822800`, `0x822820` | first `DISABLE_EXTEND_OPT_TPC_GPC` and exclusive tested end | `0x701d`, `0x7022` | verified membership range |
| `0x823800/04/08/0c/10/24/28/2c` | feature-override PLMs/data/readouts (including ECC and row-remapper descriptors) | `0x49ae`; `0x2b91/0x2b9d`; `0x2b6f/0x2b88`; `0x2ae3/0x2af4`; `0x2afd/0x2b0d`; `0x2511/0x251f/0x2b3c/0x2b48`; `0x5e03`; `0x2b16/0x2b24` | verified direct literals; no claim that every call site changes the feature |
| `0x824254`, `0x8242fc`, `0x825800` | FPF ucode GFW revision, FPF spare-fuse-0, clock-switch monitor | `0x03c2`, `0x7ed7`, `0x0349` | verified direct literals |

Absence warning: this table is a literal census, not a semantic census.  An
address can be table-provided, calculated, copied through DMEM, or generated by
a helper without appearing here.

## Target FWSEC: synthesized register constants

This is the most material addition to earlier exact-dword scans.  Falcon code
stores a dword register address divided by four, adds an array index, and then
shifts the result left by two.

| Instruction context | Exact calculation | Corroborated result | Confidence |
|---|---|---|---:|
| `0x6436 mov r9,0x20820e`; `0x643a add r10,r0,r9`; `0x643d shl r10,2` | `(0x20820e + r0) << 2` | `0x820838 + 4*r0`, `NV_FUSE_CTRL_OPT_TPC_GPC(r0)` | 99% |
| `0x6619 mov r15,0x208290`; `0x661d add r10,r3,r15`; `0x6620 shl r10,2` | `(0x208290 + r3) << 2` | `0x820a40 + 4*r3`, `NV_FUSE_RECONFIG_OVERRIDE_OPT_TPC_GPC(r3)` | 99% |
| `0x7005 mov r9,0x20835c`; `0x7009 add r10,r10,r9`; `0x700c shl r10,2` | `(0x20835c + r10) << 2` | `0x820d70 + 4*r10`, `NV_FUSE_STATUS_OPT_ROP_L2_FBP(r10)` | 99% |
| `0x7011 mov r9,0x20825c`; `0x7015 add r10,r10,r9`; `0x7018 shl r10,2` | `(0x20825c + r10) << 2` | `0x820970 + 4*r10`, `NV_FUSE_CTRL_OPT_ROP_L2_FBP(r10)` | 99% |
| `0x70ef mov r9,0x20830e`; tail branch at `0x70f3` | quarter-address candidate `0x20830e` | header arithmetic maps it to `0x820c38`, `NV_FUSE_STATUS_OPT_TPC_GPC(0)`; this site alone does not expose the add/shift dataflow | 90% inferred candidate, not a verified dereference |
| `0x70f7 mov r9,0x208290`; `0x70fb add r11,r11,r9`; `0x70fe shl r10,r11,2` | `(0x208290 + r11) << 2` | `0x820a40 + 4*r11`, reconfiguration-override array | 99% |
| `0x7107 mov r9,0x208a00`; `0x710b add r11,r11,r9`; `0x710e shl r10,r11,2` | `(0x208a00 + r11) << 2` | `0x822800 + 4*r11`, `NV_FUSE_DISABLE_EXTEND_OPT_TPC_GPC(r11)` | 99% |

The direct `0x820a40` literal at `0x66bd` seeds an eight-iteration loop:
`r6` is incremented by four at `0x6727` and the loop exits after `r2 == 8` at
`0x672a`.  This establishes direct handling of eight consecutive
reconfiguration-override registers in this routine.  It does not establish
whether a particular invocation enables or disables a TPC; the value path and
call preconditions still matter.

Cross-build check: the target image is unusual in also carrying the direct
`0x820a40` literal, but it is **not** unique in referring to the array.  The
A100 comparison FWSEC synthesizes the same quarter-address at `0x6856`,
`0x6923`, and `0x7331`; the CMP 10-GB comparison does so at `0x660e`.
Therefore “only CMP 1585 knows this register” would be a wrong conclusion.

### Verified range loops

At `0x6fb8`, the target code first calls a predicate (`lcall 0x6b6a`) and
returns without clearing anything when its result is zero (`0x6fc0 ->
0x7003`).  Only on the other branch does it:

1. present `0x82081c` with zero (`0x6fc4..0x6fc9`);
2. iterate `[0x820838, 0x8208b8)` in steps of four (`0x6fcb..0x6fe6`), exactly
   32 TPC-control dwords;
3. iterate `[0x8209bc, 0x8209fc)` in steps of four (`0x6fe9..0x7000`), exactly
   16 PES-control dwords.

Thus “FWSEC always clears all GPC/TPC/PES controls” is false.  The clear exists
but is conditional; the predicate's product meaning is not proved here.

At `0x701d..0x703a`, another helper tests whether its input equals one of eight
addresses in `[0x822800,0x822820)`.  That is verified address-membership logic,
not proof of a read or write at the input address.

## Target LS-UDE / DevInit register census

LS-UDE uses absolute BAR0-window values of the form `0x14000000 + register`.
Subtracting the window base produces these header-corroborated GA100
registers.  Offsets are in the extracted IMEM (`7b30aca9...`).

| Bare register | GA100 descriptor | LS-UDE `mov` offsets |
|---:|---|---|
| `0x820110` | `OPT_SCI_BG_VALID` | `0x857d` |
| `0x820148` | `OPT_DEBUG_FEATURE_SW_OVERRIDE_ENABLE` | `0x3adb` |
| `0x820288` | `OPT_TS_CALIBRATE` | `0x8818` |
| `0x820290` | `OPT_INT_TS_VALID` | `0x8894` |
| `0x82030c` | `OPT_UPHY_PLL_BANDGAP_TRIM_PCIE` | `0x383c` |
| `0x82033c` | `OPT_SUBREVISION` | `0x3744` |
| `0x820520` | `OPT_PCIE_MAGIC_BITS_D` | `0x3aec`, `0xcd7f` |
| `0x82064c` | `OPT_ADC_CAL_FUSE_REV` | `0x248e` |
| `0x820684` | `OPT_NVLINK_DISABLE` | `0x20ad`, `0xccd8` |
| `0x8206d4` | `OPT_SCI_TEMP_COEFF_ADJ_A` | `0x851b` |
| `0x820c14` | `STATUS_OPT_FBIO` | `0x147c`, `0x170e`, `0x23a6`, `0x4dfc` |
| `0x820d38` | `STATUS_OPT_FBP` | `0x1366`, `0x2fee` |
| `0x82380c` | `FEATURE_OVERRIDE_ECC` | `0x4d39` |
| `0x823814` | `FEATURE_READOUT` | `0x4d52` |
| `0x824388` | `SPARE_BIT_17` | `0x382a` |
| `0x8243e4` | `SPARE_BIT_40` | `0x374e` |
| `0x8243e8` | `SPARE_BIT_41` | `0x3764` |
| `0x8243f0` | `SPARE_BIT_43` | `0x3769` |

A useful concrete control-flow example is `0x3adb..0x3af1`:

```text
0x3adb  mov r9,0x14820148
0x3ae0  ld  r9,D[r9]
0x3ae2  and r9,0x1
0x3ae5  bra-e 0x3af3
0x3ae8  mov r15,0x00200000
0x3aec  mov r9,0x14820520
0x3af1  st  D[r9],r15
```

Verified interpretation: if logical bit 0 of
`OPT_DEBUG_FEATURE_SW_OVERRIDE_ENABLE` is nonzero, LS-UDE writes
`0x00200000` to `OPT_PCIE_MAGIC_BITS_D`.  The GA100 descriptor's physical/IFF
alias maps the former logical field to record bit 6, explaining why some
notes call it “bit 6”; LS-UDE itself reads logical bit 0.  Also, the descriptor
names bit 25 (`0x02000000`) of `PCIE_MAGIC_BITS_D` as
`GEN4_SPEED_DISABLE`, whereas this code writes bit 21 (`0x00200000`).  It is
therefore not evidence that this branch sets the documented Gen4-disable
field.  Calling it that would be a one-bit-position error and a tenfold hex
error.  The purpose of bit 21 remains unknown.

The instruction `mov r15,0x208000` at `0x36f0` is **not** a fuse-controller
address synthesis.  Here it is ORed into a value loaded from another register
and later stored back; there is no index-add/left-shift address pattern.  This
is a concrete false-positive guard for automated constant miners.

No exact DSOV, EN_SW, IFF_RECORD, IFF_SW_FUSING, CRC_STATUS, or
RESENSE_DISABLE dword is present in the bounded target LS-UDE IMEM.  That is a
100%-confidence statement about exact literals only, and at most a
25%-confidence statement about semantic absence because LS-UDE consumes
table-provided addresses.

## HULK and Booter comparison images

### Target HULK (`f0822315...`)

Direct, in-range fuse-register literals are:

- `0x820258` at `0x02a6`, `0x825800` at `0x02b1`, and `0x824254` at
  `0x032a`;
- `0x8204d8` (`OPT_PCIE_DEVIDA`) at `0x13b0` and `0x82056c`
  (`OPT_PCIE_DEVIDB`) at `0x13bd`;
- identity fields `OPT_LOT_CODE_0/1`, `FAB_CODE`, `WAFER_ID`, `VENDOR_CODE`,
  and `X/Y_COORDINATE` at `0x820264`, `0x820268`, `0x820260`, `0x82026c`,
  `0x82025c`, `0x820270`, and `0x820274`, respectively, at
  `0x1f43..0x1f8a`;
- `0x8206f4` (`OPT_SW_VPR_ENABLED`) at `0x22ca`.

No direct DSOV, EN_SW, IFF_RECORD, or IFF_SW_FUSING literal was found.

### Current Booter comparison (`0a1f5bda...`)

Header-range literals are `0x820434` (`OPT_PRIV_SEC_EN`) at `0x1366`,
`0x820344/0x820348` (`OPT_PDI_0/1`) at `0x1ea0/0x1eb0`, `0x824310`
(`OPT_FPF_FIELD_SPARE_FUSES_4`) at `0x75b6`, `0x820d38`
(`STATUS_OPT_FBP`) at `0x76b4`, and `0x820c14` (`STATUS_OPT_FBIO`) at
`0x76bf`.

Several unrelated 32-bit constants happen to begin with byte/hex prefix
`0x82` (for example `0x828a5d9e` at `0x521a`).  They are outside the GA100
fuse-register aperture and are not counted as MMIO references.  No direct
DSOV, EN_SW, IFF_RECORD, or IFF_SW_FUSING literal was found.

## RISC-V `lui` + signed-`addi` recovery

An exact four-byte scan of a RISC-V executable can report zero occurrences of
an address even when executable code uses it.  In this PMU ELF, addresses are
split into an upper immediate and a signed low 12-bit addend.  The following
pairs are instruction-verified and the subsequent `fuseRead`/`sysBar0Read`
call corroborates address use.

This is a development/integration ELF, not proof of the exact production PMU
running on the four cards.

| Function / instructions | Reconstruction | Descriptor | Confidence |
|---|---:|---|---:|
| `clkCntrGpcMaskGet_GP100`: `0x20091a90 lui a0,0x821`; `0x20091a94 addi a0,-996`; call `fuseRead` | `0x820c1c` | `STATUS_OPT_GPC` | 99% code reference; 55% deployed relevance |
| `fifoIsEngineDisabled_TU10X`: pairs at `0x20091c80/84`, `0x1c90/94`, `0x1ca4/a8` | `0x820c24` | `STATUS_OPT_NVDEC` | 99% / 55% |
| same function: pairs at `0x20091cbc/c0`, `0x1cc8/cc` | `0x820d68` | `STATUS_OPT_NVENC` | 99% / 55% |
| same function: `0x20091cd4/d8` | `0x820c28` | `STATUS_OPT_SEC` | 99% / 55% |
| `pgIslandIsEnabled_GM10X`: `0x20096140/48` | `0x820568` | `OPT_GC6_ISLAND_DISABLE` | 99% / 55% |
| `lsfVerifyPrivSecEnabled_GA100`: `0x20097150/54`; call `sysBar0Read` | `0x820434` | `OPT_PRIV_SEC_EN` | 99% / 55% |
| `fbHBMSiteNonFloorsweptFBPAIdxGet_GA100`: `0x2009ca54/58` | `0x820c14` | `STATUS_OPT_FBIO` | 99% / 55% |
| `s_thermTestGpcEnMaskGet_GA100`: `0x200a011c/24` | `0x820c1c` | `STATUS_OPT_GPC` | 99% / 55% |
| `s_thermTestBjtEnMaskForGpcGet_GA100`: `0x200a0150/54` | `0x821004` | `OPT_TS_DIS_MASK` | 99% / 55% |
| `clkConstruct_SchematicDag`: `0x200cc078/80` | `0x820c14` | `STATUS_OPT_FBIO` | 99% / 55% |

The same specific `lui 0x820..0x825` plus signed-low-address pattern did not
produce a direct fuse-register pair in the inventoried GSP development
objdump.  This is not semantic proof that GSP never accesses fuses: it may use
a wrapper, table, RPC, relocatable data, or a different build.

## Repeatable mining patterns

The following search rules are now justified by real GA100 examples:

1. **Falcon quarter-address arrays**: find 24-bit immediates in
   `0x208000..0x2097ff`; require a nearby index add and `shl ...,2`; compute
   `(imm + index) << 2`.  Reject an isolated `0x208xxx` used as data.
2. **Falcon direct MMIO**: find `mov rN,0x0082xxxx`; require the value to fall
   inside a descriptor-backed aperture.  Inspect its consumers before calling
   it a read or write.
3. **BAR0-window MMIO**: for LS-UDE, accept `0x14000000 + 0x0082xxxx` and
   subtract the window base.  Do not apply the subtraction to arbitrary
   engines without corroboration.
4. **RISC-V upper/lower synthesis**: recover `lui` plus signed `addi`; use
   register dataflow, not textual adjacency alone.  A negative low addend is
   normal (`0x821000 - 0x3e4 = 0x820c1c`).
5. **Range sentinels**: an exclusive end such as `0x8208b8` is not itself a
   register descriptor; it proves an iteration bound.
6. **Membership helpers**: comparing an input against register addresses does
   not prove dereference.
7. **Table-driven blind spot**: absence of literals is weak when firmware has
   condition/data tables or function arguments that supply addresses.

No new register should be assigned semantics solely because it lies near a
known one.  The GA100 descriptor, repeated independent code use, or live
read-only behavior must corroborate it.

## EN_SW, DSOV, IFF, RIR, and the selected data plane

### The VBIOS EN_SW tuple is a read predicate

The target ROM (`789e8f8d...`) contains condition-table entry 147 at absolute
ROM `0x6896`, repeated in the second PCI image at `0x66896`:

```text
40 00 82 00  01 00 00 00  00 00 00 00
```

The descriptor-backed 12-byte schema is three dwords: `condAddress`,
`condMask`, and `condCompare`.  The schema source has SHA-256
`efb487ed6ec4c5ec0cef1fdd6e001e71b0401b5b1bd5ede534898b6fa3674d72`
(lines 3633-3640); its read/AND/compare handler has SHA-256
`69403b5e761d21929424d2acd7da9b56b124b4cc4239af546553a2180b4aea2f`
(lines 4115-4160).  The entry therefore means:

```text
(read32(0x820040 /* EN_SW_OVERRIDE */) & 1) == 0
```

It does not mean “write value 1 to `0x820040`.”  The complete 158-entry table
has SHA-256 `038e12f49852fb9e4596cb81d3e054ab2d005f5fe7784b545f4e72f0b1083095`
and is byte-identical in the target 1585, corroborating 1586, CMP 10-GB, and
A100 ROMs.  It is not an 8-GB/A100 discriminator.  Bytes, index, schema, and
predicate semantics are 99-100% confident.

What this does **not** prove is execution.  The classic init-script table
terminates immediately, BIT reports no boot-script range, and the bounded PCI
image contains no direct `INIT_CONDITION,0x93` selector.  A compiled, indirect,
or externally selected use remains possible.  Confidence that entry 147 is
evaluated on every target boot is only 20%; the gated operation is unknown.

### Physical IFF is not software IFF

The evidence-backed earliest ordering is physical conventional/FPF sense and
physical IFF, then LS-UDE/DevInit, then the target FWSEC/HULK path, then
SEC2/ACR/Booter and GSP/runtime firmware.  Confidence that physical IFF
precedes DevInit is 98%; the exact cycle at which DSOV status is latched
relative to each physical-IFF transaction remains unknown.

Physical IFF is an OTP-encoded early command stream.  Software IFF is the
volatile EN_SW/IFF_RECORD/FUSEADDR/FUSEWDATA/IFF_SW_FUSING load path described
below.  A live `IFF_RECORD` range or controller readback must not be treated as
proof that physical rows changed.

One owner-image arithmetic lead is worth preserving only as a warning.  The
source-backed physical-IFF encoding places the marker at bit 5, opcode at bits
4:0, and dword address at bits 27:6.  A `WRITE_DW EN_SW_OVERRIDE` command would
encode as `0x0820043d`; owner physical row 502 is currently `0x00000008`, a
zero-to-one subset of that command.  That arithmetic is reproducible, but it
does not prove address acceptance, privilege, safe stream reframing, ordering
before DSOV latch, or a useful cold result.  Even ideal execution would assert
EN_SW; it would not make DSOV status zero.  This report records no burn plan.

The complete derivation and safety disposition are retained in
[`ga100-dsov-earliest-persistent-bypass-2026-11-23.md`](ga100-dsov-earliest-persistent-bypass-2026-11-23.md),
while the full FF/IFF grammar and four-card state separation are in
[`ga100-public-rnd-contradictions-iff-live-audit-2026-11-17.md`](ga100-public-rnd-contradictions-iff-live-audit-2026-11-17.md).

RIR is a separate physical-row repair/remap mechanism.  Strong implementation
evidence maps conventional DSOV to primary row 0 bit 5 and redundant row 1
bit 5.  RIR can in principle force repaired logical row bits, but it does not
become an OPT override or IFF command.  The captured owner RIR shape cannot be
monotonically retargeted to clear both DSOV aliases; that specimen-specific
negative result does not prove that every GA100 has the same RIR availability.

### Verified software sequences

The implementation evidence separates four mechanisms:

1. **Direct volatile OPT override.** `private recovered source (location withheld)` enables
   `NV_FUSE_EN_SW_OVERRIDE`, writes caller-supplied logical OPT addresses, and
   reads them back (lines 108-128).  It does not write physical fuse rows.
2. **Volatile SW-IFF image.** `private recovered source (location withheld)` enables
   EN_SW, programs IFF start/last, then for each selected row writes FUSEADDR
   and FUSEWDATA and triggers `IFF_SW_FUSING`; it subsequently reads the same
   rows through FUSECTRL/FUSERDATA to verify (lines 112-165).
3. **Physical row read.** `private recovered source (location withheld)` always issues
   FUSEADDR + FUSECTRL READ and consumes FUSERDATA (lines 151-168).  It does
   not switch to an alternate address source merely because EN_SW is set.
4. **Physical sense/latch.** `LatchFusesToOptRegs` first disables EN_SW,
   triggers SENSE_CTRL, pulses PRIV2INTFC, and polls sense-done (lines
   236-252); Ampere then arranges a fundamental reset (Ampere lines 175-203).

`private recovered source (location withheld)` reads the logical
`disable_sw_override` fuse and only returns allowed when it is zero (lines
168-173).  This is the strongest source-level connection between DSOV policy
and software override.  It is a policy check, not evidence that writing EN_SW
changes DSOV.

`SetupHwFusing` explicitly clears EN_SW and IFF start/last before hardware
fusing (Ampere lines 229-239).  The actual OTP path separately computes only
0-to-1 changes, enables the programming source, writes FUSEADDR/FUSEWDATA,
issues FUSECTRL WRITE, polls, disables the source, marks cached reads dirty,
and verifies (Ampere lines 37-109).  These sequences are evidence against
treating a direct logical OPT write as equivalent to an OTP burn.

FPF is also separate: `private recovered source` has its own EN_SW, FUSEADDR, FUSECTRL,
FUSERDATA, and sense/latch sequence.  Conventional EN_SW must not be assumed
to redirect FPF.

### Plane-selection model

The narrowest model consistent with all evidence is:

```text
physical conventional OTP rows
        |  sense/read, with physical repair/record handling (RIR/IFF)
        v
logical conventional OPT/status shadow ------------------+
                                                          | selected/overlaid
software direct OPT values or software-IFF row image -----+ when EN_SW is allowed
                                                          v
                                               firmware/engine consumers

physical FPF rows -> separate FPF shadow/override controls
```

The diagram is an inference about the hardware mux, not an official block
diagram.  What is directly verified is the separation of APIs/registers and
their sequencing.

### What setting EN_SW would theoretically change

| Question | Evidence-backed answer | Confidence |
|---|---|---:|
| Does EN_SW itself set DSOV to zero? | No evidence. DSOV is read as a prerequisite policy value; EN_SW is a separate RW control. | 97% that they are distinct; 0% for EN_SW changing DSOV |
| Does EN_SW burn or repair OTP? | No. The observed direct-OPT and SW-IFF paths are volatile software paths; OTP uses a separate programming-source/FUSECTRL-WRITE sequence. | 99% |
| Does raw FUSEADDR/FUSERDATA start reading “a different fuse map”? | Not established. The physical read routine is unchanged. SW-IFF readback can expose the software-loaded IFF rows in its selected range, but the exact internal mux point is undocumented. | 90% for unchanged API; 55% for internal mux location |
| Does EN_SW bypass RIR? | Unknown. Physical RIR correction belongs to sense/row interpretation; direct OPT writes happen after logical decode. SW-IFF may replace/overlay IFF row data, but no artifact proves whether repaired physical rows remain observable beneath the overlay. | 35% model confidence; no verified bypass |
| Can EN_SW override logical floorsweep fields? | The API is designed to write caller-supplied OPT addresses and verify them, so logically yes when policy and PLMs allow. Which fields each production firmware trusts after reset is field-specific. | 95% API behavior; 60% end-to-end production effect |
| Is it persistent across fundamental reset/cold boot? | No evidence. Resense explicitly disables EN_SW; the code treats software state and OTP as separate. | 98% non-OTP; 0% evidence of cold persistence |
| Does EN_SW redirect FPF? | No support; FPF has separate controls. | 95% |
| Would setting EN_SW alone unlock SM/HBM/PCIe? | No. It only opens/selects a volatile override mechanism; values, IFF encoding, policy, firmware consumers, resets, and later software gating still matter. | 98% |

### DSOV and an “earlier persistent skip”

No mined target code proves an earlier persistent fuse that causes the next
boot to skip DSOV population.  The named SEC2 DSOV logic found in source is a
GA102+ path and is stubbed for the examined GA100 build; target FWSEC/HULK/
Booter/LS-UDE literal and synthesized-address searches did not reveal a
replacement GA100 decision point.

This leaves three possibilities open: table-driven DevInit behavior, hardwired
fuse-macro logic before these firmware stages, or another unexamined/opaque
stage.  None may be promoted to “the answer” without a target dynamic trace or
a matching production binary path.

## Corrections to tempting but unsupported conclusions

| Tempting conclusion | Correct version |
|---|---|
| “The exact-dword scanner found no address, so firmware never uses it.” | False on both Falcon and RISC-V. Quarter-address synthesis and `lui`/signed-`addi` recover real uses. |
| “`0x208000` always means FUSECTRL/4.” | False. LS-UDE `0x36f0` uses it as a data bitmask/value component. Require address dataflow. |
| “Target-only direct `0x820a40` means only CMP 1585 has TPC reconfiguration override logic.” | False. Comparison builds synthesize the same array address. |
| “The FWSEC clear loop always runs.” | False. A predicate gates the entire GPC/TPC/PES clear at `0x6fbc..0x6fc0`. |
| “LS-UDE writes the documented Gen4-disable bit.” | Not at `0x3ae8`: it writes `0x00200000` (bit 21), while the descriptor's Gen4-disable field is bit 25 (`0x02000000`). |
| “DSOV, EN_SW, IFF, and RIR are names for one switch.” | False. DSOV is a policy/status value, EN_SW selects/allows volatile override, IFF is a record/image mechanism, and RIR repairs/remaps physical row defects. Their interactions are partly unknown. |
| “SetSwFuses writes fuses.” | Misleading. In this implementation it writes logical OPT MMIO under EN_SW. `BlowFuses` is the separate OTP path. |
| “EN_SW makes raw reads harmless or passive.” | False operationally: raw row reads still write FUSEADDR and FUSECTRL READ and poll state. They are semantically read-only, not zero-write MMIO. |

## Confidence and unresolved questions

| Finding | Confidence | Reason |
|---|---:|---|
| Listed direct instruction constants and offsets | 100% | byte-for-byte disassembly checked against hashed artifacts |
| Quarter-address calculations and descriptor names | 98-99% | exact arithmetic plus exact GA100 array descriptors |
| RISC-V reconstructed constants | 99% as code references | exact instruction arithmetic and calls; deployment relevance only 55% |
| LS-UDE BAR0 subtraction | 99% for listed sites | repeated `0x1482xxxx` memory accesses plus descriptor matches |
| Direct OPT vs SW-IFF vs physical OTP are distinct paths | 99% | separate implementations, controls, and verification sequences |
| EN_SW is a volatile logical-override selector/gate | 95% | register name plus direct implementation behavior; internal mux not documented |
| DSOV gates permission to use SW override | 92% | `IsSwFusingAllowed` checks `disable_sw_override == 0`; exact production enforcement location remains unknown |
| EN_SW causes a different physical map/RIR source to be read | 15% | no implementation evidence; physical read API is unchanged |
| SW-IFF's exact position relative to physical RIR correction | 40% | API makes an overlay/image plausible, but no hardware block diagram or target trace proves the mux order |
| EN_SW persistence across cold boot | 0% evidence; 98% likely non-persistent | explicit disable/resense and separation from OTP |
| A fuse exists that persistently skips early DSOV population | 0% confirmed | no target code path or descriptor-backed control was found |
| Every GA100 fuse register/semantic has now been recovered | 0% | table-driven, indirect, opaque, and unexamined paths remain |

Outstanding evidence needed:

- a target-production trace of writes/reads around `0x820040`, `0x820084`,
  `0x820050`, and `0x820088` before and after a successful glitch;
- a read-only comparison of physical rows, logical OPT/status, and IFF/RIR
  views across normal, glitched, EN_SW-enabled, resensed, and fundamental-reset
  states;
- function-level recovery of the predicate at FWSEC `0x6b6a` and the common
  access helpers at `0x1023`, `0x1048`, `0x65a4`, and `0x7517`;
- target dynamic confirmation of which firmware stages consume
  `RECONFIG_OVERRIDE`, `DISABLE_EXTEND`, and each feature override;
- official or electrically verified documentation of the internal
  conventional-IFF-RIR-OPT mux and reset domains.

## Commands and generated artifacts

Representative read-only commands:

```sh
research-sources/envytools/build/envydis/envydis \
  -m falcon -V fuc5 -F crypt secure.decrypted.bin
research-sources/envytools/build/envydis/envydis \
  -m falcon -V fuc5 cmp1585-ls-ude-imem.bin
python3 tools/ga100_firmware_register_scan.py \
  --fuse-range 0x00820000:0x00826000 --range-alignment 1 ARTIFACT
rg 'lui.*0x82|addi.*# 82' g_c85b6_ga100_riscv.objdump
```

No repository script or binary artifact was created by this pass.  Temporary
disassemblies and the extracted LS-UDE IMEM were created only under `/tmp`:

- `/tmp/cmp1585-fwsec.fuc5.dis`
- `/tmp/cmp1585-hulk.fuc5.dis`
- `/tmp/cmp1585-ls-ude-imem.bin`
- `/tmp/cmp1585-ls-ude.fuc5.dis`
- `/tmp/booter-current.fuc5.dis`
- `/tmp/a100-fwsec.fuc5.dis`, `/tmp/a100-hulk.fuc5.dis`
- `/tmp/cmp10gb-fwsec.fuc5.dis`, `/tmp/cmp10gb-hulk.fuc5.dis`

The only persistent artifact added by this pass is this report.
