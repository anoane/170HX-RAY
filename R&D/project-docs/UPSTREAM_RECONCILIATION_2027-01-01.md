<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Console 2.1.1 reconciliation — 1 January 2027

Source: [portz3r0/pico-ga100vfi-console `f0b199b`](https://github.com/portz3r0/pico-ga100vfi-console/commit/f0b199bdb0c44999f9668da016d5604b67c6fa0f), authored 2027-01-01 03:27:41 UTC and independently checked as the public `main` tip at 12:45 UTC. The reviewed range is `18d36920..f0b199bd`: seven commits, 17 changed files, 1,140 insertions and 261 deletions. The exact local source diff is retained in the pinned Console checkout. This release adds **no newly proven fuse coordinates**, no new Pico firmware, and no cold-persisted 20b5 specimen.

| Upstream change | XRAY integration | Boundary or correction |
|---|---|---|
| `b4e1d3b`: open `CTRL_PLM` before controller reads | Add opt-in, unbound-only typed kernel access probe with exact initial mask and address-latch receipt; normal capture is unchanged. | Address latch is not command-read proof. A partial resulting mask remains distinct from fully open; OTP still requires full mask. Kernel load defaults this capability off. |
| `472dba2` and `33c0a73`: P2P display and startup-row counts | Decode complete 512-row captures offline into explicit startup/tail count and conditional P2P state; cross-check SM topology against existing observations. | Console reads rows 488–511 by temporarily clearing `EN_SW_OVERRIDE`; XRAY does not do that in passive mode. P2P status is not a link-traffic test. |
| `49721de`: suppress host bridge errors during Hunt | Add exact-ancestor PCI config snapshot and offline proposal/rollback review. | Upstream clears PCI Command `0x0400` as “SERR#”, but SERR# is `0x0100`; `0x0400` is INTx Disable. Host-wide bridge masking is not silently run by XRAY. |
| `f0b199b`: driver 615 minimum for ROM overrides | Require exact installed NVIDIA module version and loaded-driver version at least 615; unknown/malformed versions fail closed. Gate explicitly requested NVML core offsets on the loaded driver as a conservative extension. | Upstream's `driver_too_old` treats an unreadable version as acceptable. XRAY binds the `modinfo` tool and module bytes before host staging. The source does not prove that every older-driver offset fails. |
| Per-FBPA HBM PLL scan in `memunlock.py` and `overclock.py` | Add v2 offline input with all 24 partition samples; select an active stable partition and require active multiplier agreement. | V1 partition-zero-only inputs remain readable but carry an explicit blocker. Direct PLL writing remains unqualified. |
| Aligned BAR0 writer and categorical never-write policy | Change narrow userspace append transport to an aligned native `u32` store; enforce rows 0/1, FF bit 5, and two prohibited IFF WRITE_DW targets in plan/queue imports and typed live dispatch. | A software store shape is not electrical qualification. Direct option-column bit 5 remains valid where the typed allowlist permits it. |
| Two-flash InfoROM ECC reset proposal | Add an independent, native-IFR offline two-stage image builder, per-card backup/review journal and exact supplied-readback comparison. | Live flashing is `EOPNOTSUPP`: no same-die physical effect, effective driver hold, native provenance or power-loss recovery is established. Upstream's driver-hold creation can fail silently. |
| New HBM temperature and live SM details | Add offline SM summary and optional decoding of separately supplied maintenance latch samples with explicit provenance. | Console calls FBPA `+0x3CBC` a pure read; XRAY classifies it as a read-to-advance latch and does not add it to passive capture. |
| `f940c04`: Update button ignores harmless untracked files; GUI/features guide | Record as Console-specific updater/UI behavior. XRAY uses pinned source manifests, checksum release gates and its separate console. | No auto-update button exists in XRAY, so importing its untracked-file rule would weaken the release gate without adding a feature. |

## Source behavior that must remain distinct

The new source's access-mask opener tries one write to `0xffffffff` when bit 4 appears writable. It then tests `FUSEADDR` latching if the readback remains partial. XRAY records both outcomes separately and does not elevate either to fuse-write authorization. Its typed operation never issues a fuse command and is disabled by default at module load. It leaves the volatile mask at its observed postwrite value. A failed latch poisons the helper instance without a speculative restore.

The source's P2P tail path uses an `EN_SW_OVERRIDE` store and therefore belongs to a maintenance-level read, even though its purpose is observation. XRAY's normal MAIN helper already reads all 512 rows twice under a fixed software-override state. Offline P2P decoding requires that complete capture and valid IFF structure.

The source's bridge workaround is not safe to copy verbatim. It edits every ancestor bridge and does not restore those changes until a restart. XRAY's read-only proposal identifies the correct bit and computes exact rollback values; it does not claim that suppressing fatal reports prevents hardware failure.

The source's two-flash ECC story is a plausible workaround for an InfoROM writer that preserves lifetime counters. There is no supplied same-die pre/post native IFR readback and counter proof in this diff. XRAY exports staged images for peer review but never invokes NVFlash for this route.

Existing signed typed OTP intents retain the earlier `160ae9a` source pin. Advancing a watch pin to `f0b199b` does not silently re-authorize them. The 2.1.1 categorical guard is added at import and live-dispatch boundaries without changing earlier signed intent bytes.

Validation for this merge is recorded in [`RELEASE_HASHES.md`](../RELEASE_HASHES.md). Kernel ABI/module build and Python tests are software checks, not a held 2080 card, electrical waveform, cold recovery or feature-stability result.
