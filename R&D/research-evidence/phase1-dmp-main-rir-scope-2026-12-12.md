<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GA100DMP and GA100PLN MAIN binding does not bind RIR

**Date:** 2026-12-12. **Scope:** read-only binary compatibility and report
semantics; no GPU or irreversible command was used.

The retained GA100DMP v2 grammar captures two 512-row MAIN passes and a
MAIN-derived `IDV2`, but has no native `RIR0`/`RIR1` member. The older v1
grammar includes two raw RIR passes and an `IDV1` whose digest algorithm
remains unverified. GA100PLN v2 binds a complete MAIN `BASE` to `IDV2` and
replays its ordered `STEP` list to a MAIN `POST`; it contains no RIR baseline
or effective RIR-corrected image. A retained dated producer-format audit
describes the source layout, but that audit was later removed from the
upstream public tree and is not republished here. The original
correction-author DMP/PLN/key pair is still absent from the bounded public
corpus, so this is a grammar and synthetic-test finding, not a native
artifact verification.

Previously, `bind_ga100dmp_to_ga100pln()` returned
`roundtrip_level=B4-input-binding` after MAIN equality and historical
register-condition comparisons. That label did not say that RIR was absent
from the native v2 capture. It could be read as a complete effective fuse
state match. The importer now reports `rir_capture_status=NOT_CAPTURED` for
v2 and `TWO_EQUAL_RAW_PASSES` for a v1 pair. Both explicitly set
`rir_effective_state_verified=false`. The binding grade is now
`B4-MAIN-image-input-binding`, with a `binding_scope` object stating that
the plan has no RIR base and effective RIR-corrected state is unbound.
An otherwise valid signed synthetic plan that omits an adjacent protected
`RCHK` column now receives only `P-MAIN-image-input-binding`. Its exact MAIN
match and valid signature remain reported, while typed MAIN plan binding is
explicitly incomplete. This closes a separate false `B4` label for an
unexplained protected-column relationship.

The positive synthetic signed-plan test still proves exact MAIN/BASE equality
and masked historical register comparisons. Negative tests still reject
wrong IDV2 or MAIN images. Focused GA100 artifact and adversarial tests
passed. No parser acceptance, signature rule, feature meaning or write
authority changed. A complete current physical state still needs a same-die
RIR capture, its interpretation, and a live held-state check before any
execution claim.
