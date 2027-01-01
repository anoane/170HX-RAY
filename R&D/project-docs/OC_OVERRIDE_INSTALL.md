<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Experimental A100 ROM override host staging

This procedure stages the six Console 2.1 driver ROM override records for one
through four **already converted A100 PCIe** cards. It can select a 300, 325 or
350 W maximum. It does **not** reload a driver, set a power limit, change a
clock, flash a ROM or fuse a card. Staging and post-load observation do not
qualify a board for operation at the selected maximum.

The upstream record grammar and values are credited to
[portz3r0/pico-ga100vfi-console at `f0b199bd`](https://github.com/portz3r0/pico-ga100vfi-console/blob/f0b199bdb0c44999f9668da016d5604b67c6fa0f/host/ga100vfi/overclock.py).
XRAY independently derives the six records, checks their byte replay on both
embedded VBIOS windows of the exact full-SPI image, and implements the host
stage under AGPL-3.0-or-later. See [the record review](OC_OVERRIDE_REVIEW.md).
The source now requires NVIDIA driver **615 or newer** for these overrides.
XRAY refuses staging when the driver version is missing, malformed, or older.

## Stage manifest

The manifest is strict JSON: duplicate or unknown keys are refused. Its exact
top-level keys are `schema`, `boot_id`, `cards`, `watts`, `rom_sha256`,
`nvflash_sha256`, `driver_module_sha256`, `modinfo_sha256`,
`driver_version`, `initramfs_tool_sha256`,
`initramfs_extractor_sha256`, `initrd_sha256`, `initramfs_mode`, and
`kernel_release`. `schema` is
`170hx-xray-oc-override-host-stage-v2`; `initramfs_mode` is
`update-initramfs`. Each of one to four `cards` has exactly `bdf`, `uuid`,
`subsystem_device`, and `physical_path`. The BDF is canonical
`domain:bus:device.function`; the UUID is a **prior driver-bound claim**, not
independently readable during the unbound stage. The physical path is the
resolved sysfs PCI path. The current host boot ID, running kernel release,
exact current-kernel initrd bytes, pinned tools and selected cards are bound
to the manifest. The ROM SHA-256 must be
`4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`
for the 1 MiB `A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom`.

The driver module must be a `nvidia.ko` file or supported compressed variant
under the selected kernel's module tree. Its hash binds an **on-disk file**.
The manifest also binds the exact module version and the SHA-256 of the
`modinfo` executable. Stage resolves a distribution `modinfo` symlink to its
regular executable, verifies those bytes, copies them under the required
`modinfo` basename, and invokes that private copy with `-F version` and the
**exact pinned module path**. The result must match the manifest and have a
major version of at least 615 before any host files are changed. This does
not prove which module bytes are later loaded. The exact
`/boot/initrd.img-<running-kernel-release>` file is required. `dracut` is not
supported because this implementation has not qualified an equally exact
rebuild-and-archive-closure path for it.

## CLI sequence

Run from the XRAY project directory with a carefully prepared manifest:

```text
python3 xray_live_maintenance.py oc-override-stage-review --manifest MANIFEST.json
```

The review prints the canonical manifest digest and the exact
`OC-OVERRIDE:<digest>:<watts>` confirmation token. It checks JSON shape and
option length, without changing the host or proving live card identity.

After the NVIDIA driver is fully unloaded and the target cards are unbound,
the root-only stage command is:

```text
python3 xray_live_maintenance.py oc-override-stage \
  --manifest MANIFEST.json \
  --rom A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom \
  --nvflash PINNED_NVFLASH \
  --driver-module PINNED_NVIDIA_MODULE \
  --modinfo PINNED_MODINFO \
  --initramfs-tool PINNED_UPDATE_INITRAMFS \
  --initramfs-extractor PINNED_UNMKINITRAMFS \
  --initrd /boot/initrd.img-RUNNING_KERNEL_RELEASE \
  --output-dir NEW_PRIVATE_RECOVERY_DIRECTORY \
  --confirm OC-OVERRIDE:CANONICAL_MANIFEST_SHA256:325
```

Replace every uppercase placeholder with the manifest-bound exact value. The
stage requires an interactive TTY `yes` after the double backups and final
preflight. A five-card request is refused because the source driver option
exceeds 1,024 bytes with these six records per card.

The stage takes a host maintenance lock, checks the boot ID and unbound PCI
identity/subsystem/path, scans bounded modprobe configuration for another
override option, and rereads the pinned inputs and on-disk module version
immediately before the first host write. It obtains two NVFlash InfoROM and
VBIOS exports per card. Each
VBIOS export must be byte-identical to either the pinned **full 1 MiB SPI**
image or the exact `0x42400` embedded VBIOS window of that image. The result
records which form each card produced. A window export does not prove the
entire physical SPI contents; an unrecognized export is refused. The native
InfoROM provenance of the accompanying `.ifr` exports is not established by
this host stage and is not used as a precondition for record identity.

Host writes use new fixed firmware and modprobe paths, with a durable journal
entry before each command and fsynced atomic file creation. The hook copies
all six firmware records **and the NVIDIA modprobe configuration** into the
initramfs. `update-initramfs -u -k <running-kernel-release>` must change the
exact current-kernel image digest. XRAY then invokes the pinned
`unmkinitramfs` and checks exact bytes of all seven files under recognized
archive segment roots. A zero exit from the rebuild tool alone is never
accepted as completion. External command output is bounded while it runs.

On success, the private recovery directory contains the original initramfs,
each card's two exports, the pinned NVFlash binary, the rebuild log, journal,
and `result.json`. On any uncertainty after host writes begin, the journal is
marked `poisoned`; inspect the retained evidence and recover deliberately.
There is no automatic rollback or blind retry. A hard power loss may prevent
the final poison record, which is why the journal entry before each command
and the original initramfs copy are retained.

After a **separately controlled** driver load, a read-only check can observe
the selected option, loaded driver version, and NVML power range:

```text
python3 xray_live_maintenance.py oc-override-verify \
  --manifest MANIFEST.json \
  --stage-result PRIVATE_RECOVERY_DIRECTORY/result.json \
  --stage-result-sha256 EXACT_STAGE_RESULT_SHA256 \
  --nvidia-smi PINNED_NVIDIA_SMI \
  --nvidia-smi-sha256 EXACT_NVIDIA_SMI_SHA256 \
  --output-dir NEW_PRIVATE_VERIFICATION_DIRECTORY
```

The check requires exact PCI identity/path, prior UUID, VBIOS version,
an observed loaded NVIDIA driver version matching the manifest and at least 615,
`/proc/driver/nvidia/params` option text, and a 100 W lower plus the selected
upper NVML limit. An unknown, old, or mismatched loaded version produces a
non-success report. It also reports refusal if the driver does not expose the
chosen range, including 325 or 350 W. It still cannot prove the driver's loaded
VBIOS image bytes, the loaded kernel module hash, that the bootloader used
this rebuilt initramfs, or electrical and thermal safety at that limit.
No power limit is raised by the stage or verification commands.

## Current boundaries

The host lock coordinates XRAY maintenance commands. A separate process can
modify modprobe files or driver state between checks; userspace cannot make
that global state atomic. The stage therefore rechecks just before writes,
but it cannot claim kernel-owned transaction isolation. A per-card UUID is
verified only after the driver is loaded. Synthetic filesystem and command
tests cover successful closure, missing/old/mismatched driver versions,
modinfo digest mismatch, changed-image enforcement, missing archive
config, decoy paths, option collisions, interruption poisoning, option
refusal, and the 1–4 card cap. No live host stage or board power qualification
has been performed by these tests.
