<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Volatile fuse-controller access probe

Console [2.1.1 at `f0b199b`](https://github.com/portz3r0/pico-ga100vfi-console/commit/f0b199bdb0c44999f9668da016d5604b67c6fa0f) adds a `CTRL_PLM` opener before row reads and burns. Some cards retain a partial mask after the write but accept a `FUSEADDR` latch. XRAY represents those as **address-latch observations**, not proven command access or fuse-write eligibility.

XRAY's `kernel/170hx_xray.c` exposes a separate typed `XRAY_IOC_CTRL_ACCESS` operation only when loaded with `allow_ctrl_access=1`. The default module does not advertise it. It requires `CAP_SYS_RAWIO`, one exact full-domain PCI identity and generation, an unbound device, a claimed BAR0 region, live D0/BAR rechecks, exact idle controller, clean CRC, inactive software override and IFF, canonical address, and an exact expected starting mask. It performs at most one 32-bit mask store and two address stores. It never issues `FUSECTRL` READ, SENSE, or PROGRAM. The mask is **left at its observed postwrite value** until power loss or another owner changes it.

The Python wrapper records a durable per-card intent before the ioctl and a response afterward. A failed address latch poisons the helper's card instance and **does not issue speculative cleanup writes**. Entry and exit snapshots carry explicit validity flags; a zeroed exit snapshot after poison is unavailable evidence. The kernel cannot exclude a preexisting userspace `resource0` mapping or produce a power-loss-proof journal, so this path remains experimental.

```text
# READ32 inspection only; no MMIO stores:
python3 tools/170hx_controller_access.py --bdf 0000:01:00.0

# Explicit volatile operation on an unbound maintenance card, with an
# interactive exact-phrase confirmation and exclusive intent/receipt files:
python3 tools/170hx_controller_access.py --bdf 0000:01:00.0 \
  --open --expected-mask 0xfffffffe --output /secure/card-01-ctrl-access.json
```

The second command requires the helper to have been loaded with `allow_ctrl_access=1`; it has **not** been run on a physical card in this release. A successful `access_probe_succeeded` value means only that the address latched and restored under the recorded mask. `mask_fully_open` separately reports whether `CTRL_PLM` reached `0xffffffff`. Neither status proves that a `CMD_READ` works. A subsequent exact-current MAIN/RIR capture supplies that separate evidence. The existing OTP append backend still requires a fully open controller mask and does not consume this receipt as burn authorization.

Unlike Console's opportunistic opener, neither ordinary XRAY capture nor full report calls this operation. The no-write `--bdf` inspection can be used first to record the starting state.
