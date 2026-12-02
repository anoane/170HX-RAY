<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Static and kernel validation — 2026-12-02

This is the controlling static/kernel record for the pre-glitch 4.5.0
source candidate. It supersedes the tool-result claims in the 2026-11-28
ledger where files or test counts changed. A compiler, linter, parser or
hardware-inert state-machine pass is not electrical qualification and does not
authorize a voltage glitch, MMIO mutation, VBIOS flash or OTP pulse.

## Exact tool and policy set

| Tool | Version / policy |
|---|---|
| CPython used by local static tools | 3.15.2 |
| Ruff | 0.17.6 |
| Pylint | 4.1.4 |
| Bandit | 1.9.4 |
| Mypy | 2.3.1 |
| Semgrep OSS | 1.187.0 |
| pip-audit | 2.10.0 |
| Linux build environment | Debian arm64, headers `6.12.118+deb13-arm64` |
| GCC | 14.2.0 |
| Clang / LLVM / clang-format | 19.1.7 |
| Linux formatting policy | upstream Linux v6.12 `.clang-format`, SHA-256 `32679a26a81ca0346045382f17c1e3af78922cc7f09ae0a65914a5958f55da44` |

## Green gates

- Ruff's release-blocking parse/undefined-name rules pass the first-party
  Python corpus.
- Pylint `--errors-only` passes the operational and test corpus.
- Bandit reports no high-severity finding.
- Mypy `--check-untyped-defs` passes all 20 first-party `xray_*.py` modules.
  The hardening removed 30 type-boundary errors with annotations, casts and
  explicit Optional narrowing, without ignores or behavioral changes.
- `pip-audit -r requirements-crypto.txt` reports no known vulnerability for
  pinned `cryptography==50.0.2`.
- `git diff --check`, the generated `UNLOCK_PLAN.md` contract check, the
  28-check frontend self-test and Python/kernel register-set audit pass.
- The register audit matches 1,109 catalogued addresses to 1,084 kernel-safe
  reads, with 771 generated names over 770 unique generated addresses. It
  explicitly reports incomplete semantic/planning confidence; address parity
  is not semantic proof.

## Kernel and ABI gates

The final container rerun passed all of the following with both GCC and
Clang/LLVM 19 using `W=1 KCFLAGS=-Werror`:

- the controller and thermal modules;
- the hardware-inert sealed-contract module;
- the sealed-contract KUnit objects;
- controller and thermal UAPI ABI tests;
- the sealed OTP UAPI ABI test, including fixed offset 16 and seven-`u32`
  width assertions for `plane_maximum_supported_stage`;
- the capsule ABI probe; and
- the hardware-inert OTP policy/model host test.

Clang-format 19 `--dry-run --Werror` passes every first-party kernel `.c` and
`.h` file under the exact Linux v6.12 policy above. The sealed module reports
`MODULE_LICENSE("GPL v2")`; its first-party module, policy, model and UAPI
sources are dual-licensed `GPL-2.0-only OR AGPL-3.0-or-later`. Its undefined
symbols are limited to allocation, user copy, sealed shmem/file inspection and
read, SHA-256 crypto, misc-device, mutex, random and time helpers. It imports no
PCI, BAR, MMIO, resource, GPIO, I2C, PMBus or programming symbol. It maps no
BAR, registers no PCI ID and exposes no generic coordinate writer.

The optional contract module now consumes the strict capsule parser through
`LOAD_CAPSULE`. It accepts only two distinct readable, unlinked shmem/memfd
objects with immutable WRITE/GROW/SHRINK/SEAL seals, verifies their exact
sizes and caller-supplied whole-file SHA-256 values, copies all bytes privately,
validates the capsule section/policy/hash/time structure, and binds the capsule,
opaque signature digest, policy digest, nonce and validation time once. Success
stops at `CAPSULE_LOADED` with every verdict bit clear. It does not parse or
verify the signature grammar. Preflight, recovery, attestation and execution
remain `EOPNOTSUPP`. The ABI/layout, host-model, KUnit-object and Kbuild tests
were supplemented by an isolated QEMU boot with no GPU or PCI passthrough. In
that guest, the module was loaded and a real process exercised `GET_CAPS`,
`QUERY`, sealed-memfd `LOAD_CAPSULE`, wrong-digest refusal, rebind refusal and
every unavailable progress ioctl. The session stopped at `CAPSULE_LOADED`;
every authority bit remained clear; preflight, execution, recovery and
attestation returned `EOPNOTSUPP`. This closes only the hardware-inert
live-ioctl integration gate. See
`KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md`.

## Explicitly non-green or qualified tools

- Full `mypy --strict` is not a green claim. The pre-hardening run reported
  1,563 legacy annotation/boundary errors. The release gate is the explicitly
  documented first-party module command, not a suppressed strict result.
- Repository-wide Black formatting is not claimed. It would be a broad,
  unrelated rewrite and must be handled as a separate review if adopted.
- Semgrep OSS ran 153 community Python/C rules over 64 first-party targets
  with Git-ignore disabled. It reported 12
  findings from a generic rule that incorrectly
  labels owner-only mode `0700` as more permissive than `0644`; the sites are
  intentionally private state/output directories. It also emitted three
  partial-parsing warnings on Linux-kernel annotations and
  `module_param`/macro syntax in the controller, thermal and sealed-contract
  modules, plus two rule timeouts in the large frontend. The kernel sources
  pass GCC and Clang Kbuild. These are recorded as triaged false positives and
  parser/timeout limitations, not presented as a zero-finding pass.
- Linux checkpatch remains advisory and was not promoted to a clean gate by
  this pass.

## Physical boundary

No validation recorded here loaded an XRAY module on a GPU host, opened a GPU BAR, ran a
glitch adapter, toggled a rail, changed a power limit, flashed a VBIOS or
issued an OTP command. The following remain external: real held-`2080` and
converted-`20b5` specimens, measured waveforms, power-loss injection, physical
plane recovery, cold functional validation, per-link board routing and
independent reproduction.
