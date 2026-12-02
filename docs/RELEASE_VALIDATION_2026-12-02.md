<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# 170HX-XRAY 4.5.0 pre-glitch public-source validation — 2026-12-02

This is the controlling validation ledger for the sanitized public-source
post-roadmap candidate. It supersedes the 2026-11-28 software-count and
source-identity claims where the tree changed. The older ledger and retained
four-card report remain dated evidence; the report itself is not redistributed
and was not relabeled as a new acquisition.

No validation in this ledger glitched a GPU, loaded an XRAY module on a GPU
host, opened a GPU BAR, issued MMIO, changed a power limit, flashed a VBIOS,
asserted a programming source or issued an OTP command.

## Upstream snapshot

The requested public heads were fetched or clean-cloned, studied
adversarially, and rechecked with `git ls-remote` at
`2026-12-02T12:44:31Z`:

| Source | Exact HEAD validated |
|---|---|
| `sayhellotojungle/cmp170hx-ffcalc` | `2a438ba1a09ea310453a2f92233aabcc57a1c7e8` |
| `dalzyu/pico-ga100vfi` | `f342d996c02b63a09430febb7a725c271ef13591` |
| `portz3r0/pico-ga100vfi-console` | `2a07acca721723a2a29f0f014e54d250db41a9ee` |
| JRex286 fuse gist | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| `scrameta/cmpunlocker_fused` | `8d28f2f88abd8a8c1f8a83958a314b709c5e05ad` |

`allspark.md`, `feedback1.txt`, `feedback2.txt` and
`RUNBOOK_CORRECTION_2026-11-28.md` were reread in full. Exact dispositions,
including the console's force-rewritten history and the rejected claims, are
in `UPSTREAM_RECONCILIATION_2026-12-02.md`.

## Runtime matrix

Every run used `PYTHONDONTWRITEBYTECODE=1`. The Linux 3.9 run used the official
`python:3.9-slim` image at digest
`sha256:2d97f6910b16bd338d3060f261f53f144965f755599aab1acda1e13cf1731b1b`,
with Git and pinned `cryptography==50.0.2` installed in the container.

| Validation context | CPython 3.15.2 | CPython 3.14.8 | CPython 3.9.25 clean container |
|---|---:|---:|---:|
| Fresh recursive public clone | 576 pass, 73 explicit fixture/platform skips | 576 pass, 73 explicit fixture/platform skips | 577 pass, 72 explicit fixture/environment skips |
| Fixture-enriched release-audit workspace | 644 pass, 5 platform/fixture skips | 644 pass, 5 platform/fixture skips | not used |

Every complete discovery found the same 649 tests. The **fresh recursive public
clone** is the controlling release result. Its explicit skips are tests whose
raw hardware bundles, sibling edition, third-party producer checkouts or
retained irreversible-manifest fixtures are deliberately outside the public
tree; the macOS runs additionally skip Linux-only C/memfd probes. The clean
Linux 3.9 container mounts that public clone read-only and runs the applicable
Linux probes, producing one more pass and one fewer skip. The enriched
workspace result is supplementary evidence only: the indexed source is the
same, but tests discover separately retained evidence and sibling public-tool
checkouts outside the repository. It must not be described as a standalone
public-clone result.

No missing fixture is converted to a pass. Public decoder tests use
self-contained synthetic FF/IFF/RIR/topology images and do not require a
parent workspace. The provenance boundary passes 3/3.

The public edition passes:

- `tools/update_unlock_plan_contract.py --check`;
- the 28-check `170HX-XRAY.py self-test`;
- complete unittest discovery rather than a hand-selected subset;
- Ruff critical rules, first-party Pylint errors-only and Bandit high-severity
  gates; and
- whitespace and normal/sanitized parity checks.

The public registry audit exactly matches 1,109 catalogued addresses and 1,084
kernel-safe reads. It reports the distinction between direct catalog authority
and specimen-scoped structural plannability in machine-readable form.

## Ordered roadmap result

| Phase | Validated software result | Still not established |
|---:|---|---|
| 1. Format/plan compatibility | Strict GA100DMP/GA100PLN verification, signed-plan byte authentication, typed RCHK adjacency, console codecs, Danylo bundle closure and B0–B4/P compatibility/replay for the available corpus | Promised correction-author native DMP/PLN/key artifacts and every cross-producer physical target fixture |
| 2. Authenticated native plans | Detached two-role Ed25519 approvals, revocation/expiry/rollback policy, exact identity/tool/waveform/image binding, typed v2 planes and v1/v2 capsule bridges | Kernel trust-policy/v2 semantic consumption, persistent highest-seen epoch and HSM deployment |
| 3. Kernel boundary | Sealed UAPI, parser/model primitives, identity/generation/D0/BAR fault model, no generic coordinate writer, and hardware-inert admission of fully sealed capsule/signature memfds through strict byte/hash/parser checks to `CAPSULE_LOADED` only; the module-loaded misc-device path passed in a GPU-free QEMU guest | Kernel signature/trust-policy verification, PCI ownership, BAR mapping, persistent journal, command backend, electrical interlocks, and any mutating ioctl execution |
| 4. Glitch bench | Hardware-inert Pico 2/Pico/ESP32/PMBus profiles, fixed/adaptive/reset-overlap compilation, telemetry/transcript integrity and stop replay; a separate DSOV qualification schema and evaluator require a bound held-state double capture and keep `successful_glitch` distinct from `eligible_to_burn` | Live serial/GPIO/I2C/PMBus transport, firmware flashing, an authentic held state and measured pulse qualification |
| 5. Typed planes | Separate complete-image-bound FF, FPF, IFF, SW-IFF and RIR-review grammars with independent replay and reserves; the SW-IFF sandbox models save/apply/readback/restore, chained transcripts and deterministic recovery faults without exposing a live mutation surface | Qualified physical executors; live SW-IFF transport and reset behavior; RIR polarity/precedence/recovery evidence |
| 6. Planner coverage | One non-skippable five-stage model for all 22 requested feature families | Unknown coordinates and unproved recipes remain review-only |
| 7. Multi-epoch routes | Signed retain-20c2/convert-20b5 state machines, exact cold rebases, validation gates, VBIOS/SPI bindings | Physical epoch execution, power removal, flash and EFI/driver continuation |
| 8. Functional validation | Content-closed validator for HBM, SM operation classes, PCIe/P2P/GDS/NVLink, MIG/media/ECC, power/clock/thermal, stability and cold boots | The workloads and measurements themselves |
| 9. Operational UX | Authenticated loopback-only API/web foundation, private history, preflight/recovery guidance, VBIOS inventory and closed support bundles; immutable offline admission independently checks candidate-plan envelopes and complete full-report trees, while the API remains list-only and grants no authority | Hardware controls, plan/report generation or promotion, adapter/driver/power/flash execution |
| 10. Physical evidence | Machine-checkable, content-closed intake for eight campaigns: held-2080, converted-20b5, electrical, power-loss, FF/FPF/IFF cold recovery, feature A/B, NVLink routing and independent reproduction | Every real specimen, measurement, recovery run and independent reproduction named by those campaigns |

The phrase “implemented” in phases 1–9 means the stated offline contract or
foundation exists and is tested. It does not mean that the open right-hand
column was waived.

## Kernel and security gates

The final Debian arm64 rerun against `6.12.118+deb13-arm64` headers passed GCC
14.2.0 and Clang/LLVM 19.1.7 `W=1 KCFLAGS=-Werror` builds for the normal
modules, sealed contract and KUnit objects; all host ABI/model probes passed.
The exact Linux v6.12 clang-format policy passes every first-party kernel C and
header file. See `STATIC_AND_KERNEL_VALIDATION_2026-12-02.md` for exact tools,
qualified Semgrep results, type-checking boundary, dependency audit and
module-symbol audit. A separate boot of the same kernel in an isolated QEMU
guest loaded the optional contract module and passed its hardware-inert live
ioctl/memfd probe; see `KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md`.

## Package and publication boundary

Root package counts and manifest digests are recorded only in each edition's
`RELEASE_HASHES.md`, which is excluded from its `SHA256SUMS` to avoid
self-reference. `SHA256SUMS` also excludes itself. Every other admitted regular
file is covered after cache cleanup and freeze.

This public candidate retains the pinned `anoane/archbench` mode-`160000`
gitlink and `.gitmodules`; ArchBench bytes are outside the parent package
manifest and are bound separately by URL, commit, tree, modes and the 104-file
tracked-content manifest. The final pin is
`4bf8a70e3885030881c4d6bafaa11d0af416698a` (tree
`69f471fdf58f14c52620d773dcb67ebc82d9e051`); its launcher disables bytecode
before importing local modules, and plain `./bench selftest` passes 134/134
without leaving ignored cache files in the initialized submodule. The
repository omits raw card reports and raw
third-party plan fixtures, retains the hash-only source-lineage fallback, and
publishes only the separately sanitized Markdown archive under `R&D/`.

## Authority boundary

```text
signature valid
  != semantically correct
  != independently reviewed
  != policy-authorized intent
  != exact-current execution-eligible
  != physically validated
```

The kernel contract can admit immutable capsule/signature bytes only to
`CAPSULE_LOADED`; it sets no cryptographic, semantic, approval, authorization,
or execution verdict. Preflight, recovery, attestation, and execution requests
return `EOPNOTSUPP`. Malformed or unreadable requests can fail earlier with
typed errors. No passing test or valid signature in this ledger changes that
boundary or supplies a safe fuse recipe.
