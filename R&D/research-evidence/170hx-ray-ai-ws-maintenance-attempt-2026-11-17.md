# 170HX-RAY `ai-ws` maintenance attempt and recovery hold

Date: 2026-11-17, Europe/Rome  
Host: `ai-ws`, Linux `6.12.116+deb13-amd64`  
Target selected for the first semantic-read trial: `0000:c1:00.0`  
Result: **no fuse-controller transaction ran; NVIDIA driver removal stalled; host GPU recovery is held for an explicitly authorized reboot**

> **Resolved later on 2026-11-17:** the owner authorized the reboot. The clean-boot ABI-5 retry
> acquired certified two-pass MAIN and RIR images from all four cards and restored every service.
> See
> [`170hx-ray-ai-ws-physical-survey-2026-11-17.md`](170hx-ray-ai-ws-physical-survey-2026-11-17.md).
> The chronology below intentionally preserves the earlier incident state.

## 1. Evidence-preserving disposition

This was not a fuse-read failure and it was not an OTP event. The first target never reached the
170HX-RAY `DUMP_MAIN_FF` or `DUMP_RIR` ioctl. The write to NVIDIA's sysfs `unbind` file entered the
proprietary/open-kernel driver's removal path and did not return because NVIDIA's internal
`nvl->usage_count` remained nonzero after the device had already been removed from the driver's public
device list.

At the preserved checkpoint:

- no `FUSEADDR` write, `FUSECTRL.CMD_READ`, `DEBUGCTRL.RWL` change, `FUSEWDATA` write,
  `FUSECTRL.CMD_WRITE`, program-source assertion, reset, flash, or OTP operation had run;
- `0000:c1:00.0` had no driver symlink but retained PCI command `0x0406`;
- the other four NVIDIA functions still showed the `nvidia` driver symlink;
- `nvidia-smi` returned status 9 because the core NVIDIA module was in an incomplete unload state;
- GDM was deliberately stopped to release Xorg's device references and remained inactive;
- the unbind task remained in `nv_pci_remove_helper()` / `os_delay()`;
- a later exact-module removal request was also blocked while the NVIDIA core reported an invalid
  transient `lsmod` use count of `-1`;
- the system itself remained reachable and `systemctl is-system-running` reported `running`.

The correct response is not to patch `nvl->usage_count`, issue controller commands into a
half-removed device, retry unbind, or continue with another card. A clean host reboot is the only
supported recovery identified from this state. It has not been initiated because rebooting the
whole workstation is a materially broader action than GPU observation and requires owner approval.

## 2. Exact chronology

1. The integrated GPL observation helper was built against the running kernel and loaded with:

   ```text
   allow_bound_controller=0
   allow_bound_read32=1
   ```

   The loaded file had SHA-256
   `592cf467dd480cb429bd51adbe9adb38bdf7b32c7dd415de31dc33814fc7e02d` and advertised ABI 3.
   It contained the corrected physical-IFF-aware preflight, but it predates the subsequent ABI
   revisions that prevent old and new safety semantics from sharing a revision number.
   That loaded ABI-3 file is now historical and must not be reused. An intermediate ABI-4/3.1.0
   helper was compiled but never loaded; it is also obsolete because its cleanup/journal and
   command-counter semantics predate the final hardening. The final hardened ABI-5 source
   was compiled—but deliberately **not loaded**—against the same kernel after this incident. Its
   module version is 3.1.1, vermagic is
   `6.12.116+deb13-amd64 SMP preempt mod_unload modversions`, and `170hx_ray.ko` SHA-256 is
   `e3a2603a8a438b8125c1e42d4d7858f92ad9defaf3794af55def2425e6ca8730`. The exact build inputs are:

   ```text
   170hx_ray.c       edfb60a08238ebaf5ea21265b2579a9592f7ece6fa649cc57daef8c1e8a733f1
   170hx_ray_uapi.h   c775501b461b1aa091d0b830c3c2150c9681fc3f231d591d790fcda6e040e339
   Makefile          e85a7d5585b25d4d2d3d4fb1696872d2cde02a8bb7b424ff3c22dc4abbac9c81
   ```

   ABI 5/3.1.1 adds device-lock serialization, D0/non-waking runtime-PM validation, exact BAR
   revalidation, unbound transaction-time BAR ownership, kernel-only response initialization,
   bounded non-interruptible cleanup-idle proof, poison-cause journal retention and native-64-bit
   layout assertions. It still exposes no OTP or generic-write operation.

2. An allowlisted two-pass BAR-read capture completed on all four CMP cards. It performed 1,208
   `readl()` operations, zero helper/MMIO writes, zero controller commands, and zero OTP commands.
   The immutable exported artifact is:

   - `research-evidence/170hx-ray-ai-ws-helper-bar-read-2026-11-17.json`
   - SHA-256 `54aa57ca135049f02fe5df9a52e314b1ef1844fe2a5bcaf7dec33204ad039a0e`

   That artifact was produced by RAY 3.0.0, where the access label `passive` included direct
   allowlisted BAR reads. In RAY 3.1.1 terminology it is a **Level-2 `bar-read`**, not Level-1
   metadata-only passive capture.

   The deployed `/tmp/170HX-RAY.py` version-3.0.0 file was subsequently recovered and preserved as
   `research-evidence/170HX-RAY-3.0.0-ai-ws-source.py`, SHA-256
   `4f293d84c6cdc3968affb3b04a0c98ea2ac6c923a028aefada9e582d4b2aa8e7`. Its register set and ABI
   match the capture, but the JSON contains `tool.sha256: null` and the recovered file's timestamp is
   later than the capture. It is therefore a high-confidence deployed-source snapshot, **not a
   cryptographic source-to-capture binding**.

3. Before maintenance, all four CMP cards reported no compute applications, inactive displays, and
   only Xorg/gnome graphics handles. The selected `c1` target was not an active display.

4. The trial installed an EXIT/HUP/INT/TERM shell trap that would rebind `c1` if the unbind command
   returned or the shell exited. The sysfs unbind call entered NVIDIA removal and stopped returning.

5. Kernel evidence at 11:03:01 CET was:

   ```text
   [drm] [nvidia-drm] [GPU ID 0x0000c100] Removing device
   NVRM: Attempting to remove device 0000:c1:00.0 with non-zero usage count!
   ```

   The installed NVIDIA source at `kernel-open/nvidia/nv-pci.c:2878-2913` confirms that this path
   removes the device, then loops in 500 ms delays until the internal count becomes zero.

6. GDM was stopped. Xorg and gnome-shell exited, and exhaustive `/dev/nvidia*` descriptor searches
   found no remaining user-space owner. Disabling persistence for the already-removed UUID returned
   success but could not restore the device to the driver's public list. The internal count did not
   clear.

7. `nvidia_drm` and `nvidia_modeset` were unloaded after GDM stopped. They did not clear the stuck
   count. A subsequent exact request to remove `nvidia_uvm` and `nvidia_fs` removed those modules but
   also left the core module in an incomplete removal path. No further module, bind, BAR, or
   controller action was attempted.

8. At 11:13:00 CET the preserved state was:

   ```text
   170hx_ray  loaded
   nvidia     use count shown as -1 (transient/incomplete unload)
   gdm        inactive
   c1         unbound, PCI COMMAND 0x0406
   nvidia-smi status 9
   DUMP_MAIN_FF/DUMP_RIR not invoked
   ```

## 3. What the completed BAR-read evidence establishes

Every card returned the same stable controller/status values in both passes:

| Register | All four observed values | Narrow interpretation | Certainty |
|---|---:|---|---:|
| `FUSECTRL` | `0xe0040000` | command field NONE and controller state IDLE; high unrelated bits retained | 100% decode of captured bits |
| `DEBUGCTRL` | `0x00000000` | RWL/test controls observed clear | 100% |
| `IFF_RECORD` | `0x01fb01e8` | `START=488`, `LAST=507` | 100% field decode |
| `EN_SW_OVERRIDE` | `0x00000000` | software override observed inactive | 100% |
| `IFF_SW_FUSING` | `0x00000000` | software-IFF loading observed inactive | 100% |
| `CRC_STATUS` | `0x00000055` | both known three-bit halves report present/no error | 100% field decode; not semantic validation |
| `ENABLE_FUSE_PROGRAM_STATUS` | `0x00000001` | EFP status set | 100%; not sufficient write eligibility |
| `DISABLE_FUSE_PROGRAM_STATUS` | `0x00000000` | independent disable status clear | 100% |
| `BYPASS_FUSES_STATUS` | `0x00000000` | bypass status clear | 100% |

The nonzero `IFF_RECORD` observation is important. It is present with both software controls clear on
all four cards, and its `488..507` interval exactly matches the active physical IFF command interval
in the retained 512-row image (the retained rows 508..511 are invalidations). This is strong evidence
that the live register can report the currently selected/latched physical-IFF execution interval when
software redirection is inactive. Confidence: 95% for that interpretation, 100% for the raw values
and arithmetic match.

It is **not** proof that the four cards have the same physical row image as the retained specimen,
that `START/LAST` is OTP, or that writing the register reclassifies/reclaims physical rows. Recovered
Ampere code also overwrites the same fields to select a volatile software-IFF RAM window after
enabling `EN_SW_OVERRIDE`. The corrected rule is therefore:

- a nonzero stable `IFF_RECORD` is not evidence of software redirection;
- software-redirection exclusion requires `EN_SW_OVERRIDE[0]=0`, `IFF_SW_FUSING[0]=0`, stable
  entry/exit state, exclusive ownership, and a successful atomic transaction;
- the register is useful corroborating live interval metadata, never the sole authority for physical
  row boundaries; and
- writing `START/LAST` cannot erase an OTP type bit or reclaim a spent row.

## 4. Safe recovery and next survey attempt

After an owner-authorized reboot:

1. verify all five NVIDIA functions, the display manager, CUDA/NVML, and `nvidia-smi` before loading
   any research module;
2. rebuild/load the current **ABI-5** helper and record its source/module hashes;
3. repeat the Level-2 BAR-read capture and compare all sentinels to the preserved artifact;
4. schedule an actual maintenance window with all GPU work stopped;
5. stop the display manager **before** detach, disable persistence while every target is still fully
   present, and verify no `/dev/nvidia*` descriptors or NVIDIA compute/graphics clients remain;
6. unload the RAY helper before detaching NVIDIA so its PCI reference/BAR mapping does not span the
   driver transition; unload ancillary DRM/modeset/UVM/GDS modules with exact non-recursive operations
   while the core driver is healthy, or unload the complete NVIDIA stack through a reviewed procedure;
7. verify module state and driver ownership before issuing any sysfs unbind; only after a clean,
   completed unbind load the current RAY helper for the controller transaction;
8. unload RAY before rebind, capture one card, inspect the complete MAIN/RIR journals,
   rebind/reinitialize it, and validate
   `nvidia-smi` before proceeding; and
9. stop immediately on any usage-count warning, restore failure, context change, or poisoned-helper
   state.

Do not use `allow_bound_controller=1` merely to bypass the failed detach. It does not provide the
private RM/GSP lock and would turn a driver-lifecycle problem into a controller-concurrency problem.

The helper's `pci_dev_get()` reference keeps the Linux PCI object alive, but it does not call
NVIDIA's `nv_open_device()`/`nvidia_dev_get()` paths and does not directly increment NVIDIA's private
`nvl->usage_count`. Confidence in that separation is 99% from the installed driver source and helper
call sites. The exact lingering NVIDIA owner remains unconfirmed; Xorg/GDM, persistence, UVM/GDS,
another kernel client, or a close/remove race remain plausible classes.

## 5. Research consequence

This failed attempt acquired no physical rows. A later, separately documented post-reboot session
did acquire all four certified MAIN/RIR pairs; it does not rewrite this incident chronology. All
permanent-write modes remain unavailable.
