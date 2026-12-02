# GA100 decrypted firmware and target-ROM inventory

Audit date: 2026-11-23 (Europe/Rome)  
Method: static file/container parsing, hash comparison, public-debug-key decryption,
instruction-byte reconstruction and source/message provenance. The inspected public
debug-key source was compiled locally and applied only to copied AES-aligned module
slices; no archive-supplied executable was run and no GPU operation was performed.

The standalone, hash-manifested artifact set is
[`ga100-firmware-artifacts-2026-11-23/`](ga100-firmware-artifacts-2026-11-23/README.md).
It retains all 203 binary/container files and 141 analysis companions in the bounded
GA100-path scan, two directly related GA10x-on-GA100 comparisons, four canonical
card ROMs, exact module extractions, the ROP archive, and generated segment splits.

## Controlling corrections

1. The target/user cards are subsystem `1585` with VBIOS `92.00.6D.00.0A`.
   The Discord `.01` ROM is subsystem `1586`, currently classified by cmp.wiki as a
   32-GB variant. It corroborates firmware bytes but is not the target stock ROM.
2. The target 8-GB FWSEC is a June 3, 2021 build, not the March 5, 2021 10-GB/A30
   build used in older disassembly notes. March function/gadget offsets are invalid
   for the target until structurally re-anchored.
3. A July Discord `app_0_code` attachment can now be linked exactly to one generated
   GA100 Booter debug header. It is no longer an unidentified fragment, but it is an
   older 23,552-byte app and not the later 34,304-byte Booter.
4. The current debug Booter secure image is reproducibly decrypted and its supplied
   disassembly reconstructs the bytes exactly. The production secure image remains
   encrypted. No 29,381,504-byte GSP-RM image referenced by the ROP work is present;
   retained scripts/prose consistently claim stock SHA-256
   `d157e3b7dd5da2ca8d1ccb6ca98958f9e35d10a9ef7326277ebac133e4b0d1a7`.

## Target and comparison ROMs

| Image | Exact identity | Secure-module result | Certainty and boundary |
|---|---|---|---|
| Target CMP 1585 `.0A` | `cmp-wiki/files/CMP170HX_92.00.6D.00.0A.rom`; 1,044,480 B; SHA-256 `789e8f8d4c70dc9eb114c9fdcef6ed2d00aedf15a1eca522519de02042818723`; ROM date `04/07/22` | FWSEC_DBG @ `0x14948`, `0xB400`: ciphertext `11ca19b17ef63dd6ffb2b45797b38b37ee3e71eab5c1c7af25936d67faa27e6d`, plaintext `54a5e3ddc50f2c809b2b28901a2f532c61f84368f742c59aadb1dca60e09f108`, build June 3 2021. HULK_DBG @ `0x2C500`, `0x3600`: ciphertext `b35ef566997f2c7f870913dcca4c0a09aace97187499e084c239ac63f7815cf4`, plaintext `f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004`. | **99%** byte/container identity and decrypt; subsystem association is supported by owner/live cards and wiki. Public debug-key plaintext does not prove production secure-module identity. |
| Corroborating CMP 1586 `.01` | Discord `cmp170hx-1586-92006D0001-stock...rom`; 1,044,480 B; SHA-256 `573a3f6862c5ff56fd3250e9d432fa33484ebdfd0c8a888de8f57c3cb871abac`; uploaded 2026-09-02, message `1544692792909893733` | FWSEC/HULK secure slices are byte-identical to target `.0A`. | **99%** byte identity; **95%** 1586/32-GB classification from adjacent uploader message and current wiki. Not target evidence by itself. |
| 10-GB comparison | Discord `Backup170HX...rom`; 1,044,480 B; SHA-256 `35e21b121848ab5293f9a98786e40f40c038824a6712adbbd239f4a1f169e099`; ROM date `04/23/21` | FWSEC @ `0x14948`, `0xB300`: ciphertext `135d579c8c9a0a685c6fe3a809d423a1e0c43455ddcb8aa73a48da7cdf4e6d05`, plaintext `ea17decb645981723ac73d26cb75dec1f2a04ea58ee3a0b61ce4109faaeb34a5`, build March 5 2021. | **99%** different FWSEC build. It is 45,824 B versus target 46,080 B; only 1,320-byte common prefix, 827-byte common suffix and 16,976 same-position bytes. Raw offsets must not transfer. |
| A100 80-GB comparison | Discord A100 ROM; 1,048,576 B; SHA-256 `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`; uploaded 2026-11-12 | FWSEC @ `0x14A64`, `0xB600`: ciphertext `697886d51d6d441d4fb7da9739ff5f8e2f67a2cc5eaa46a0a5fdb893ae783d6c`, plaintext `9a7e7ede58750b3d70e662cc750009b1203c042ba998ec133461e5889f79bc46` (Sep. 15 2021). HULK @ `0x2CA1C`, `0x3700`: ciphertext `35d809915c89f9cc08f154ae3d61c77244ab8bc1b9c065270fac650d11d21e2f`, plaintext `c4d9a2f23a50ec41ffc57f65dce564c9cc906d562260f2b1cc5a0d2682385934` (Nov. 16 2021). | **99%** descriptor-bounded, debug-key-decryptable slices. Production A100 secure modules remain encrypted. |

## Exact Booter artifacts

### Generated 23,552-byte debug app

`g_booteruc_load_ga100_dbg.h` is 112,790 B, SHA-256
`4362eff8bce41d09a11c91212e1157455a368f967c38b601ced85bb87754c69b`.
It embeds a 35,328-byte raw image, SHA-256
`388c26a07435cca739c4f936175e6b1ef13b857ccfd93aff096132accd3575cc`:

| Segment | Size | SHA-256 |
|---|---:|---|
| non-secure OS code | 256 | `85e2fed9a63f0f2a50283d8b36913c19490a81e1a116d096f308c22cc11b8ae1` |
| secure app ciphertext | 23,552 | `7113d5b3d96be073b17a76fb137bc8387d4a05119a9960cb890b06f12d57939a` |
| secure app plaintext | 23,552 | `1dc64c981cea71fc8789cff0698d0268d113d64f2f79a3bc2c183af6eeda95ad` |
| OS data | 11,520 | `2ddbd07ddfda5d4f9b1c44c8ff16f7e38027d275af6bf57f317b136060d695a9` |
| reconstructed all-plaintext image | 35,328 | `6ea54ddcd33b9fc206c7f092819d460880452466b510c473b4d7ea263ad50c8e` |

The plaintext is exactly Discord `app_0_code...bin`, posted 2026-07-01 by
`stsoftware`. **Certainty: 100% byte identity; 95% provenance link from generated
metadata plus message.** It is not the later/current Booter.

The paired generated file named as a production header is 112,790 B, SHA-256
`1959975d30ad01c4289cd9778c726315201aae7a0654cc0353abc49ca755676f`.
Its extracted 35,328-byte array is byte-identical to the all-plaintext reconstruction
above (`6ea54d...5c8e`), while the paired production signature is all zero. This is a
stronger correction to the earlier `mixed/unknown` classification: the label does
**not** identify a usable production-encrypted or production-signed image. The
signature header is 3,292 B, SHA-256
`f50a0d42ec1734680484d958afa49b3d773a8673c171700a27f1ba4ac0fb8823`;
it contains a debug signature and zero production signature, not a private key.

### Current 34,304-byte debug Booter

| Artifact | Size | SHA-256 | Disposition |
|---|---:|---|---|
| secure plaintext `.dec` | 34,304 | `0a1f5bda54da70d51bd552319f55ddbff3c40acdbfa524bb241d8d04bb86f0e8` | strongest current decrypted Booter |
| matching `.dis` | 545,157 | `cd6cedf7e3b5b2159815d21442da042022127e228ae2b48bca202fd203d5da72` | instruction bytes reconstruct `.dec` exactly |
| secure ciphertext | 34,304 | `e28751d4976dc26723e887ab3bf8c7be660e66718fc305a8a5088b182ce83a78` | retained both as a direct Discord attachment and inside the debug image; public debug AES decrypts exactly to `.dec` |
| non-secure code | 256 | `545e90dafb12b0df7599afaf4333b21f21acbdcc1042fd6772317e84f37a489b` | exact |
| data | 25,600 | `c65206769723a13afe80c0d925531639ceef9c2eb97eee3b1b542739ec40597f` | exact |
| concatenated debug image | 60,160 | `4cc5ab7a69a7dad7dc191a611383cc6e1979abdcf8ad21605b931ff2c238d54a` | exact |
| production full image | 60,160 | `edacea964e7199268b031ac0baac60358eb6845b38456c0b3e7dc8e2c35daf86` | secure portion still encrypted |
| RSA signature | 384 | `52b5cb1af90737f9e41dbcd4f3d50f19b579e87b3b4e71fadecf54bbc2cf3929` | direct Discord attachment co-posted with the production full image; association not cryptographically reverified; public signature material only |

**Certainty: 100% byte/decrypt/reconstruction identity.** A July 9 standalone ASM
has one merged/malformed instruction at logical `0x800c`; the July 18 ZIP fixes it
and reconstructs exact bytes. Do not cite the stale listing at that point.

## Other exact executable/plain artifacts

| Family | Exact retained result | Boundary |
|---|---|---|
| Generated HULK debug container | Header SHA `47ae0008e8b4d86fe251b961ad237d539c7d1a558f640c979425c255c475f833`; container 16,044 B SHA `f75d4882ff10074ffdc26b1ea0792f6a2237871c80b6e8a616291721f653ecf9`; secure plaintext SHA `f1d55838cafb15c229bca219367cf30d5f9f41da93a7a77e50d3d05ca50da1e0` | Reproducibly decryptable but not target HULK `f082...`; version-aware mapping required. |
| GA100 GSP integration ELF | 699,600 B, SHA `499271666910ee2545d8c3295d0567114cdf714eb2f37da677772f11e49dbed7`, ELF64 RISC-V, entry `0x200681a0`, debug/not stripped | Strong implementation evidence, not target signed runtime image. |
| GA100 GSP development ELF | 691,984 B, SHA `b94d1671016cbce21152337021f7bc51ef89eec068db0ae8aa4a1b3624af414a`, entry `0x20069c5c` | Same boundary. |
| Development PMU RISC-V ELF | 15,032,640 B, SHA `2dbaffaabbf2c7c4625065d13eaf283b5e19d6c2273fa0ec2c6e7505905ebfcb`, entry `0x20090c7c` | Symbol-rich development artifact, not target production ucode. |
| SEC2 Falcon `.out` / plain images | Integration `.out` SHA `48e4c415...`, plain image `d47249f1...`; development `.out` `6a205b21...`, plain image `643a2015...` | Exact plain/development evidence. Explicit dbg/prod 157,696-byte images `e79c1093...` / `86522ab2...` remain encrypted/opaque. |
| FBFalcon plain images | Integration 79,872 B SHA `3fa8c92f...`; development 86,016 B SHA `742e600d...` | Exact internal builds; not target firmware identity. |

The detailed full hashes and file classifications remain in
[`ga100-binary-rom-audit.md`](./ga100-binary-rom-audit.md).

## ROP/GSP evidence and contradiction

`handoff_ROP...zip` is 765,040 B, SHA-256
`e2ece33a79a4a1b44e41a8f625e202744369ad177bd8c2ca2c45c5fdcad5d217`.
It contains exact current Booter images and sparse ROP/memory-descriptor payloads,
not a standalone GSP firmware. The referenced external `gsp_tu10x.bin` (expected
29,381,504 B, claimed SHA-256
`d157e3b7dd5da2ca8d1ccb6ca98958f9e35d10a9ef7326277ebac133e4b0d1a7`) and
README-referenced DMEM artifacts are absent. A workspace-wide exact-name and
exact-size search on 2026-11-23 found no candidate. Retained TU10x GSP ELFs are much
smaller and are not that image.

An older Q&A says hardware ran stock GSP only; an October 8 follow-up says patched
GSP hardware was proven. A failed attempt log shows repeated Booter `0x31` and attach
failure. A healthy October 5 log proves ROP boot and GSP RPC initialization, but the
Q&A says the image was stock. **Certainty: 90% that ROP/stock-GSP boot worked; 35%
that a patched GSP hardware boot is established by retained artifacts.** The newer
testimony raises the prior but lacks the exact image and uniquely identifying success
log. Require both before treating the contradiction as resolved.

## DSOV and early-policy implication

Strong GA100 implementation evidence maps:

- `EN_SW_OVERRIDE` to `0x820040`;
- IFF range/record control to `0x820050`;
- read-only DSOV status to `0x820084`;
- software-IFF trigger/state to `0x820088`;
- DSOV physical primary/redundant locations to row 0 bit 5 / row 1 bit 5.

The software-IFF implementation loads volatile SRAM, permits it only when logical
DSOV is zero, and explicitly clears the software enable/range; a fundamental reset is
used for re-sense. **Certainty: 98% for this software model; 0% that it proves a
non-OTP cold-persistent DSOV mechanism.** A volatile policy must be replayed before
every relevant consumer after every reset. Late Booter/GSP replay cannot be assumed to
retroactively change FWSEC/DevInit decisions; exact consumer ordering is still missing.

A GA10x SEC2 production DSOV check is a cross-architecture trap: dispatch assigns it
only to GA102-and-later and leaves pre-GA102 stubbed. It is not GA100 evidence.

No DSOV/IFF register reference was found in the target/current decrypted Booter or
named firmware text. The target June FWSEC must be disassembled directly. The March
FWSEC notes remain semantic leads—floorsweep tables, engine classifier and PLM/NVLink
paths—but not valid offsets.

## Document contradictions to preserve

- `UCODE_FWSEC...md` is explicitly the March 10-GB/A30 `ea17...` build. Label all
  function offsets non-target until re-anchored to June `54a5...`.
- `STRUCTURE...md` describes the 10-GB B300 region; target is B400/+0x100.
- A30-vs-10GB claims that “all six Falcon IMEM are identical” must not be generalized
  to 8-GB: FWSEC differs. PRE_OS, LS_UDE IMEM and HULK match; LS_UDE DMEM differs.
- Consensus `Hardware-VBIOS.md` presents the March map too generically; qualify it as
  the 10-GB/66-family map.
- HULK semantics transfer strongly only when the decrypted hash is exact; file offsets
  can still differ.

## Safe next analysis steps

1. Disassemble target June FWSEC and diff by call graph, constants and basic-block
   signatures, never by March raw address.
2. Map internal HULK `f1d558...` to symbols/source and signature-match it to target
   HULK `f082...`.
3. Symbolically trace target FWSEC accesses to DSOV/IFF and feature control/status
   addresses.
4. Prove consumer order across DevInit, FWSEC, Booter, SEC2 and GSP before proposing
   early volatile replay.
5. Require exact patched-GSP image hash plus a boot log binding that hash before
   accepting a hardware-success claim.

Do not execute archive binaries. The target debug FWSEC and HULK slices are now
reproducibly decrypted, but target GSP/SEC2/DevInit and production-secure equivalents
remain missing or opaque; development/internal artifacts are not silently relabelled
as the card's production firmware.
