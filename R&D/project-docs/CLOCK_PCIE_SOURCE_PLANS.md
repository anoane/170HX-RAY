<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Console memory PLL and CiMP PCIe source plans

XRAY can review the pinned source sequences offline and export machine-readable
JSON. These are **source plans, not executable commands or permission to write**.
The parser rejects missing values, error sentinels, wrong PCI identity, wrong
link generation, active compute, and the known Gen4 fuse gate. It cannot prove
that a supplied observation came from the named card. A valid review file does
not establish live eligibility.

The module is [`xray_clock_pcie_review.py`](../xray_clock_pcie_review.py). It
contains no BAR, PCI config, NVML, or serial write primitive. All three routes
can be called directly or through `xray_live_maintenance.py`:

```text
python3 xray_live_maintenance.py memory-pll-review --input pll.json --output pll-plan.json
python3 xray_live_maintenance.py pcie-e1-review --input e1.json --output e1-plan.json
python3 xray_live_maintenance.py pcie-retrain-review --input post-e1.json --output retrain-plan.json
```

Output is JSON to standard output if `--output` is omitted. An output path
must be new; existing evidence is never overwritten. The CLI has no route to
execute a candidate.

## Source pin and actual sequence

| Route | Pinned source | Ordered action modeled | Required new evidence |
|---|---|---|---|
| Memory PLL | [console `f0b199b`, `host/ga100vfi/overclock.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/f0b199bdb0c44999f9668da016d5604b67c6fa0f/host/ga100vfi/overclock.py) | Inspect all 24 FBPA partitions because partition 0 may be off; select a stable active coefficient, require active multipliers to agree, substitute bits 15:8; broadcast one value to `0x98BC98`; write zero fence at `0x1211FC`; poll and read back at the selected partition | Exclusive card/driver coordination, exact board clock profile, journaled write, full HBM/ECC validation, cold recovery |
| E1 PHY init | [CiMP `00ae163`, `tools/pcie/cmp-e1steps`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/00ae163296bfd2f23e58e493fc73ee523fb99a0b/tools/pcie/cmp-e1steps) | Seven masked BAR0 read-modify-writes below, on a driver-bound idle `10de:20c2` at Gen3 with `GEN23_DISABLE=0` and `DISABLE_SW_OVERRIDE` bit 0 set | Exclusive coordination with bound NVIDIA driver, exact card/root binding, one-store semantics, per-step journal/readback and host recovery |
| Gen4 retrain | [CiMP `00ae163`, `tools/pcie/cmp-gen4retrain`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/00ae163296bfd2f23e58e493fc73ee523fb99a0b/tools/pcie/cmp-gen4retrain) | On a fresh **post-E1** capture advertising 16 GT/s at both ends: root LnkCtl2 target 4, endpoint LnkCtl2 target 4, root LnkCtl Retrain Link bit 5; one attempt and 60 s settle | Root-port ownership, link-loss containment, signal-margin and repeated-cold-boot qualification |

The exact E1 order is:

| Step | BAR0 offset | Change |
|---:|---:|---|
| 1 | `0x88610` | Set bits in `0x1001` |
| 2 | `0x8841C` | Set bits 11, 13; clear 12, 14, 30, 31 |
| 3 | `0x8C2C0` | Clear bits 0, 2, 3, 13, 23 |
| 4 | `0x88CE4` | Set low byte to `0x14` |
| 5 | `0x88CE0` | Set bits 5:0 to 6 |
| 6 | `0x8C1C0` | Set bits 19:16 to 4 |
| 7 | `0x8C040` | Clear bits 19:18 |

Before step 7, CiMP sets Hardware Autonomous Speed Disable (`LnkCtl2` bit
5) on root and endpoint. It then avoids BAR0 access for three seconds and
checks the root port before the endpoint. After any E1 step, a future executor
must stop on a register readback mismatch, poisoned BAR read, Gen3/width
change, new AER UE, or new Xid. The pinned CiMP script prints a readback
mismatch but does **not** make that mismatch alone stop the loop; XRAY's source
plan explicitly requires the stronger rule. A fresh capture is mandatory
between E1 and retrain. Pre-E1 config-space `LnkCap` cannot be reused as
post-E1 proof.

CiMP reports a whole-host halt at step 7 on a card with
`OPT_PCIE_BOOT_GEN23_DIS` still set. It also reports a transient zero-store
hazard in its earlier BAR writer, and a slot that dropped the card at 16 GT/s
despite completing E1. Those are source reports on specific machines, not a
qualification of another host. The current XRAY read helper can share a BAR
mapping with a bound driver, but it does not own or serialize the driver's
state. The current user-space BAR and config routes therefore cannot meet
this operation's ownership boundary. The memory PLL writer has the same
bound-driver race. An interactive confirmation alone cannot remove it.
Console 2.1.1 changed its BAR0 writer from `struct.pack_into` to an aligned
native `u32` memoryview store after reporting a transient zero-store hazard.
XRAY also changed its narrow userspace blank-FF append transport to this
primitive. The actual PLL waveform and bound-driver ownership remain
unmeasured, so this is still a review-only route.

## Strict offline input examples

Values below are **synthetic examples** for parser testing, not captures or
recommended clock settings. The `identity` object is repeated in each file:

```json
{"bdf":"0000:05:00.0","vendor_id":4318,"device_id":8386,"subsystem_vendor_id":4318,"subsystem_device_id":5509,"uuid":"GPU-12345678"}
```

`pll.json`:

```json
{
  "schema": "170hx-xray-memory-pll-observation-v1",
  "identity": {"bdf":"0000:05:00.0","vendor_id":4318,"device_id":8386,"subsystem_vendor_id":4318,"subsystem_device_id":5509,"uuid":"GPU-12345678"},
  "memory_pll": {"lock":4294967295,"configuration":32,"coefficient":305412096,"stock_multiplier":56,"target_multiplier":60}
}
```

That v1 example remains importable for historical artifacts but carries a
partition-zero-only blocker. The preferred v2 schema replaces `lock`,
`configuration`, and `coefficient` with `partitions`: exactly 24 ordered objects
`{"index":0..23,"lock":u32,"configuration":u32,"coefficient":u32}`.
Unavailable partitions may report `0`, `0xffffffff`, or a `0xbad...`
coefficient. Every active partition must have a stable configuration and the
same multiplier. V2 can select a nonzero active partition; neither schema
authorizes a live PLL write.

`e1.json`:

```json
{
  "schema": "170hx-xray-cimp-e1-observation-v1",
  "identity": {"bdf":"0000:05:00.0","vendor_id":4318,"device_id":8386,"subsystem_vendor_id":4318,"subsystem_device_id":5509,"uuid":"GPU-12345678"},
  "pcie": {"root_bdf":"0000:00:01.0","driver_bound":true,"compute_process_count":0,"endpoint_lnksta":259,"root_lnksta":259,"endpoint_aer_ue":0,"root_aer_ue":0,"xid_count":0},
  "registers": {"0x820084":1,"0x82057c":0,"0x088610":0,"0x08841c":0,"0x08c2c0":0,"0x088ce4":0,"0x088ce0":0,"0x08c1c0":0,"0x08c040":0}
}
```

`post-e1.json` uses the same identity and PCIe object with these three extra
keys in `pcie`: `"endpoint_lnkcap":4`, `"endpoint_lnkcap2":16`, and
`"root_lnkcap2":16`. Its schema is
`170hx-xray-cimp-retrain-observation-v1`. These values must come from a fresh
post-E1 capture to have evidential value.

## Boundaries for future implementation

1. A typed kernel transaction must bind the exact endpoint and root port,
   detect hotplug and ownership generation changes, and coordinate with the
   bound NVIDIA driver. A generic writable BAR mapping is insufficient.
2. The transaction needs a durable journal before each command, no retry
   after ambiguous link or PLL state, per-step readback, and poison-on-loss.
3. E1 needs a qualified single 32-bit store primitive. Both the endpoint
   and root must remain readable and at the expected width; AER and Xid
   deltas must be recorded.
4. PCIe retrain needs one attempt, 60-second settling, controlled fallback to
   Gen3 only while both functions remain readable, and a cold recovery route
   when either vanishes.
5. Memory clock changes need card-specific stock limits, per-step HBM address
   and data testing, ECC counters when available, power and thermal telemetry,
   and a measured recovery sequence. A source lock bit alone is not write
   authority.

All three routes have `execution_eligible: false` in exported JSON. Nothing in
this review promotes them to live commands.
