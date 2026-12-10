<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Pre-glitch completion and experiment sequence

This is the controlling order for continuing XRAY research. It separates work
that can be established from public source and inert artifacts from work that
requires a real held glitch state. A later-looking artifact, a valid signature,
or a successful offline simulation cannot skip a stage.

## 0. Freeze and reproduce the public software baseline

Before touching a card:

1. publish one immutable candidate commit;
2. clone that commit from the public repository into a new directory;
3. restore the exact locked ArchBench submodule;
4. pass `tools/170hx_public_release.py check`;
5. run the complete supported Python, static, kernel, ArchBench, and
   hardware-inert QEMU matrix; and
6. retain the commit, submodule commit/tree, manifests, tool versions, and test
   results.

No experiment should use an uncommitted research worktree as its tool identity.

## 1. Reconcile upstream changes iteratively

For each new public-tool or community-R&D revision:

- record repository URL, immutable commit, author/publish time, acquisition
  time, and any rewritten-history observation;
- diff code and policy, not only README claims;
- test format compatibility and semantic replay with independent fixtures;
- classify each new field as `observed`, `representable`, `plannable`,
  `execution-eligible`, or `physically-validated`;
- retain contradictions and negative results instead of silently replacing the
  older conclusion; and
- update plan/documentation tables from the same source of truth.

Newness raises review priority; it does not make a claim correct by itself.

## 2. DSOV-only glitch campaign

The first physical objective is a stable, observable DSOV=0 state—not fuse
programming. Before a live campaign exists, XRAY supports only inert campaign
compilation, telemetry replay, deterministic failure injection, and DSOV
artifact qualification.

When a qualified bench becomes available, bind the exact card, board/VRM,
adapter, firmware, controller, waveform profile, rail instrumentation, host
boot, tool commit, and baseline capture. Stop automatically on Goldilocks,
partial state, controller uncertainty, link loss, timeout, or telemetry-chain
failure. Preserve ordinary and partial outcomes with the same fidelity as a
candidate success.

A retained `2080`/DSOV=0 claim must include multiple stable samples and
complete double-pass MAIN/RIR/register captures in the same held epoch. It
still grants neither SW-IFF nor burn authority. See
`DSOV_QUALIFICATION.md` and `GLITCH_BENCH.md`.

## 3. Read-only held-state characterization

While the state is held, acquire all safe observation levels and unknown-field
windows without changing the storage plane. Compare:

- ordinary `20c2`, partial-glitch, and candidate `2080` states;
- physical MAIN/RIR versus the exposed runtime/shadow view;
- DSOV, EN_SW, IFF descriptor/frontier, CRC, controller, topology, feature,
  identity, PCIe, NVLink, media, MIG, ECC, and rate-selector observations; and
- repeated captures for drift, timeout-as-absence, missing-block-to-zero, and
  stale-driver-cache errors.

This phase is where hypotheses about read precedence and visibility are
refined. It must not invoke an OTP command or reinterpret an unavailable read
as zero.

## 4. SW-IFF before permanent state

First compile and replay the proposed SW-IFF transaction using
`tools/170hx_sw_iff_sandbox.py`. Bind complete 512-word MAIN and eight-word RIR
baseline/restore images, exact card/board/capture/tool hashes, typed intents,
three independent observations, and every modeled fault boundary.

A future live SW-IFF transport may be considered only after independent review
of its ownership, save/apply/readback/restore and fault behavior. The live
experiment must:

1. save the exact baseline;
2. apply one typed, allowlisted hypothesis;
3. recapture the complete relevant state;
4. run the isolated functional test;
5. restore and independently recapture the baseline; and
6. perform the required reset/cold checks before the next hypothesis.

Ambiguous apply or restore means stop and preserve evidence. Do not chain
several guessed fields into one trial. Offline `artifact_restoration_verified`
is not physical restoration proof. The current SW-IFF sandbox supports only
SS0/SS1 as offline modeled targets; it has no live transport or functional
test runner. See the [complete staged workflow](STAGED_UNLOCK_WORKFLOW.md) for
the per-feature A/B coverage required before claiming a reversible unlock.

## 5. Promote field knowledge one hypothesis at a time

Use SW-IFF A/B results, controls, repeated resets, functional workloads, and
independent reproduction to update field confidence. Co-occurrence proves only
compound survivability. It does not establish the polarity, necessity, or
sufficiency of one bit.

The expected deliverable for each field is a complete evidence bundle and an
explicit disposition: rejected, still ambiguous, specimen-conditional, or
promoted to the next evidence stage. Update the planner and generated plan
documentation together so they cannot drift.

## 6. Permanent programming only if still necessary

Fuse programming remains the last resort, after the same desired result has
been explored through held-state observation and reversible SW-IFF. First
restore physically, perform a genuine cold recapture, and independently review
the paired A/B evidence. Rebase, independently review and approve the proposed
candidate and sealed manifest from the post-restore cold image **before**
obtaining a new Goldilocks window. In that second window, capture the complete
exact-current held MAIN/RIR/register state and re-attest every approved
precondition. If any byte differs, stop and replan/reapprove; never revise a
signed plan in-window. The first window's capture or manifest is not current
authorization for the second. A future
permanent path additionally requires:

- an exact-current, complete-image plan with a typed storage-plane grammar;
- independent semantic replay and two-person approval;
- kernel ownership, durable journal-before-command, source-low interlock,
  poison-on-uncertainty, and no retry after an ambiguous pulse;
- electrically measured programming envelopes for the exact board/adapter;
- fault-injected power loss at every transaction boundary;
- external recovery and plane-specific repeated cold recovery; and
- an independently reproduced physical qualification bundle.

XRAY has an experimental userspace v3 blank-FF append backend, but it does not
meet the kernel-owned or physical-qualification conditions above. The kernel
sealed executor remains contract-only and refuses execution. Thus the staged
workflow has no **physically qualified** irreversible execution path. The
existence of a plan or a `20b5` goal does not change that.

## Current boundary

The public software can be reproduced, parse and cross-check artifacts, model
campaigns and typed planes, produce plans, validate evidence bundles, and test
the hardware-inert kernel admission contract. The following remain physical
inputs rather than software tasks: a real held `2080`, a same-die converted
`20b5`, calibrated waveforms, controlled power-loss specimens, plane-specific
cold recovery, functional post-change runs, and reproduction by another team.
