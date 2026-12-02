# Live `20b5` / `2080` specimen feasibility and identity-attestation record

> **Public provenance note:** A specimen-local module path was replaced with a generic placeholder. Technical conclusions, limitations, and confidence language were retained.

Audit and hardening date: 2026-11-23 (Europe/Rome)  
Live host: `ai-ws`  
Scope: determine whether the current four-card system can produce a genuine,
reversible live `10de:20b5` or `10de:2080` specimen without a Pico, voltage
fault injection, OTP change, VBIOS flash or GPU reset; then close the kernel
helper's cached-identity trust gap.  All host investigation was read-only.  The
new helper was compiled but was **not loaded** and no GPU/controller transaction
was run for this audit.

## Result

There is no established reversible software-only route from the current live
`20c2` cards to a genuine host-visible `20b5` or `2080` endpoint.

- `20b5` is a post-conversion identity.  The current evidence requires either
  an already-converted/real A100 specimen, or a physical glitch window followed
  by monotonic DEVID A/B fuse appends and a cold power cycle.  Publicly described
  “reversal” is another physical fuse append in another glitch window; it is not
  undo, volatile emulation or a reversible host setting.
- `2080` is the reported all-zero/failed-sense GA100 identity, normally with
  `CRC_STATUS=0`, the PRI ring held in reset and a largely unusable endpoint.
  It is not the useful Goldilocks state.  A useful Goldilocks card remains
  `20c2`, with clean CRC/controller state and DSOV suppressed.
- Driver naming patches, `driver_override`, dynamic PCI ID tables, Zagitta
  recipes, ROM PCIR metadata and the VIX/GSP VBIOS loader all consume or label
  an identity; none changes PCI configuration dword 0.
- A synthetic sysfs fixture or emulated PCI function can test RAY's routing and
  fail-closed gates.  It is not a live GA100 validation and cannot substantiate
  `20b5`/`2080` register semantics.

Confidence: **99%** for “no route in the inspected current host/software”; **95%**
for “no currently evidenced general reversible software-only GA100 route.”  The
remaining uncertainty covers unpublished hardware/firmware mechanisms, not an
observed path on `ai-ws`.

## Exact-current live state

At `2026-11-23T14:03:01+01:00`, four independent host views agreed:

| BDF | sysfs vendor:device | config dword 0 | subsystem | driver |
|---|---|---|---|---|
| `0000:01:00.0` | `10de:20c2` | `20c210de` | `10de:1585` | `nvidia` |
| `0000:41:00.0` | `10de:20c2` | `20c210de` | `10de:1585` | `nvidia` |
| `0000:82:00.0` | `10de:20c2` | `20c210de` | `10de:1585` | `nvidia` |
| `0000:c1:00.0` | `10de:20c2` | `20c210de` | `10de:1585` | `nvidia` |

`lspci`, sysfs `vendor`/`device`, a direct read of config bytes `0..3`, and
`nvidia-smi` all agreed.  `driver_override` was null for every card.  The exact
current Level-3 captures under
[`170hx-ray-ai-ws-level3-3.4.0-2026-11-23/`](170hx-ray-ai-ws-level3-3.4.0-2026-11-23/README.md)
also agree on every card:

```text
DISABLE_SW_OVERRIDE_STATUS = 0x00000001
EN_SW_OVERRIDE             = 0x00000000
OPT_PCIE_DEVIDA            = 0x000020c2
OPT_PCIE_DEVIDB            = 0x000020c2
CRC_STATUS                 = 0x00000055
PMC_BOOT_0                 = 0x170000a1
```

At `2026-11-23T14:13:45+01:00`, USB enumeration contained only host root hubs,
AMI virtual devices and the ASMedia hub.  There was no Pico/RP2040/RP2350,
`/dev/ttyACM*`, `/dev/ttyUSB*`, or relevant HID endpoint.  No QEMU/libvirt
command was installed and no `vfio`/`pci_stub` module was loaded.  These facts
do not prove that no fixture exists elsewhere; they prove that the present host
cannot invoke the inspected physical or emulated route as configured.

## Why the apparent software routes do not create a specimen

### Installed NVIDIA patch set

The loaded module was built from NVIDIA open 615.71.09 and matched the retained
build exactly:

```text
/lib/modules/6.12.116+deb13-amd64/updates/cmpunlocker/nvidia.ko
SHA-256 5dc90752d37a615e94e6016340843b345b6996711a442b595d2a4b75917a2403
```

The installed name patch (SHA-256
`2793fd6671cbc104453dc0cbe84fc39b4dc299d21fc254b2eb73348db1d3f881`)
reads `pGpu->idInfo.PCIDeviceID` and substitutes the cosmetic name
`NVIDIA CMP 170HX` for supported CMP identities.  An exact assignment/write
search found no patch that changes `PCIDeviceID`, `pdev->device`, PCI config
vendor/device, `OPT_PCIE_DEVID*`, `FUSEADDR` or `FUSECTRL`.

`driver_override` and a driver's `new_id` interface affect driver matching and
binding.  They do not rewrite the endpoint's read-only vendor/device identity in
PCI configuration dword 0.  Similarly, rescan or function reset can make an
endpoint re-enumerate, but cannot supply a different GA100 strap/fuse identity.

### Zagitta / gpu-unlock

The inspected beta was commit
`50c30a31f92f37d590bc0047c841cb42c22654c4` dated
`2026-11-19T00:46:02+01:00`.

- [`main.c:68`](../research-sources/Zagitta-gpu-unlock-3.0.0-beta/kernel/gpu_unlock/main.c#L68)
  selects a recipe from the already enumerated `pdev->device`.
- [`recipes.c:678`](../research-sources/Zagitta-gpu-unlock-3.0.0-beta/kernel/gpu_unlock/recipes.c#L678)
  maps `20c2`/`2082` to the full GA100 family and `20b5` to a reduced
  `ga100_hbm` family.  There is no `2080` recipe.
- [`unlock.c:147`](../research-sources/Zagitta-gpu-unlock-3.0.0-beta/kernel/gpu_unlock/unlock.c#L147)
  constructs the cached identity, while later diagnostic boundaries compare it
  with a real config-dword read.

This implementation reacts to identity; it does not generate another one.
After a real conversion, `20b5` also selects a different/reduced recipe, which
must not be confused with making the conversion happen.

### VBIOS, PCIR and the VIX loader

The VIX loader parser explicitly requires a ROM PCIR vendor/device dword to
equal the live GPU identity at
[`615-vbios-override-per-gpu.patch:18`](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/patches/615-vbios-override-per-gpu.patch#L18).
The selected image is then copied into host/GSP-owned memory at
[`patch:156`](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/patches/615-vbios-override-per-gpu.patch#L156).
There is no SPI flash, OTP or PCI identity write.  Editing PCIR metadata therefore
cannot make a `20c2` endpoint enumerate as `20b5`; with this loader it causes a
mismatch and refusal.

The generic `0x2080` value in FwSec NPDS headers is also not a live PCI specimen.
The seven-image comparison records it independently of each image's PCIR device
ID at
[`Hardware-VBIOS.md:304`](../research-sources/Consensus-Protocol-cmp170hx-wiki/Hardware-VBIOS.md#L304).
Likewise, `NV2080_CTRL_*` identifiers are RM control-class names, not evidence
that the PCI endpoint is `10de:2080`.

### Current physical tooling and public conversion report

The newest inspected console was commit
`d89f072df481ce2c1215269b11af9296e89b24fe`, dated
`2026-11-23T12:42:44+11:00`.  Its documented campaign requires a Pico on the
same host ([`CONSOLE.md:19`](../research-sources/portz3r0-pico-ga100vfi-console/docs/CONSOLE.md#L19)); its DEVID pair is queued within a physical window and takes
effect only at the next cold boot ([`CONSOLE.md:227`](../research-sources/portz3r0-pico-ga100vfi-console/docs/CONSOLE.md#L227)).

The conversion report was commit
`feb61e250b357cae5acd424a6685b2f27c1e806a`, dated
`2026-11-21T13:27:01+08:00`; the document SHA-256 is
`0eb090938739a6cc05ee52d42db27e015a0e24baf59428c7966f95ba0f80f151`.
It describes DEVID A/B FF appends, a cold boot to `20b5`, and then a matching
signed A100 VBIOS for a functional stack.  Its reverse procedure is another
append burn plus cold boot
([`cmp_a100_conversion.md:168`](../research-sources/EthanZhangCN-cmp170hx-final-crack/CMPGlitch/cmp_a100_conversion.md#L168)).
This is a useful single-author report, not a locally reproduced reversible path.

### What `2080` actually establishes

Kate Temkin's 2026-11-10 report, [Using voltage glitching to unlock the
A100](https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/),
separates two states:

- an over-glitched/all-zero sense state: almost all options zero, CRC `0x00`,
  PCI ID `2080`, PRI held reset, endpoint essentially unusable; and
- the useful Goldilocks state: PCI ID still `20c2`, controller idle, CRC `0x55`,
  and the targeted security override suppressed.

Therefore a live `2080` capture would validate RAY's catastrophic-state refusal
and metadata behavior, not a successful unlock or burn-ready state.

## Exact prerequisites for genuine live validation

### `20b5`

For an identity-only capture:

1. a physically installed A100/converted GA100 that answers config dword 0 as
   `20b510de`, or a real VFI/OTP conversion followed by a full cold power cycle;
2. BAR0 present, correctly decoded, memory space enabled and device in D0; and
3. explicit RAY scope including `--device 0x20b5` (the default remains `20c2`).

For RAY Level 3 in addition:

1. exclusive/unbound ownership;
2. helper load with the explicit, default-off `allow_a100_controller=1` gate;
3. accessible GA100 PRI/fuse controller, idle command state, clean CRC and no
   software-IFF redirection; and
4. the usual two-pass, restoration, postflight and journal checks.

A matching signed A100 VBIOS and sufficient host MMIO aperture are necessary for
a functional post-conversion A100 software stack, but not for proving the bare
PCI identity.  A CMP ROM plus fused `20b5` may enumerate but remain nonfunctional.

### `2080`

A genuine specimen requires a reset-time physical fault that causes the all-zero
fuse-sense outcome while the endpoint remains enumerable.  Config dword 0 must
independently read `208010de`; changing a sysfs fixture is not enough.

Capture order should be metadata/config first.  PRI/BAR reads may be inaccessible
because this state reportedly holds PRI in reset.  RAY Level 3 should refuse
before controller writes when `RAY_DUMP_F_CLEAN_CRC` observes CRC zero; successful
MAIN/RIR acquisition is neither expected nor required to validate that refusal.

## Offline fixture coverage (not live validation)

An ephemeral fake-sysfs test with one `20b5` and one `2080` display function
produced:

```text
DISCOVER=[["0000:01:00.0", "0x20b5"], ["0000:02:00.0", "0x2080"]]
DEFAULT={"status":"no_matching_devices","cards":0,
         "allowed":["0x20c2"],"effective":"passive"}
EXPLICIT={"status":"captured",
          "cards":[["0000:01:00.0","0x20b5"],
                   ["0000:02:00.0","0x2080"]],
          "allowed":["0x2080","0x20b5"],
          "effective":"passive","writes":0,"controller_commands":0}
```

The built-in identity self-test and the registry-access suite also passed.  This
proves default-scope refusal and explicit passive routing only.  It does not prove
that a real `20b5`/`2080` exposes any register or controller behavior.

## Kernel identity-attestation hardening

The audit found that helper 3.4.0 filled identity from cached `struct pci_dev`
fields.  Its PCI/BAR validation did not independently re-read config dword 0, so
a kernel-side cached-ID shim could falsely label a mapped endpoint.  Helper
3.4.1 closes that gap without changing UAPI ABI 5.

Implemented identically in the normal and sanitized trees:

- config dword 0 is read with `pci_read_config_dword(..., PCI_VENDOR_ID, ...)`;
- read failure is normalized to `-EIO` rather than leaking a positive PCIBIOS
  status through an ioctl;
- live vendor/device is compared with both the cached `pci_dev` fields and the
  vendor/device frozen when BAR0 was mapped; mismatch returns `-ESTALE`;
- mapping attests before resource inspection and again after `pci_iomap_range`
  before accepting the card;
- INFO attests before reporting identity;
- the common device-state validator attests before accepting D0/command/BAR;
- READ32 and DUMP attest immediately before MMIO and re-attest on exit; and
- a DUMP postflight failure retains the safety journal, marks `-EUCLEAN` and
  poisons the card, preserving the prior fail-closed contract.

Source anchors:

- [`170hx_ray.c:338`](../170HX-RAY/kernel/170hx_ray.c#L338): config identity
  attestation;
- [`170hx_ray.c:512`](../170HX-RAY/kernel/170hx_ray.c#L512): common live-state
  validator;
- [`170hx_ray.c:841`](../170HX-RAY/kernel/170hx_ray.c#L841): READ32 boundaries;
- [`170hx_ray.c:912`](../170HX-RAY/kernel/170hx_ray.c#L912): DUMP boundaries; and
- [`170hx_ray.c:1125`](../170HX-RAY/kernel/170hx_ray.c#L1125): map-time gates.

The compile-time assertion locks `PCI_VENDOR_ID == 0x00`; existing ABI structure
size/offset assertions remain unchanged.  The mirrored static test is
[`test_kernel_identity_attestation.py`](../170HX-RAY/tests/test_kernel_identity_attestation.py).

### Validation boundary and hashes

| Item | SHA-256 / result |
|---|---|
| normal helper source | `6a501eef2537b4f07fa87322e45547d80f27a726e8b5f7d1446f99a32ad5c3d2` |
| sanitized helper source | same; byte-identical |
| UAPI, both trees | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74`; unchanged ABI 5 |
| identity static test, both trees | `2b5601b24ab37b27ddec605cf7230475af58e0c47ca966330519bdb7e1c30202`; byte-identical |
| focused identity suite, normal | 8/8 PASS on Python 3.14 and 3.15 |
| focused identity suite, sanitized | 8/8 PASS on Python 3.14 and 3.15 |
| remote Kbuild | Linux `6.12.116+deb13-amd64`, `W=1`, PASS with no warning |
| built module | `ce787f50fb347ff4971172e6b69e0d37f0173e90d7cecf62a65163df98ae8c2e`; `version=3.4.1`, ABI 5 |

The build was performed in `/tmp/170hx-ray-identity-build.3QKXPV` and frozen
read-only at
`<specimen-host-module-path>/170hx_ray.ko` on `ai-ws`.
No `insmod`, `rmmod`, bind/unbind, reset, PCI write or controller ioctl was
executed by this audit.  Static and build validation establish the gate's
construction.  They do **not** count as live mismatch fault injection, real
`20b5`, real `2080`, KASAN/KCSAN/lockdep, or post-conversion functional
validation.

## Disposition

| Claim/action | Status on 2026-11-23 |
|---|---|
| exact-current live identity on four owner cards | **GO:** independently `20c2` |
| normal/sanitized helper config-ID attestation | **GO:** static suites + W=1 build; ABI preserved |
| offline `20b5`/`2080` discovery and scope gates | **GO:** fixture-only |
| genuine reversible live `20b5` without physical/OTP/VBIOS change | **NO-GO:** no mechanism present or evidenced |
| genuine live `2080` without physical VFI | **NO-GO:** no mechanism present or evidenced |
| call fixture/emulation “live GA100 validation” | **NO-GO** |
| claim helper 3.4.1 was live-loaded/tested by this audit | **NO-GO:** compiled only |

User authorization can permit a risky operation; it cannot create the absent
physical state or turn emulation into hardware evidence.  A future live result
must retain config dword 0, cold-boot provenance, VBIOS/driver state and RAY
pre/postflight evidence as separate facts.
