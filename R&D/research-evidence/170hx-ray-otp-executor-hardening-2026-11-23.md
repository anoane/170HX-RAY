# 170HX-RAY staged OTP executor audit and fail-closed scaffold

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


> **Frozen legacy-v1/scaffold audit.** RAY 3.6.1 now contains a separate,
> deliberately narrow sealed-v2 userspace append backend and 24 exact-current
> owner-card/profile manifests.  The historical “no write path” statements below
> describe this scaffold and the observation-kernel ABI, which still exposes no
> fuse-write ioctl; they do not describe the v2 userspace implementation.  Current
> status is in [`goals_permanent_unlock_planning.md`](./goals_permanent_unlock_planning.md)
> and [`170hx-ray-3.6.1-validation-2026-11-23.md`](./170hx-ray-3.6.1-validation-2026-11-23.md).
> No live/electrical OTP pulse or cold result exists.

Date: 2026-11-23 (Europe/Rome)  
Scope: controller/program-source/timing/resense/reset audit; sealed-manifest
compiler; durable hardware-inert execution model; kernel-facing safety
specification; build/static-analysis feasibility.  
Live-write status: **no volatile write, OTP write, reset, module load, or GPU
transaction was performed by this work.**

## Result

The planning-to-execution boundary is now machine-testable without creating a
write path. `tools/170hx_otp_executor_spec.py` validates and seals one exact
BDF/profile/complete-image plan, emits only `executable=false` manifests,
requires exact interactive review confirmations, and simulates the complete
one-attempt lifecycle with a create-only, fsync-per-event, hash-chained journal.
The host-only C contract in both RAY editions rejects retries, arbitrary rows,
nonblank targets, and real-hardware compilation. The production UAPI still has
no programming ioctl and no generic `write32`.

A real hardware executor was deliberately **not** invented. The retained code
establishes the logical controller transaction but does not establish the CMP
170HX board's programming-source electrical contract or a working security
transition. Those are prerequisites, not optional polish.

## Evidence binding

The first pass used the curated `private recovered source (location withheld)`
copy. A second pass was then made over the completed full extraction. The
integration branch contains later-featured implementations and is byte-bound
here alongside the curated/dev copies:

| Source | SHA-256 |
|---|---|
| `private recovered source (location withheld)` | `158f957f805d0a9af4e9e536e9c7c30f7e8737d73cef9337b1aae667a19f5344` |
| `private recovered source (location withheld)` | `c95f9796f614b389515bd63af7975d5ee74d9e598e81b6a828ec20ba2074718e` |
| `private recovered source (location withheld)` | `e087f79a46543a1268324034fc983879abe9a7b2b714ae55d9a4fef0765d2e63` |
| `private recovered source (location withheld)` | `7ce6ae71a64bfdfa38a160668654daa79c110b21abddb45702eb5db540ed34ba` |
| GA100 `private recovered source (location withheld)` | `6eeb4a186bbe356c7404dab3acc4c5ec5b9aed097ce984dce87745b8d24b66c3` |
| GA100 `private recovered source (location withheld)` | `599fa651251eff7b2735cf88253fd32b8dd4aa9f8e2e6b318b10cbb8e2397f71` |
| full `private recovered source (location withheld)` | `03b55a069a3649315cc4dc80af98aaa955aaaae2821b65bfa972bb55a6b9610f` |
| full `private recovered source (location withheld)` | `68431fd71eb917148dd0208d2aa92f18cf5f615c9b5971c7bdc9ea643b258d11` |
| full `private recovered source (location withheld)` | `4b884fd6cf27398ad4335d62d1d809f0fb45536b6ab7a9c0f8b50d7321d19821` |
| full `private recovered source (location withheld)` | `54f34e115054ca6b967ffd77f5c3b3084bd6e55dfb766eaf5d202cb081b5bb1f` |
| full `private recovered source (location withheld)` | `49595c90381cdac8dd25b66669e129399b50221fa0b485f84f20b4ce6d773c24` |

The full files are under `private recovered source (location withheld)`; the curated
copies are under `private recovered source (location withheld)`.
The extracted filesystem mtimes put the dev and integration Ampere files on
2022-02-21, with dev about 80 minutes later, while copyright ranges and added
features make the integration implementation look newer in source history.
Neither mtime nor copyright proves branch ancestry. Accordingly, facts common
to both get highest confidence; differing reset behavior is reported as a
versioned contradiction rather than silently choosing one. The snapshot dates
still do not prove that every production GA100 board follows either path.

## Exact lifecycle reconstructed from code

### Main physical-fuse transaction

1. Both Ampere accessors require a high diagnostic security-unlock level before
   entering the function (curated/dev `private recovered source (location withheld)`; full
   integration `:53-58`). This is a software
   authorization gate, not a silicon security-bypass recipe.
2. `SetupHwFusing()` disables software override and clears IFF start/last
   (curated/dev `:229-239`; integration `:250-260`). It then clears the fuse
   controller (curated/dev `:47-50`; integration `:63-66`).
3. It tests privilege security and calls `LowerFuseSecurity()` when needed
   (curated/dev `:52-55`; integration `:68-71`). The inherited implementation
   only prints “not implemented” and returns success (curated/dev
   `private recovered source (location withheld)`; integration `:289-293`). Therefore neither
   branch
   **not** contain a working security-lowering procedure.
4. It obtains a cached complete physical image and requires equal vector size
   (curated/dev `private recovered source (location withheld)`; integration `:73-86`).
5. For each row it computes `desired & ~cached`, skipping rows with no new 1
   bits (curated/dev `:76-83`; integration `:92-106`). On the first changed row
   it drives GPU GPIO index 19 high (integration `:88-106`; index defined at
   integration `private recovered source (location withheld)`).
6. It writes row, new-bit mask, and `CMD_WRITE`, then polls idle
   (integration `private recovered source (location withheld)`). The source stays asserted
   across all rows.
7. On the normal path it drives GPIO 19 low, dirties the read cache, and compares
   the complete desired image (integration `:115-124`).

Certainty that this is the code's sequence: **100%**. Certainty that GPIO index
19 maps to the correct CMP 170HX board signal, polarity, voltage, mux, and
electrical source: **0%**; none of those board facts is present. It must not be
confused with Raspberry Pi GPIO 19.

### Confirmed failure in the retained Ampere implementation

The changed-row loop uses early-return `CHECK_RC` calls after source assertion.
If the controller poll fails at integration `private recovered source (location withheld)`,
control can return before the source-low block at `:115-119`. The curated/dev
copy has the same issue at `:96` versus `:99-103`. There is no scope guard.
Certainty: **100% by control-flow inspection in both branches**. Any future
executor requires an independent
source-low watchdog and unconditional cleanup whose success is measured, not
assumed.

The full integration branch adds `SetupFuseBlow()` and `CleanupFuseBlow()`
wrappers (`private recovered source (location withheld)`), but this does not fix the direct
Ampere row loop: `BlowFuses()` still toggles GPIO itself and can return early.
Those wrappers are used by a separate Falcon rework flow
(`private recovered source (location withheld)`). That flow can also hit an early `CHECK_RC` after setup
and before cleanup (`:355-359`), so it is not a scope guard either.

More importantly, `GpuSubdevice::GpioSetOutput()` returns `void`. In the RM path
it logs direction/write failures but cannot propagate them; in the pre-RM path
it writes direction/output/trigger without independent electrical readback
(`gpusbdev.cpp:9242-9289`). Consequently both integration wrapper methods return
an apparently successful `RC` even when GPIO programming logged an error. The
later code therefore strengthens, rather than closes, the requirement for an
external source-low measurement. Certainty: **100% for the software behavior;
0% for the external electrical state**.

The older generic path is different: its wrapper calls `BlowFuseRows`, then
restores visibility and commands source low before propagating the inner error
(`private recovered source (location withheld)`). But that older wrapper can retry a failed blow
(`:443-451`). An OTP timeout has uncertain outcome; automatically repeating the
command is not acceptable for RAY. The new specification consumes a one-attempt
token before the command boundary and never retries.

### Physical transition semantics

`desired & ~cached` proves that the controller request only asks to create 1
bits. It does **not** make a logical clear into physical erasure; FF changes use
new append rows whose later records supersede prior logical blocks. A safe RAY
plan additionally requires every target physical word to be exactly zero and
rejects any complete-image change outside its sealed allowlist. Certainty:
**100% for the bitwise behavior; 99% for the observed FF append interpretation
on the retained specimens**.

The retained accessor does not proactively reject a requested complete image
that attempts to clear an already-1 physical bit. It would burn other missing
bits and detect the impossible clear only during final verification, after an
irreversible change. RAY fixes the ordering: 1-to-0 and nonblank-target checks
are preflight blockers.

### Controller family and register-map mismatch trap

The main GA100 fuse macro is described by `private recovered source (location withheld)`: base `0x00820000`,
controller state bits `20:16`, idle state `4`, commands read/write/sense `1/2/3`,
address `0x00820004`, read data `0x00820008`, and write data `0x0082000c`
(`private recovered source (location withheld)`). The separate KFUSE/key-fuse controller is at `0x00109000`
and has different state encodings and timings (`private recovered source (location withheld)`).

These are not interchangeable header revisions. They are distinct controller
blocks. A tool that combines the main-fuse address/data path with KFUSE idle
state or timing is wrong. Certainty: **100% from distinct names, bases, and
layouts**. RAY's observation path uses the main `0x00820000` family.

### Timing

Both branches report a 50 MHz fuse clock / 20 ns period (integration
`private recovered source (location withheld)`). The optional duration setter reads
`FUSETIME_PGM2`, computes integer `blowTimeNs / 20`, and changes only its program
width field (integration `private recovered source (location withheld)`; curated/dev `:877-906`). A zero
request leaves the runtime default
unchanged. The generated main-fuse header gives reset field values, including
`PGM2.TWIDTH_PGM=0xfb` and `TSUP_PS=9` (`private recovered source (location withheld)`).

Certainty that these are the source constants: **100%**. Certainty that the CMP
170HX is actually clocked at 50 MHz during the proposed operation: **unmeasured,
at most 50%**. Certainty that reset defaults are electrically qualified burn
timings for this board/process/temperature/source voltage: **0%**. The code's
optional arithmetic also truncates non-multiple durations and does not itself
prove voltage or pulse tolerances. No value is copied into a live executor.

`SetFusingVoltage()` in integration `private recovered source (location withheld)` (and the older
`SetCoreVoltage()` path) controls NVVDD through a PWM path.
It is not evidence of the OTP program-source voltage. Conflating NVVDD glitch
settings with the fuse program source is unsupported.

### Security

The predicate treats fuse privilege security as active when option privilege
security is enabled and either FUSEWDATA or FUSECTRL disallows level-0 writes
(`private recovered source (location withheld)` in the integration branch). The only lowering
method in this retained path
is the success-returning stub described above. Confidence that the predicate is
implemented as stated: **100%**. Confidence in a usable CMP 170HX lowering
sequence: **0%**. A glitched DSOV state may change reachability, but it does not
fill in this missing transaction by itself.

### Verification, resense, and reset

The immediate verifier rereads and compares every physical row (integration
`private recovered source (location withheld)`). The higher-level flow then resenses every fuse
macro, with the main fuse macro last because it may enable security (integration
`private recovered source (location withheld)`). Generic resense disables software override, issues
`SENSE_CTRL`, toggles `PRIV2INTFC.START` with 1 and 4 time-unit delays, and polls
`FUSE_SENSE_DONE` (integration `private recovered source (location withheld)`).

Both Ampere versions say a fundamental reset is needed for clean resense and
try to couple it before sensing, but their mechanics differ. The curated/dev
copy tests an XVE reset-control PLM and calls `HotReset(...Enable)`
(`private recovered source (location withheld)`). The integration copy tests write access to
`XTL_EP_PRI_RESET`, writes the coupling field when accessible, warns rather than
asserts when unavailable, and later calls `HotReset(...Default)` (`:191-224`).
The integration comment allows a hot-reset fallback if coupling is protected.
This is a real versioned mismatch; without branch/device selection evidence,
RAY cannot choose either call sequence for production. Both comments also
acknowledge that privilege masks can rise after sensing. This establishes that
“write row and read it back” is not the complete activation lifecycle.

Certainty that each retained diagnostic branch performs its own stated calls:
**100%**. Certainty about which branch is authoritative for the target card:
**unconfirmed**. Certainty that either reset sequence is safe with a production driver, active
workloads, converted identity/VBIOS, and the CMP board: **not established,
20% at most**. Cold-boot validation and recovery remain separate gates.

## Implemented fail-closed interfaces

### Sealed manifest compiler

`tools/170hx_otp_executor_spec.py` implements:

- strict JSON parsing with duplicate-key rejection and candidate self-digest;
- exact canonical BDF and unique profile selection;
- complete 512-word MAIN and eight-word RIR parsing/hashing;
- independent FF record-envelope checks (data/block/chain);
- exact blank-target, 0-to-1-only, contiguous allowlist, measured-frontier,
  IFF-boundary, quarantine, full-image-diff, prefix-hash, active-IFF-signature,
  RIR-preservation, capacity, recovery-reserve, and margin checks;
- optional byte-exact fresh MAIN/RIR binary attestation;
- complete baseline/proposed images in the manifest, not just deltas;
- create-only publication, explicit hard blockers, and an invariant
  `executable=false`, `execution_authorized=false`, backend absent;
- exact interactive BDF/profile/manifest/baseline confirmations that produce a
  non-enabling review receipt;
- a pure in-memory executor with source-low cleanup and 11 fault points;
- create-only, mode-0600, fsync-per-record, hash-chained JSONL journals;
- journal verification and one-command-per-row proof.

The manifest is conservative about process crashes: the one-attempt journal
record must be durable before a future command. A crash in the gap can waste an
attempt without issuing hardware, but it cannot cause an unsafe automatic
retry. That asymmetry is intentional.

The SHA-256 self-digest is an integrity binding, not authentication: anyone who
can replace a manifest can recompute it. A future executor also requires a
detached signature and configured trust root over the manifest and qualified
hardware-profile digests. No signing scheme is pretended here.

### Kernel-facing scaffold

Both `170HX-RAY/kernel/` and `170HX-RAY-SANITIZED/kernel/` now contain:

- `170hx_ray_otp_spec.h`: pure C11 state contract, real-hardware compile error,
  exact-row/blank/one-attempt state, quarantine, emergency source-low proof;
- `170hx_ray_otp_spec_test.c`: successful and adversarial host tests;
- `Makefile.otp-spec`: separate host-only build with fault injection enabled.

The normal module `Makefile`, production C source, and UAPI were not modified.
No offset, timing value, GPIO operation, WDATA command, or write ioctl exists in
the scaffold. Fault injection is disabled unless the host-test macro is set and
is a compile error with `__KERNEL__`.

The sanitized files are byte-identical to the normal package files and contain
no private source-tree names or provenance.

## Tests performed

### Python

`python3 -m unittest -v tools/tests/test_otp_executor_spec.py` on Python 3.15.2:

- **15/15 pass** in about 2 seconds;
- all **40** exact-current same-capture combinations (four BDFs × ten profiles)
  from candidate SHA-256
  `d2a163eed2f9f341ba97d19ba329ebe95850afc8b6b4d0c244169273b39f5f1f`
  independently validate;
- digest tampering, duplicate keys, nonblank target, quarantine target,
  manifest tampering, incomplete/mismatched fresh baselines, confirmation
  mismatch, journal tampering, and overwrite attempts are rejected;
- success issues exactly one modeled command per row;
- rehashed-but-semantically-invalid journals (changed binding, command before
  durable attempt, or verification before source-low proof) are rejected;
- every injected fault terminates ABORTED or QUARANTINED, never retries, and
  proves source low except the deliberate source-low-failure case.

The retained exact-current manifest set is under
`170hx-ray-otp-manifests-exact-current-2026-11-23/`. All 40 manifests have
byte-exact MAIN/RIR attestation, remain non-executable, and completed the
hardware-inert simulator and journal verifier: 328 modeled commands were paired
with exactly 328 durable one-attempt tokens.

Python 3.9 grammar parsing passes. A Python 3.9 runtime is not installed on this
host, so runtime behavior there is **not directly tested**. Python 3.15 runtime
tests pass.

### C host scaffold

Both editions pass:

```text
cc -std=c11 -O2 -Wall -Wextra -Werror -pedantic \
  -DRAY_OTP_SPEC_ENABLE_FAULT_INJECTION=1 ...
170hx_ray_otp_spec_test: PASS (hardware backend absent)
```

The normal scaffold also passes Clang AddressSanitizer + UndefinedBehaviorSanitizer,
ThreadSanitizer, and the Clang static analyzer. The test is single-threaded, so
the ThreadSanitizer result proves no fault in this run, not concurrent coverage.
Separate negative compilation tests confirm that `RAY_OTP_ENABLE_REAL_HW` fails
the build and that enabling specification fault injection with `__KERNEL__`
also fails the build.

### Existing production observation module

At this scaffold audit's earlier freeze, a CPU-only `make W=1` build succeeded
with no warnings on `ai-ws` against Linux `6.12.116+deb13-amd64`. The remotely
built source hashes exactly matched that then-current local production snapshot:

- `170hx_ray.c`: `e67f39057367096905c39cac305ea80b00f84bdca90b8d1c10f07951a56b3e2d`
- `170hx_ray_uapi.h`: `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74`

No module was loaded and no GPU was touched by that build. It is historical and
must not be mistaken for the final helper identity. The later production helper
3.4.1 source is
`6a501eef2537b4f07fa87322e45547d80f27a726e8b5f7d1446f99a32ad5c3d2`;
its separate hardening campaign completed compiler/static checks, 330,000 live
Level-2 reads, refusal/lifecycle stress and a bounded KFENCE run. That helper
still exposes no OTP interface.

The later campaign installed and passed `sparse`; `smatch` was not part of the
final matrix. The running kernel still has KASAN, KCSAN, PROVE_LOCKING,
DEBUG_LOCK_ALLOC, DEBUG_MUTEXES and DEBUG_SPINLOCK disabled. Therefore genuine
KASAN/KCSAN/lockdep testing still requires an instrumented kernel and reboot;
userspace sanitizers and KFENCE do not substitute for those checks.

## Exact remaining blockers for a real executor

1. Measured CMP 170HX program-source pad/routing/mux, active polarity, voltage,
   current, rise/fall behavior, and an independent hardware source-low sensor.
2. Qualified fuse clock and every program/read setup/hold/pulse timing over
   relevant voltage and temperature, including controller runtime values.
3. A demonstrated privilege/security transition after the intended glitch;
   the retained lowering method is not an implementation.
4. Exact controller reset/initial state and error recovery without retrying an
   uncertain row.
5. Resense, fundamental reset, cold boot, converted identity/VBIOS, and
   out-of-band recovery proven on sacrificial hardware.
6. A same-session complete MAIN/RIR capture and stable unique die identity; BDF
   plus PCI tuple alone is not cryptographic die identity.
7. Independent review of every field coordinate and every prefix's bootability;
   structural FF validity is not functional proof.
8. A hardware watchdog that lowers the source if the process, kernel thread,
   CPU, PCIe link, or host dies. A software `finally` block is insufficient.
9. A new narrow manifest-only kernel ABI with no arbitrary offset/value input,
   plus KASAN/KCSAN/lockdep/sparse/smatch coverage on the exact implementation.
10. A configured signature/trust-root policy; an unkeyed SHA-256 self-digest is
    not operator authorization or provenance authentication.

Until all ten are closed, the correct status is: **GO for offline sealed
manifests, review receipts, simulation, and safety-state tests; NO-GO for real
volatile/OTP execution.** This is an evidence boundary, not a permissions
boundary.
