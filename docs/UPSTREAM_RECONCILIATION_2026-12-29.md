<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# 29 December upstream reconciliation

The [exact-ref audit](../R&D/research-evidence/upstream-refresh-2026-12-29.md)
found two advances among 45 tracked Git refs and one among nine priority
refs. Only [CiMP `00ae163`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/commit/00ae163296bfd2f23e58e493fc73ee523fb99a0b)
affects an XRAY workflow. The other advance is Anemone inference serving.
dalzyu Pico, portz3r0 console, ffcalc, ga100-ff-tools, Zagitta, gpcprobe and
the other tracked source tips are unchanged.

CiMP's new commit changes **no 8 GB fuse map, burner or firmware**. It adds
interrupted-burn warnings and a 10 GB column-pair completion diagnostic. XRAY
keeps uncertainty fail-closed, preserves the journal and calls for independent
review before a controlled cold recovery. Its 10 GB review refuses a missing
or incomplete raw image rather than reporting primary/redundant parity. The source's
short-image parity shortcut and warning-only cold-cycle path are not imported.

The source delta does not establish a new VRM mapping, waveform, OTP sequence,
ECC correction result or general A100 conversion proof. Existing author
outcomes retain their author-reported status. XRAY's source-derived review
does not make any plan executable or physically validated.
