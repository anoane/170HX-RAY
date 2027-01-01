<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Loaded-driver gate for volatile core offset

Console [2.1.1 at `f0b199b`](https://github.com/portz3r0/pico-ga100vfi-console/blob/f0b199bdb0c44999f9668da016d5604b67c6fa0f/host/ga100vfi/overclock.py) reports that NVIDIA drivers before major version 615 ignore its A100 VBIOS override records. This is source behavior and a reported compatibility bound, not an independent proof that every NVML offset request on every older driver fails.

XRAY's `core-power-apply` now applies a conservative gate when `--offset-mhz` is present, including an explicit zero offset. It asks NVML for the **loaded** driver version after binding the exact BDF and UUID. The value must be a complete dotted numeric version with major version at least 615. Missing or malformed versions, a missing NVML query, and older versions refuse the profile before any NVML setter. The observed version is written to the baseline, journal and result. A normal power limit and core clock request without an offset can use an older version when its live NVML limits admit the request.

The gate does not imply that a VBIOS override was installed, the board supports a higher power budget, an offset is stable, or the requested frequency was reached. XRAY still checks the live offset range and reads it back; it re-reads the maximum clock before an above-baseline clock request. A profile remains volatile and requires separate workload and electrical validation.

Focused synthetic coverage: `python3 -m unittest -q tests.test_core_power` checks old, unknown, malformed, 615, newer and no-offset older-driver cases. No GPU was touched by these tests.
