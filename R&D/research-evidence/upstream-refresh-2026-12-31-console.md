<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# 31 December 2026 source check: Console 2.1

At `2026-12-31T09:41:01Z`, the read-only nine-ref Git drift watcher queried each exact public ref. Eight retained their 30 December pins. Only `portz3r0/pico-ga100vfi-console` advanced, from `160ae9a518e1b96299ed14c429a21f5ecf0de369` to `18d36920e896ccbff45aea7e720834c9bfede17f`. The latter is the 2.1.0 release commit dated 31 December 2026 17:58:48 +1100. A separate clone and diff review found one commit and no changed fuse, glitch, OTP, InfoROM, firmware or plan code. Its substantive changes are stress tests, host system logs, support bundle content, 300/325/350 W driver ROM override choices, and two-stage core-clock application after an offset. See the [dated reconciliation](../../docs/UPSTREAM_RECONCILIATION_2026-12-31.md) for the feature and defect dispositions.

These are observed Git identities, not physical evidence. The 45-ref broad inventory retains other non-priority commits from its prior dated observation; only the Console entry is advanced here. No new fuse coordinate or irreversible execution authority follows from this refresh.

| URL | Ref | Observed commit |
|---|---|---|
| `https://github.com/sayhellotojungle/cmp170hx-ffcalc.git` | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` |
| `https://github.com/dalzyu/pico-ga100vfi.git` | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` |
| `https://github.com/portz3r0/pico-ga100vfi-console.git` | `HEAD` | `18d36920e896ccbff45aea7e720834c9bfede17f` |
| `https://gist.github.com/0480d2b2b35ad594e57b6543952be307.git` | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| `https://github.com/scrameta/cmpunlocker_fused.git` | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` |
| `https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools.git` | `HEAD` | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` |
| `https://github.com/kprinssu/ga100-ff-tools.git` | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| `https://github.com/matstatman/gpcprobe.git` | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` |
| `https://github.com/Zagitta/gpu-unlock.git` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` |
