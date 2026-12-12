<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Retained functional-evidence audit (12 December 2026)

This summarizes an offline audit of retained report bundles and Discord
claims. Its machine audit JSON has SHA-256
`4921adb0ed9aa1464fd8226f6af8cf633fd616b6367740366fc4ee5d86759aaa`.
The private raw bundles are excluded from this public Markdown archive.
Artifact inventory/hash checks establish file continuity, not that a
claimed feature works or a projected unlock is safe.

Two distinct four-card `20c2` batches acquired on 4 December each had four
successful 512-row MAIN controller captures. All eight cards reported 8 GiB
and 70 CUDA-visible SMs at capture time. XRAY's model projected 80 GiB on
each, with per-card SM counts 108, 110, 110, 128 and 124, 108, 128, 126.
Those are **topology predictions**, not 80-GiB address tests, per-SM health
results or permanent post-cold unlocks. The two batch inventories contained
2,123 and 487 verified files, respectively, with no unmatched entries in
the archived inventory comparison.

A separate November four-card report had 64-GiB CUDA-visible memory and 74
visible SMs per card under a 150-W power cap. The audit recorded multiple
benchmark and P2P results, but it does not turn them into proof that every
memory address, newly enabled SM, media engine or ECC domain functions after
an A100 conversion. A prior four-card media diagnostic recorded zero decoded
frames in its attempts. Decoder visibility and handles should therefore
remain distinct from verified workload output.

Reported external finished-card outcomes, CiMP release claims and wiki
summaries are graded separately in the [runbook](../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md).
They cannot be substituted for exact same-die before/immediate-after/cold
MAIN/RIR/shadow captures and targeted functional tests.
