# 170HX-RAY candidate-planner adversarial validation — 2026-11-23

## Result

The workspace candidate planner has an independent, offline adversarial oracle at
`tools/tests/test_candidate_planner_adversarial.py`. The oracle does not import
`tools/170hx_candidate_plan.py` or either 170HX-RAY implementation. It reads the
emitted JSON, the hash-bound source captures, and the public-model evidence, then
reconstructs the relevant state with a separate implementation of the documented
GA100 FF and RIR grammars.

The tested output remains a **non-executable research artifact**. Passing these
tests does not establish electrical programmability, cold bootability, feature
sufficiency, silicon stability, official fuse-coordinate authority, or permission
to write OTP.

## Test command

From the workspace root:

```sh
python3 -m unittest tools/tests/test_candidate_planner_adversarial.py -v
```

The test fixture invokes the planner in a temporary directory with:

```sh
python3 tools/170hx_candidate_plan.py \
  --root . \
  --physical-dir research-evidence/170hx-ray-ai-ws-physical-2026-11-17 \
  --live research-evidence/170hx-ray-ai-ws-live-3.4.0-2026-11-23/level2-all-safe-exact.json \
  --output TEMP/candidate.json
```

The canonical harness intentionally lives under `tools/tests`, not inside either
shareable 170HX-RAY tree, because it depends on workspace-level captures and
research sources.

## Independently checked invariants

### Source and card binding

- Exact four-card set: `0000:01:00.0`, `0000:41:00.0`, `0000:82:00.0`, and
  `0000:c1:00.0`.
- Physical and live PCI identity tuples match the source artifacts for each BDF.
- Planner, selected decoder, live capture, each physical capture, both pinned
  public sources, the public-faithful audit, and its auditor are SHA-256 bound.
- Native MAIN and RIR attestations point to the corresponding physical artifact.
- The report states that BDF plus PCI identity is not cryptographic same-die
  authentication.

### Complete physical images and FF replay

- Each baseline contains exactly 512 MAIN words and eight RIR words.
- Packed little-endian hashes are recomputed from the words and compared with the
  report and source capture.
- MAIN and RIR words are byte-for-byte equal to their bound physical capture.
- The oracle independently derives `F` as one row after the last nonzero FF/spent
  word below `B`; it verifies `S=222`, `E=511`, `B`, the observed gap, the exact
  quarantine policy for row 487, and the distinction between physical `E` and
  live IFF `LAST=507`.
- FF records are replayed with independent last-record-wins logic. Reserved
  chains and the FF/IFF type bit are handled separately.

### Controller and current-state continuity

- Sixteen required controller/security/IFF registers have independently pinned
  GA100 addresses.
- Every current register is a successful `pure_read`, is marked required-stable,
  and has three identical pass values equal to the final value.
- Fourteen historical transaction entry and exit values are equal to each other
  and to the later live value. SBFE and secure-WDATA are explicitly current-only
  because the older ABI snapshot did not contain them.
- `IFF_RECORD.START/LAST`, inactive software IFF, inactive software override,
  MAIN routing, CRC `0x55`, and the current negative write-window result are all
  independently derived from raw values.
- The current `IFF_RECORD.START` must equal the physical decoder's `B`.

### Exact operations and every prefix

- Every operation consumes the next physical zero row from measured `F`, remains
  below `B`, avoids row 487, and is bound to an ordered stage contract.
- Each FF word is independently encoded as
  `(data << 16) | (block << 6) | chain`; the IFF bit must remain clear.
- Logical old/new continuity, set/clear accounting, targeted-bit masks,
  preservation of non-target/co-resident bits, evidence inventory, immediate
  readback requirements, and cold-latch requirements are checked.
- The complete 512-word proposed image is rebuilt from the baseline and operations
  rather than trusted from the report.
- The raw active-IFF region is identical at every final image; all `n+1` prefixes
  have recomputed full-image hashes, correct frontiers, exact selected-field
  values, correct device-ID consistency, and declared dependency risks.
- Missing effective FF blocks used as zero projections are inventoried for current
  and final fields and require an explicit blocker; they are not promoted to an
  authoritative decoder result.

### Target and model separation

- Disable targets must be subsets of current disable masks and retain every
  observed defect bit.
- Identity targets are exactly `0x20b5` and use a separate identity model.
- Exact field and PCIe-bit inventories are pinned for all ten profiles. In
  particular, isolated PCIe models cannot silently absorb device-ID operations,
  and the identity-only model cannot absorb PCIe gates.
- Public-corrected, specimen-derived, best-evidence, comparison, faithful-public,
  and recovery model types remain explicit. Comparison output is non-merging and
  preserves all per-model disagreements.
- Repeatable `--profile` selection is exact and order-preserving; duplicate profile
  arguments fail closed.

### RIR, recovery, and capacity

- The independent RIR decoder uses eight 32-bit rows, two linear 16-bit entries
  per row, address in bits 15:2, forced data in bit 1, and enable in bit 0.
- Effective repairs, duplicate-address groups, replay availability, and whether a
  repair points into the fuseless interval are independently recomputed.
- Every profile preserves the exact eight-word RIR image and hash.
- Append-only recovery has exactly one logical restoration record per changed
  chain/block, uses fresh zero rows, avoids quarantine and IFF, restores the
  specimen baseline value, and maintains the additional eight-row margin.
- Recovery is explicitly typed as a hypothetical append-only logical restoration,
  never as erasure or guaranteed recovery.

### Card-specific ceiling calculations

- GPC and per-GPC TPC defect masks are independently converted to TPC and SM
  ceilings (`2 SM/TPC`).
- FBP defect masks are independently converted to usable FBP and HBM ceilings
  (`8 GiB/FBP`).
- NVLink global-group and SYS_PIPE projections are recalculated without treating
  them as proof of feature bring-up.

## Adversarial failure injections

The suite re-signs mutated reports, so a failure cannot be attributed only to the
top-level self-digest. It proves rejection of:

- a wrong FF word;
- a forged prefix hash;
- a forged complete image with a recomputed image hash;
- recovery allocation into quarantine;
- allocation at the IFF boundary;
- swapped physical-card bindings;
- a stale live-capture source hash;
- a forged controller-context value;
- a false positive write-window claim; and
- PCIe/device-identity model conflation.

It also invokes the planner on mutated source inputs and proves fail-closed
behavior for:

- a modified native physical row;
- stale physical/live PCI identity pairing;
- an unstable required direct-option register;
- a stable but historically different `IFF_RECORD` value;
- non-pure access metadata on a required controller register;
- duplicate JSON object keys; and
- duplicate `--profile` selection.

## Gaps found and closed during this validation

The iterative audit caused the planner/report contract to add or tighten:

- mandatory nonempty decoder version binding;
- duplicate-key rejection for every evidence JSON loader;
- pinned public-source and faithful-audit/tool lineage hashes;
- complete per-operation evidence, verification, prefix, and recovery contracts;
- workspace-relative report paths;
- explicit reporting and blocking of implicit-zero field projections;
- same-session recapture as a mandatory blocker for the historical gap;
- a complete design-only preflight, per-record, cleanup, cold-latch, and feature
  validation lifecycle;
- stable live controller/security/IFF context and exact historical-entry
  crosschecks;
- explicit model/recovery/comparison typing;
- exact RIR preservation and replay proof; and
- selectable, order-preserving profile generation.

## What the tests cannot confirm

1. The field coordinates are evidence-backed hypotheses, not an official GA100
   descriptor. Duplicating them in an independent oracle detects implementation
   drift; it does not create new silicon authority.
2. Historical physical and later live captures have no unique-die cryptographic
   binding. Exact PCI identity and context continuity are corroboration only.
3. No same-session post-glitch complete MAIN/RIR capture exists yet. Every profile
   therefore remains blocked before execution review.
4. No physical burn, voltage-glitch window, controller-preparation sequence,
   partial-pulse behavior, cold boot, VBIOS transition, or hardware recovery path
   is exercised by this suite.
5. Defect masks bound a topology ceiling. They do not prove that every projected
   HBM partition, SM, PCIe mode, or NVLink group is stable or firmware-usable.
6. The candidate planner has no MMIO backend or controller-write primitive. These
   tests must not be interpreted as validation of a future writer.

## Final reproducibility record

Frozen version: 170HX-RAY `3.4.0`.

SHA-256 bindings:

| Artifact | SHA-256 |
|---|---|
| `tools/170hx_candidate_plan.py` | `2aaabe61e5cda08eefea08d8500e78efdfcad955c40e7407c92a4fdd37049682` |
| `tools/tests/test_candidate_planner_adversarial.py` | `6b1d89d222f06f6fc4b89bac1bf25e33f04a82b70e6a4c470d4ac1f2a16b5415` |
| `tools/tests/test_candidate_planner_same_capture.py` | `66665a7f1a00aa70bda3505e271b23138a00d814f91823de548710020a6a2b92` |
| `research-evidence/170hx-ray-specimen-plans-2026-11-23.json` | `4fc7f9766a66049e0d8c82bf637de1dd8f4a3bc81d75826598b867c728934985` |
| `research-evidence/170hx-ray-specimen-plans-exact-current-level3-2026-11-23.json` | `d2a163eed2f9f341ba97d19ba329ebe95850afc8b6b4d0c244169273b39f5f1f` |
| exact 3.4.0 four-card Level-2 capture | `55b150f0c2e80ab60d401ef39a8a76e343007a7ee864a9c8331e13f067d889b4` |
| normal `170HX-RAY.py` | `8c9c40f4766ea0d82093f8b51312952272a0fd8c6878aa4b0f5a90acce6d35ac` |
| sanitized `170HX-RAY.py` | `4b9326e50d47ff47c594ab3189c0d5b653d48a677d19b03b4d2f8404480153d0` |
| public-faithful audit JSON | `a57bcb6ece059c126ff4c1dfe379f6fc42d492e9779d894d78ee7322ff1bd55e` |
| public-source auditor | `b40080ee701eecc820195fa53979affb5ba2575d05dc764505b2bd68623cfded` |

Final results:

- Python 3.14: candidate-planner adversarial suite **11/11 PASS**.
- Python 3.15: candidate-planner adversarial suite **11/11 PASS**.
- Python 3.14 and 3.15: same-capture candidate suite **9/9 PASS** on each.
- Python 3.14 and 3.15: normal 170HX-RAY unit suite **52/52 PASS** on each
  interpreter.
- Python 3.14 and 3.15: sanitized 170HX-RAY unit suite **50/50 PASS** on each
  interpreter.
- Normal and sanitized built-in `self-test`: **PASS** on both interpreters.
- Normal/sanitized behavioral parity probe: **PASS** for version, dump-format
  profiles, 1,091 operational register definitions, 30 logical-field definitions,
  and decode semantics on one real 512-row MAIN plus eight-row RIR specimen
  (`266` FF records and `13` IFF records).
- Sanitized forbidden-reference scan: **PASS**.

The committed candidate artifact was regenerated after the 3.4.0 freeze and is
itself one of the 11 oracle test cases; a stale committed artifact therefore fails
the suite even if a freshly generated temporary artifact passes.
