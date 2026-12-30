<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Live Pico voltage-glitch adapter

`xray_live_glitch.py` is an opt-in, independently written transport for the
published RP2350 Pico line protocol. It pins console `160ae9a`, dalzyu
`f342d996`, and CiMP `00ae163`. Dalzyu's `f342d996` firmware is accepted for
offline manifest review only: its `v` output has no `fw=` marker, its `u` reply
does not verify `wp`/`cfg`, its `g` reply has no timing receipt, and it restores
a fixed VRM profile. The console and CiMP sources supply the source-specific
`v`/`u`/`z`/`g`/`w` receipts; CiMP push3 adds an extended echo and a measured
`release_at` line in place of the timeline's reset-release action. XRAY parses
those two timing dialects separately. The adapter sends one explicit, bounded native shot at a
time, reviews the complete timing receipt, then invokes XRAY's zero-write
`glitch-read` branch. XRAY reads FUSECTRL first and stops before other BAR
reads on BADF/BAD0 poison or an unavailable FUSECTRL. A controller ACK is
never a measured physical trough, and Goldilocks is never OTP authorization.

## Binding and execution

The JSON manifest schema is `170hx-xray-live-pico-v1`. It requires an exact
source commit, PCI BDF and five PCI identity fields, the SHA-256 of physical
MAIN rows 8–15 for that die, a stable `/dev/serial/by-id/` path and exact USB
serial, the source-specific **debug** firmware marker (null for offline-only
dalzyu), exact CiMP `board=` and `build=` status values (null for other
sources), a local UF2 file/hash,
the card's own six MP2888B register values (`0xba`, `0xb9`, `0x30`, `0x31`,
`0x32`, `0x45`), one or more complete twelve-field native waveforms, a
cooldown and the XRAY helper path. No default voltage or timing is inserted.
Advanced CiMP `reset_at_us`, `dither` and `hold_at` semantics are represented
per shot; unqualified combinations are refused by `run`.

```sh
python3 xray_live_glitch.py inspect /secure/card-specific-live-manifest.json
python3 xray_live_glitch.py run /secure/card-specific-live-manifest.json \
  --output-dir /var/lib/170hx-xray/runs/unique-run-id \
  --execute --confirm-bdf 0000:01:00.0 \
  --confirm-sha256 EXACT_SHA256_PRINTED_BY_INSPECT
```

`run` needs `pyserial>=3.5`, Linux sysfs, an unbound target GPU, the loaded
XRAY helper, a debug Pico build with a working ADC sense lead, and a
writeable persistent ledger at `/var/lib/170hx-xray/live-pico.jsonl`. It checks
the rail at least 500 mV before every PCI preflight and after every shot,
checks the exact PCI identity and D0 state, repeats a complete physical MAIN
capture for the rows 8–15 die-ID digest, and compares all six VRM profile
registers before and after each shot. Each Pico command is journaled and
fsynced **before** transmission. The same-boot ledger caps the card at 200
intended shots; a partial, lost, uncertain or held outcome blocks further
shots in that boot. The adapter never clears this ledger automatically.

Every shot forces firmware hand-back (`revert=1`). It requires password,
write-protect and config-ID readback, an exact echoed waveform, complete
timing1 lines, no reported failed PMBus step, PWM-VID mode and a safe fresh
ADC reading before any post-shot PCI access. CiMP push3 additionally requires
one alarm-driven reset release 0–4 µs after scheduled release. The adapter
stops on the first non-ordinary GPU observation. Only a fully ordinary exit
uses the simple `w` hand-back. Any abort, partial state, link loss, controller
uncertainty, or Goldilocks stops without a bare `w` or further PCI/BAR access
and records that a separately qualified stock-held park is required. CiMP's
park procedure holds the rail at stock under PMBus, verifies READ_VOUT, resets
and checks the link while held, and only then hands back. That park procedure
is now available through a **separate, explicit** `park-cimp` command. It is
never invoked automatically by `run`. Never treat a bare `w` as recovery from
a crashed card.

With `revert=1`, the firmware's timed return to PWM-VID has already relinquished
PMBus rail control by post-shot classification. A Goldilocks **logical** held
state does not mean the rail remains PMBus stock-held. `park-cimp` establishes
and verifies a new stock hold before it performs recovery reads or reset.

## Explicit CiMP stock-held park

The operator may invoke `park-cimp` after an XRAY CiMP shot in the **same host
boot**. It requires the exact prior manifest hash and a durable `shot-intent`
in XRAY's private ledger. It cannot reset the shot budget or authorize another
campaign. The exact BDF must still have an unbound sysfs endpoint. The same
USB serial, reviewed CiMP push3 firmware marker, Pico board/build IDs and UF2
hash must match. This entry point intentionally does not read the GPU's die
identity or PCI config before the rail is held at stock; it relies on the
prior run's exact-die check and same-boot ledger binding.

```sh
python3 xray_live_glitch.py park-cimp /secure/card-specific-live-manifest.json \
  --output-dir /var/lib/170hx-xray/runs/unique-park-id \
  --execute --confirm-bdf 0000:01:00.0 \
  --confirm-sha256 EXACT_SHA256_PRINTED_BY_INSPECT
```

The command reads MP2888B `STATUS_WORD` first and refuses a latched-off
output. It takes the rail to source-documented stock `VOUT_COMMAND=0x007e`
and PMBus control `E1=0xc2fa`, waits 300 ms, then requires `READ_VOUT` inside
700–830 mV and PMBus mode readback before touching PCI. It verifies the six
bound profile registers, sends one source-defined 100 ms `PEX_RST` pulse,
waits 1.5 s, and reads PCI config dword 0. If the expected CMP ID does not
return, it leaves the rail **held at stock** and sends no `w`. A matching link
permits one conditional hand-back. After hand-back, a rail below 500 mV is
re-held at stock before another PCI read; the command then stops. Any unknown
receipt or failed check stops without an automatic retry. Every serial command
and result is fsynced to the persistent ledger before or immediately after
the corresponding action. The command has hardware-free tests only and must
be reviewed on the exact board/VRM/firmware combination before live use.

## Scope and gaps

| Source feature | Current XRAY live disposition |
|---|---|
| Console status, unlock, shot, timing, revert | Typed serial transport and per-shot refusal; console `share`/GUI are not called. |
| Dalzyu f342 status, unlock, shot, revert | Offline manifest review only; its absent firmware marker/timing receipt, unchecked unlock writes, and fixed profile restore prevent safe live execution. Adaptive retuning is also not called. |
| CiMP basic push3 shot and alarm evidence | Native echo and `release_at` checked; exact firmware marker required. |
| CiMP reset lead, fast subsets, dither, hold-at-release | Typed in the manifest but execution refused pending an electrically bound waveform profile and source-specific scheduler/rail test. |
| CiMP stock-held park | Explicit `park-cimp` path, restricted to a same-boot XRAY CiMP shot and exact manifest. The ordinary campaign does not call it. No first-shot reset or retry is automatic. |
| Console Hunt and CiMP hunt/ladder | A predeclared list of up to 200 native shots can execute, stopping on non-ordinary outcomes. Adaptive next-shot choice, across-boot orchestration and fast `revert=0` remain unqualified. |
| CiMP config/watch/classify/test | XRAY semantic preflight, poison-first glitch-read, source receipt review and ordinary/partial/held classification cover the read path. CiMP's richer cell statistics and training engine remain external. |
| Pico UF2 flashing | `flash-cimp` extracts the tracked `tools/cimp` bytes from exact public CiMP commit `00ae163` into a private directory and invokes its guarded `cimp_pico.py` flash path with isolated Python. CiMP validates UF2 blocks/family/marker, a unique RP2350 BOOTSEL device, and a post-flash banner. XRAY independently binds a sealed Linux memfd copy of the approved UF2 bytes and records the source exit; serial `fw=` still does not cryptographically attest flashed bytes. |

For a Pico already in BOOTSEL, the guarded flash adapter is separate from
`run` and requires its own consent and card-parked assertion. It will refuse a
modified CiMP checkout or a changed UF2 file. It requires Linux sealed memfd
support, and ignored files in the source checkout cannot enter the extracted
execution copy:

```sh
python3 xray_live_glitch.py flash-cimp \
  --repo /secure/pinned-cimp-checkout --board pico2_w \
  --uf2 /secure/verified-push3-debug.uf2 --sha256 VERIFIED_UF2_SHA256 \
  --port /dev/serial/by-id/EXACT_PICO_PORT \
  --output-dir /var/lib/170hx-xray/runs/unique-flash-id \
  --execute --confirm-card-parked --confirm-sha256 VERIFIED_UF2_SHA256
```

This delegation uses `picotool load -v -x` through CiMP; it does not force a
running Pico into BOOTSEL. XRAY does not substitute a different flasher if the
CiMP source gate or USB identity check fails. Add `--debug` only when deliberately
flashing CiMP's debug build; its documented RP2350 DVDD is 1.50 V. The live
glitch runner above currently requires that debug build to read the ADC rail
before it touches PCI after a shot.

The adapter has hardware-free tests only. It has not been exercised on an
attached Pico or GPU. Its direct serial protocol does not replace a kernel
owned GPU transaction or an oscilloscope qualification. A valid live receipt
does not make a fuse-burn plan executable.

CiMP's `tools/vfi_hunt.py` distinguishes a first shot after a park from later
back-to-back shots because they start from different rail control states. Its
`tools/vfi_common.py` park routine also requires a stock-held voltage witness
before config access. XRAY therefore does not silently insert a park into an
adaptive sweep or treat measured success counts as a per-card success rate.
Adaptive retuning still needs a trace-bound state transition for each candidate
and a qualified recovery after lost or partial results; this source pin has not
supplied that evidence for XRAY's exact board and firmware binding.
