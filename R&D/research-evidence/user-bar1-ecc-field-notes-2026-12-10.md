<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# December 10 user-supplied BAR1 and ECC field notes: bounded interpretation

These are two **user-supplied text notes**, not raw hardware captures. Their
original Discord message IDs, authors, timestamps, card identity, full PCI
config, fuse images, journals and logs were not supplied with the files. The
local file modification date is December 10, 2026; it is not proof of when the
underlying observations occurred. We pin the exact supplied bytes so a later
primary-source package can be matched without treating this paraphrase as
physical verification.

| Supplied file | SHA-256 | Scope |
|---|---|---|
| `128MB_BAR_discord_msg.md` | `5facffa117922abe0ca50a6b38c99f16dfce9ad7aff77a86cb65bcb5dacbcac4` | A proposed diagnosis after a `20b5` A100 VBIOS flash; the filename says **128 MB**, while its body says **128 GiB**. Neither is a measured BAR size in the note. |
| `ECC_fuse_warning_discord_msg.txt` | `0de513e36ada2bbe84d461e6808f019e96285f827f47d335ea604d98e9f8f6ba` | A claimed one-card negative ECC result after a twelve-write Goldilocks burn and subsequent runtime-write bisection. |

## BAR1 and InfoROM

The BAR note reports PCI enumeration as `10de:20b5`, failed BAR reads, a Linux
`nvflash` restart message and no device in Windows `nvflash64 --list`. Those
symptoms justify collecting exact BDF-bound `lspci -vv/-xxxx`, sysfs `resource`
and `enable`, PCI COMMAND, root-bridge windows, kernel logs, VBIOS/InfoROM
hashes and the flasher log **before** choosing a recovery action. The note
contains none of those raw outputs. A failed or unassigned large BAR1 is a
plausible explanation, but it does not by itself prove why BAR0 or a flasher
failed, and neither an `EIO` nor `0xffffffff` read proves GFW halted.

[CiMP at `ac5d30e`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/ac5d30e912cceeda93278911acbbc1ca9b7b99c1)
does run a preflight in its `flash-vbios` path. Its
[`check_mmio_and_rebar`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/cimp/cimp_a100.py#L277-L294)
requires a reported 128-GiB 64-bit PCI window and a Physical Resizable BAR
string, and the flash command refuses if the preflight fails. That checks a
coarse host capability; it does not reserve a future BAR placement, prove the
bridge has enough free space for every card or guarantee post-flash assignment.
Conversely, the [December 7–8 community reports](https://cmp.wiki/wiki/Voltage-glitch_unlock:_the_A100_identity_route)
include a reduced 32-GiB BAR1 case and a 64-MiB boot workaround. Thus a
universal 128-GiB aperture rule and the note's “almost always” diagnosis are
**unconfirmed**. Host resource windows, the image actually flashed, chosen
ReBAR size and every downstream bridge must be checked for the particular
boot.

There is a separate current CiMP UI classification hazard: its
[`_remote_probe_bench`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/cimp/cimp_a100.py#L1513-L1524)
labels **every** `20b5` BAR1 below 100 GiB as `in_recovery` and every
`20b5` BAR1 at or above 100 GiB as `vbios_active`. The
[UI then describes a recovery/flash path](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/cimp/cimp_ui.py#L5976-L5990).
That threshold is only a heuristic: a deliberately reduced BAR1 may be
active, and a large assigned BAR1 alone cannot prove healthy firmware.
XRAY must distinguish measured PCI allocation and driver/firmware status;
it must not infer the latter from BAR1 size alone.

The note proposes direct writes to PCI runtime-power state, sysfs `enable`
and the complete PCI COMMAND word, then an InfoROM patch. These are **state
changes**, not passive diagnosis. A whole-word `COMMAND=0x0006` can alter
other PCI command flags and cannot allocate an absent BAR. CiMP's
[`patch-inforom` command](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/cimp/cimp_a100.py#L2182-L2193)
exists, but it needs a working, correctly identified PCI/flasher path; the
note does not prove that path is available on the affected card. Its
`--enable-ecc` option cannot reverse an OTP control bit. The proposed SPI
voltage, image size and necessity are board-specific and unverified here.
XRAY's migration/recovery wizard must present the read-only evidence and
distinct state-changing choices; it must not auto-run those commands on the
strength of this note.

## ECC, row remapper and ordering

The ECC note claims that one converted 80-GiB card with ECC data/control
grade `(1,1)` retained runtime ECC during a prior 15-hour soak, then failed
booter startup with error `0x57` whenever the ECC runtime recipe was applied
after twelve planned fuse writes. It reports rows 6/7 and 48/49 among the
changes, plus media and speed-select records. Removing individual groups of
runtime register writes did not restore ECC; two arms were invalid, and one
was silently rejected by the recipe packer. This is a credible **negative
field lead** and a strong reason to refuse the remapper/ECC combination on a
similarly graded die, pending same-die evidence.

It is **not** an isolated remapper-causality experiment: twelve OTP changes
landed in one session, and the later bisection varied volatile writes rather
than those irreversible changes. The note's claims that the ECC control bit
forces zero, that no undo mechanism exists, and that ECC must always be fused
before row remapper are not established across all GA100 specimens by the
provided text. Do not turn the ordering hypothesis into an authorized fuse
recipe. [CiMP's current column check](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ac5d30e912cceeda93278911acbbc1ca9b7b99c1/tools/burn/ffcheck.py#L663-L684)
does refuse `col_row_remap` when either ECC-control bit 29 is set and requires
ECC bit 28 on both rows or in the same plan. This is a useful conservative
software guard, not independent proof of polarity, population safety or ECC
correction. XRAY keeps both operations **review-only/NO-GO**.

To promote this finding, retain the exact same-die pre-burn, immediate-post
and post-cold 512 MAIN plus RIR captures; the twelve-step typed plan and
durable journals; immutable card/boot identities; the exact eleven-write
runtime recipe and per-arm applied/readback receipts; booter and driver logs;
InfoROM before/after bytes; and full-range memory/ECC injection/counter
results. A separate controlled experiment would be needed to isolate the
remapper interaction. No such package accompanied either note.

## Upstream freshness

At the December 10 20:29 UTC check, `git ls-remote` still showed CiMP
`main`/`HEAD` at `ac5d30e912cceeda93278911acbbc1ca9b7b99c1` (authored
December 9 at 23:34 -06:00). The previously documented Dec 8 ECC/remapper
guard and Dec 9 trough-hunter changes remain its latest upstream changes at
this checkpoint. A source publication date is a provenance fact, not a
substitute for raw same-die evidence.
