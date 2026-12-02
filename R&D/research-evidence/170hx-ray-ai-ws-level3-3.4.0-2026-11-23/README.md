# Exact-current four-card Level-3 evidence, 2026-11-23

Host: `ai-ws`, Linux `6.12.116+deb13-amd64`, boot ID
`7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`.

This directory is the exact-current successful Level-3 follow-up to the
Level-1/2 record in `../170hx-ray-ai-ws-live-3.4.0-2026-11-23/`. The owner
authorized an exclusive maintenance window. `anemone-serve-tcb123.service` and
the display manager were stopped; no GPU compute process remained; every CMP
card was detached, observed, and rebound individually. The owner asked that the
two services remain stopped and will reboot manually later.

## Acquisition binding

- RAY source SHA-256:
  `a2b8c72af86964f464dc26629eb2e869aa12067fc92973b565cb0ac54c568816`
- RAY version: `3.4.0`
- kernel-helper source SHA-256:
  `e67f39057367096905c39cac305ea80b00f84bdca90b8d1c10f07951a56b3e2d`
- exact `170hx_ray.ko` SHA-256:
  `459346ba073ff17c6821a3f5e751dfff1cb34cf4d2deb3854960a35da4ac701c`
- helper ABI: 5
- load policy: `allow_bound_controller=0 allow_bound_read32=0
  allow_a100_controller=0`
- device node used: `/dev/170hx_ray`
- capture profile: `core`, two MAIN and two RIR passes, no driver queries
- declared decode interval: empirical `S=222,E=511`; this declaration is not
  represented as an official NVIDIA descriptor.

The kernel module was absent after every session. Each target was back on the
NVIDIA driver and visible with zero allocated MiB at the final check. See
`host-final-state.txt`.

## Successful results

Every successful session reports:

- top-level and per-card effective access `semantic-read`;
- controller transaction attempted and performed;
- 1,040 `CMD_READ` commands: two times 512 MAIN rows plus two times eight RIR
  words;
- 2,084 operational helper MMIO writes;
- zero OTP commands;
- complete counts and no transport/protocol error;
- equal entry/exit controller context;
- restored `FUSEADDR` and `DEBUGCTRL`;
- idle `FUSECTRL=0xe0040000`, `CRC_STATUS=0x55`, `RWL=0`,
  `EN_SW_OVERRIDE=0`, and `IFF_SW_FUSING=0` at both boundaries;
- complete, coherent, helper-certified MAIN and RIR images.

| BDF | MAIN SHA-256, both passes and both new sessions | RIR SHA-256, both passes and both new sessions | First capture SHA-256 | Repeat capture SHA-256 |
|---|---|---|---|---|
| `0000:01:00.0` | `742e092933db82c9d55ee4fa4012feb31c99dc098c5cb3c593ffa7427c6b28d3` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | `71be805499e628735696f0bbe7b45b4f1633a46b9d79efdc9ac965b679226340` | `56395be20ae22aa6bfc5c5c635dc143c15c432e9e3572bd0f064212c5ac42eb0` |
| `0000:41:00.0` | `e09528d4b848bc3b0300ed6862a117c8b9ce35a5afab0a9a0d9475ccad452c37` | same | `4dfebb1d72e872196d551d506e716fe434cc5eff4a331ec25a38455ca88bd945` | `9c68adbb0c73ad2b038b949030e896055c5db1f3e14bd6888a20dd392953329f` |
| `0000:82:00.0` | `d85433334f4bfe7997ebb90424275b3c4ed11cc6e65b6e21df53151652819a8b` | same | `a9c49c11408ae189ab12046ba10fbcf64173e123c195b7339a55012642cf6e71` | `d7ad2128f6915caa3fe1a87d1740c582405439ad8adc79abf56629777679ec8f` |
| `0000:c1:00.0` | `feb8d4bc9fa78c1ddf0a096af12264237afe1ab6e9c28f14b672142938f549c9` | same | `ec87d13eff02d746926dcfbb869c28943bb06b0072ff8b46eaca160450225245` | `e4da481f04a50f2293604031c522765b96fb45df2414056dad074898b3ac3859` |

The four MAIN hashes and the common RIR hash exactly match the independent
2026-11-17 artifacts in `../170hx-ray-ai-ws-physical-2026-11-17/`. This is a
cross-boot, cross-session byte-for-byte result, not merely duplicated hashes
inside one transaction.

The eight files under `analysis-current/` were independently reopened through
the strict JSON importer. For every card and session, RAY certified the native
MAIN envelope, embedded same-specimen RIR envelope, complete structure, and
GA100 semantic validity. The decoded `analysis`, `rir_analysis`, conditional
RIR view, conventional alias decode, and goal-assessment objects are exactly
equal between the two new sessions for each card.

## Retained failed-closed trials

Failures are retained rather than rewritten:

- `c1-level3-physical.json` requested `all-safe`. Six engine registers are not
  readable in this unbound maintenance state, so the ordinary register capture
  was not coherent and RAY correctly did not issue a controller command. It is
  Level 2, not Level 3.
- `c1-level3-core.json` raced the optional hyphenated udev alias immediately
  after module load. The helper was absent from that invocation, so RAY fell
  back to metadata/passive and issued no MMIO command.
- `c1-level3-core-retry2.json` used the guaranteed kernel misc node
  `/dev/170hx_ray` and is the successful first `c1` session in the table.

These trials establish two operational requirements: use `core` for the
detached preflight and wait for `/dev/170hx_ray`; use the bound-driver Level-2
`all-safe` survey for the wider register inventory.

## What this proves and does not prove

This evidence moves exact-current `20c2` Level 3 to GO: the known controller
read procedure, restoration, strict importer, and per-card repeatability are
demonstrated on all four installed cards. It does not by itself prove an
official `S/E` descriptor, every field semantic, an electrical programming
source, a safe OTP payload, a `20b5` post-conversion card, or a live `2080`
glitch specimen. No Pico/RP2040/RP2350 USB device and no ACM/USB serial endpoint
was present on `ai-ws` at the final inventory; those live identity paths require
external specimen creation rather than a relabeling of this `20c2` evidence.
