<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# InfoROM ECC counter reset: offline review only

XRAY can inspect a native NVFlash IFR backup and prepare a typed, two-stage
review bundle. The first proposed image removes the final EEN and ECC objects.
The second restores the original EEN object and a blank ECC object. Other
objects must remain byte-for-byte identical. The bundle contains the original
backup, both images, SHA-256 hashes, expected exact readback hashes, card
identity, and a durable **review** journal.

The observed motivation is the public console's 2027-01-01 change: it reports
that flashing a blank ECC record directly retains old counters and proposes
removing the record first. XRAY has **not** independently confirmed that this
resets counters on a physical GA100 card. The source's IFR patch script is
GPL-2.0-only; XRAY's parser and image builder are independently implemented.

The path is deliberately **not execution eligible**. XRAY has a separately
guarded, single-candidate native InfoROM flash path in `xray_inforom_apply.py`,
but it cannot execute this two-stage ECC-reset proposal or establish its
effect. No same-card two-stage pre/post readback specimen is available. A
future live implementation must prove, before each flash command:

1. The target's exact identity, complete native IFR backup, staged image, and
   NVFlash/helper hashes still match a sealed transaction.
2. No NVIDIA driver or module is active, and an effective temporary driver-load
   hold remains in force. Failure to establish the hold must stop the sequence.
3. Explicit operator confirmation names the exact card and image hash, and a
   durable journal is committed before the command.
4. The command has exactly one attempt. On uncertain outcome, the controller
   and transaction are poisoned; there is no automatic retry or cleanup flash.
5. Same-card native readback exactly equals the staged image before advancing.
   A failed first stage may leave ECC objects absent, so the second stage must
   never be inferred safe from a command return code alone.

The offline verifier compares a supplied readback file with the canonical
backup-derived stage image. It cannot attest that the file came from the card.
`execute_live()` returns `EOPNOTSUPP` even when confirmation flags are supplied.

The review module is `xray_inforom_ecc_reset.py`; its CLI exposes `review` and
`verify-readback` only. Synthetic tests cover format rejection, object
preservation, no-op detection, bundle integrity, cross-card identity mismatch,
and live-execution refusal. Native same-die captures and power-loss recovery
remain required before enabling a flash path.
