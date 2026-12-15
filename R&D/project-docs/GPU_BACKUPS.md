<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Per-card GPU backup coverage

XRAY keeps each card's evidence in a separate private directory. A PCI BDF is a
location during one boot, not a durable card identity. The backup index records
the observed BDF and PCI IDs, a caller-supplied serial when available, and
the hash of physical fuse rows 8–15 when a certified semantic capture is
available. That fingerprint is evidence for matching sessions, not an
authenticated serial. A missing serial is reported as missing; XRAY does not invent one.
Do not merge two cards because they share a serial label or later occupy the
same slot.

The term *backup* here means a byte-for-byte capture of a **named, readable
plane** with a recorded source and digest. A decoded register value or a
`nvidia-smi` InfoROM summary is not a raw InfoROM backup. A complete XRAY
full-dump is complete only for its **requested and supported products**. No
tool can truthfully claim to have copied every physical GPU area: secure
on-die memories, inaccessible OTP domains, VRM NVM and arbitrary MMIO have no
qualified general read path.

## Read-level placement

| XRAY level | Capture class | Operational effects and limit |
|---|---|---|
| `passive` | PCI identity, link and raw sysfs PCI configuration where readable | Host PCI configuration **reads**; no controller commands or VRM access. |
| `bar-read` | Existing allowlisted BAR0 register/shadow and topology observations | Reads only named registers; this is not a full BAR0 image. |
| `semantic-read` | Existing double-pass physical MAIN and RIR, IFF reconstruction; optional NVFlash IFR/VBIOS export and Pico PMBus VRM snapshot | MAIN/RIR controller commands write control/address registers to perform reads. NVFlash effects are external and version dependent. PMBus register reads write a command pointer, not a VRM value. These accessory reads are opt-in and require their own gates. |
| `glitch-read` | Isolated held-state phenotype | Do not start NVFlash, serial PMBus, or another controller transaction from this zero-write phenotype path. A separate qualified semantic capture is needed for physical rows. |

The NVFlash accessory path requires a selected GA100 card to be **unbound** and
all NVIDIA modules unloaded. It exports the card's flat `.ifr` InfoROM and a
separate `.rom` VBIOS image. The latter is the image selected by the installed
NVFlash version; it is **not automatically a full physical SPI-chip read**.
Both files need format checks, byte counts and SHA-256 hashes. A full-SPI read
from an external programmer is a distinct, explicitly imported artifact with
its own provenance and must never silently replace the card's IFR export.
The structural IFR inventory currently recognizes the observed flat `ROM`
v1.2 layout; another layout remains retained as raw bytes and is marked
incomplete pending format review.

The Pico accessory path reads the attached MP2888B over PMBus. XRAY records
two raw passes, register widths, values, read mismatches, the Pico port and
optional USB identity observed through sysfs, and the firmware status where
available. The port-to-GPU association is caller supplied, not attested by
the MP2888B. In particular it captures the
six transient-response registers `BA/B9/30/31/32/45` and the relevant
configuration, command, status and voltage registers. The result is a **live
register/profile snapshot**, not the complete controller EEPROM/NVM. No
password, unlock, glitch, voltage value write, profile application or restore
command is part of the backup reader. A missing adapter or a read requiring a
state-changing unlock is recorded as unavailable.
The live Pico reader requires the optional Python `pyserial` package.

## Coverage inventory

Each card has a coverage entry with `captured`, `captured_partial`,
`captured_conditional`,
`captured_external_unverified`, `not_requested`, `not_captured`,
`not_configured`, `blocked`, `unavailable`, `error` or `unsupported` for each
plane. A captured entry identifies the exact
file, byte count, SHA-256, source tool and observation level. An unavailable
entry gives a concrete reason. The inventory includes at least:

| Plane | Required interpretation |
|---|---|
| PCI config and metadata | Raw sysfs bytes and parsed identity are separate products. |
| Allowlisted BAR0/shadow | Capture only the declared register profile; unknown addresses are not silently scanned. |
| MAIN 512 words and RIR 8 words | Require certified, matching double passes for a physical-row claim; IFF is decoded from the complete MAIN image. |
| InfoROM IFR | Preserve original card-specific `IMG`, `EEN`, `ECC`, `RRL` and unknown objects as raw bytes. A donor `A100.ifr` is never a replacement. |
| VBIOS export and raw SPI | Record separately; verify whether the ROM export includes or excludes the InfoROM region. |
| VRM | Preserve actual per-card live values; never substitute a firmware's hard-coded `stock` constants. Full VRM NVM remains unsupported without a qualified reader. |
| Other areas | Board FRU/EEPROM, HBM contents, arbitrary BAR space, secure Falcon SRAM/GSP on-device memory and unreadable OTP are explicitly outside this reader. |

A card with every supported source available has a directory shaped like this;
missing products have coverage records in `index.json` instead of placeholder
files:

```text
backups/cards/card-001__serial-...__die-...__bdf-.../
  main/pass-1.u32le.bin          main/pass-2.u32le.bin
  rir/pass-1.u32le.bin           rir/pass-2.u32le.bin
  iff/decode.json                shadow/snapshot.json
  mmio/snapshot.json             config.bin
  vpd.bin                        nvflash/original.ifr
  nvflash/verify.ifr             nvflash/original.rom
  nvflash/verify.rom             nvflash/manifest.json
  vrm/observed-profile.json      vrm/profile-u16le.bin
```

The MAIN/RIR files are repacked from the two retained capture passes; the IFF
file is a conditional decode of MAIN, and the VRM binary contains only the six
selected live register words. Each output is linked to its source observation
and checked by `verify-full-dump`. A requested but unavailable backup makes
the bundle `PARTIAL` even when its manifest remains internally valid.

The bundle uses private `0700` directories and `0600` files. Its SHA-256
manifest proves **self-consistency**, not hardware provenance or authenticity.
Backups may contain serials, board data and persistent error history; retain
the originals offline and do not publish them with the source repository.

## Offline whole-image InfoROM comparison

`170HX-XRAY.py inforom-compare` compares two saved flat `.ifr` exports without
opening a GPU. It verifies both structural inventories, hashes every full
image, counts every changed byte, and reports changed offsets outside both
the old and new named-object maps. This last check matters: identical object
hashes do not imply that unclassified directory gaps are unchanged. The result
also records whether an
`RRL` payload moved from nonzero bytes to all zero bytes, but does not decode
retired-row entries or infer why they changed. A nonzero RRL is not evidence of
overclock damage and is never automatically cleared.

The compare result cannot establish same-card identity from IFR bytes alone.
Check the card-bound manifests, die fingerprint and original raw backups before
interpreting a before/after pair. The command performs no flashing, repair,
ECC provisioning or remapper change and grants no write authorization.

## A100 migration use

Capture and seal each original CMP card's IFR and ROM before changing its
device ID or flashing a VBIOS. After the identity/VBIOS epoch, obtain a fresh
IFR export and compare every object with the original. Only then consider a
separate, card-bound InfoROM candidate: an `IMG` identity update or `EEN/ECC`
provisioning is not a fuse write and does not prove working ECC. Preserve the
card's own `RRL` and unknown objects. If a full donor SPI image was written,
explicitly verify which original InfoROM bytes survived and keep an external
recovery copy.

See [the staged workflow](STAGED_UNLOCK_WORKFLOW.md) and [the CiMP/InfoROM
source comparison](CIMP_RECONCILIATION_2026-12-06.md) for the separate
conversion and ECC evidence gates.
