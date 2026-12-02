# 170HX-RAY kernel concurrency and hardening revalidation — 2026-11-23

## Verdict

The earlier unresolved line "No KASAN/KCSAN/lockdep stress" must not be read as
"no kernel hardening was performed."  The exact current observation-helper
source already has a substantial, reproducible campaign:

- **GO (bounded):** the source-identical `3.4.1` helper's bound-driver Level-2
  `READ32` surface, exclusive-open/refusal behavior, module lifecycle exercised
  by the recorded campaign, and the static build matrix described below.
- **GO (bounded):** 330,000 successful allowlisted Level-2 reads across four
  `10de:20c2` cards, including 320,000 concurrent reads and 10,000 reads across
  25 load/read/refuse/unload cycles.
- **GO (bounded):** KFENCE observed the primary and lifecycle campaigns with no
  reported bug or zombie allocation.  This is not a module-specific leak proof.
- **CONDITIONAL:** source-level lock/lifetime review found no demonstrated UAF,
  deadlock, or lock-order cycle in the tested path, but it identified one
  diagnostic runtime-PM access that should use an explicitly single-copy read.
- **NOT RUN:** KASAN, KCSAN, lockdep/prove-locking, kernel UBSan, kmemleak, and
  failslab.  They are unavailable in the booted kernel, not failed tests and not
  implied by the userspace sanitizer or KFENCE results.

This revalidation did not load a module, access a GPU, reboot the host, or alter
the running system.

## Exact-current binding

The current normal and sanitized helper sources are byte-identical:

| Input | SHA-256 |
|---|---|
| `170HX-RAY/kernel/170hx_ray.c` | `6a501eef2537b4f07fa87322e45547d80f27a726e8b5f7d1446f99a32ad5c3d2` |
| `170HX-RAY/kernel/170hx_ray_uapi.h` | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |

Those hashes match the source manifest in
[`170hx-ray-kernel-hardening-artifacts-2026-11-23/source-sha256.txt`](170hx-ray-kernel-hardening-artifacts-2026-11-23/source-sha256.txt).
The artifact set's complete
[`SHA256SUMS`](170hx-ray-kernel-hardening-artifacts-2026-11-23/SHA256SUMS)
was rechecked with `shasum -a 256 -c`; every entry passed.

The controlling campaign and raw evidence remain documented in
[`170hx-ray-kernel-hardening-2026-11-23.md`](170hx-ray-kernel-hardening-2026-11-23.md).

## Revalidated results

The four final harness records are:

| Harness | Threads × iterations | Successful reads | Result |
|---|---:|---:|---|
| GCC release | 32 × 4,000 | 128,000 | PASS |
| Clang release | 32 × 4,000 | 128,000 | PASS |
| ASan+UBSan userspace harness | 16 × 2,000 | 32,000 | PASS |
| TSan userspace harness | 16 × 2,000 | 32,000 | PASS |

The lifecycle artifact contains exactly 25 helper PASS records and 25 cycle
PASS records, each cycle exercising four threads × 100 reads.  The total is
therefore `128000 + 128000 + 32000 + 32000 + 25*400 = 330000` successful
allowlisted MMIO reads.  No successful controller command or controller write
was part of this campaign.

The exact source also passed:

- GCC 14.2 Kbuild `W=1 KCFLAGS=-Werror`;
- Clang/LLVM 19.1 Kbuild `W=1 KCFLAGS=-Werror`;
- sparse 0.6.4 `C=2 W=1 CF=-Wsparse-error` with compiler warnings fatal;
- a constrained Clang static-analyzer pass;
- GCC/Clang warning-fatal builds and cppcheck exhaustive analysis of the UAPI
  stress harness.

The raw `scan-build` wrapper failure remains correctly excluded: it stopped on
GCC-only Kbuild flags before source analysis.

## Lock and lifetime audit

| State or operation | Serialization/lifetime rule | Assessment |
|---|---|---|
| device file ownership | `atomic_cmpxchg(ray_opened, 0, 1)` permits one open file; `.owner = THIS_MODULE` pins the module while open | coherent |
| privilege | `CAP_SYS_RAWIO` is checked at both `open` and every ioctl | coherent; inherited descriptors do not bypass the per-call check |
| per-card READ32/DUMP/LAST | `card->lock` serializes all mutable per-card state and MMIO transaction paths | coherent |
| PCI identity/BAR/state | transaction paths take `card->lock`, then `device_trylock`, then re-attest identity and BAR/state before MMIO | one consistent lock order; no reverse `device lock -> card lock` path was found |
| `last`, `last_valid`, `poisoned` | read/written only under `card->lock` | coherent |
| global card table/generation | initialized before `misc_register`; immutable while the interface is registered; torn down after `misc_deregister` | coherent under module lifetime rules |
| runtime-PM reference | successful transaction paths use `pm_runtime_get_if_active` and pair positive results with `pm_runtime_put_noidle` | balanced in every inspected exit path |
| PCI region claim | only used for unbound cards and released on every inspected exit path | balanced |
| large UAPI buffers | `kvmalloc`/`kvzalloc` paired with `kvfree`; caller bytes are cleared before journaling | coherent |

The exclusive-open rule makes cross-process ioctl concurrency impossible, but
multiple threads may issue ioctls through one inherited/shared descriptor.  The
recorded 32-thread run therefore exercises the real `card->lock` and
cross-card/device-lock behavior rather than merely opening multiple files.

## One source-level concurrency qualification

`ray_ioctl_info()` copies
`card->pdev->dev.power.runtime_status` directly while holding the device lock.
The Linux runtime-PM documentation states that runtime-status values are only
stable under the runtime-PM lock or conditions preventing a transition.  This
field is informational and is not used to authorize MMIO, so this observation
does not invalidate the tested READ32 transaction path.  It does prevent a
claim that every access is KCSAN-clean before KCSAN is actually run.

Minimal hardening is to make the diagnostic snapshot explicitly single-copy,
for example:

```c
ci->runtime_status = READ_ONCE(card->pdev->dev.power.runtime_status);
```

That gives the field honest snapshot semantics and removes a plain compiler
data access.  It still does not make the value a transaction-wide PM proof;
the later `pm_runtime_get_if_active()` plus state revalidation remains the
authorization mechanism.  A KCSAN-enabled campaign is required to discover
any additional races.

## Exact booted-kernel ceiling

Read-only reinspection of `/boot/config-6.12.116+deb13-amd64` confirmed:

```text
# CONFIG_KASAN is not set
# CONFIG_KCSAN is not set
# CONFIG_PROVE_LOCKING is not set
# CONFIG_DEBUG_LOCK_ALLOC is not set
# CONFIG_DEBUG_ATOMIC_SLEEP is not set
# CONFIG_UBSAN is not set
CONFIG_KFENCE=y
CONFIG_SLUB_DEBUG=y
CONFIG_DEBUG_LIST=y
# CONFIG_DEBUG_MUTEXES is not set
```

Consequently no command on this boot can truthfully produce a KASAN, KCSAN, or
lockdep result.  Reaching GO for those exact labels requires a separately built
kernel with the corresponding configs, a reboot into it, and rerunning at
least:

1. warning-fatal GCC/Clang/sparse builds against that kernel;
2. mixed INFO/READ32/LAST/refused-DUMP concurrency;
3. open/close and load/unload loops;
4. signal interruption and userspace-copy fault injection;
5. runtime-PM transition and PCI remove/reset fault campaigns on sacrificial or
   otherwise electrically safe hardware;
6. log capture proving zero sanitizer/lockdep reports.

KASAN and KCSAN should be separate boots/runs if the selected kernel toolchain
or configuration makes their combination unsupported.  Lockdep should cover
both.  Passing one is not evidence for either of the others.

## Remaining exclusions

This evidence does not cover controller Level-3 transactions, a live `20b5` or
`2080` endpoint, surprise PCI removal, a reset during MMIO, volatile-write
paths, or OTP execution.  Those are independent state/safety claims and cannot
be promoted by extrapolating the Level-2 stress result.
