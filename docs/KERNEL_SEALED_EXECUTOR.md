<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Kernel-owned sealed executor contract

> **No hardware executor exists here.** These files are a reviewable,
> hardware-inert contract. They map no BAR, own no PCI function, define no
> programming register and cannot issue `CMD_PROGRAM`.
> `XRAY_OTP_REAL_HW_SUPPORTED` is zero and the execution capability bit is
> absent. `LOAD_CAPSULE` can now copy and structurally admit immutable bytes as
> far as `CAPSULE_LOADED`. Preflight, execution, recovery and attestation still
> return `-EOPNOTSUPP`; malformed, unreadable or ABI-invalid load arguments
> fail with a typed error. Every input/output ioctl validates its ABI header;
> `QUERY`, preflight, execution and attestation also reject nonzero reserved
> data before a valid request reaches the unsupported-operation boundary.

The contract exists so the irreversible path can be reviewed and fault-tested before anyone connects it to hardware. It is intentionally separate from the observational `170hx_xray` helper.

## Files

- `kernel/170hx_xray_otp_uapi.h` defines a fixed-width ABI with sealed capsule/signature descriptors. The only execution selector is a signed commit-group ID plus a session nonce. There is no generic MMIO, row, bit or value argument.
- `kernel/170hx_xray_otp_policy.[ch]` defines the strict capsule directory,
  SHA-256 verification, evidence stages, monotonic state machine and
  typed-plane policy. The load ioctl now calls the byte verifier after both
  complete sealed objects have been copied and their caller-supplied hashes
  have been checked.
- `kernel/170hx_xray_otp_model.[ch]` is a fake, hardware-free device-owner and
  transaction model. It enforces exact identity/generation/epoch/D0/BAR state,
  the fixed lock order, before/after-command revalidation and poison behavior.
  It has no PCI registration, MMIO address or command callback.
- `kernel/170hx_xray_otp.c` is a contract-only misc device. It exposes
  capabilities and query state, admits immutable bytes to `CAPSULE_LOADED`,
  and refuses every operation that could progress toward hardware.
- `kernel/170hx_xray_otp_kunit.c` tests strict parsing and hashes,
  evidence-stage ceilings, success-state ordering, ownership races, power-loss
  boundaries, poison monotonicity and OTP bit monotonicity.
- `kernel/170hx_xray_otp_model_host_test.c` executes the same fake ownership
  model under GCC and Clang without loading a module or touching a device.

The ordinary module build remains unchanged. `make otp-contract` is an
explicit optional target for the refusing contract module; `make otp-kunit`
compiles the KUnit objects, while `make otp-kunit-module` additionally needs a
KUnit-enabled kernel. None of these targets adds the contract to the ordinary
`all` target.

## Current sealed-load boundary

The loader accepts two distinct sealed memfds:

1. a canonical little-endian execution capsule;
2. a detached author/reviewer signature bundle.

Both must be readable, unlinked regular shmem objects and carry
`F_SEAL_WRITE`, `F_SEAL_GROW`, `F_SEAL_SHRINK` and `F_SEAL_SEAL`. The current
implementation intentionally excludes hugetlb memfds. It takes file
references, rejects aliases to the same inode, verifies the exact inode size
and seals before and after reading, copies every byte with a private file
position, and retains no userspace pointer. It then verifies both complete-file
SHA-256 values supplied by the caller and runs the strict capsule byte parser.
Unknown mandatory sections, duplicate sections, nonzero reserved values,
arithmetic overflow, overlap, noncanonical order, an expired validity window
or a changed byte fails closed without changing session state.

Only after all checks and the output copy succeed are the two private byte
copies, their digests, the authorization-policy section digest, validation
time, sizes and nonzero session nonce bound to the session. A second load is
`-EALREADY`. Closing the descriptor releases the private copies. A successful
load reports `CAPSULE_LOADED`; every verdict bit remains clear.

The detached-signature object is deliberately opaque. Its bytes and digest are
bound, but this version has no signature-bundle grammar, Ed25519 verifier,
trusted keyring, revocation logic or approval promotion. A digest match is not
a signature check. Likewise, the validity interval is evaluated against the
kernel real-time clock only for structural expiry handling; that clock is not
promoted to trustworthy authorization time.
The newer offline cold-intent v3 schema has a separate, still unimplemented
[kernel trust-consumption design](KERNEL_COLD_INTENT_TRUST_V3.md). It cannot be
loaded as an authenticated v2 capsule or treated as authority by this ABI.

The load path preserves typed failures:

- `-EPROTO` for an ABI/version/structure-size mismatch;
- `-EINVAL` for invalid flags, reserved data, size ceilings, zero nonce or
  aliased descriptors;
- `-EBADF` for a descriptor that cannot be acquired;
- `-EMSGSIZE` for a declared/inode-size mismatch;
- `-EPERM` for missing immutable seals;
- `-EBADMSG`, `-EKEYREJECTED`, `-ENODATA`, `-EOVERFLOW`, `-E2BIG` or `-ETIME`
  from hash, directory, policy-binding, bounds or validity checks;
- `-EALREADY` if immutable session state is already bound;
- `-EFAULT` for an unreadable input or unwritable result structure.

Revision 1 requires these sections, in order:

1. exact target and per-probe identity;
2. complete 512-word MAIN pre-image;
3. complete 512-word MAIN post-image;
4. complete eight-word RIR pre-image;
5. complete eight-word RIR post-image;
6. masked conditions;
7. typed repair-column checks;
8. typed operations;
9. expected immediate and cold post-state;
10. tool/helper/firmware hashes;
11. board, VRM, adapter, waveform and telemetry binding;
12. authorization policy;
13. signed commit groups and permitted pause boundaries.

A signature authenticates bytes to a principal. It does not prove semantic correctness, independent review, authorization or live execution eligibility. The kernel must derive and expose those verdicts separately.

`xray_otp_validate_capsule_bytes()` verifies every section SHA-256, the
authorization-policy/header digest equality, and the whole-capsule digest with
the digest field zeroed. `xray_otp_validate_loaded_bytes()` additionally binds
the caller's complete-file capsule and signature-bundle hashes before invoking
that parser. This closes the immutable outer-byte admission primitive only. No
kernel path parses canonical JSON, verifies Ed25519 approvals, evaluates
trust/revocation, or promotes a verdict.

## Ownership model required before integration

A production executor must be a separate `struct pci_driver`, bound only through an exact `driver_override` workflow. Its `probe()` must:

- verify the complete supported PCI tuple;
- claim BAR resources for the full device lifetime, then map BAR0;
- create a fresh random per-probe generation and monotonically changing device epoch;
- hold runtime PM in D0 for an active transaction;
- refuse if any observer lease or NVIDIA driver owns the endpoint;
- expose a per-device node, never a global target-selecting writer.

`remove`, AER, reset, suspend and surprise-removal callbacks must invalidate the epoch and durably poison any session whose setup began before unmapping.

The lock order is fixed:

```text
device_lock -> per-device transaction mutex -> session lock
```

## Mandatory per-command revalidation

One locked function must run immediately before and after every controller command, including reads and sense operations. It must prove:

1. the executor remains the bound owner;
2. probe generation and device epoch still match;
3. the endpoint is present and not removing, resetting, suspended or in AER recovery;
4. vendor, device, subsystem, revision and stable board identity still match;
5. PCI power is D0 and the runtime-PM reference is held;
6. memory decode and all policy-bound command bits match, including raw PCI
   COMMAND Memory Space Enable (`0x2`) in the mask and expected value;
7. BAR start, length, flags, decoded config address, mapping and resource ownership match;
8. capsule, policy, trust metadata, journal and waveform state remain valid;
9. the controller is in the exact phase state allowed by the capsule;
10. the independent electrical source/watchdog state matches that phase.

Only one reviewed function may ever write the controller command field, and its call sites must be statically enumerable.

The fake model splits its boundary into `fake_command_begin()` and
`fake_command_end()`. Both require all three modeled locks and revalidate the
complete observed identity. This permits deterministic injection of removal,
AER, reset, suspend, D3, BAR relocation, generation/epoch change or identity
change between the two checks. The “command” only increments a test counter
and transitions to `COMMAND_UNCERTAIN`; it does not synthesize controller idle,
source-low, verification or success. An independent modeled idle observation
is still required by the policy state machine. There is no callback that could
reach hardware.

The hardware-inert owner model now requires all-zero, never-used context
storage at construction. A second `xray_otp_model_init()` call on the same
object returns `-EALREADY` without clearing an open or poisoned fake command
state. This is a local object invariant only; a trusted persistent journal
and high-water anchor are still required across object replacement, module
reload and power loss.

## State and poison rules

The modeled state sequence is:

```text
EMPTY
  -> CAPSULE_LOADED
  -> CAPSULE_VERIFIED
  -> PREFLIGHT_OK
  -> SETUP_DIRTY
  -> GROUP_ACTIVE
  -> ATTEMPT_DURABLE
  -> COMMAND_UNCERTAIN
  -> COMMAND_IDLE
  -> SOURCE_LOW
  -> OP_VERIFIED
  -> PENDING_COLD
  -> COMPLETE
```

The live contract module can enter only `EMPTY -> CAPSULE_LOADED`. Every later
arrow remains model-only and unreachable through the ioctl surface.

`REFUSED`, `REMOVED` and `POISONED` are terminal. A fault or removal after volatile setup begins becomes `POISONED`. Once `ATTEMPT_DURABLE` is recorded, the attempt is consumed even if no later software observation proves whether the pulse reached the macro. There is no retry transition.

Closing a file descriptor, unbinding, module unload, kexec or ordinary reboot must not clear poison. That requirement needs a kernel-owned persistent backend with explicit flush/FUA behavior and rollback protection. The current contract module has no such backend and therefore cannot advertise execution.

A hardware-inert 96-byte record/replay foundation and host fault harness now
exist; see [KERNEL_JOURNAL_FOUNDATION.md](KERNEL_JOURNAL_FOUNDATION.md). They
detect torn/reordered records and model journal-before-command refusal, but do
not provide a persistent sink, an anti-rollback anchor, or a command path. The
policy model's `ATTEMPT_FLUSHED` event remains a test assertion, not a live
durability proof.

## Journal ordering

Before one command can be possible, the durable journal must contain and flush:

```text
SESSION_CREATED
CAPSULE_VERIFIED
PREFLIGHT_VERIFIED
SETUP_INTENT
WATCHDOG_ARMED
SOURCE_ASSERTED
ATTEMPT_CONSUMED_COMMAND_MAY_HAVE_ISSUED
```

Only after the last record is durably committed may the kernel revalidate again and cross the command boundary. Later records are `COMMAND_IDLE`, `SOURCE_LOW`, `POST_VERIFIED` and `PENDING_COLD` or `COMPLETE`. Any ambiguity after the attempt record is poison, never cleanup-and-retry.

## Typed storage planes

Every plane needs its own grammar, allocator, reserve policy, coordinate allowlist and policy hash:

- **FF append:** dynamic frontier and active-IFF boundary from a complete current image, exact blank rows, structural replay, reserve margin and explained BASE-to-POST delta.
- **FPF columns:** field/action IDs only. Policy expands them to primary, redundant and adjacent control/undo coordinates; `RCHK` covers all related columns.
- **IFF:** typed records, live descriptor, exact interval and suffix digest, collision/replay proof and independent reserves.
- **SW-IFF:** a volatile save/apply/readback/restore sandbox. It never shares the OTP grammar.
- **RIR:** representable review material only until polarity, precedence and cold recovery are physically proven. Execution remains `-EOPNOTSUPP`.
- **VBIOS:** a separate digest- and board-bound SPI migration transaction, not a fuse row operation.

The current evidence matrix stops every plane below `execution-eligible` and `physically-validated`.

## Integration gates

Do not add this contract to the ordinary module build or connect it to a real
execution backend until all of the following exist:

- canonical native-plan and detached two-person approval verification in kernel;
- a revocation-aware trusted keyring and trustworthy time;
- a real per-device PCI owner with hotplug/AER/reset/runtime-PM handling;
- a persistent, rollback-resistant poison journal;
- a scope-qualified independent source-low watchdog;
- execution of the compiled KUnit suite in a KUnit-enabled kernel, plus
  malformed canonical-payload and typed-policy coverage beyond the binary
  directory/hash layer;
- QEMU/fake-PCI hot-remove, D3, BAR-relocation, reset and AER tests;
- KASAN, KCSAN, lockdep, kmemleak and syzkaller passes;
- power-cut injection at every journal and command boundary;
- isolated, cold-reproduced qualification for each enabled storage plane;
- independent reproduction by another team.

Until then, the current userspace `resource0` executor remains a research artifact, not a production authorization path, and this kernel contract remains intentionally unable to mutate hardware.

## Build and fault-test evidence (2026-12-02)

On Debian Linux 6.12.116, the following hardware-free gates pass:

```sh
make otp-abi-test
make otp-model-test
make HOSTCC=clang otp-model-test
make otp-kunit
make W=1 KCFLAGS=-Werror otp-contract
make C=2 CHECK=sparse W=1 KCFLAGS=-Werror \
  CF=-Wsparse-error otp-contract
```

The optional contract also builds with Debian Clang 19.1.7 and
`W=1 KCFLAGS=-Werror` against a separately prepared LLVM Linux 6.12.116 source
tree. The running Debian header tree is GCC-configured and therefore is not
misreported as a Clang build. The KUnit objects compile cleanly; the running
kernel has no KUnit framework, so the KUnit suite was not booted or executed.
The executable host test also verifies one-time immutable capsule binding,
nonzero digest/nonce requirements and rejection of rebinding. KUnit adds
success, caller-hash mismatch and structurally invalid load-byte cases. It also
individually mutates every bound BDF, PCI identity,
class, physical-path/board digest, generation/epoch, BAR, command, ownership,
decoded-BAR/mapping generation, resource claim, lifecycle, runtime-PM, D0 and
memory-decode invariant both before the command and after the ambiguous
boundary. It also covers lock order, every modeled
lifecycle event, pre-setup refusal, post-setup poison and no retry after an
ambiguous boundary. Those host/KUnit tests did not load a module or access PCI
or a GPU and, by themselves, establish only userspace layout, constants,
binary-parser and state-model agreement.
The [December 10 fake-owner audit](../R&D/research-evidence/otp-model-pci-mse-audit-2026-12-10.md)
found that the model previously allowed a mask omitting raw PCI COMMAND.MSE,
so a stale derived `memory_decode=true` could hide a raw decode-disable
transition. Model initialization now refuses that mask, an expected MSE zero,
or an initially mismatched raw command word. The old model fails the new
negative regression; the corrected host model passes. This does not prove a
future driver reads fresh configuration space or owns the device.
A [second fake-owner regression](../R&D/research-evidence/phase3-policy-device-generation-binding-2026-12-10.md)
binds the policy's probe generation and device epoch to the expected device
at initialization and at both sides of the fake command boundary. The old
model could accept a policy from another generation; the corrected model
fails closed and poisons after uncertainty. Host ASan/UBSan tests pass. KUnit
objects compile against tested Debian headers, while the available header
package lacks exported KUnit assertion symbols for module linkage. No real
PCI owner or command path follows from this model result.
A [December 12 ownership-handoff regression](../R&D/research-evidence/phase3-uncertain-handoff-2026-12-12.md)
found that the fake model previously released its session lock while a command
window was open or while the result remained uncertain. The corrected model
poisons a premature handoff without lowering lock depth. Once setup is
poisoned, it refuses further handoff because this contract has no qualified
source-isolation or recovery proof. A normal handoff requires `PENDING_COLD`
with source-low, durable-attempt and consumed-attempt evidence. The host test
reproduced the old failure and now passes on native Linux and under Mac
ASan/UBSan; a matching KUnit case compiled against Debian `6.12.121` headers
but was not executed in this pass.
Retained model lock depth is an abstract quarantine token, not a proposal to
hold a sleeping kernel mutex across power loss. This is lock-state modeling
only. The live contract still returns
`-EOPNOTSUPP` for preflight, execution and recovery.

A [second December 12 handoff audit](../R&D/research-evidence/phase3-pending-cold-handoff-2026-12-12.md)
found that the model still accepted `PENDING_COLD` handoff after an identity
change occurring after the post-command check. The first handoff unlock now
revalidates while all modeled locks remain held. A second regression found
an inter-step gap, so every remaining handoff unlock also revalidates before
dropping its lock; relocking midway or after completion is refused. Direct revalidation
refuses poisoned or terminal policies. The new host test failed on the old
model, then passed on Linux and under ASan/UBSan; KUnit objects compiled but
the suite was not run. The same audit confirmed that a duplicate
`ATTEMPT_CONSUMED` journal record fails closed in the version-1 grammar.
That result does not supply a durable journal or make read-only replay an
authorized recovery decision.

A later [terminal-before-handoff fault test](../R&D/research-evidence/phase3-terminal-before-handoff-2026-12-12.md)
found that the policy layer could mark a still-owned fake transaction
`COMPLETE`, bypassing the model's `PENDING_COLD` revalidation during unlock.
The model now refuses release of a setup-started terminal session and keeps
its lock depth, including after a modeled AER event. The previous model fails
the new assertion; the corrected Linux host and sanitizer runs pass. The
matching KUnit object compiled against Debian `6.12.121+deb13-arm64`
headers, but the suite was not executed. This guard
does not supply a trusted cold witness or make policy completion authoritative.

The separate hardware-inert live gate has now also passed in an isolated
AArch64 QEMU guest running Debian kernel `6.12.118+deb13-arm64`, with no GPU or
PCI passthrough. The module was loaded, and the userspace probe exercised real
`GET_CAPS`, `QUERY` and sealed-memfd `LOAD_CAPSULE` ioctls. A bad digest was
rejected without a state change; the valid load stopped at `CAPSULE_LOADED`;
rebinding was rejected; and preflight, execution, recovery load and
attestation all returned `EOPNOTSUPP`. See
`KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md` for the exact assertions and
boundary. This closes the loaded-misc-device integration gate only; it is not
GPU, PCI, execution or electrical evidence. An undefined-symbol and string
audit of the optional module contains no PCI registration, resource claim, BAR
mapping, MMIO write or `CMD_PROGRAM` primitive; its external surface is limited
to the misc device, sealed-file copy, mutex/random/allocation/time and SHA-256
crypto helpers.

## Licensing boundary

The newly authored kernel-internal contract, policy, model and UAPI sources are
explicitly dual-licensed `GPL-2.0-only OR AGPL-3.0-or-later`; the optional
modules use `MODULE_LICENSE("GPL v2")`. The GPL-2.0-only option supplies the
Linux-kernel-compatible grant, while the AGPL option remains available for the
wider XRAY project. `NOTICE` records the same boundary. Existing observation
helper files derived from gpcprobe remain GPL-2.0-only and were not relicensed.
Host-only probes and tests retain their own file-level SPDX terms.

This source-license correction does not qualify or authorize loading the
module. The optional module remains hardware-inert, excluded from the ordinary
build, and subject to the same ABI, static, kernel-version and physical-evidence
gates as before.
