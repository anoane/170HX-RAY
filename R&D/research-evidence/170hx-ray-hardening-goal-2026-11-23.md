# 170HX-RAY hardening and GA100 fuse-planning goal

> **Historical queue freeze.** This table records the first 3.4-era closure
> pass and is retained so its evidence decisions remain auditable. The active
> successor goal is the 3.6.1 promotion campaign summarized in
> [`170hx-ray-3.6.1-validation-2026-11-23.md`](170hx-ray-3.6.1-validation-2026-11-23.md).
> Current results include an exact four-card 3.6.1 Level-3/full-dump campaign,
> CPython 3.9/3.14/3.15 execution, and a narrow sealed-v2 userspace append
> backend. They do not retroactively turn absent `20b5`/held-`2080` specimens,
> an electrical OTP pulse, instrumented-kernel coverage, or a cold unlock into
> completed tests.

Date opened: 2026-11-23 (Europe/Rome)  
Status: frozen predecessor; superseded for current status by the 3.6.1 validation record  
Execution boundary at this freeze: observation, offline analysis, planning,
disassembly and controlled emulation. The later v2 implementation is host-tested
but has not received a live execution receipt or performed a fuse pulse.

## Working rule

Items are closed one at a time only after all applicable gates pass:

1. the original failure or uncertainty is reproduced;
2. direct and independent evidence is recorded with exact hashes/offsets/lines;
3. normal and sanitized implementations are kept operationally equivalent;
4. positive, negative, malformed and regression tests pass;
5. live-hardware claims are separated from synthetic/offline claims;
6. remaining assumptions receive an explicit confidence and blocker;
7. documentation and retained validation artifacts are updated.

## Ordered work queue

| ID | Item | State | Closure evidence required |
|---|---|---|---|
| FMT-01 | Reject duplicate numeric row aliases in JSON mappings | complete | Deterministic alias/property tests in both editions; see format-hardening report |
| FMT-02 | Make indexed-text strictness explicit and reject trailing garbage | complete | Strict whole-line grammar plus narrow explicit-log tolerance tests |
| FMT-03 | Reject empty or malformed embedded RIR passes with `AuditError` | complete | Controlled-error regression and malformed RIR corpus |
| FMT-04 | Reject ambiguous JSON objects containing multiple row sources | complete | Ambiguity rejection plus intentional portable-redundancy equality gate |
| FMT-05 | Preserve or explicitly reject ffcalc `option_words` semantics | complete | Known and unknown option words round-trip with explicit loss keys |
| FMT-06 | Separate Danylo shape recognition from integrity/conformance | complete | MAIN/RIR content-digest gate; projection remains explicitly nonconformant |
| FMT-07 | Exhaustive import/export cross-product and malformed corpus | complete for declared outputs | Eight output formats re-imported; deterministic parser properties and real fixtures pass |
| ATT-01 | Re-attest source artifacts and strengthen plan/apply bindings | complete for retained inputs | Source/capture/tool hashes, duplicate-key rejection and re-signed semantic-tamper tests pass; captures remain unsigned and BDF is not unique-die authentication |
| REG-01 | Generate per-address provenance for the full registry | complete with disclosed unknowns | 1,091-row registry-audit v2; 461 entries retain missing interpretation confidence |
| REG-02 | Cross-check every Python/kernel offset and safety class | complete for current allowlist | Python/kernel 1,066/1,066 equality; 736 direct-header address matches; no expansion by evidence alone |
| REG-03 | Audit every available bitfield, width, mask and alias | complete for selected direct header | 80/112 curated fields confirmed, zero conflicts, 32 outside selected header remain explicit |
| ABI-01 | Exercise every ABI structure/ioctl and error path | complete offline/current-kernel compile | ABI/access tests and ai-ws kernel build pass; runtime fault injection remains ACC-04/TEST-03 |
| ACC-01 | Exact-current Level 1 and all metadata permutations | complete for no-driver-query path; driver-query matrix partial | Exact metadata-only artifact plus every access-name/no-backend fallback tests; optional RM/NVML effects remain outside userspace proof |
| ACC-02 | Exact-current Level 2 on every backend | ray-helper complete; legacy backends blocked | Exact 3.4.0 four-card all-safe run is coherent with 13,080 reads/zero writes; current sysfs/gpcprobe parity not rerun |
| ACC-03 | Exact-current Level 3 MAIN/RIR | complete for four installed `20c2` cards | Exclusive unbound `core` captures repeated twice/card; complete coherent MAIN/RIR, checked restoration, zero OTP commands; byte-identical to the independent 2026-11-17 images |
| ACC-04 | Level-3 fault injection and concurrency | exclusive-open/lifetime pass; controller faults unverified | Second root open returns EBUSY and open fd pins module; timeout, signal, detach, restore, poison and transaction races not run |
| ID-01 | Add and validate read-only `20b5` post-conversion support | static complete; live blocked | Level-2/read attestation plus default-off controller gate tested; no converted specimen available |
| ID-02 | Validate `2080` glitch-state behavior | live blocked | Static identity/read gates pass; no real 2080 specimen exists in the retained session |
| DEC-01 | Revalidate FF `F/B/gap` format and replay | complete for retained evidence | Direct-source tests, randomized differential and all four complete captures pass; S/E descriptor authority remains absent |
| DEC-02 | Revalidate IFF opcodes, spaces, ordering, CRC and frontier | complete for documented grammar | Opcode/length/order/space malformed corpus and four captures pass; malformed-silicon behavior remains unknown |
| DEC-03 | Revalidate RIR encoding, duplicate precedence and reuse | linear format complete; precedence/reuse blocked | Exhaustive 14-bit linear round-trip and four captures pass; duplicate/general programming semantics unresolved |
| DEC-04 | Revalidate `S`, `E`, capacity and topology calculations | complete as empirical model | Per-card partitions and corrected TPC formula pass 32/32; official S/E and nonrestricted TPC control states remain unknown |
| PLAN-01 | Inventory and reproduce every public fuse plan | complete for retained public corpus | Four histories normalized; every distinct retained offline planner executed on four cards; decoder-only corpus classified separately; 16 assertions and 12 tests pass |
| PLAN-02 | Correct each public plan using validated semantics | complete offline for CMPGlitch/Danylo models | Corrected-intent variants emitted and oracle-checked; no electrical authority follows |
| PLAN-03 | Implement RAY best-evidence specimen-specific plans | complete offline | Four cards × ten profiles, complete images/prefixes/recovery emitted; all remain non-executable |
| PLAN-04 | Support multiple plan types and comparisons | complete offline | Faithful, corrected, specimen, RAY-best, comparison and recovery types remain separate |
| PLAN-05 | Build post-operation validation lifecycle | complete as design; hardware untested | Preflight/per-record/cleanup/cold/feature gates emitted; no operation executed |
| FW-01 | Hash and classify every firmware artifact | complete for bounded bundle | 470-artifact scan and manifest/source map pass; scope is not every NVIDIA artifact ever produced |
| FW-02 | Recover code/data boundaries and symbols | complete where containers/state establish them | Exact target FWSEC and LS-UDE tables analyzed; opaque/authenticated stages remain explicit |
| FW-03 | Trace DSOV reads, predicates and consumers | complete bounded static trace | Condition 147 and GA100 SEC2 dispatch corrected; computed/table consumers remain possible |
| FW-04 | Trace complete boot chain through VBIOS/SEC2/GSP/PMU/FB | complete as bounded stage map | Known handoffs and skipped GA100 FRTS path recorded; missing decrypted/entry state remains explicit |
| FW-05 | Controlled emulation of established routines | methodologically blocked | Entry/base/DMEM/MMIO/auth/mailbox/reset state insufficient; invented-state emulation rejected |
| TEST-01 | Standalone unit/property/fuzz suite | complete for declared corpus | 43/41 package tests, 11 historical/cross-date and nine same-capture candidate oracles, plus deterministic properties/malformed corpus pass |
| TEST-02 | Python 3.9 through current-version runtime matrix | 3.14/3.15 complete; 3.9 runtime unavailable | 3.9 grammar/API gate passes, but no real 3.9 execution claim |
| TEST-03 | Kernel sanitizers, fault injection and stress | blocked / unverified | Normal and W=1 current-kernel builds pass; KASAN/KCSAN/lockdep and stress not run |
| REL-01 | Synchronize normal/sanitized release and evidence | complete for 3.4.0 | Semantic parity, forbidden-name scan, exact manifests, links and controlling validation report pass |

## Fuse-plan model contract

Every future non-empty plan must identify its model type and must contain:

- exact source artifact hashes and per-card identity;
- complete, independently attested old physical MAIN/RIR/IFF state;
- complete proposed physical image and all semantic projections;
- every `0 -> 1` transition and proof that no `1 -> 0` transition is assumed;
- FF ordering, active-IFF effects, RIR corrections and final-capacity rescan;
- every interruption prefix and whether it remains bootable/recoverable;
- recovery reserve and alternative placement analysis;
- controller preparation, programming, verification, cleanup and cold-boot checks;
- required hardware/firmware feature validation after the change;
- confidence and source for every field used; and
- `executable=false` until an independently reviewed executor and an explicit later
  authorization exist.

Public plans will be represented faithfully first, even when wrong. Corrections and the
new RAY model will be separate artifacts so provenance is never rewritten.

## Firmware-analysis contract

Static matches alone are leads, not proof. A DSOV claim must distinguish:

- literal string/symbol matches;
- direct MMIO/fuse-address references;
- data-flow into a predicate;
- control-flow gating of override, boot, security or floorsweep behavior;
- stage-to-stage propagation; and
- behavior confirmed by emulation or hardware observation.

Encrypted, compressed, signed, relocated or architecture-unknown blobs remain explicitly
unresolved until their transformation and load address are established.

## 2026-11-23 closure snapshot

The controlling validation record is now
[`170hx-ray-3.6.1-validation-2026-11-23.md`](170hx-ray-3.6.1-validation-2026-11-23.md).
The former final record,
[`170hx-ray-final-release-audit-2026-11-23.md`](170hx-ray-final-release-audit-2026-11-23.md),
is retained as a frozen predecessor.
The earlier
[`170hx-ray-3.4.0-validation-2026-11-23.md`](170hx-ray-3.4.0-validation-2026-11-23.md)
is retained as the pre-Level-3/full-dump freeze.
Supporting workstream records are the format, registry/access, decoder,
candidate-planner and firmware/DSOV reports dated 2026-11-23.

PLAN-01, ACC-03 and REL-01 were closed for the retained corpus and the then-current
`20c2` 3.4.0 release. The 3.6.1 successor repeats and extends those gates; consult
its validation matrix rather than treating this historical table as current.
