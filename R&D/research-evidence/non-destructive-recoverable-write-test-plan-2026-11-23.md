# Non-destructive/recoverable write-test plan — not authorized for execution

Date: 2026-11-23  
Scope: validate a future 170HX-RAY volatile-write lifecycle without programming OTP.

## Controlling conclusion

No GA100 fuse-aperture register has yet been proved to be both semantically inert and
safe to write on an in-service card. “Recoverable on cold power” is not the same as
non-disruptive: a volatile override can change topology, memory routing, firmware
policy or enumeration until reset. Therefore the first three tests below are offline
or journal-only. The first real hardware write is a separately reviewed maintenance-
window experiment on one card with cold-power rollback; it is **not** approved by
this document and is not implemented in RAY 3.3.0.

Prohibited in every phase:

- `FUSEWDATA`, `FUSECTRL.CMD_WRITE`, fuse timing, program-source/GPIO assertion;
- RIR programming, OTP sense/program, permanent FF/IFF append or retry;
- any operation while the target has a workload, NVIDIA client or bound proprietary
  driver;
- relying on FLR, PEX reset or warm reboot as the sole rollback;
- writing a target whose exact entry value and reset domain were not captured.

## Phase R0 — deterministic offline writer simulation

1. Feed a hash-bound plan to a fake helper implementing the future typed write ABI.
2. Enumerate every interruption prefix: before open, after identity check, before
   write, after write/before verify, after verify/before restore and during restore.
3. Require an append-only journal containing BDF/serial/UUID, source/plan/helper
   hashes, exact old/new values, sequence number, monotonic time and expected rollback.
4. Inject timeout, short write, wrong identity, device-generation change, stale plan,
   changed entry register, readback mismatch and lost helper.
5. Pass only if no simulated failure advances after uncertainty and every known
   mutation reaches verified entry state or an explicit poisoned/manual-recovery
   state.

Success is 100% branch coverage of the lifecycle and deterministic artifact equality.
This tests software state handling, not hardware safety.

## Phase R1 — live journal-only rehearsal with zero writes

On one idle, cleanly unbound card in a maintenance window:

1. cold-capture exact identity, PCI state, all-safe Level-2 registers, two-pass MAIN
   and RIR, controller/CRC/PLM/IFF context and kernel log;
2. construct a one-operation volatile manifest but replace the execution primitive
   with `EOPNOTSUPP` immediately before the write;
3. run every identity, ownership, power, BAR, plan-hash and entry-state precondition;
4. capture the same observations again and require zero register/sentinel/controller
   delta beyond explicitly classified volatile telemetry;
5. rebind and cold-validate the unchanged card.

This is the only live test currently supported by RAY's refusal boundary. It should
be repeated against forced wrong-BDF, busy-owner, changed-generation and stale-entry
fixtures to prove fail-closed behavior.

## Phase R2 — candidate one-register volatile restore test (future, conditional)

The least-bad candidate is `EN_SW_OVERRIDE` because its entry value is observable and
cold power clears the demonstrated volatile state. It is **not yet a safe target**:
enabling it can expose stale software-IFF SRAM/range state, and current public glitch
classifiers already contaminate experiments by writing it.

Do not authorize R2 until all of these are independently proved:

- target is a designated sacrificial/maintenance card, cleanly unbound and externally
  power-cycleable without rebooting or affecting other devices;
- entry `DSOV`, EFP/DFP/bypass/SBFE, all PLMs, CRC, controller idle, software-fusing,
  `EN_SW_OVERRIDE`, IFF range and relevant SRAM/readback state are known;
- the software-IFF window is demonstrated empty/inert through a read-only method that
  does not guess missing values;
- a hardware interlock makes all OTP/program-source paths unavailable;
- external UART/console and a known-good ROM recovery path exist;
- exact cold rail removal—not just PEX/FLR—is available as rollback;
- a second reviewer approves the exact old/new/restore values and stop conditions.

If those gates are ever met, the operation would be: verify entry value; perform one
typed volatile write; immediately read back through two independent observation
paths; restore the exact entry value once; verify; then cold-power and recapture.
Any uncertain write/readback stops without retry. No IFF payload, range, topology or
option value is changed in the same causal window.

Required pass criteria are exact restored entry state, identical cold MAIN/RIR and
region hashes, identical topology/PCI identity, no new AER/Xid/PBUS/IFR error and a
complete helper journal. A failed restore, unexpected topology change or inaccessible
card is a failed experiment even if cold power later recovers it.

## Phase R3 — temporary software-IFF experiment (future research, higher risk)

This is a separate experiment, not an extension of R2. It requires a preserved
glitched DSOV0 session and a fully modeled software-IFF record whose only intended
effect is independently measurable and harmless on a sacrificial card. The complete
preimage, record ordering, bounds, type/opcode, privilege/security context and reset
domain must be known. Cold power is the rollback. It must never be combined with OTP,
ID, HBM, SM, PCIe, ECC, MIG, media or NVLink changes.

No such record is currently qualified. RAY must continue to emit zero operations.

## Why runtime OC is not the fuse-writer test

A conservative RM clock offset can be reset and is useful for testing generic
transaction journaling, but it exercises a different proprietary control path. It
cannot validate fuse-controller ordering, software-IFF semantics, privilege masks or
rollback. Keep it as an optional harness test, not evidence that R2/R3 is safe.

## Authorization boundary

Creating, reviewing or simulating this plan does not authorize R2/R3. A future run
requires an explicit maintenance-window decision naming the card, exact operation,
entry capture, external rollback and reviewer. RAY 3.3.0 intentionally implements no
live volatile or OTP write primitive.
