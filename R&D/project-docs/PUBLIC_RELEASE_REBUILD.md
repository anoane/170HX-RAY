<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Public-tree rebuild and independent release admission

A public XRAY release must be produced from a fresh checkout of the public
repository. A private research tree, a copied source directory, or a source
archive without Git/submodule identity is not a release input. ArchBench must
be restored as the exact pinned submodule and independently verified before
the candidate can enter the runtime/static/kernel test matrix.

This gate verifies source identity and package hygiene. It performs no GPU
access and does not establish that a glitch, volatile override, VBIOS action or
OTP operation is safe.

## Fresh public checkout

Clone the public repository without borrowing objects or files from another
XRAY worktree:

```sh
git clone https://github.com/anoane/170HX-RAY.git 170HX-RAY-release
cd 170HX-RAY-release
python3 tools/170hx_public_release.py restore-and-check
```

`restore-and-check` first validates the parent public origin, `.gitmodules`,
the mode-`160000` gitlink and the checked-in ArchBench lock. Only then does it
run the equivalent of the following narrowly scoped restoration:

```sh
git submodule sync -- third_party/archbench_cuda13_5_v0_2_0
git -c protocol.version=2 submodule update \
  --init --recursive --checkout -- \
  third_party/archbench_cuda13_5_v0_2_0
```

It then runs the complete check-only admission pass. The restoration command
may use the network and writes only the locked submodule worktree. It does not
update the gitlink, follow a branch, merge, or accept a different commit.

## Check-only admission

For an initialized checkout, the deterministic CI/reviewer command is:

```sh
python3 tools/170hx_public_release.py check
```

`check` performs no network request and writes no file. It fails closed unless
all of the following are true:

- the selected directory is the public Git top level and its `origin` is the
  canonical public XRAY repository;
- the parent index is merged, clean, and free of untracked or ignored output;
- `.gitmodules` contains only the locked ArchBench path and URL;
- the parent entry is a mode-`160000` gitlink at the exact locked commit;
- ArchBench is an initialized Git worktree with the exact origin, commit and
  tree, a clean checkout, and the exact tracked-file count;
- every ArchBench path, executable mode and SHA-256 matches the independently
  checked parent-owned 104-file manifest;
- every admitted file is opened beneath its repository root without following
  a symlink in any path component; nonblocking open plus post-open type checks
  reject FIFOs/devices before they can stall the gate, in-memory reads are
  bounded to 64 MiB per file, and mutation during a read/hash is refused;
- root `SHA256SUMS` covers every indexed regular parent file except its own
  deliberately excluded self-reference and `RELEASE_HASHES.md`;
- `R&D/SHA256SUMS` covers every Markdown document and `R&D/` contains no raw
  binary payload;
- no ignored cache/build/report/private-evidence payload remains in the public
  checkout; and
- the public provenance, absolute-workspace-path and common-secret boundary is
  clean across every indexed parent and ArchBench text file.

The parent and submodule cleanliness, commit, tree and origin are checked
again after content verification, so an identity change during the pass is a
failure rather than an admission of mixed epochs.

The machine-readable result has schema
`170hx-xray-public-release-check-v1`. Its authority block always records
`hardware_access=false`, `glitch=false`, `volatile_write=false` and
`otp_write=false`.

## Candidate freeze ordering

Use this ordering so the evidence is about the bytes actually published:

1. Make and review source changes in the public tree.
2. Run focused and complete software tests.
3. Refresh public-safe project-document copies in `R&D/`.
4. Regenerate and verify `R&D/SHA256SUMS`.
5. Remove caches, generated reports, build products and temporary evidence.
   Prefer non-polluting validation in the first place: use Ruff `--no-cache`,
   Mypy `--cache-dir=/dev/null` or an external cache directory, and ArchBench's
   cache-free `bench` launcher. Require `git status --ignored` to be empty
   before and after the no-write release check.
6. Regenerate root `SHA256SUMS` from indexed regular files, excluding only
   itself and `RELEASE_HASHES.md`.
7. Freeze `RELEASE_HASHES.md`, commit the candidate, and push a review branch.
8. Clone that exact public commit into a new directory, run
   `restore-and-check`, and rerun the complete Python/static/kernel/ArchBench
   matrix from that clone.
9. Promote the exact reviewed commit without rewriting it.

Changing any admitted file after step 6 invalidates the package seal. A
passing source gate does not replace the independent runtime matrix, compiler
gates, electrical qualification, cold recovery, or physical reproduction.

## Focused regression tests

The gate's adversarial tests use disposable local Git repositories and no
hardware:

```sh
PYTHONDONTWRITEBYTECODE=1 \
  python3 -m unittest -v tests.test_public_release
```

They cover missing/restored submodules, wrong URL, wrong HEAD, dirty/ignored
content, mode/hash drift, root and R&D manifest tampering, cache admission,
provenance rejection, FIFO/special-file refusal, machine-readable output and
read-only check behavior.
