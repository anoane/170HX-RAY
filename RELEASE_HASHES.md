<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# 170HX-XRAY 4.4.0 post-roadmap public-source identity

Release date: 2026-12-02 (Europe/Rome)

This ledger identifies the clean public-source update. It adds the post-roadmap
offline contracts, tests, hardware-inert sealed-capsule admission boundary and
the public-safe Markdown R&D archive. It contains no generated card report,
raw/private evidence, cache, bytecode, build product or macOS metadata.

This file and root `SHA256SUMS` are excluded from that manifest to avoid
self-reference. Every other regular indexed parent-repository file is covered.
The pinned ArchBench gitlink is the only non-regular indexed object.

## Version set

| Component | Version / contract |
|---|---|
| XRAY frontend | 4.4.0 |
| Full-report orchestrator | 0.8.0 |
| Diagnostics orchestrator | 2.0.0 |
| Temperature probe | 1.7.0 |
| Controller helper | 4.2.0 / native LP64 UAPI ABI 6 |
| Thermal helper | 1.5.1 / native LP64 UAPI ABI 5 |
| Candidate planner | 0.6.0 |
| VFI manifest compiler | 0.6.0 / sealed manifest v3 |
| Full-release bundler | 0.6.0 / bundle schema v2 |
| Experimental userspace append backend | 1.1.0 / sealed manifest v3 only |
| Hardware-inert OTP oracle | 0.2.0 |
| Kernel sealed-capsule contract | UAPI ABI 1; admission only |
| ArchBench submodule | 0.2.0 at `6209b36e3c40a5a964842194c4851bdcdf79bcff` |

## Package seal

| Indexed regular files | Manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 293 | 291 | 1 | `c0c20c765c30790614ffe6fa7052a376f60f14126e7c74ed7f105ddb5ae3d4da` |

All 291 entries pass `shasum -a 256 -c SHA256SUMS`. The indexed tree has 294
paths: 281 mode-`100644` files, 12 mode-`100755` files and one mode-`160000`
gitlink. No indexed symlink is present.

The public R&D archive contains 152 Markdown documents plus its own checksum
file. Its 152-entry manifest passes and has SHA-256
`2c4889c56f7644f1f5af80cf4aa3f56b3df0648859c0a74b81b1da03837e6269`.
The archive contains the consolidated runbook, 27 current project/design
documents, four core notes and 118 research/evidence documents. A broad text
scan finds zero occurrence of the prohibited private-source name or its short
form, private source file/class tokens, absolute user paths or common secret
patterns. Raw dumps, binaries, reports and source mirrors are excluded;
historical links to them are explicitly archival provenance citations.

## Runtime and contract validation

Every complete discovery run found the same 580 tests:

| Runtime | Result |
|---|---:|
| CPython 3.15.2 | 577 pass, 3 platform/fixture skips |
| CPython 3.14.8 | 577 pass, 3 platform/fixture skips |
| CPython 3.9.25, clean read-only `python:3.9-slim` container | 509 pass, 71 explicit fixture/environment skips |

The Linux image was `python@sha256:2d97f6910b16bd338d3060f261f53f144965f755599aab1acda1e13cf1731b1b`
with Git and pinned `cryptography==50.0.2`. The clean container had no sibling
research tree, raw card fixtures, compiler or retained irreversible manifests;
those absences remain explicit skips rather than passes. Public decoder tests
use self-contained synthetic FF/IFF/RIR/topology images.

The following also pass:

- the generated `UNLOCK_PLAN.md` contract check;
- the 28-check frontend self-test;
- the hash-only public-plan provenance boundary;
- Ruff critical parse/name rules, Pylint errors-only and Bandit high-severity
  gates;
- Mypy `--check-untyped-defs` over all 17 first-party `xray_*.py` modules;
- `pip-audit` for pinned `cryptography==50.0.2`; and
- `git diff --check` and the Python/kernel register-set audit.

Semgrep OSS ran 153 rules over 57 first-party targets. Its 12 findings are a
triaged generic-rule error that labels owner-only mode `0700` as less safe than
`0644`. It also emitted three partial-parsing warnings for Linux-kernel syntax
in the controller, thermal and sealed-contract modules. This is a qualified
result, not a zero-finding claim.

## Kernel boundary

Debian arm64 `6.12.118+deb13-arm64` headers passed GCC 14.2.0 and Clang/LLVM
19.1.7 `W=1 KCFLAGS=-Werror` builds for the controller, thermal, sealed-contract
and KUnit objects. Host ABI/model probes passed under both compilers, and every
first-party kernel C/header file passes Linux v6.12 clang-format policy.

`LOAD_CAPSULE` admits two distinct immutable sealed shmem/memfd objects only
after exact-size, seal, private-copy, caller SHA-256, capsule-structure,
section, policy, time and nonce validation. Success stops at `CAPSULE_LOADED`
with every verdict bit clear. Signature bytes remain opaque. The kernel does
not establish signature validity, trust, review, authorization, exact-current
eligibility or physical safety. Preflight, recovery, attestation and execution
remain `EOPNOTSUPP`; no PCI/BAR/MMIO/programming surface was added. A
module-loaded live ioctl/memfd test was not available and is not claimed.

## ArchBench dependency

ArchBench remains a separately published AGPL submodule at:

- URL: `https://github.com/anoane/archbench.git`
- commit: `6209b36e3c40a5a964842194c4851bdcdf79bcff`
- tree: `d7150409058f37c18b9a7fde2677b73ae817fc73`
- tracked files: 104
- tracked-content manifest SHA-256:
  `f018760a12b15c6b97d7abd6198b453f98f930bed076b4b610c2b8da1c41b129`

Its bytes are outside the parent manifest and are verified separately by URL,
commit, tree, mode and per-file content hash.

## Upstream and evidence boundary

The 2026-12-02 reconciliation pins the exact current ffcalc, Pico VFI, console,
JRex286 gist and `cmpunlocker_fused` revisions. Signed-plan compatibility,
typed feature stages, multi-epoch routes, glitch campaign compilation and
storage-plane models remain evidence-gated. A valid signature or software test
never implies a correct, authorized or physically safe plan.

No validation in this release glitched a GPU, loaded an XRAY module on a GPU
host, opened a GPU BAR, issued MMIO, changed a power limit, flashed a VBIOS,
asserted a programming source or issued an OTP command. The package seal proves
byte identity and tested software behavior only. Git records the final commit
identity after this non-self-referential ledger is frozen.
