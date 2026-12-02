# 170HX-RAY four-card physical MAIN/RIR survey

Date: 2026-11-17, Europe/Rome  
Host: `ai-ws`, boot ID `bdf49a22-7c34-4f8a-8fe9-33d0b7f5308f`  
Kernel: `6.12.116+deb13-amd64`  
Result: **all four CMP 170HX cards produced certified, coherent two-pass physical MAIN and RIR captures**

## Acquisition identity and procedure

The host was rebooted with the owner's explicit authorization. The stale ABI-3 helper was absent and
the NVIDIA stack enumerated all five GPUs normally. Before acquisition, the auto-started
`anemone-serve-tcb99.service`, GDM, persistence on the four CMP cards, and the auxiliary NVIDIA
modules were stopped/unloaded. There were no remaining NVIDIA device-file owners and the core
`nvidia` module had use count zero.

The exact reviewed RAY source was copied to a fresh remote directory and rebuilt against the running
kernel:

| Item | SHA-256 / value |
|---|---|
| `170HX-RAY.py` | `c6fabbb2077b25395d0dbc326961f7e19cec4aabca45c1f543aa19de37298198` |
| `170hx_ray.c` | `edfb60a08238ebaf5ea21265b2579a9592f7ece6fa649cc57daef8c1e8a733f1` |
| `170hx_ray_uapi.h` | `c775501b461b1aa091d0b830c3c2150c9681fc3f231d591d790fcda6e040e339` |
| `Makefile` | `e85a7d5585b25d4d2d3d4fb1696872d2cde02a8bb7b424ff3c22dc4abbac9c81` |
| rebuilt `170hx_ray.ko` | `08518cc2af7bf4b3e39959eae76c560d006ddbab1ca25d8d8822a82066505291` |
| module version / ABI | `3.1.1` / `5` |
| vermagic | `6.12.116+deb13-amd64 SMP preempt mod_unload modversions` |
| remote Python | `3.13.5`; all 18 RAY self-tests passed |

The changed `.ko` hash versus the earlier never-loaded build is expected for this fresh Kbuild path;
the reviewed source inputs, module version, ABI and vermagic are pinned above.

Each card was handled separately: confirm bound and active, cleanly unbind from NVIDIA, load the
helper with `allow_bound_controller=0 allow_bound_read32=0`, acquire two atomic 512-row MAIN passes
and two atomic eight-word RIR passes, unload the helper, then rebind and validate the card before
moving to the next BDF. No helper was carried across a bind transition.

## Immutable raw artifacts and results

The raw JSON files are in
[`170hx-ray-ai-ws-physical-2026-11-17/`](./170hx-ray-ai-ws-physical-2026-11-17/).

| BDF | Artifact SHA-256 | MAIN pass SHA-256 | RIR pass SHA-256 | Conditional `F/B/gap` for empirical `S=222,E=511` |
|---|---|---|---|---|
| `0000:01:00.0` | `0aad1e3c9e13e35344181e846f46e0d9e6c1763790ad5e103af8a306b5807049` | `742e092933db82c9d55ee4fa4012feb31c99dc098c5cb3c593ffa7427c6b28d3` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | `296 / 488 / 192` |
| `0000:41:00.0` | `295814dae93b741ecd26d34b56978dc81455f8b3ff60ee3a139eedd6b538bc87` | `e09528d4b848bc3b0300ed6862a117c8b9ce35a5afab0a9a0d9475ccad452c37` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | `297 / 488 / 191` |
| `0000:82:00.0` | `1a57fec039d4a10c094cb589e7c764c91561214e34bbc4e0dc75d3c95df6f393` | `d85433334f4bfe7997ebb90424275b3c4ed11cc6e65b6e21df53151652819a8b` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | `298 / 488 / 190` |
| `0000:c1:00.0` | `b30b7c316d1d53ae39a2de2bca38839eea6e3de8bc56af6ae1cd99a8dfbd85ac` | `feb8d4bc9fa78c1ddf0a096af12264237afe1ab6e9c28f14b672142938f549c9` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | `297 / 488 / 191` |

Remote and local artifact SHA-256 values matched byte-for-byte.

For every card, the verifier established:

- exactly one full-domain-bound target identity and helper ABI 5;
- two complete 512-row MAIN passes with identical pass hashes;
- two complete eight-word RIR passes with identical pass hashes;
- helper and userspace coherence true, protocol status zero, no failed row/pass and complete counters;
- 1,024 MAIN plus 16 RIR `CMD_READ` commands, with all 1,040 data reads completed;
- exact entry/exit controller snapshot equality, restored `FUSEADDR`, restored `DEBUGCTRL.RWL`, and
  driver unbound throughout each atomic transaction;
- `CRC_STATUS=0x55`, `EN_SW_OVERRIDE=0`, `IFF_SW_FUSING=0`, stable
  `IFF_RECORD=0x01fb01e8` (`488..507`), controller idle, EFP 1, DFP/bypass 0;
- 2,084 narrow operational MMIO writes per card (2,049 MAIN and 35 RIR), all required for address,
  `CMD_READ`, RWL and restoration; and
- **zero `FUSEWDATA`, `CMD_WRITE`, program-source, reset, flash or OTP commands**.

All four RIR images are identical:

```text
ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffff0923
```

The four MAIN hashes are distinct. Pairwise images differ in 98–121 rows, entirely below row 298;
the physical suffix `488..511` is identical on all four cards. Conditional on the still-empirical
`S=222,E=511`, the first live IFF command is row 488 on every card while the final consumed FF-side
frontier varies from 296 to 298. These are observed-image facts, not authorization to allocate the
reported gaps; authoritative descriptor bounds and a safe writer remain absent.

## Post-acquisition restoration

Every CMP function was rebound to NVIDIA and all five GPUs passed `nvidia-smi` identity/memory
queries. No new Xid, nonzero-usage warning, helper poison/failure, or AER error appeared during the
survey. The helper is unloaded. CMP power limits were restored to 150 W, persistence was restored,
GDM is active, and `anemone-serve-tcb99.service` is active and reports ready on
`127.0.0.1:1920`; its process again owns all five GPUs. No permanent state was changed.

## Decision

The requested **read phase is complete and certified**. These captures remove the earlier missing
per-card MAIN/RIR blocker for offline decoding and planning. They do not resolve the missing official
GA100 descriptor, physical feature mappings, electrical program-source qualification, safe pulse
timing, interruption-safe ordering, or reset/recovery executor; permanent writes remain NO-GO.
