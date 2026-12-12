<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GA100DMP v1 extension cannot claim v2 plan binding

**Date:** 2026-12-12. **Scope:** read-only binary compatibility; synthetic
artifact only. No GPU or programming command was run.

The retained [original-format account](https://github.com/portz3r0/pico-ga100vfi-console/blob/e9e9a33c8b3515563959f7239a0df2a1a3b6eef3/evidence/60-gpu2-burn-truth.md)
describes GA100DMP v1 with RIR0/RIR1 and an RIR-bound IDV1, while v2 contains
the MAIN-derived IDV2 used by GA100PLN v2. The original collector and signed
native artifacts are absent from this public tree; the v1 IDV1 digest formula
has not been independently established. The local source-gap record is
[phase1-ga100dmp-original-source-gap-2026-12-10.md](phase1-ga100dmp-original-source-gap-2026-12-10.md).

The DMP parser deliberately preserves unknown extension frames. Before this
fix, a synthetic v1 capture with equal MAIN and RIR passes plus an extra,
correctly computed IDV2 frame was accepted by the v2 DMP-to-PLN binder. It
earned `B4-MAIN-image-input-binding` for a signed synthetic plan even though
the dump was still a version-1 container. That was a format-version promotion
through an extension field, not evidence that the v1 collector produced the
native v2 capture contract. The regression failed before the binder change.

The binder now requires DMP version 2 before awarding either plan-binding
grade. The same v1+IDV2 artifact remains parseable and byte-preservable at
`B0` for inspection, with its equal raw RIR passes retained. The parser labels
its computed digest `idv2_format_role=V1_EXTENSION_ONLY`. This gate does
not establish v2 die identity, effective RIR state, live conditions, plan
correctness, authorization, or electrical safety.

Verification: `python3 -m unittest tests.test_ga100_artifacts
tests.test_ga100_binary_adversarial tests.test_ga100_binary_boundaries
tests.test_ga100_rchk_extra_boundary tests.test_ga100_binary_integrity_sweep`
passed 47 tests after the change; the new regression specifically reproduced
the prior acceptance before the change. `git diff --check` and Python compile
checks passed.
