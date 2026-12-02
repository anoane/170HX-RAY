# `ai-ws` live-state and Level-3 prerequisite audit, 2026-11-23

## Scope and result

This is a non-mutating follow-up made at `2026-11-23T14:48:34Z`.  It did not
unbind a driver, map BAR0, load a helper, issue a controller command, reset a
device, run a GPU kernel, or enter the OTP executor.

| Question | Result | Evidence boundary |
|---|---|---|
| Is the retained four-card Level-3 result internally intact? | **GO** | Every file in its `SHA256SUMS` verifies.  Each card completed two MAIN and two RIR passes with zero OTP commands. |
| Is the installed live population still the tested four-card `20c2` population? | **GO** | Both PCI config-space identity and the NVIDIA query API report four `10de:20c2` devices at the same BDFs. |
| Is a new, current-3.5 Level-3 transaction established by this audit? | **Not attempted** | Such a transaction is operationally mutating and requires detaching the NVIDIA owner.  The prior exact-current 3.4 result remains valid evidence, not a substitute for a 3.5 execution. |
| Is there a live converted `20b5` specimen? | **NO** | No installed GA100 has device ID `20b5`. |
| Is there a live glitch-state `2080` specimen? | **NO** | No installed GA100 has device ID `2080`; no Pico serial/USB endpoint is present. |
| Is a held DSOV=0 burn window established now? | **NO EVIDENCE** | The latest exact controller reads observed DSOV=1.  Current DSOV was deliberately not re-read because that would require the excluded Level-3/MMIO operation. |
| Can v2 OTP preflight or programming truthfully be promoted to live GO? | **NO** | Exact target identity alone is insufficient.  The required held DSOV=0 window, Pico/electrical source, reviewed sealed receipt, and exact-current v2 preflight are absent. |

Authorization changes what may be attempted; it does not create a `20b5`,
`2080`, or DSOV=0 specimen.  Relabeling the present `20c2` evidence as one of
those states would be a category error.

## Exact live inventory

The host reported:

```text
UTC=2026-11-23T14:48:34Z
HOST=ai-ws
BOOT_ID=7a9b34e1-ab2e-473a-8a48-c89df1dc2e49
KERNEL=6.12.116+deb13-amd64
0000:01:00.0  10de:20c2  driver=nvidia
0000:41:00.0  10de:20c2  driver=nvidia
0000:82:00.0  10de:20c2  driver=nvidia
0000:c1:00.0  10de:20c2  driver=nvidia
```

`/proc/modules` contained the NVIDIA module and no `170hx_ray` or `gpcprobe`
module.  `170hx-ray-helper.service`, `nvidia-persistenced.service`,
`display-manager.service`, `gdm.service`, and `anemone.service` were inactive.
There was no matching RAY, gpcprobe, Pico, or `nvidia-smi` process after the
query.  No `/dev/ttyACM*`, `/dev/ttyUSB*`, `/dev/serial/by-id` entry, Raspberry
Pi Pico USB ID, RP2040 ID, or RP2350 ID was present.

The read-only NVIDIA query returned:

```text
00000000:01:00.0, 0x20C210DE, NVIDIA CMP 170HX, 65536 MiB, Gen2 x16
00000000:41:00.0, 0x20C210DE, NVIDIA CMP 170HX, 65536 MiB, Gen2 x16
00000000:82:00.0, 0x20C210DE, NVIDIA CMP 170HX, 65536 MiB, Gen2 x16
00000000:C1:00.0, 0x20C210DE, NVIDIA CMP 170HX, 65536 MiB, Gen2 x16
```

The compute-process query was empty.  This establishes identity, software
memory presentation, current link state, and absence of an active CUDA client.
It does **not** establish any fuse-controller register value.

## Retained Level-3 evidence

The successful transactions were acquired on the same boot ID between
`13:29:34Z` and `13:30:39Z`.  For each card the entry vector was:

```text
BDF             ID      DSOV        CRC         EN_SW       IFF_SW      FUSECTRL
0000:01:00.0    20c2    0x00000001  0x00000055  0x00000000  0x00000000 0xe0040000
0000:41:00.0    20c2    0x00000001  0x00000055  0x00000000  0x00000000 0xe0040000
0000:82:00.0    20c2    0x00000001  0x00000055  0x00000000  0x00000000 0xe0040000
0000:c1:00.0    20c2    0x00000001  0x00000055  0x00000000  0x00000000 0xe0040000
```

All four transactions report coherent equal entry/exit state and
`otp_commands=0`.  Their first-session SHA-256 identities are:

```text
71be805499e628735696f0bbe7b45b4f1633a46b9d79efdc9ac965b679226340  01-level3-core.json
4dfebb1d72e872196d551d506e716fe434cc5eff4a331ec25a38455ca88bd945  41-level3-core.json
a9c49c11408ae189ab12046ba10fbcf64173e123c195b7339a55012642cf6e71  82-level3-core.json
ec87d13eff02d746926dcfbb869c28943bb06b0072ff8b46eaca160450225245  c1-level3-core-retry2.json
```

The retained checksum manifest has SHA-256
`67bdb4ce5f102263be6ab0084c046a70b78ea2daf1753c111729dac983070821`;
`shasum -a 256 -c SHA256SUMS` returned `OK` for every listed file during this
audit.

## Why the live OTP gate remains closed

The executable v2 path requires all of the following at the same exact target
and execution epoch:

1. exact-current, same-capture, two-pass MAIN and RIR evidence;
2. a reviewed schema-v2 manifest and receipt bound to the exact implementation;
3. an electrically held DSOV=0 state with CRC `0x55`, coherent identity,
   non-poisoned controller reads, open privilege masks, and EN_SW=0 at entry;
4. two fresh 512-row preflight passes matching the sealed baseline;
5. an exclusive unbound target, durable journal, one-shot authorization, and a
   defined cold-power verification/recovery procedure.

The present host satisfies only the stock identity and historical read-evidence
parts.  The most recent real controller vector has DSOV=1, and no hardware
glitch endpoint is connected.  Therefore running preflight now would at best
prove the expected locked-card refusal while disturbing the driver's ownership;
it could not establish an executable burn window.

## Reproduction commands

The live checks used only `date`, `hostname`, `/proc` and `/sys` reads,
`lspci -Dnn`, `systemctl is-active`, `ps`, `lsusb`, device-node listing, and:

```sh
nvidia-smi --query-gpu=pci.bus_id,pci.device_id,name,uuid,memory.total,pcie.link.gen.current,pcie.link.width.current --format=csv,noheader,nounits
nvidia-smi --query-compute-apps=pid,gpu_uuid,process_name,used_memory --format=csv,noheader,nounits
(cd research-evidence/170hx-ray-ai-ws-level3-3.4.0-2026-11-23 && shasum -a 256 -c SHA256SUMS)
```

No command in this audit wrote GPU MMIO or PCI configuration space.
