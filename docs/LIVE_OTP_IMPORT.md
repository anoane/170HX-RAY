<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Upstream OTP plan import and experimental transactions

This module compares a console master plan or a CiMP 8 GB burn plan against a complete, explicitly trusted 512-row MAIN image. Its output is a **review artifact**, never burn authority. No OTP command was run in development of this module.

Pinned source revisions: console `160ae9a518e1b96299ed14c429a21f5ecf0de369`, CiMP `00ae163296bfd2f23e58e493fc73ee523fb99a0b`, dalzyu Pico transport `f342d996c02b63a09430febb7a725c271ef13591`. The importer is independently implemented under XRAY's AGPL license. Source queues are not copied as generic MMIO programs.

## Commands

Through XRAY's wrapper, use `python3 170HX-XRAY.py live-otp-import -- <subcommand> ...`. The examples below use `python3 xray_live_otp_import.py` directly; both reach the same importer.

| Action | Accepted input | Effect |
| --- | --- | --- |
| `review` | console master-plan JSON, complete `MAIN.bin`, 512-byte trust map | Offline typed FPF/FF/IFF review and source-order image replay. |
| `review-cimp` | CiMP `vfi_burn.py` plan JSON, matching `vfi_snap.py --rows` cold snapshot JSON, 512-byte trust map | Offline plan review. Preserves CiMP's normal FF → columns → red FF order. |
| `live-preflight` | Either reviewed input plus exact PCI identity | Reads all 512 MAIN rows twice through the fuse controller with exact-gate and controller-poison checks; issues no OTP command. Driver must be unbound. |
| `execute-v3-ff` | console FF-only review plus a separately sealed XRAY v3 blank-row manifest | Requires exact row/word/baseline equivalence and delegates to the existing one-shot v3 writer. |
| `experimental-typed-execute` | Exact signed CiMP column-only or console direct/FF/IFF intent, two independent Ed25519 signatures, held-state capture, canonical trust policy | Opt-in source-specific one-shot execution. Physically unqualified. Never auto-retries. |

Offline console review:

```sh
python3 xray_live_otp_import.py review \
  --plan console-master-plan.json --main MAIN.bin \
  --trusted-rows trusted-512.bin --output console-intent.json
```

Offline CiMP review:

```sh
python3 xray_live_otp_import.py review-cimp \
  --plan cimp-plan.json --snapshot cimp-cold-snapshot.json \
  --trusted-rows trusted-512.bin --output cimp-intent.json
```

To prepare a signed, exact-card intent, add `--identity identity.json --rir RIR.bin --expires-utc 2027-01-01T00:00:00Z --trust-store /etc/170hx-xray/typed-otp-trust.json` to `review` or `review-cimp`. `identity.json` must contain exactly `domain_bdf`, `vendor`, `device`, `subsystem_vendor`, `subsystem_device`, `revision`; the typed path requires `10de:20c2`. The complete MAIN bytes, SHA-256 of an all-trusted 512-row vector, eight RIR words, PCI identity, source variant, source commits, tool/backend hashes, trust-policy hash and expiry are included in the signed intent. The live path rejects any untrusted MAIN row. The trust policy must be root-owned, regular, non-symlink, and not group/world writable. Private signing keys belong offline, not on the glitch host. The trust policy schema is `170hx-xray-typed-otp-trust-v1` with two distinct unrevoked Ed25519 PEM public keys in `keys`, one `author` and one `reviewer`. The detached approval schema is `170hx-xray-typed-otp-approvals-v1`; each signature is over `b"170HX-XRAY typed OTP intent v1\0" + bytes.fromhex(intent_sha256)`.

The experimental CiMP column-only command requires `--source-variant cimp`, `--intent`, `--approvals`, `--trust-store`, `--held-state-capture`, `--journal`, `--write-strategy evidence-led-guarded`, `--identity`, `--rir`, `--expires-utc`, `--accept-userspace-race`, and `--acknowledge-electrical-unqualified`, in addition to the `review-cimp` source inputs. It requires EFP=0 and RESENSE_DISABLE=0, so XRAY's setup takes CiMP's EN_SW → SENSE → arm path; an already armed state or SENSE-before-EN strategy is refused. It demands an interactive TTY confirmation of the exact BDF, signed digest, and freshly observed complete MAIN digest **after** read-only preflight and immediately before sense/arm. Each program command is preceded by a synced journal event. A pulse with an ambiguous result stops; it is never retried. The command writes only the single permitted delta bit into each FPF row.

For a console master plan, use the same signed-intent options with `review`, then `--source-variant console --write-strategy public-direct-compat` for `experimental-typed-execute`. This path accepts only the pinned console's explicit direct columns whose mirrored pair is complete in the signed target image, contiguous blank-row FF append with at least 16 rows reserved below the live IFF boundary, and the complete 484–487 SS0/SS1 IFF tuple. It rejects IFF in-place retarget, optional unselected columns, synthetic zero records, row remapper live writes, source refusals, every untrusted row, and any changed old word or complete image. A selected chain-2 DEVIDA/DEVIDB record (block 37 or 38) requires `--post-cold-identity post-identity.json` for signed **offline review**, with all six expected post-cold PCI fields. **Live identity FF execution remains refused**, even for a paired plan: DEVIDA/DEVIDB order relative to VBIOS migration is not qualified. No A100 device ID is inferred from a generic FF word. The full live command also requires the same two detached signatures, exact held capture, TTY answers, canonical journal and risk acknowledgements as CiMP.

Two signatures provide only procedural separation if the trust store and signer keys are independently provisioned and protected. Local root ownership of a public-key file alone cannot prove two independent human approvals, prevent a privileged operator from replacing both keys, or provide HSM/offline-key assurance.

## Source-specific ordering and blocked combinations

Console v2 uses GPIO19/TRIGGER and EN_SW readback brackets around every source pulse; CiMP's direct-column path uses an armed controller without that GPIO bracket. The `--source-variant` value is part of the signed intent and is rechecked before any MMIO write. The console path adds only six typed register-write roles to XRAY's guarded session: EN=0, FUSECTRL=0, GPIO19 high/low/restore, and GPIO TRIGGER=1. GPIO values are derived solely from a preflighted saved latch, never supplied by a plan. The path requires the console's GPIO19 normal mux, non-inverted push-pull low-latch preflight, then SENSE, WDATA_SECURE, SBFE setup in source order. Its stricter XRAY gates can refuse a source window that the console accepts; no gate is relaxed to manufacture compatibility.

For each direct or IFF row, console mode issues one delta pulse. For each FF record, it writes and reads back the word with chain bits cleared first, then writes and reads back only the chain bits. The intermediate chain-zero word is inert to the FF walk. Before the first pulse, the entire proposed FF queue is replayed against twice-read current MAIN and stable live DEFECTIVE mirrors; a later unsafe row stops the earlier direct columns too. Before each FF row, the full image and that row's affected defect planes are rechecked. This includes the FBPA tail carried in chain-1 block 8. Each pulse journals the expected old word, target, delta, step and complete pre-pulse image digest **before EN=1**, then strobes GPIO19 high, writes FUSECTRL=0, FUSEADDR, FUSEWDATA delta and CMD_PROGRAM, waits for idle, strobes low, clears EN and reads back the row. The second FF pulse is never issued unless the inert word reads back exactly. All rows are read twice before setup, the post-arm image is rechecked with EN=0, and the final complete MAIN is read twice after the queue. An ambiguous command or journal failure after CMD_PROGRAM stops the queue without retry or subsequent cleanup MMIO. `execute-v3-ff` remains a separate exact-equivalence route and does **not** claim electrical equivalence to console's GPIO sequence.

A mixed CiMP plan with normal FF, columns and/or red FF is **review-only** in this importer. It records every operation in the real source order; the FPF-only experimental executor refuses the mixed intent before hardware. Running only its columns would skip earlier normal FF steps and change the route. An independent, signed per-epoch transaction preserving the source order is needed before mixed execution can be claimed.

CiMP command correspondence at the pinned revision:

| CiMP stage | XRAY importer status |
| --- | --- |
| `check` / `status` | `review-cimp` and `live-preflight` cover source image/order and live controller gates; they do not reproduce every CiMP planner, media-sweep or register check. |
| `arm-check` | No equivalent arming test: XRAY's `live-preflight` deliberately issues no SENSE/EN/OTP command. |
| `burn` | Column-only direct-delta experimental route exists with signed two-person/TTY gates. CiMP mixed FF/column/red FF remains blocked. Console direct/FF/IFF has its own source-specific GPIO19 path. |
| `verify` | Immediate row and complete MAIN pair are checked after each pulse. A separate [typed post-cold verifier](LIVE_TYPED_OTP_COLD.md) can close exact physical row persistence from a signed-intent journal, held capture, measured power attestation and native post-cold MAIN/RIR pair. No-op replanning and feature validation remain separate. |

## Hard limits

- Neither typed path has been electrically qualified or run on a card. All console sequencing tests use a mock BAR. Userspace `resource0` binding has a race that only a kernel-owned transaction can eliminate. Typed OTP execution and its read-only live preflight take `/run/lock/170hx-xray-live.lock` before the per-card DeviceLock, coordinating with XRAY maintenance/glitch paths that use that same host lock. Independent tools and any process using a different lock remain outside this exclusion.
- Typed execution emits a source-bound `typed-final-image-verified` journal event after the final two-pass MAIN read and gate check. The journal binds absolute detached-approval and public-key trust-policy paths and their SHA-256 hashes; the [typed cold verifier](LIVE_TYPED_OTP_COLD.md) independently rechecks both signatures, historical expiry, the held-state suffix, complete event sequence, measured power loss and native post-cold MAIN/RIR image. A journal event is immediate readback evidence, **not** cold persistence. The existing XRAY v3 journal verifier enforces blank-FF event grammar and cannot close typed FPF/FF/IFF journals by itself. A typed cold receipt establishes row persistence only; no-op replanning and feature tests remain separate.
- An exact signature proves only who signed exact bytes. It does not prove that the fuse semantics, physical pulse, card health, or plan are correct.
- Console IFF SS0/SS1 four-word execution is experimental; the effect, allocation safety across other dies, cold behavior and field semantics are not physically qualified. FF records outside the pinned known GA100 field-block catalog, including unresolved chain-2 block 81, are review-only. Row-remapper live execution is refused until same-die post-cold native ECC function is demonstrated; an ECC fuse bit alone is insufficient and remapper can break software ECC. RIR physical mutation and arbitrary MMIO/row writing are not exposed.
- The CiMP native importer requires complete watched cold snapshot fields and parses every `burn` record. It is still a narrower independent review than CiMP's entire `check_plan` FF replay, target policy, and media-sweep validation. No output claims full CiMP plan validation.
- FF record, FPF column and IFF storage planes must remain separate. The importer refuses missing data, untrusted rows, unexpected source variants, changed source builds, changed PCI identity, stale held captures, stale old words and unreviewed columns.
