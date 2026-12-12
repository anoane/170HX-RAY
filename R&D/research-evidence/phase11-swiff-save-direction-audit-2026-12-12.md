<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 11 SW-IFF A/B save-direction audit — 2026-12-12

## Concrete contradiction

`xray_sw_iff_ab_semantics._event()` required a `read` call in a save event,
but it accepted additional declared `write` or `control` calls in the same
save event. A fully synthetic, canonical, content-addressed package with a
read followed by a write in `events[0].transport_calls` returned
`OFFLINE_SEMANTIC_MATCH` and `semantic_consistency_verified=true`. All
physical authority fields remained false. The issue was a false *offline
semantic* match, not a physical restoration or execution-eligibility claim.

The saved image is supposed to precede the volatile apply. A declared write
or control operation during save contradicts that phase even if later
caller-supplied applied, restored and cold image bytes match. Extra calls
could otherwise hide an earlier mutation or transition inside a nominal
baseline capture.

## Narrow correction

The verifier now requires **every** declared call in a save event to have
direction `read`. It still requires a write in apply/restore and a control
call in a declared transition, without assuming that those raw request bytes
are semantically decoded. The retained-byte test adds both a write and a
control call after a valid save read and requires `FAIL` in each case.

Replaying the same synthetic package after the correction returned:

```text
status=FAIL
semantic_consistency_verified=false
errors=['events[0] save contains a declared write or control call']
physical_restoration_proven=false
execution_eligible=false
```

`python3 -m unittest tests.test_sw_iff_ab_semantics -v` passed 19 tests on
2026-12-12. This is a hardware-inert regression: it reads only temporary
synthetic files. No live SW-IFF transaction, MMIO write, GPU register access,
or fuse operation was performed.

## Remaining boundary

`direction` and `transport_calls` are supplied labels. The verifier still
cannot prove their completeness, the semantics of hex requests, that the
save was physically read-only, real restoration, or a functioning SW-IFF
effect. `command_transport_semantics_verified`, `physical_restoration_proven`,
and `execution_eligible` remain false for every result. A real A/B claim
still needs independently sourced command capture and same-die
before/apply/readback/restore/cold evidence.
