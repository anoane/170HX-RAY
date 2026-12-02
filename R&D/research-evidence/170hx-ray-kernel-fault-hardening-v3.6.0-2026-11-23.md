# 170HX-RAY kernel fault/concurrency hardening, v3.6.0 — 2026-11-23

## Verdict

This pass found and fixed one concrete controller-completion bug, then rebuilt
the exact resulting source with four independent compiler/static-analysis
configurations.  No module from this pass was loaded and no GPU MMIO was
performed.

| Claim | Status | Scope |
|---|---|---|
| Exact-current v3.6.0 helper compiles cleanly | **GO** | GCC 14.2 and Clang 19.1 Kbuild, `W=1`, warnings fatal; sparse 0.6.4; GCC `-fanalyzer` |
| ABI 5 LP64 layout and ioctl numbers are unchanged | **GO** | Native x86-64 host compilation plus kernel `BUILD_BUG_ON` locks |
| Exact GA100 idle acceptance | **GO, source/fixture level** | Only `FUSECTRL == 0xe0040000` is accepted; weak `0x00040000` is rejected by construction and regression oracle |
| Lock order, lifetime, and unwind invariants | **GO, source-contract level** | Mechanical regression tests plus manual audit; this is not dynamic lockdep evidence |
| Historical four-card v3.5.0 Level-3 evidence remains compatible | **GO, bounded** | Every retained transaction entered/exited at `0xe0040000`; the v3.6.0 change narrows acceptance and would accept those recorded snapshots |
| Live v3.6.0 Level-3 transaction | **NOT RUN** | The new module was intentionally never loaded |
| KASAN, KCSAN, lockdep, failslab, KUnit | **UNAVAILABLE ON THIS BOOT** | Required kernel features are disabled; no result is inferred |
| Surprise removal, reset-during-MMIO, SIGBUS containment | **NOT ESTABLISHED** | Static checks cannot electrically reproduce these faults safely |

The result closes the exact-current build, ABI, static lock/unwind, and idle
predicate gaps.  It does **not** relabel unavailable dynamic instrumentation as
a pass.

## Controlling inputs

Normal and sanitized copies are byte-identical for every file below.

| File | SHA-256 |
|---|---|
| `kernel/170hx_ray.c` | `8eec677b970fb415a518036c0a3a6a4b01a60682ae3da001422f242c6c35bfe3` |
| `kernel/170hx_ray_uapi.h` | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| `kernel/170hx_ray_uapi_abi_test.c` | `60eb65619f19f5db324691a1a180a1764749d08967109ac88c3e5a04a0fa195c` |
| `kernel/Makefile` | `8ef292bb91ef6ea71a0d7cccc412e9e4e4e52ffbc3c821c030fedfa0f2361a87` |
| `tests/test_kernel_identity_attestation.py` | `7f86755f64b2610d62431d88d47a147bc712c829c4d796bcfc304e4dbd9fb401` |

The module reports version `3.6.0`; the UAPI remains ABI 5.  Changing the module
version rather than the ABI is intentional: the accepted controller state was
tightened, but no userspace structure or ioctl encoding changed.

## Concrete bug fixed

The earlier `ray_controller_idle()` accepted a value whenever the command bits
were `CMD_NONE` and the state field was `STATE_IDLE`.  That predicate also
accepted `0x00040000`, even though every retained successful GA100 transaction
shows the full completion value `0xe0040000`.  The three high completion
indicators were therefore being discarded.

The v3.6.0 implementation defines:

```c
#define RAY_CTRL_IDLE_VALUE 0xe0040000U

static bool ray_controller_idle(u32 fusectrl)
{
        return fusectrl == RAY_CTRL_IDLE_VALUE;
}
```

This predicate is used by preflight, per-row command admission, normal polling,
signal-insensitive cleanup polling, restoration, and exit validation.  A
regression test requires exact equality and forbids reintroducing the old
command/state masks inside this function.

The retained v3.5.0 four-card campaign independently records
`FUSECTRL=0xe0040000` at both entry and exit of every successful MAIN and RIR
transaction.  It therefore supports the new constant without pretending that
v3.6.0 itself was loaded.

## Build and static-analysis matrix

All builds targeted the running ai-ws kernel
`6.12.116+deb13-amd64`.  None was inserted.

| Check | Result | Unloaded artifact SHA-256 |
|---|---|---|
| GCC 14.2 Kbuild, `W=1 KCFLAGS=-Werror` | PASS, no warning | `e37da2e2c9b6b1f95d2f2ddb69af70a27daeeb644f89cc651611ba8d92660f25` |
| sparse 0.6.4, `C=2`, `W=1`, endian checks, compiler warnings fatal | PASS, no finding | `c372dfc8c991ab2abc10cd43936c7b10019f9aa0d25657e319b657a78018e10b` |
| Clang/LLVM 19.1 Kbuild, `W=1 KCFLAGS=-Werror` | PASS, no warning | `367be938e0b465e64cf523d5539b51b8f2876767135e59ecad7769b8a3e80a0f` |
| GCC 14.2 Kbuild, `W=1 KCFLAGS='-Werror -fanalyzer'` | PASS, no analyzer finding | `03fb221e1d3b571469b01679a352b45c79e4e562f47c94094624a6d7ac1b53fd` |
| Clang static analyzer core/unix/dead-code checks through `clang-tidy` | PASS, no selected-check finding | not an artifact build |
| cppcheck 2.17.1, exhaustive warning/style/performance/portability set | PASS with two style-only const-pointer suggestions | not an artifact build |

The different `.ko` hashes are expected because they were built in different
paths and with different compiler/analyzer flags.  All expose the same module
`srcversion=901FABE4CEFC857FEF55CCF`, `version=3.6.0`, ABI-facing source, and
kernel vermagic.  The Clang analyzer invocation suppressed only driver-option
diagnostics for GCC-only Kbuild flags; seven non-selected diagnostics were
reported as suppressed by its check filter.  It did not suppress a selected
analyzer finding.

The hardware-inert host ABI test was built with:

```text
cc -std=c11 -Wall -Wextra -Werror -I... 170hx_ray_uapi_abi_test.c
```

It passed all six structure-size checks, four critical member offsets, ABI
version, and exact ioctl encodings:

```text
RAY_IOC_INFO   = 0x85a05201
RAY_IOC_READ32 = 0xc0305202
RAY_IOC_DUMP   = 0xd0e05203
RAY_IOC_LAST   = 0xd0e05204
```

## Mechanical test matrix

The normal and sanitized identity/fault suites passed **26/26** tests.  They
mechanically require:

- exact complete idle equality;
- frozen/live PCI identity checks before and after MMIO;
- mapping attestation before resource inspection and again after `pci_iomap`;
- the helper write alphabet to remain limited to `FUSEADDR`, read-command
  `FUSECTRL`, and `DEBUGCTRL` RWL/restoration operations;
- absence of `FUSEWDATA`, programming commands, a generic write ioctl, and a
  compat ioctl;
- `card->lock` serialization for READ32, DUMP, and LAST;
- lock order `card->lock` then nonblocking device lock;
- exclusive open and `.owner = THIS_MODULE` module lifetime pinning;
- teardown order `misc_deregister` before unmapping;
- LIFO cleanup order: PCI region, runtime-PM reference, device lock, card lock;
- bounded but signal-insensitive controller cleanup before restoration writes;
- byte identity of normal and sanitized kernel/UAPI/ABI-test sources.

The ABI executable adds a compiled C layout oracle rather than relying only on
Python `ctypes` or source-text checks.

A project-wide normal-tree discovery run executed 128 tests: 127 passed and one
unrelated format-conversion test errored because its generic fixture no longer
satisfied a newly tightened certified-native prerequisite.  No kernel test
failed.  That format failure was handed to its owning workstream and is not
counted as a kernel pass or failure; sanitized full discovery was not started
by the chained command after the normal-tree error.

## Lock, lifetime, and failure-path audit

Exclusive open prevents independent file owners but does not prevent multiple
threads sharing one descriptor.  The real concurrency boundary is therefore:

1. READ32, DUMP, and LAST acquire the per-card mutex.
2. READ32 and DUMP then use nonblocking `device_trylock()`; no reverse
   device-lock-to-card-lock path exists.
3. Identity, presence, PCI D0 state, memory decoding, BAR identity, and runtime
   PM are revalidated before MMIO.
4. Unbound paths claim BAR0's PCI region and unwind it before releasing the PM
   reference and locks.
5. `.owner = THIS_MODULE` prevents module text/state from disappearing while a
   file operation is active.  The card table is published before
   `misc_register()` and torn down only after `misc_deregister()`.

INFO takes only the device lock and fails with `EBUSY` if a transaction owns
it.  It never waits while holding a second lock, so it does not introduce the
reverse edge needed for a card/device lock cycle.

After an interruption, cleanup ignores `signal_pending()` for at most the same
250 ms controller deadline.  It refuses to write DEBUGCTRL/FUSEADDR restoration
state while the controller is non-idle.  Timeout, restore mismatch, or context
drift poisons that mapped card until module reload.  These are reviewed and
mechanically guarded source properties, not injected hardware-fault results.

The main residual lifetime risk is surprise physical removal or a platform
reset that makes an already mapped BAR fault during `readl()`/`writel()`.  The
helper checks PCI presence/channel/identity/state/BAR before and after and holds
the device lock, but Linux cannot turn every architecture's poisoned-MMIO or
SIGBUS/MCE behavior into a recoverable driver error.  Only a dedicated
sacrificial fault campaign can establish that behavior on this platform.

## Why KASAN/KCSAN/lockdep remain not run

The exact boot configuration reports:

```text
# CONFIG_KASAN is not set
# CONFIG_KCSAN is not set
# CONFIG_PROVE_LOCKING is not set
# CONFIG_DEBUG_LOCK_ALLOC is not set
# CONFIG_DEBUG_SPINLOCK is not set
# CONFIG_DEBUG_MUTEXES is not set
# CONFIG_DEBUG_ATOMIC_SLEEP is not set
# CONFIG_FAULT_INJECTION is not set
# CONFIG_KUNIT is not set
CONFIG_KFENCE=y
CONFIG_KFENCE_SAMPLE_INTERVAL=0
```

`/proc/lockdep_stats`, KASAN debugfs, and KCSAN debugfs interfaces are absent.
No module compiler flag can add the missing in-kernel runtimes to this already
booted kernel.  A truthful dynamic result requires booting instrumented kernels
and then rerunning mixed INFO/READ32/LAST/DUMP, signal interruption,
copy-to/from-user faults, open/close/unload loops, runtime-PM transitions, and
controlled PCI reset/removal.  KASAN, KCSAN, and lockdep should be reported
separately; none is implied by sparse, static analyzers, userspace sanitizers,
or KFENCE.

## Final host state

At `2026-11-23T15:38:25Z`, boot ID
`7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`:

- all four CMP devices (`0000:01:00.0`, `0000:41:00.0`, `0000:82:00.0`,
  `0000:c1:00.0`) remained `10de:20c2`, unbound, and protected by
  `driver_override=170hx-ray-observe-lock`;
- `170hx_ray` was absent from the loaded-module list;
- no helper was inserted, no device was bound, and no reboot, MMIO transaction,
  service restoration, volatile write, or OTP operation occurred in this pass.

## Required dynamic closure campaign

Moving the remaining instrumentation labels to GO requires an owner-scheduled
reboot into suitable test kernels and a separate electrically controlled fault
campaign.  At minimum:

1. KASAN plus lockdep/prove-locking: mixed ioctl concurrency, userspace-copy
   faults, signals at every transaction stage, and repeated load/open/close/
   unload cycles.
2. KCSAN plus lockdep: the same mixed workload with deliberate thread sharing
   of one descriptor and cross-card operations.
3. Fault-injection kernel: failslab/fail-page allocation for `kvzalloc`,
   `kvmalloc`, and mapping/setup exits, with leak and journal checks.
4. Sacrificial/platform-qualified hardware: runtime suspend boundaries, FLR or
   secondary-bus reset, orderly remove, and surprise removal during each MMIO
   phase, with kernel log and cold-recovery evidence.
5. Only after those observation tests pass, repeat the exact-current Level-3
   capture with v3.6.0.  This still would not qualify OTP execution.

Until those runs exist, the exact wording is **not run/unavailable**, not a
failure and not a pass.
