<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Offline first-shot audit

`xray_first_shot_audit.py` audits retained, normalized glitch-attempt logs. It
does not contact a GPU or glitch controller. It does not issue pulses, write
registers, or approve fuse operations. Its output describes the supplied log,
not the underlying population of cards or a Goldilocks probability.

The input is UTF-8 JSONL: one JSON object per *observed attempt*, in shot order
within each card and boot. Each record requires a card ID, boot ID, one-based
shot index, role (`conditioning` or `probe`), settings ID, and self-reported
outcome. Keep failed attempts if they were recorded. Do not invent a missing
first shot or map an `ABORT` to `ordinary`.

```json
{"schema":"170hx-xray-first-shot-record-v1","card_id":"card-a","boot_id":"cold-001","shot_index":1,"role":"conditioning","settings_id":"profile-a","outcome":"ordinary"}
{"schema":"170hx-xray-first-shot-record-v1","card_id":"card-a","boot_id":"cold-001","shot_index":2,"role":"probe","settings_id":"profile-a","outcome":"goldilocks"}
```

Run the standalone, offline CLI from the repository root:

```sh
python3 xray_first_shot_audit.py --input attempts.jsonl --capture-scope complete-attempts > first-shot-audit.json
```

The same audit is available through the main XRAY CLI:

```sh
python3 170HX-XRAY.py first-shot-audit --input attempts.jsonl --capture-scope complete-attempts > first-shot-audit.json
```

Use `successful-settings-only` when the source lists only successful settings;
use `unknown` when its collection policy is unclear. The declared scope is
caller supplied and cannot prove a complete denominator. The report therefore
keeps outcome counts and first-versus-later/conditioning partitions, but leaves
`hit_rate` null for **all** scopes. It flags missing first shots, gaps, first
shots used for conditioning, and probes after conditioning. `input_sha256`
binds the report to the exact input bytes.

This JSONL schema is separate from the strict XRAY glitch campaign schema.
Convert existing campaign or external console logs explicitly and preserve
their originals and provenance. A list of successful voltage/timing parameters
is not an attempt log; it cannot establish a success rate or reveal first-shot
bias without boot-level failed-attempt records.
