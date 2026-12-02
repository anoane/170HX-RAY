# GA100 disassembly-register miner: reproducible evidence freeze (2026-11-23)

## Result

The offline miner is reproducible against three frozen textual disassemblies.
It parsed all three without error and emitted 127 findings plus three explicitly
rejected or unproved candidates.  Its exact machine-readable result and inputs
are retained in
[`ga100-disassembly-register-miner-2026-11-23/`](ga100-disassembly-register-miner-2026-11-23/).

| Input | Findings | Classification detail | Rejected/unproved |
|---|---:|---|---:|
| target CMP 1585 FWSEC | 90 | 84 direct Falcon literals; 6 proved indexed quarter-address chains | 1 |
| target CMP 1585 LS-UDE | 24 | 23 proved BAR0-window dereferences (21 reads, 2 writes); 1 literal without a proved dereference | 2 |
| development/integration PMU RISC-V | 13 | 10 `lui`/signed-`addi` reconstructions reaching a recognized read call; 3 reconstructed values without a proved consumer | 0 |

The FWSEC direct-literal total must not be read as “84 MMIO reads.”  It contains
46 address-plus-nearby-call candidates, 26 literals without a proved
dereference and 12 range-sentinel or membership candidates.  Only the six
quarter-address chains have their indexed construction locally proved.  The
PMU input is useful cross-build corroboration but is not evidence that the exact
production PMU on the four cards executes those routines.

## Recovered construction patterns

The frozen result independently reproduces the hand-audited patterns:

1. direct Falcon fuse-aperture literals in `0x00820000..0x00825fff`;
2. six Falcon `(quarter_literal + index) << 2` chains resolving to
   `0x820838`, `0x820a40`, `0x820d70`, `0x820970`, `0x820a40` and `0x822800`;
3. LS-UDE `0x14000000 + register` BAR0-window dereferences; and
4. RISC-V `lui` plus signed 12-bit `addi` reconstruction, including the
   important negative-low-immediate cases.

The miner intentionally keeps the isolated FWSEC `0x20830e` literal as a 90%
address candidate rather than inventing an add/shift chain.  It also rejects
the two LS-UDE `0x208000` ordinary-data uses.  These three retained negatives
are evidence that the broad `0x208xxx` pattern is not being promoted blindly.

No new register semantic was inferred solely from numerical proximity.  The
machine result agrees with the existing hand analysis; it automates recovery
and false-positive separation rather than replacing the descriptor/source and
control-flow checks in
[`ga100-firmware-en-sw-register-mining-2026-11-23.md`](ga100-firmware-en-sw-register-mining-2026-11-23.md).

## Confidence and limits

| Claim | Confidence | Basis / limit |
|---|---:|---|
| frozen input identity and result integrity | 100% | byte sizes plus SHA-256 ledger; native JSON embeds each input hash |
| six reported Falcon indexed-address constructions | 99% | local seed/add/shift dataflow and exact arithmetic |
| 23 reported LS-UDE BAR0-window dereferences | 99% | local address construction followed by 21 loads or 2 stores |
| 10 PMU synthesized addresses with recognized read calls | 99% as code references | exact `lui`/signed-`addi` arithmetic and local consumer; only 55% production-deployment relevance |
| field meaning of a descriptor-matched address | descriptor-dependent, not established by this miner | names require independent GA100 descriptor/source corroboration |
| runtime execution/reachability of any static site | unknown | no emulator, target trace or hardware execution was used |
| complete recovery of all GA100 register accesses | 0% | table-driven, relocated, interprocedural, opaque and raw-binary-only references remain blind spots |

This is a straight-line textual-disassembly analyzer.  It does not construct a
control-flow graph, propagate interprocedurally, recover relocation/table
entries, decode raw binaries, emulate firmware or prove hardware effects.  Its
confidence percentages describe the stated instruction/dataflow
classification, not end-to-end hardware semantics.

## Reproduction and validation

The copied reproducer and repository copy both passed all 20 focused tests.
The tests cover deterministic ordering/hashing, binary-input refusal, Falcon
direct and quarter-address cases, range/membership separation, register
clobbers, LS-UDE reads/writes, RISC-V signed-low reconstruction, false comment
matches and out-of-aperture negatives.

Run the commands in the bundle README.  `results.json` has SHA-256
`58ca856e335d7d3b6de9872877df0a205fe70364c92aeb0731757d3d3a93d8f9`.
Absolute input path strings are location-dependent; hashes, offsets,
classifications, findings and totals are the portable comparison surface.
