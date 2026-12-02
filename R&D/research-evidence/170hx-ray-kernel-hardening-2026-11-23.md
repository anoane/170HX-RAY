# 170HX-RAY kernel-helper hardening and runtime stress — 2026-11-23

## Result

The final `3.4.1` observation helper passed the strongest runtime and static
matrix that the currently booted `ai-ws` kernel can provide without a reboot.
This is a **GO for the tested bound-driver Level-2 helper surface** and for the
specific refusal properties below.  It is **not** a KASAN, KCSAN, lockdep,
kmemleak, controller-transaction, `20b5`/`2080`, volatile-write, or OTP result.

Controlling inputs:

| Input | SHA-256 |
|---|---|
| Normal and sanitized `kernel/170hx_ray.c` | `6a501eef2537b4f07fa87322e45547d80f27a726e8b5f7d1446f99a32ad5c3d2` |
| Loaded `3.4.1` module | `ce787f50fb347ff4971172e6b69e0d37f0173e90d7cecf62a65163df98ae8c2e` |
| [`tools/170hx_ray_uapi_stress.c`](../tools/170hx_ray_uapi_stress.c) | `38a91222be51a4e59e647633abbc26251d909a35f35b8c5f792a5ef9828e7b18` |

The loaded module reported ABI 5, source version
`1ABB86DA75DA3CE23A622B8`, and was loaded only with:

```text
allow_bound_controller=N
allow_bound_read32=Y
allow_a100_controller=N
```

Thus no successful controller transaction was possible in this campaign.  The
module has no generic write ioctl and no OTP surface.

## Static/build matrix

The source was built against Debian kernel `6.12.116+deb13-amd64`.

| Check | Result | Evidence |
|---|---|---|
| GCC 14.2, Kbuild `W=1 KCFLAGS=-Werror` | PASS, no warning | [`gcc-w1-werror.log`](170hx-ray-kernel-hardening-artifacts-2026-11-23/gcc-w1-werror.log) |
| sparse 0.6.4, `C=2`, `W=1`, `CF=-Wsparse-error`, compiler warnings fatal | PASS, no sparse/compiler warning | [`sparse-c2-w1-werror.log`](170hx-ray-kernel-hardening-artifacts-2026-11-23/sparse-c2-w1-werror.log) |
| Clang/LLVM 19.1, Kbuild `W=1 KCFLAGS=-Werror` | PASS, no warning | [`clang-w1-werror.log`](170hx-ray-kernel-hardening-artifacts-2026-11-23/clang-w1-werror.log) |
| clang static analyzer core/unix/dead-code checks | PASS, no displayed finding | [`clang-tidy-core-sanitized-db.log`](170hx-ray-kernel-hardening-artifacts-2026-11-23/clang-tidy-core-sanitized-db.log) |
| UAPI stress harness, GCC and Clang `-Wall -Wextra -Wpedantic -Werror` | PASS | Empty build logs and [`uapi-stress-binary-sha256.txt`](170hx-ray-kernel-hardening-artifacts-2026-11-23/uapi-stress-binary-sha256.txt) |
| UAPI harness, cppcheck 2.17.1 exhaustive warning/performance/portability set | PASS, no finding | [`uapi-stress-cppcheck-exhaustive.log`](170hx-ray-kernel-hardening-artifacts-2026-11-23/uapi-stress-cppcheck-exhaustive.log) |

The raw `scan-build` wrapper was **not** counted as a pass.  Its compiler
wrapper made Kbuild mis-detect Clang and supplied seven GCC-only driver flags;
the run stopped before analysis.  The failed log is retained.  For the useful
analyzer run, those seven driver-only flags were removed from Bear's otherwise
exact Clang compilation database; no source define, include, warning, or
optimization flag was changed.  Direct Clang Kbuild remained the primary
compiler proof.

The independent build artifacts were:

- GCC and sparse: `d651f7fa998b48eef57775d33e9a34c3171800bc96d4db53531beec40adca739`;
- Clang: `dff4d5e2f71469ad565a6238ee9f1766b006d55fa22958981c4ca86b0138c5ca`.

They were not loaded; the separately frozen module listed above was loaded and
is source-identical.

## Live concurrency, refusal, and sanitizer matrix

The controlling run used all four NVIDIA-bound `10de:20c2` cards.  Each card
was at 0 MiB before and after.  GCC and Clang release harnesses each ran 32
threads × 4,000 allowlisted `READ32` calls; ASan+UBSan and TSan harnesses each
ran 16 threads × 2,000 calls.  All four returned zero:

| Harness | Successful Level-2 reads | Result |
|---|---:|---|
| GCC release | 128,000 | PASS |
| Clang release | 128,000 | PASS |
| GCC ASan+UBSan userspace harness | 32,000 | PASS, no sanitizer report |
| GCC TSan userspace harness | 32,000 | PASS, no race report |

See [`final-live-exit-codes.txt`](170hx-ray-kernel-hardening-artifacts-2026-11-23/final-live-exit-codes.txt)
and the adjacent four `final-live-*.txt` records.  These sanitizers instrument
the userspace exerciser, **not the kernel**.

Every invocation also proved:

- a second open is rejected with `EBUSY`;
- wrong ABI, stale generation, unknown ioctl, unaligned/out-of-range offset,
  null userspace pointer, and unknown DUMP flag fail with the expected errno;
- an already-open descriptor cannot bypass `CAP_SYS_RAWIO` after the child
  drops permanently to `nobody`;
- a MAIN DUMP while NVIDIA owns the card returns an `EBUSY` journal with zero
  completed passes, zero `CMD_READ` operations, and zero MMIO writes;
- `RAY_IOC_LAST` returns that exact zero-transaction refusal journal.

The `READ32` calls are real allowlisted MMIO reads.  “Zero controller reads”
here means zero `FUSECTRL.CMD_READ` operations; it does not pretend ordinary
status-register `readl()` calls did not happen.

An additional 25 load/read/refuse/unload cycles each completed four threads ×
100 reads, adding 10,000 successful reads and 25 lifecycle/refusal checks.
The controlling total is therefore 330,000 successful Level-2 reads.  The
lifecycle log contains exactly 25 harness PASS records and 25 cycle PASS
records.

## KFENCE and kernel log

`CONFIG_KFENCE=y` was the only booted kernel memory checker available.  Its
sample interval was temporarily changed from `0` to `100 ms` for the primary
run and `25 ms` for the lifecycle loop, then restored to `0` by a cleanup trap.

For the primary run KFENCE advanced from 36 to 71 total allocations while
enabled and reported:

- zero bugs;
- zero zombie allocations;
- zero capacity skips;
- one incompatible allocation skip.

The lifecycle loop advanced the cumulative allocation count from 72 to 136
while enabled, again with zero bugs and zero zombies.  “Currently allocated”
is global to the host, not module-attributed, so these counters are not a
standalone module leak proof.  The six-line primary kernel-log delta contains
only KFENCE enablement and the four expected card mappings/helper banner; no
BUG, WARNING, Oops, race, bounds, UAF, or panic signature was present.

## What the booted kernel cannot prove

[`kernel-hardening-config.txt`](170hx-ray-kernel-hardening-artifacts-2026-11-23/kernel-hardening-config.txt)
records the exact limits:

- `CONFIG_KASAN` and `CONFIG_KCSAN` are disabled;
- lockdep/prove-locking/debug-lock allocation are disabled;
- kernel UBSan and fault-injection/failslab are disabled;
- KFENCE is compiled in but was disabled until this bounded run;
- kmemleak has no active debugfs interface.

Consequently KASAN, KCSAN, lockdep, kernel UBSan, failslab, and kmemleak remain
**not run**, not “passed.”  Enabling them requires booting a suitably built
kernel.  The user's no-automatic-reboot constraint was preserved.  Userspace
TSan is not a substitute for KCSAN and KFENCE is not a substitute for KASAN.

## Host changes and final state

To close the static-analysis gaps, `sparse`, `clang`, `lld`, `llvm`, and `bear`
were installed from Debian packages.  No kernel was changed and no reboot was
performed.

At handoff:

- the helper module is unloaded;
- KFENCE sampling is restored to `0`;
- all four CMP cards are NVIDIA-bound and report 0 MiB;
- display manager and `anemone-serve-tcb123.service` remain inactive as the
  owner requested;
- no volatile/controller/OTP transaction occurred.

The complete raw logs and their manifest are in
[`170hx-ray-kernel-hardening-artifacts-2026-11-23/`](170hx-ray-kernel-hardening-artifacts-2026-11-23/).

