<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Contribution and release gates

Changes to XRAY are reviewed as evidence tooling for irreversible hardware, not
as ordinary application changes. A pull request is not releasable until every
applicable gate below has a retained command/result or a precise, justified
waiver. “Tests pass” without versions and scope is not evidence.

## Pull-request description

State:

- the problem and exact user-visible outcome;
- files, schemas, ABI fields, registers and access levels changed;
- whether device reads, operational MMIO writes, volatile state, reset, flash,
  OTP, benchmarks or external tools are reachable;
- the source, commit/date, specimen and confidence for every new hardware claim;
- contradictions with older sources and why the selected interpretation wins;
- backward-compatibility and migration behavior;
- tests run, exact runtimes/kernels, and artifacts retained;
- untested paths, external blockers and rollback/recovery limits.

Never use a newer timestamp as the sole reason to trust a source. Direct
descriptor, raw capture, controlled A/B and independently reproduced functional
evidence outrank prose or screenshots.

## Safety and scope review

- [ ] Every CLI path has an explicit access/risk level.
- [ ] Observation commands cannot call volatile/OTP backends.
- [ ] Driver-query side effects are labeled opaque.
- [ ] Every controller read records operational writes and restoration.
- [ ] Unknown fields remain unknown; missing values are not changed to zero.
- [ ] Defect, disable, control, override, status and software-policy planes stay
      distinct.
- [ ] SS0, SS1 and the dedicated FP64 selector/control path are not conflated;
      scalar override names are not presented as Tensor-throughput proof.
- [ ] Media/MIG plans read direct defect words; `STATUS == DISABLE` is never
      used as a zero-defect proof, and bits 146/371 remain an unordered pair.
- [ ] Physical defects are preserved in every candidate.
- [ ] No generic MMIO, arbitrary row or IFF, RIR, key/security or occupied-row
      programming surface was introduced.
- [ ] Experimental execution still requires exact identity, complete images,
      independent replay, receipt, journal, held-state evidence, interactive
      confirmation, prefix checks and cold verification.
- [ ] No test performs a real OTP pulse, glitch, VBIOS flash, GPU reset, MIG
      reconfiguration or ECC injection without a separate hardware protocol and
      explicit authorization.

## Python compatibility and tests

Every release candidate must also be rebuilt from a fresh public checkout with
the pinned ArchBench submodule restored. Follow
[`docs/PUBLIC_RELEASE_REBUILD.md`](docs/PUBLIC_RELEASE_REBUILD.md), then retain
the JSON output of:

```sh
python3 tools/170hx_public_release.py restore-and-check
python3 tools/170hx_public_release.py check
```

The first command is the explicit networked restoration step. The second is
the no-network, no-write reviewer/CI gate; both must identify the same locked
submodule and package bytes.

Run the complete suite in both normal and sanitized editions on every supported
runtime available to CI/release engineering. The minimum matrix is CPython 3.9
and the current 3.15; include 3.14 when available.

```sh
python3 -m pip install -r requirements-crypto.txt
python3 -m pip install -r requirements-live.txt
python3 -m compileall -q .
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 -m unittest -v \
  tests.test_console_compat tests.test_native_plan_auth \
  tests.test_native_plan_v2 tests.test_sealed_capsule \
  tests.test_sealed_capsule_v2 tests.test_glitch_bench \
  tests.test_glitch_adapters tests.test_glitch_raw_evidence \
  tests.test_ga100_ff_tools_declared_fields \
  tests.test_ga100_binary_adversarial tests.test_ga100_binary_boundaries \
  tests.test_storage_planes \
  tests.test_feature_stages tests.test_feature_frontend \
  tests.test_epoch_routes tests.test_epoch_validation \
  tests.test_operational_ux \
  tests.test_full_dump tests.test_inforom_backup tests.test_inforom_compare \
  tests.test_vrm_backup tests.test_first_shot_audit \
  tests.test_sw_iff_hbm_review \
  tests.test_live_glitch tests.test_live_otp_import \
  tests.test_inforom_apply tests.test_vbios_apply \
  tests.test_bar_maintenance tests.test_core_power \
  tests.test_live_cli_bridges tests.test_glitch_read_layout \
  tests.test_typed_otp_cold tests.test_live_host_lock \
  tests.test_clock_pcie_review
python3 tools/update_unlock_plan_contract.py --check
python3 170HX-XRAY.py self-test --output /tmp/xray-self-test-new.json
python3 170HX-XRAY.py registry-audit \
  --kernel-source kernel/170hx_xray.c \
  --output /tmp/xray-registry-new.json
```

Required test classes include:

- parser/import/export round trips for every supported JSON, JSONL, text and
  binary format;
- duplicate-key, NaN/Inf, bool/int/float alias, missing/extra key and malformed
  container mutation tests;
- full BDF/PCI/UUID identity and multi-card ordering;
- Python/kernel register allowlist equality and direct-header conflicts;
- FF/IFF/RIR replay, complete image, frontier/gap, prefix and recovery proofs;
- per-specimen HBM/SM/pipe/media defect arithmetic;
- manifest compilation, receipt, journal, interruption and cold-verifier fault
  injection with a fake controller only;
- full-dump create-only modes, hash manifest, relocation and tamper refusal;
- full-report five-state inventory (`completed`, `failed`, `skipped`,
  `not-yet-supported`, `not-requested`) and independent benchmark-power
  aggregate recomputation;
- normal/sanitized behavior parity and the sanitized boundary test.

Do not update expected counts simply to make a test pass. Explain every changed
count and independently verify the new set.

## Python static analysis

Use pinned tool versions in CI when they are available. A tool being unavailable
is a recorded waiver, not a silent pass.

```sh
ruff check --no-cache --select E9,F \
  170HX-XRAY.py otp_vfi_append.py xray_*.py tools diagnostics tests
pylint --errors-only --jobs=1 \
  170HX-XRAY.py otp_vfi_append.py xray_*.py tools/*.py diagnostics/*.py tests/*.py
mypy --cache-dir=/dev/null --check-untyped-defs --explicit-package-bases \
  170HX-XRAY.py otp_vfi_append.py xray_*.py tools/*.py diagnostics/*.py tests
bandit -q -r -lll 170HX-XRAY.py otp_vfi_append.py xray_*.py diagnostics tools tests
semgrep scan --no-git-ignore --timeout=120 \
  --config p/python --config p/c --metrics=off \
  170HX-XRAY.py otp_vfi_append.py xray_*.py diagnostics tools kernel tests
pip-audit -r requirements-crypto.txt
```

Repository style is the controlling format where an automatic formatter would
produce a broad unrelated rewrite. `black --check` and full `mypy --strict`
remain advisory debt gates until the legacy corpus is formatted/annotated in a
separately reviewed change; do not claim that either passes. Semgrep timeouts
and triaged false positives must be reported explicitly rather than counted as
a clean run. Resolve or document each warning; never hide a hardware-safety
finding behind a global ignore. Linux-macro partial parsing must be cross-checked
against the mandatory GCC and Clang Kbuild gates.

## Kernel and C/CUDA gates

Use headers matching the test kernel and retain compiler/module hashes:

```sh
make -C kernel clean
make -C kernel
make -C kernel abi-test
make -C kernel -f Makefile.therm clean
make -C kernel -f Makefile.therm
make -C kernel -f Makefile.therm abi-test
make -C kernel -f Makefile.otp-spec test
make -C kernel otp-abi-test
make -C kernel otp-model-test
make -C kernel otp-journal-test
make -C kernel otp-journal-object
make -C kernel cib1-parser-test
make -C kernel cib1-parser-object
make -C kernel otp-kunit-objects
make -C kernel otp-contract
```

The optional OTP contract target is hardware-inert and must advertise no
execution capability. Its first-party module/policy/model/UAPI sources are
dual-licensed `GPL-2.0-only OR AGPL-3.0-or-later`, and the loadable module uses
the kernel-compatible GPL option. A successful build or contract-only load
does not waive the missing trust parser, PCI owner, journal, electrical or
physical-validation gates.

When installed:

```sh
make -C kernel C=1 CHECK='sparse'
scripts/checkpatch.pl --strict kernel/*.c kernel/*.h
clang-format --style=file:/path/to/linux/.clang-format --dry-run --Werror \
  kernel/*.c kernel/*.h
clang --analyze kernel/170hx_xray.c
clang-tidy diagnostics/ga100_diag.cu -- <reviewed CUDA compile flags>
```

Use the matching Linux kernel tree's `.clang-format` for kernel sources; never
substitute a userspace preset or blindly rewrite kernel C. For CUDA/userspace
C, first compare the formatter result and reject changes that obscure CUDA or
ABI semantics.

For the recorded Linux 6.12.116 Clang gate, configure and build an exact source
tree with `LLVM=1`, generate its `Module.symvers`, and then run external-module
Kbuild with `LLVM=1 W=1 KCFLAGS=-Werror`. Do not filter the GCC-only flags from
the running Debian-header compilation database and call that a Clang Kbuild.
The formerly unavailable-tool, GCC-flag, and 780-format-difference notes are
historical; the current helper-4.2/CUDA commands and results are in
[`docs/STATIC_AND_KERNEL_VALIDATION_2026-11-28.md`](docs/STATIC_AND_KERNEL_VALIDATION_2026-11-28.md).
The 2026-11-26 document remains a historical helper-4.1 record.

KASAN/KCSAN/lockdep stress requires a dedicated compatible host and must record
kernel configuration, workload, duration, dmesg/Xid deltas and module lifetime.
Absence of that host is an explicit release limitation.

## Live observation and benchmark validation

Safe live validation is proportional to the change:

- Level 1 on all selected functions;
- Level 2 with exact helper identity and before/after Xid/utilization checks;
- Level 3 only in an exclusive maintenance window, normally unbound, two passes
  per MAIN/RIR image, checked entry-state restoration and zero program commands;
- converted `20b5` and held `2080` specimens only when physically present;
- benchmark families at the declared limit (release default 150 W), with
  pre/enforced/post/restored limit and sampled min/max/average draw;
- typed storage, P2P direct/host, GDS, media, MIG/ECC inventory and ArchBench
  only when their prerequisites are available.

The final report must say exactly which levels and families are `completed`,
`failed`, `skipped`, `not-yet-supported`, or `not-requested`. It must not fold
unrequested work into `skipped`.

## Documentation and evidence synchronization

- [ ] `README.md`, `USAGE.md`, plan models and credits match implementation.
- [ ] Register/field entries include certainty, source and limitation.
- [ ] Historical inventories are never relabeled as the current 24-profile /
      12-review-only / 7-execution-eligible contract.
- [ ] Release-manifest filenames use exactly
      `<BDF-slug>__<canonical-profile>.json` and fail closed on aliases.
- [ ] Normal and sanitized trees differ only at documented provenance boundaries.
- [ ] The sanitized boundary scan includes regular files, binaries and caches;
      caches/build products are removed before the final scan.
- [ ] Release hashes are generated only after every file is frozen.
- [ ] Demo reports contain no secret unless publication was explicitly approved.
- [ ] Links and Markdown render correctly on GitHub.
- [ ] Upstream glitch-tool safety deltas (VRM-unlock checks, cooldown and
      rollback reports) are pinned by commit and not promoted to electrical
      qualification.

## Independent review

At least one reviewer should reproduce security-critical decoders, arithmetic,
manifest/prefix checks and access gates without importing the producer's result.
When available, an additional review may use Astra, Fable, Neon, Daybreak
Blue/Red, Astra Cyber, Fable/Mythos Cyber or another independent security/code
review system. These names are suggestions, not claims that a service is
installed or that an automated pass replaces human/hardware review.

For a security-relevant finding, preserve the exact tool/version/configuration,
input hash, raw finding, disposition and regression test. Do not paste secrets,
private source or proprietary binaries into an external service without explicit
authorization.

## Release closure

Before merge/release:

1. freeze implementation and docs;
2. rerun all normal/sanitized runtime suites and boundary scans;
3. rebuild helpers and ABI tests on the target Linux kernel;
4. generate a fresh complete report with explicit skips;
5. regenerate `SHA256SUMS` and `RELEASE_HASHES.md`, then verify every listed
   file;
6. verify the initialized ArchBench submodule against its 104-entry
   mode/SHA-256 manifest and repeat the public edition from a recursive clone;
7. verify the public `.gitmodules`, JSON lock, origin URL, commit/tree and
   mode-`160000` gitlink bind that same reviewed ArchBench content;
8. run the no-write public release checker after all tests and require
   `git status --ignored` to remain empty; Ruff must use `--no-cache`, Mypy
   must use `--cache-dir=/dev/null` (or an external cache directory), and all
   kernel/CUDA build products must be cleaned before this gate;
9. tag/commit the exact tested tree; and
10. publish only after the commit, report and hashes agree.

No green software gate proves that a fuse image is electrically safe or that an
unmarked hardware unit is healthy.
