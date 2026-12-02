# GA100/CMP 170HX firmware artifact bundle

Created: 2026-11-23 (Europe/Rome)  
Scope: static research evidence only; no file in this directory is approved for
execution, flashing, signing, fuse programming, or use as a recovery image.

This is the standalone binary companion to
[`decrypted-firmware-inventory-2026-11-23.md`](../decrypted-firmware-inventory-2026-11-23.md)
and [`ga100-binary-rom-audit.md`](../ga100-binary-rom-audit.md). It preserves the
complete bounded GA100 binary scan as well as the card-ROM modules that were
reproducibly extracted during the final firmware pass.

## Coverage

- `internal-inventory/` contains **203** GA100-path binary/container artifacts:
  49 `.bin`, 33 Falcon `.out`, 3 RISC-V `.elf`, 104 simulator/resource `.rom`,
  4 `.zbx`, 3 `.hulk`, and 7 `.gz` files. It also contains **141** matching
  `.objdump`, `.readelf`, `.nm`, `.map`, `.sections`, and generated analysis
  companions plus the two directly related GA10x-on-GA100 new-WPR descriptor/image
  comparisons named by the audit (**346 files total**). Paths below
  `internal-inventory/` preserve their original path
  beneath the workspace extraction. These are byte-identical hard-linked
  retained copies on this filesystem.
- `card-roms/` contains four unique canonical ROMs: target CMP subsystem 1585
  `.0A`, corroborating subsystem 1586 `.01`, a 10-GB comparison, and an A100
  80-GB comparison.
- `rom-slices/` contains the original full module container, secure ciphertext,
  public-debug-key plaintext, and a generated container with only the secure
  slice replaced by plaintext. Exact extraction metadata is in
  [`MODULES.tsv`](MODULES.tsv).
- `public-booter/` preserves the directly posted current Booter ciphertext,
  plaintext, disassembly and 384-byte signature plus the older 23,552-byte app
  plaintext.
- `public-rop/` preserves the original handoff ZIP and all 48 extracted members,
  including the two ROP payloads and current debug/production Booter images.
- `generated-artifacts/` contains deterministic array extractions and segment
  splits. It is generated evidence, not a claim that those files were posted as
  standalone binaries.
- `tooling/` preserves the exact source ZIP used for AES-128-ECB public debug-key
  decryption and its extracted source. The locally built executable is
  deliberately not bundled.

This boundary is complete for the binary-like and companion classes enumerated
above. It is not a copy of all 1,556 GA100-path source files, and it is not a claim
that every opaque or encrypted artifact has been semantically recovered.

## Card ROM identities

| Bundle path | Role | Size | SHA-256 |
|---|---|---:|---|
| `card-roms/cmp170hx-1585-92.00.6D.00.0A.rom` | owner-card target, subsystem 1585 | 1,044,480 | `789e8f8d4c70dc9eb114c9fdcef6ed2d00aedf15a1eca522519de02042818723` |
| `card-roms/cmp170hx-1586-92.00.6D.00.01.rom` | subsystem 1586 corroborator, not the target | 1,044,480 | `573a3f6862c5ff56fd3250e9d432fa33484ebdfd0c8a888de8f57c3cb871abac` |
| `card-roms/cmp170hx-10gb-comparison.rom` | 10-GB/March-build comparison | 1,044,480 | `35e21b121848ab5293f9a98786e40f40c038824a6712adbbd239f4a1f169e099` |
| `card-roms/a100-80gb-92.00.A0.00.03.rom` | A100 80-GB comparison | 1,048,576 | `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c` |

The CMP 1586 image has byte-identical FWSEC and HULK containers to the target
1585 image. `MODULES.tsv` records that provenance without storing redundant
extracted copies.

## Reproducible module result

The descriptor says that every retained secure region begins `0x43c` bytes into
its full V2 container. Only that AES-aligned secure region was decrypted with
secret number 37; descriptors, nonsecure code, and data were not passed through
AES. The expected plaintext hashes were obtained exactly:

| Module | Container offset/length | Secure offset/length | Plaintext SHA-256 | Confidence |
|---|---:|---:|---|---:|
| target CMP 1585 FWSEC | `0x1450c / 0xbddc` | `0x14948 / 0xb400` | `54a5e3ddc50f2c809b2b28901a2f532c61f84368f742c59aadb1dca60e09f108` | 99% |
| target CMP 1585 HULK | `0x2c0c4 / 0x3fac` | `0x2c500 / 0x3600` | `f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004` | 99% |
| 10-GB CMP FWSEC | `0x1450c / 0xbcdc` | `0x14948 / 0xb300` | `ea17decb645981723ac73d26cb75dec1f2a04ea58ee3a0b61ce4109faaeb34a5` | 99% |
| 10-GB CMP HULK | `0x2bec4 / 0x3fac` | `0x2c300 / 0x3600` | `f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004` | 99% |
| A100 FWSEC | `0x14628 / 0xbfdc` | `0x14a64 / 0xb600` | `9a7e7ede58750b3d70e662cc750009b1203c042ba998ec133461e5889f79bc46` | 99% |
| A100 HULK | `0x2c5e0 / 0x40ac` | `0x2ca1c / 0x3700` | `c4d9a2f23a50ec41ffc57f65dce564c9cc906d562260f2b1cc5a0d2682385934` | 99% |

“Decrypted” here means reproducible public-debug-key plaintext identity. It does
not establish that a production-signed module is equivalent or that the image is
safe to load on a card.

The follow-up boot-chain audit also parsed the target ROM's embedded application
ID `0x08` (`LS_UDE`) directly, without adding or modifying a binary. Its V1
descriptor is at ROM `0x3401c`; its uncompressed 54,148-byte Falcon IMEM is at
`0x3404c` (SHA-256
`7b30aca9fd83958ea50b989961a5e9c4dd13938ed3b80b71828594e5f08cc3f5`)
and its 10,976-byte DMEM is at `0x413d0`. The deployed DevInit application
interface proves that ROM `0x6896` is condition-table entry 147,
`<EN_SW_OVERRIDE, mask=1, compare=0>`, not a register-write record. Exact offsets,
schema sources, and confidence are in
[`../ga100-firmware-dsov-boot-chain-re-2026-11-23.md`](../ga100-firmware-dsov-boot-chain-re-2026-11-23.md).

## Booter and generated-container corrections

- `public-booter/ga100-secure-current.encrypted.bin` (`e28751...a78`) and
  `ga100-secure-current.decrypted.bin` (`0a1f5b...f0e8`) are direct 34,304-byte
  Discord attachments; public debug-key decryption maps the former to the latter
  exactly, and the retained disassembly reconstructs the plaintext bytes.
- `public-booter/ga100-current-signature.bin` is a direct 384-byte attachment
  (`52b5cb...3929`) co-posted with the production full image. That association
  was not cryptographically reverified; it is public signature material, not a
  private key.
- The generated older debug header extracts to a 35,328-byte container
  (`388c26...d5cc`), with a 23,552-byte secure ciphertext (`7113d5...939a`).
  Replacing it with the directly posted app plaintext yields `6ea54d...5c8e`.
- The array in the older file named `source-production.h` also hashes to
  `6ea54d...5c8e`: it is byte-identical to that all-plaintext reconstruction.
  Its paired production signature is all zero. The filename therefore does
  **not** identify a valid production-encrypted or production-signed image.
- The internal generated HULK container (`f75d48...ecf9`) decrypts to secure
  plaintext `f1d558...a1e0`; it is not the target-card HULK `f08223...8004`.

## Important absences and prohibitions

- The referenced stock `gsp_tu10x.bin` (reported size 29,381,504 and claimed
  SHA-256 `d157e3b7dd5da2ca8d1ccb6ca98958f9e35d10a9ef7326277ebac133e4b0d1a7`)
  is absent, as are the README-referenced DMEM artifacts. A workspace-wide
  exact-name and exact-size search found no candidate; the hash is retained
  testimony/configuration evidence, not locally reverified file identity.
- No production FWSEC or HULK plaintext was recovered. The current production
  Booter secure region remains encrypted.
- Development GSP/PMU/SEC2/FBFalcon artifacts are implementation evidence, not
  the owner card's signed runtime firmware.
- The 104 internal simulator/resource ROMs are not board flash candidates.
- RSA signatures in this bundle are public signature material, not private keys.
- Do not execute archive binaries, load microcode, flash a ROM, or derive fuse
  authority from the presence of any file here.

## Integrity

[`FILE_MANIFEST.tsv`](FILE_MANIFEST.tsv) gives size and SHA-256 for every retained
file other than the two self-referential aggregate manifests. [`ORIGINS.tsv`](ORIGINS.tsv)
maps direct and generated convenience artifacts back to their exact workspace
source; `internal-inventory/` preserves that source path in its own relative name.
[`SHA256SUMS`](SHA256SUMS) is the conventional verification list. A hash proves
byte identity only; it does not prove authorship, signature validity, hardware
compatibility, or safety.
