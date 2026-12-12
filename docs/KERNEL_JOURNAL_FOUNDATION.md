<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Kernel OTP journal foundation (hardware inert)

Status: **record/replay and paired-sink commit models implemented; persistent
execution journal not implemented; hardware execution remains `-EOPNOTSUPP`.** This document describes
only the software fault models in `kernel/170hx_xray_otp_journal.{h,c}` and
`kernel/170hx_xray_otp_durable_model.{h,c}` with host/KUnit tests. It does not
qualify an OTP pulse, a persistence device, or a recovery action.

## The implemented boundary

The 96-byte, versioned, little-endian record contains a sequence number,
event, probe generation, device epoch, session nonce, capsule SHA-256, previous
record CRC32C and current CRC32C. CRC32C detects accidental tearing, alteration
and reordering in the tests. **It is not a signature, MAC, anti-rollback
counter, or evidence that data reached stable media.** The signed capsule and
approval policy must be checked independently before any record becomes
meaningful. `xray_otp_journal_prepare()` only encodes bytes and does not advance
the model; `xray_otp_journal_accept()` advances it after an independent sink
reports a successful flush. The current kernel module has no sink and calls
neither method.

`xray_otp_journal_init()` now requires a zero-initialized, never-used context.
It refuses to reinitialize the same active, replayed or poisoned object, so
the constructor cannot erase local fail-stop state. This is a same-object
guard only. A caller could create another object or clear memory, and no
persistent session registry or rollback-resistant anchor exists here.

| Byte offsets | Field |
|---|---|
| 0–7 | Magic `XRAYJNL1` |
| 8–11 | Version `1` |
| 12–15 | Event |
| 16–23 | Sequence, starting at `1` |
| 24–31, 32–39 | Probe generation, device epoch |
| 40–55 | Session nonce |
| 56–87 | Capsule SHA-256 |
| 88–91 | Previous record CRC32C, zero on first record |
| 92–95 | CRC32C of bytes 0–91 |

The single-group event grammar is:

```text
SESSION_CREATED -> CAPSULE_VERIFIED -> PREFLIGHT_VERIFIED
 -> SETUP_INTENT -> WATCHDOG_ARMED -> SOURCE_ASSERTED
 -> ATTEMPT_CONSUMED -> COMMAND_IDLE -> SOURCE_LOW
 -> POST_VERIFIED -> PENDING_COLD -> COMPLETE
```

`POISON` is a terminal record permitted after session creation. There is no
second `ATTEMPT_CONSUMED` transition, no retry event and no command callback.
Version 1 accepts at most 12 records. The model does not yet represent
multiple commit groups or storage-plane semantics; a later version must bind
an exact group/op identifier and prove a separate grammar for each plane.

Recovery from a replayed journal is **read-only**. Replay now requires a fresh
context: an active or previously failed context cannot call an empty replay
to clear its invalid state or claim `NO_RECORD`. The anchor-pair replay path
uses the same fresh-context rule. Such misuse is poisoned. The
replay context refuses all new records, including a next-stage record. A valid
prefix before `SETUP_INTENT` is classified as `REFUSE`; an incomplete prefix
from `SETUP_INTENT` through `POST_VERIFIED`, an explicit `POISON`, or any
malformed/torn record is classified as `POISON`. `PENDING_COLD` has a distinct
read-only recovery classification that still permits no same-session command
or automatic next epoch; it requires genuine cold capture and external
rebase. `COMPLETE` is terminal. A missing file with no trusted
external evidence is `NO_RECORD`, which is not evidence that an earlier file
was never created. Once a physical source may have been asserted, an
independent electrical source-low proof is required even if the journal says
`POISON`; this model neither attempts nor authorizes cleanup.

An initialized context before any storage lookup is `UNCHECKED`, not
`NO_RECORD`. The modeled `PENDING_COLD -> COMPLETE` event does not itself
prove that a real cold capture or power removal occurred.

The replay function accepts a `trusted_minimum_sequence`. If a separately
persisted, authenticated high-water value exceeds the journal tail, replay
rejects rollback. With zero as that input, an older intact prefix remains
parseable. No such trusted anchor exists in the contract module, so this
function must not be interpreted as rollback protection in production.

An additional **hardware-inert anchor-pair model** accepts an in-memory
anchor containing the same capsule, nonce, probe generation and device epoch,
plus the exact journal-tail sequence, event and CRC32C. It requires exact
anchor/journal tail equality. A journal append without its matching anchor,
an anchor update without its matching journal, or a missing journal when an
anchor exists becomes `POISON`. A separately supplied minimum sequence also
rejects a matching older pair when a trusted high-water value survives. If
both stores are restored to the same old snapshot and that external floor is
absent, the pair is still internally coherent: the model **cannot detect the
rollback**. Neither the anchor nor the floor is authenticated or persisted by
this code; the helper cannot authorize execution.

## Paired-sink commit model

`kernel/170hx_xray_otp_durable_model.{h,c}` composes the record grammar with
three caller-supplied callbacks: load a journal/anchor pair, append and flush
one record, then write and flush its matching anchor. Under the caller's
declared exclusive lock, it first requires the stored pair to replay exactly
to the active context. It appends the next record, updates the anchor, reads
both back, verifies every prior byte plus the new record and exact anchor,
and only then advances the in-memory context. A callback error, torn or stale
readback, mismatched prior pair or declared high-water violation poisons that
context; no retry or cleanup write follows. The model has no device-command
callback. It is not linked into the live OTP contract module and has a build
guard against `XRAY_OTP_ENABLE_REAL_HW`.
An empty pair must have no records, no anchor presence marker and a zeroed
anchor body. One-sided residue refuses the new session before any append;
the callback remains responsible for accurately reporting the stores.
The post-write verification image is allocated with a checked host/kernel
allocator rather than adding a second 1,152-byte array to the kernel stack.
Failure poisons before any sink callback.

Run the host cut matrix with `make -C kernel otp-durable-model-test`. It
injects before/after append and anchor failures, a torn append, failed or
stale pre/post reads, altered prior/new readback bytes, a corrupted prior
record, a mismatched anchor and an over-high declared floor at the
`ATTEMPT_CONSUMED` boundary. Every uncertain case refuses a second append in
the same context; a fresh replay of the
retained pair is classified as poison, whether the attempt record landed or
only `SOURCE_ASSERTED` remained. The positive path reaches a structurally
matched `COMPLETE` pair. A corresponding KUnit test covers an append failure
and read-only cold classification; KUnit requires a separate Linux build/run.

This composes a *test interface*, not a durable backend. The callbacks can
lie about flush success or return cache-resident bytes, and the declared
floor has no independent authority. The model does not own a PCI function,
survive process/module replacement with trusted high-water state, prevent a
second writer, prove a cold cycle or electrically measure source-low. Exact
board/host storage qualification and real interruption tests are required
before any kernel path could trust a callback or cross a controller command.

## Fault tests and limits

Run the portable host test with:

```sh
make -C kernel otp-journal-test
```

It creates a private temporary file, fsyncs its directory entry, writes and
fsyncs each record, closes and reopens the file, and replays the bytes after
every event boundary. It checks the recovery class and inability to advance a
replayed session. It also
checks a torn tail, bit flip, duplicate/reordered record, changed session
nonce, high-water rollback detection, and a modeled failed flush of the
attempt record. It now also tests replay refusal on dirty or failed contexts,
including anchor-pair replay, and the separate `PENDING_COLD` classification.
The anchor-pair cut matrix tests every exact prefix through `COMPLETE` and
both one-sided partial-commit orders through `PENDING_COLD`, plus a missing
journal, altered anchor identity/CRC, and the difference between a matching
rolled-back pair with and without an independent sequence floor. This is a
process-crash/replay model; it does **not** simulate
an electrically interrupted write cache, controller firmware, FUA, or actual
power removal. KUnit has an additional in-memory replay/torn/rollback test.

The [December 12 replay audit](../R&D/research-evidence/phase3-pending-cold-handoff-2026-12-12.md)
adds a direct duplicate `ATTEMPT_CONSUMED` test for both active acceptance and
read-only replay. Both paths fail closed and classify the context as poisoned.
No version-1 grammar bypass was found in that test. A replay classification
remains a description of supplied bytes; without an independently trusted
high-water anchor it cannot authorize cold recovery or execution.

The [same-context initialization regression](../R&D/research-evidence/phase3-journal-init-fail-stop-2026-12-12.md)
found that a second `init()` previously cleared an accepted event or failed-
accept poison on the same object. The guard now refuses both cases. It does
not prevent construction of a new object with the same identity, so it is
not persistent no-retry protection.

The journal C code is independently compiled as a kernel object with
`make -C kernel otp-journal-object` when suitable Linux headers exist. It is
linked into the optional KUnit suite, not the live OTP contract module. The
normal XRAY module is unchanged. The live OTP contract still advertises
`XRAY_OTP_REAL_HW_SUPPORTED=0`, reaches at most `CAPSULE_LOADED`, and returns
`-EOPNOTSUPP` for preflight, execution, recovery load and attestation.

## Required production backend before any command

No storage backend is selected because the required durability and rollback
properties cannot be inferred from a filesystem `fsync()` call or from a
machine's current boot configuration. A candidate backend needs all of these
properties, demonstrated on the exact host and power path:

1. Exclusive kernel ownership of the device and journal; no userspace file,
   rename, truncate, module reload, unbind, kexec or alternate boot may reset
   the poison/attempt state.
2. Creation and every journal append acknowledged only after the actual media
   and its mapping metadata are stable. Required flush/FUA ordering must be
   verified at the block device/controller level, including power-loss
   protection assumptions and error propagation.
3. An authenticated, rollback-resistant high-water anchor for sequence and
   session nonce, with a policy for anchor/journal partial commits. The anchor
   cannot be on the same freely restorable filesystem snapshot. Exhaustion,
   clock rollback or anchor unavailability must refuse execution.
4. Journal-before-command ordering across CPU, DMA, controller and device
   boundaries; a command may become possible only after the attempt record and
   its anchor are durable, followed by a fresh owner/device/source recheck.
5. On uncertain append or flush, treat the session as consumed/poisoned. No
   automatic replay, rollback, cleanup write, or second pulse may follow.
6. Fault-injected cuts at every create, append, metadata, flush, anchor and
   command boundary, followed by real cold recovery and an independent
   source-low check. Include media failure, torn sector, reordered writes and
   rollback snapshots, not only a process restart.

Until these are implemented and electrically validated, `ATTEMPT_FLUSHED` in
the policy model is an asserted **test event**, not proof of persistence. No
kernel path may promote that model event to execution eligibility.
