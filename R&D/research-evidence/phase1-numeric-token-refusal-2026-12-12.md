<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1 untrusted numeric-token refusal, 12 December 2026

An adversarial 5,000-digit decimal token in a raw ffcalc JSON row value
previously raised Python's uncaught `ValueError` at integer conversion. The
same failure class could arise from caller-supplied mapping values and row
keys. XRAY now bounds numeric text before conversion and translates a
remaining conversion failure into `FormatIRError`. The parser does not coerce
an oversized value to zero, truncate it, or award a compatibility level.

Five regression cases cover raw JSON, ffcalc mapping value and row key,
Console mapping row key, and retained duplicate-key refusal. The focused
format IR/binary-boundary suite passed 52 tests. A bounded mutation pass of
600 fully rehashed GA100DMP/GA100PLN semantic inputs produced 488 controlled
refusals and 112 benign accepted variants, with no uncaught exception or
authorization award. A further 400 CMPGlitch mutations found no case where
unknown or absent default rows earned a complete decoded-state level, or a
mismatched raw/decoded record was accepted. Seeds were `0x170B2B3` and
`0xB2B3B4` respectively. These are finite offline parser tests, not a proof
that every malformed artifact or live hardware state is covered.
After the Phase 1 additions, the full offline Python suite passed **1,077
tests with five explicit skips** on this workstation. At that checkpoint, the
19-test exact-source
provenance gate separately passed with zero skips and a complete marker
registry. Neither result qualifies physical field semantics or a fuse write.
