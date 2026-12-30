<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Narrow pico-console refresh, 30 December 2026

Only `portz3r0/pico-ga100vfi-console` was freshly fetched and reviewed for this entry. Its observed `HEAD` at **2026-12-30 16:50:16 UTC** is `160ae9a518e1b96299ed14c429a21f5ecf0de369`, committed 2026-12-30 14:16:42 UTC. The other eight priority commits below are carried forward from the [29 December exact-ref watch](upstream-refresh-2026-12-29.md); this entry does **not** claim they were rechecked on December 30. The broad watch likewise retains mixed observation dates, with only the console ref advanced here. Source behavior and evidence limits are in the [full source audit](portz3r0-console-v2-audit-2026-12-30.md) and [glitch audit](console-glitch-v2-audit-2026-12-30.md).

| URL | Ref | Commit | Observation date |
|---|---|---|---|
| `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` | 2026-12-29, carried forward |
| `https://github.com/dalzyu/pico-ga100vfi.git` | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` | 2026-12-29, carried forward |
| `https://github.com/portz3r0/pico-ga100vfi-console.git` | `HEAD` | `160ae9a518e1b96299ed14c429a21f5ecf0de369` | 2026-12-30, freshly reviewed |
| `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` | 2026-12-29, carried forward |
| `https://github.com/scrameta/cmpunlocker_fused.git` | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` | 2026-12-29, carried forward |
| `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `HEAD` | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` | 2026-12-29, carried forward |
| `https://github.com/kprinssu/ga100-ff-tools.git` | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` | 2026-12-29, carried forward |
| `https://github.com/matstatman/gpcprobe.git` | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` | 2026-12-29, carried forward |
| `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` | 2026-12-29, carried forward |

The console release adds substantial software, but its public tree supplies no native same-die result bundle, signed plan bytes or tests. No physical fuse outcome, ECC correction, universal waveform or OTP sequence is promoted by this source refresh. No GPU operation ran for this review.
