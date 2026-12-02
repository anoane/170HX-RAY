# Exact-current native Level-3 capture, 2026-11-23

This directory is the retained exact-current, native `semantic-read` campaign for
the four CMP 170HX (`10de:20c2`) devices on `ai-ws`. Each device was captured
twice with 170HX-RAY 3.5.0 and kernel-helper ABI 5. All eight files passed the
independent structural, transaction, identity, count, and payload-hash checks
described below.

This evidence moves **native Level-3 observation of this exact four-card `20c2`
state to GO**. It does not establish a live `20b5` or glitch-held `2080`
specimen, the correctness of every decoded field, or the safety/correctness of
an OTP program sequence.

## Captured specimens

| BDF | Capture A UTC | Capture B UTC | MAIN pass SHA-256 | RIR pass SHA-256 |
|---|---|---|---|---|
| `0000:01:00.0` | `2026-11-23T15:12:51.105782Z` | `2026-11-23T15:12:51.541265Z` | `742e092933db82c9d55ee4fa4012feb31c99dc098c5cb3c593ffa7427c6b28d3` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |
| `0000:41:00.0` | `2026-11-23T15:13:44.766887Z` | `2026-11-23T15:13:45.199130Z` | `e09528d4b848bc3b0300ed6862a117c8b9ce35a5afab0a9a0d9475ccad452c37` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |
| `0000:82:00.0` | `2026-11-23T15:13:47.368796Z` | `2026-11-23T15:13:47.804086Z` | `d85433334f4bfe7997ebb90424275b3c4ed11cc6e65b6e21df53151652819a8b` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |
| `0000:c1:00.0` | `2026-11-23T15:13:50.124673Z` | `2026-11-23T15:13:50.561931Z` | `feb8d4bc9fa78c1ddf0a096af12264237afe1ab6e9c28f14b672142938f549c9` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |

For each BDF, the A/B `.cards[0]` objects differ only in the two register-scan
start/finish timestamps. The register values, both MAIN passes, both RIR
passes, transaction snapshots, and derived analyses are identical. Across the
four devices, 389 of 512 MAIN rows are common and 123 differ; pairwise MAIN-row
differences range from 98 to 121. All eight RIR rows are identical on all four
devices. Thus the per-card MAIN hashes are genuinely distinct and are not an
accidental duplicate export.

## What was verified

Every file satisfies all of these predicates:

- schema `170hx-ray-v1`, tool version `3.5.0`, and embedded/self-checked tool
  SHA-256 `1cfb04e40b26147c2061a2b90b41440c0b7fcc280bb351c2b8a19cbf444dbd15`;
- status `captured`, command `capture`, one requested/resolved card, and exact
  agreement between requested BDF, card BDF, helper identity, MAIN transaction
  identity, and RIR transaction identity;
- full PCI identity `10de:20c2`, revision `a1`, subsystem `10de:1585`, with the
  target driver unbound when each controller transaction entered;
- effective access `semantic-read`, complete counts, 1,040 controller read
  commands, 2,084 operational helper MMIO writes, and **zero OTP commands**;
- two coherent 512-row MAIN passes and two coherent 8-row RIR passes;
- each transaction reports status zero, valid protocol, no failed pass/row,
  the requested row count, helper ABI 5, full-domain identity binding, and the
  same atomic helper transaction per pass;
- MAIN used 1,024 read commands and 2,049 operational writes; RIR used 16 read
  commands and 35 operational writes;
- address and debug/RWL state restored, with exact entry/exit snapshot equality;
- exact idle `FUSECTRL=0xe0040000`, `DSOV=1`, `EN_SW_OVERRIDE=0`,
  `IFF_SW_FUSING=0`, stable `IFF_RECORD=0x01fb01e8`, and CRC status `0x55` at
  transaction entry and exit;
- the top-level safety record exposes no live write primitive or OTP execution
  surface in this observation build.

The stored pass hashes were not merely trusted. They were independently
recomputed by packing every JSON row as a little-endian 32-bit word and hashing
the resulting 2,048-byte MAIN or 32-byte RIR image. All 32 recomputations
(eight files, four passes per file) match the stored hashes.

One compact structural assertion used for every file was:

```sh
for f in *.json; do
  jq -e '
    .schema == "170hx-ray-v1" and .tool.version == "3.5.0" and
    .status == "captured" and .command == "capture" and
    .access.effective_access == "semantic-read" and
    .access.controller_read_commands_issued == 1040 and
    .access.helper_operational_mmio_writes == 2084 and
    .access.otp_program_commands == 0 and (.cards | length) == 1 and
    .target_scope.requested_bdfs == .target_scope.resolved_bdfs and
    .target_scope.resolved_bdfs[0] == .cards[0].card.domain_bdf and
    (.cards[0].physical_rows.rows | length) == 512 and
    all(.cards[0].physical_rows.passes[]; length == 512) and
    (.cards[0].rir_rows.rows | length) == 8 and
    all(.cards[0].rir_rows.passes[]; length == 8) and
    (.cards[0].access.physical_ff_transaction |
      .status == 0 and .protocol_valid and .completed_passes == 2 and
      .row_count == 512 and .otp_commands == 0 and
      .driver_bound_at_entry == false and .address_restored and
      .debug_restored and .entry == .exit) and
    (.cards[0].rir_rows.transaction |
      .status == 0 and .protocol_valid and .completed_passes == 2 and
      .row_count == 8 and .otp_commands == 0 and
      .driver_bound_at_entry == false and .address_restored and
      .debug_restored and .entry == .exit)
  ' "$f" >/dev/null || exit 1
done
```

The independent pass-hash recomputation was:

```sh
for f in *.json; do
  for kind in physical_rows rir_rows; do
    for pass in 0 1; do
      jq -r ".cards[0].${kind}.passes[$pass][]" "$f" |
        perl -ne 'chomp; print pack("V",hex($_))' |
        shasum -a 256
    done
  done
done
```

## Capturing build identity

The JSON files cryptographically bind the userspace source directly:

| Item | SHA-256 |
|---|---|
| `170HX-RAY.py` recorded in every capture | `1cfb04e40b26147c2061a2b90b41440c0b7fcc280bb351c2b8a19cbf444dbd15` |
| retained kernel source used by the campaign | `3ccf760f231228af22cdc0c566ab2941a440c8fd22462b1c803cfcd140276338` |
| retained helper UAPI | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| retained GCC+sparse helper artifact | `728b702b4413cfe8802c891553e0e3c0f9a93ecc3ee72919dc0a0f1b41f56b94` |

The capture format records helper ABI 5, capability flags, and a per-load
generation token, but not the helper module file's SHA-256. Consequently, the
module hash above is supported by the campaign deployment record and retained
artifact; unlike the userspace hash, it is not self-attested inside each JSON.

## Final read-only host-state audit

At `2026-11-23T15:16:41Z`, a read-only SSH audit reported:

- boot ID `7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`, kernel
  `6.12.116+deb13-amd64`;
- all four devices still `10de:20c2`, unbound, runtime `active`, PCI command
  `0x0002`, and protected by `driver_override=170hx-ray-observe-lock`;
- `display-manager` and `anemone` inactive;
- `/dev/170hx_ray` absent and the observation helper unloaded;
- NVIDIA modules remained loaded globally, but none of these four devices was
  bound to the NVIDIA driver;
- zero `NVRM: Xid` messages since boot, 60 helper-load notices, and zero helper
  log lines matching `error|fail|timeout|WARN|BUG`.

The command used only sysfs, procfs, `systemctl is-active/is-enabled`, `lsmod`,
and `dmesg` reads. It did not bind a driver, restore a service, reset a GPU, or
reboot the host. The cards were intentionally left unbound for the owner to
recover by a later manual reboot.

## Limits

This campaign establishes repeatable observation, not all field semantics. In
particular, it does not provide:

- an authoritative physical descriptor for every GA100 fuse field or official
  proof that empirical `S=222,E=511` bounds generalize;
- a live converted `20b5`, glitch-held `2080`, or `DSOV=0` specimen;
- evidence that an OTP pulse, cold persistence, A100 VBIOS migration, or a
  post-unlock workload is safe;
- KASAN, KCSAN, or lockdep runtime stress evidence;
- proof that an absent defect bit means a disabled unit is electrically healthy.

Operational controller writes (`FUSEADDR`, read-command `FUSECTRL`, and RWL)
are inherent to this semantic-read level. They are fully counted above and are
not OTP programming commands.
