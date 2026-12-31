<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Live maintenance routes from the December source reconciliation

These commands are experimental. A failed SPI write or PCI rescan can leave a
card unusable. The code has synthetic tests; **none of these live paths has
been run on a GPU in this integration**. Use an external SPI recovery setup
before VBIOS work and keep each card's complete backup outside the repo.

The behavior was independently implemented from
[`portz3r0/pico-ga100vfi-console` at `160ae9a`](https://github.com/portz3r0/pico-ga100vfi-console/tree/160ae9a518e1b96299ed14c429a21f5ecf0de369)
and [`darkmaniac7/CiMP` at `00ae163`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/00ae163296bfd2f23e58e493fc73ee523fb99a0b).
The current [`dalzyu/pico-ga100vfi` at `f342d99`](https://github.com/dalzyu/pico-ga100vfi/tree/f342d996c02b63a09430febb7a725c271ef13591)
has no GPU InfoROM, BAR resize, VBIOS flash or core/power route; it supplies
the distinct Pico glitch implementation. The console's vendored
`host/tools/patch_inforom.py` is GPL-2.0-only. XRAY's native IFR patcher is
independent and does not include that source.

All maintenance write commands share `/run/lock/170hx-xray-live.lock` with
XRAY's CLI Pico and OTP paths, then take their own route-specific locks. Tools
that do not cooperate on this lock can still interfere. Each maintenance
write demands a full PCI BDF, exact current identity, immutable
input digests, private empty output directory, host transaction lock and a
second **interactive TTY** confirmation immediately before the write. They
record durable intent before each irreversible or disruptive command and
never automatically retry an ambiguous result.

The current bindings establish the exact **PCI function and image**, not a
unique GA100 die: two same-ID cards swapped into the same slot with the same
InfoROM/VBIOS bytes may satisfy them. A fresh rows 8–15 die-ID witness is
needed before treating a maintenance route as unique-die bound. The NVML
clock/power route loads a private digest-checked copy of the selected library;
its original path is not used after the copy.

| Route | What it does | Completion limit |
|---|---|---|
| `inforom-prepare` | Builds a native ROM v1.2 IFR candidate from an exact flat export; optional EEN/ECC provisioning and reviewed IMG identity transition | Offline only; object consistency does not prove ECC correction or card identity |
| `inforom-flash` | Fresh double IFR/VBIOS export, exact source comparison, pinned NVFlash copy, one `--flashinforom`, byte-identical readback | Cold boot and ECC/identity function tests remain necessary |
| `vbios-flash` | Exact known A100 80 GB PCIe ROM digest/PCIR, fresh double backup, external SPI recovery record, one NVFlash flash and exact readback | Cold boot, driver bind, PCIe/HBM/SM validation remain necessary |
| `bar-review` | Parses BAR1 Resizable BAR extended capability and supported size codes | Offline; does not prove host aperture placement |
| `bar-resize` | One card's BAR1 control change with decoding disabled, PCI remove/rescan and resource check | Bridge routing is not rewritten or proven; failure leaves a recovery hold |
| `core-power-apply` | Driver-mediated NVML core limit, power limit and optional GPC offset | Power and offset have readback; exact locked-clock readback is unavailable, so workload frequency remains unverified |
| `oc-override-stage-review` / `oc-override-stage` / `oc-override-verify` | Console 2.1 exact-ROM review, guarded host firmware/config/initramfs staging and separate post-load range observation | Experimental host stage; loaded VBIOS bytes and board power safety remain unproven |
| `memory-pll-review` | Offline console PLL lock/coefficient/fence source plan from a supplied snapshot | No hardware access or write authorization |
| `pcie-e1-review` | Offline CiMP seven-step E1 source plan with exact Gen23, DSOV, link and owner preconditions | No hardware access or write authorization |
| `pcie-retrain-review` | Offline CiMP post-E1 Gen4 endpoint/root retrain source plan | No hardware access or write authorization |

The three volatile source plans, their strict JSON inputs, exact ordered
register changes, and remaining ownership gates are in
[Clock and PCIe source plans](CLOCK_PCIE_SOURCE_PLANS.md).

For `inforom-flash`, first run `inforom-prepare`, review its JSON and
candidate hash, then supply the same ECC and identity flags to the flash
command. The flash command recaptures two matching IFR and VBIOS exports and
requires the live IFR bytes to equal the candidate's source exactly. Its
confirmation token is `FLASH-INFOROM:<full-bdf>:<candidate-sha256>`; the TTY
prompt is separate. A nonzero NVFlash return or mismatched readback marks the
transaction poisoned. No identity patch retry follows a failed flash.
The pinned NVFlash 5.867 command model passes the selector as one argument,
`--pcisegbus=<full-bdf>`. For this build, `--save NAME.ifr` exports InfoROM
and `--save NAME.rom` exports VBIOS; XRAY checks the InfoROM banner and flat
binary structure before accepting an IFR backup or readback.

`vbios-flash` accepts only
`A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom` with SHA-256
`4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`
and NVIDIA PCIR device `20b5`. Supply the hash of the card's **current**
freshly backed-up ROM as another binding. The external SPI recovery JSON must
name the BDF and target ROM hash and assert a verified factory backup and a
ready programmer. These assertions are not independent electrical proof.
Subsystem, power connector and downgrade overrides are separate opt-ins;
NVFlash's default refusals should be investigated before choosing them.

`bar-resize` requires all NVIDIA functions unbound and NVIDIA modules unloaded.
It also requires the current full PCI configuration digest, physical sysfs
path, supported target size and a private recovery directory. The operation
does not patch upstream bridge windows, silently shrink multiple cards, or
rebind the NVIDIA driver. If the card disappears or its BAR resources are
unplaced, stop and use the recorded pre-config/resource snapshot and cold
recovery plan. Do not retry the same host state.

`core-power-apply` requires a driver-bound exact BDF and UUID, a pinned NVML
library and live power/clock ranges. It records the previous power limit,
current graphics clock and offset before any change. NVML has no exact
locked-clock readback in this route; successful setter return is only a driver
acknowledgement. A partial application remains explicit in the journal and
does not trigger an automatic cascade of rollback writes.

Console 2.1 corrected the order for a core-clock target above the current
driver maximum when applying an offset. XRAY now stages the clock at the
current maximum, applies power and offset, reads the new NVML maximum, and
issues the final clock command only if the new maximum admits it. The
preflight additive bound is a hypothesis; the second NVML read is decisive.
If the maximum does not move, the journal marks a partial volatile profile
and no above-limit clock request is sent. This behavior has synthetic driver
tests, not a loaded-GPU frequency or stability result.

## Separate unqualified control paths

- The console's direct memory PLL route writes BAR0 through userspace
  `resource0` while the driver may own the card. XRAY models its source
  sequence offline but has not added that race-prone writer. A typed
  kernel-owned helper with one aligned 32-bit store, exact board/driver
  profile and a workload validation plan is needed.
- CiMP's Gen3/Gen4 route (`tools/pcie`) uses an RM speed helper, seven E1
  register writes, root-port retraining and a crash-loop guard. Its source
  documents a host halt when `OPT_PCIE_BOOT_GEN23_DIS` was set and a separate
  zero-store hazard in older BAR0 writers. It needs a dedicated, one-shot,
  card/port-bound kernel transaction and power-cycle recovery. XRAY models
  its E1 and retrain source sequences offline. It is not a BAR1 resize or a
  generic MMIO command.
- Console ROM registry overrides modify driver boot policy and initrd state.
  XRAY's [separate experimental host stage](OC_OVERRIDE_INSTALL.md) binds the
  exact A100 image, current-kernel inputs and per-card NVFlash exports, then
  verifies archive contents and later observes the driver option and NVML
  range. It does not prove which VBIOS image the driver loaded or qualify the
  board for the selected power ceiling. The live NVML command does not
  install these overrides.
