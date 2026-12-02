# `ga100-ff-tools` release-coverage audit — 2026-11-26

## Pinned source and boundary

- Repository: <https://github.com/kprinssu/ga100-ff-tools>
- Audited commit: `594e83ddd336469aea303d466d0c1d2a1edb2d05`
- Commit time: `2026-11-20T12:49:37-07:00`
- Audit method: source review and offline tests only. In accordance with the
  upstream `AGENTS.md`, no arm, glitch, reset, flash, or burn path was run.
- Licensing boundary: the benchmark identifies itself as GPL-2.0-only and has
  a bundled license; no repository-wide license was found. XRAY does not copy
  its implementation.

This revision is a useful public reference, but it is not an authority for a
GA100 physical boundary, RIR state, or electrically safe OTP transaction. Its
good ideas are independently represented in XRAY; its unsafe assumptions are
not imported.

## Capability coverage

| Public capability | Evidence in the pinned revision | XRAY disposition |
|---|---|---|
| Pure option/defect reads | `planner/read_defects.py:13-43`, `planner/pcie_state.py:18-82` | Covered by fixed passive/register profiles with a larger GA100 inventory and strict provenance. |
| Semantic main-row read | `planner/ff_dump.py:111-118` | Covered as a separately acknowledged semantic-read level; never described as zero-write operationally. |
| FF record replay | `planner/ff_dump.py:121-151`, `planner/ffcard.py:106-142` | Covered, including all 512 raw rows, a measured boundary, structured IFF, RIR, implicit-zero disclosure and complete-image hashes. |
| Per-die defect planning | `planner/ffcard.py:33-41,123-142` | Covered for memory, GPC/TPC/PES/ROP, SYS_PIPE, NVDEC and the guarded NVJPG/OFA pair. The three-bit global NVLink field is represented only as an offline comparison; per-link NVLink is an unsupported review with no executable plan. |
| PCIe plan | `planner/ffcard.py:44-53,187-195` | Covered as isolated and A100-route profiles with per-bit evidence rather than an unexplained whole-word target. |
| In-window and cold verification | `planner/ffcard.py:253-357` | Covered with same-capture identity/context binding, complete-image/prefix replay, independent manifest verification and explicit electrical blockers. |
| Single-row burn primitive | `burn/ff_burn.py:91-187` | Represented only in the guarded experimental executor/specification. It is not run by a report, dump, or planner command. |
| SM/HBM/NVLink plan | `planner/ffcard.py:179-234` | HBM/SM are covered with dependency stages, 64/80/96-GiB and up-to-128-SM ceilings derived from direct defects rather than a fixed SKU label. NVLink is retained only as the global offline comparison plus an explicit unsupported per-link review. |
| A100 identity | Explicitly forbidden at `planner/ffcard.py:20-21,30-31` | Covered as a separate, last-stage candidate profile; still not authorized for execution. |
| MIG/media | Not planned | SYS_PIPE/MIG, five-bit NVDEC and the inseparable bit-146/bit-371 NVJPG/OFA pair are covered experimentally and defect-gated. NVENC remains explicitly unsupported: NVIDIA documents production A100 as having no NVENC, and the four-card status result does not support inventing a target. |
| ECC/SS0/SS1/DP | Not planned | Read/inventory and evidence-backed conventional/override descriptions are covered; no unsupported OTP coordinate is fabricated. |
| Benchmark/stress | `bench/bench.cu`, `bench/sm_stress.py` | XRAY provides typed storage traffic, ArchBench acceptance, SM coverage/stress hooks, P2P/GDS/media/MIG/ECC capability tests, and per-family power evidence. |

## Contradictions and defects

### 1. The documented raw-read refusal is not implemented

The README and `planner/ff_dump.py:16-17` say raw reads are refused unless the
controller is idle and CRC is `0x55`. The code at `planner/ff_dump.py:183-192`
only adds a warning and continues to issue `CMD_READ` for every row. Correct
behavior is fail-closed before the first controller write. XRAY makes the
controller transaction level explicit and rejects a bad pre-state.

Certainty: **100%**. This is a direct prose-versus-control-flow contradiction.

### 2. `222..487` is treated as a universal FF region

`planner/ff_dump.py:42-43`, `planner/ffcard.py:30` and
`burn/ff_burn.py:48` hard-code that interval. `ffcard.py:95-98` then rejects any
IFF-marked row inside it. This cannot represent a card whose measured FF
frontier, gap, IFF start/end, or repaired row differs. It also discards the
structured-IFF evidence needed to prove that a proposed append does not alter
active IFF behavior.

Correct model: read all 512 rows, retain raw MAIN and RIR images, derive the
effective last-record-wins state, measure `F` and `B` from the same capture,
quarantine ambiguous/repaired rows, and refuse planning unless the entire
allocation interval is known.

Certainty: **100%** for the implementation limitation; **95%** that a variable
boundary is required for general tooling, based on the four complete captures
and the recovered controller/IFF definitions. No official GA100 physical
descriptor has been recovered.

### 3. The planner fingerprints only the occupied prefix

`planner/ffcard.py:101-103,218-223` binds a truncated 16-hex-character digest
of textual rows `222..last`. It does not bind all 512 physical rows, RIR,
controller context, PCI identity, register passes, the complete gap, or the
planner/decoder source. The later stray-row check helps but cannot replace an
authenticated same-session baseline.

Correct model: SHA-256 of raw u32le MAIN and RIR images, exact BDF/PCI tuple,
helper identity/ABI, repeated context and field passes, source hashes, and a
canonical self-digest. XRAY does this and still labels the result a candidate,
not a safe burn plan.

Certainty: **100%**.

### 4. A no-op OTP burn is proposed as a mechanism test

`planner/ffcard.py:180-182` deliberately consumes a fresh physical row while
leaving the logical value unchanged. It provides no feature benefit, consumes
finite append capacity, and still exercises an irreversible, electrically
unqualified pulse. XRAY forbids canary/no-op records. Dry-run, SW-IFF where
valid, controller-state observation, and a separately qualified test vehicle
are the appropriate validation layers.

Certainty: **100%** that the row is consumed and logically redundant;
electrical consequences remain board/setup dependent.

### 5. The burn call is not a complete transaction

`burn/ff_burn.py:168-187` performs a direct target write followed by one
readback. Useful preconditions exist, but there is no sealed whole-plan intent,
fresh full-image/RIR revalidation, per-prefix dependency verifier, durable
journal, supply/pulse qualification, recovery-state seal, complete resense
lifecycle, cold verifier, or cross-reset feature/stability proof. The arm steps
are split across independent scripts, so their combined state is not one locked
transaction.

Correct model: the experimental XRAY manifest binds every preparation,
operation, prefix, post-read, cleanup and cold-verification expectation. It
continues to refuse actual execution until an electrically qualified procedure
and recovery boundary exist.

Certainty: **100%** for the omitted software gates; electrical sufficiency is
unconfirmed.

### 6. Conventional fuses, RIR and feature sufficiency are absent

The tool plans FF memory/compute/NVLink/PCIe only. It cannot express SS0/SS1,
FP64 control, ECC, SW_SMC/MIG conventional controls, RIR corrections, identity,
media engines, per-link NVLink, or the two post-burn software/VBIOS routes. A
successful FF replay therefore cannot imply that any of these functions is
available.

Certainty: **100%** for tool coverage; individual feature semantics retain the
certainties in the main runbook.

### 7. Benchmark scope and power evidence are incomplete

The benchmark usefully measures memory, PCIe, CUDA-core FP16/FP32/FP64,
TF32/BF16/INT8 tensor paths and probes NVENC/NVDEC/MIG/ECC/NVLink. It does not
cover packed INT4/UINT4 or the full integer-width matrix, P2P pairs, GDS,
NVJPEG/OFA functional work, MIG profile creation/isolation, ECC injection, or
per-family requested/enforced limit plus sampled minimum/maximum/average power.
Capability probes must not be described as functional media benchmarks.

Correct model: XRAY records each family separately, labels unavailable tests,
and fails report validation when an executed family lacks its power envelope.

Certainty: **100%** from the benchmark source and output schema.

### 8. The three global NVLink bits are not the twelve-link map

`planner/ffcard.py:41,196-199` plans only Chain-1 bits 368..370.  Those bits
correspond to the three-bit global `OPT_NVLINK_DISABLE`/IOCTRL-group plane.  The
same GA100 register map separately exposes twelve-bit `OPT_PERLINK_DISABLE` at
`0x008207f0`, `CTRL_OPT_PERLINK` at `0x00820820`, and
`STATUS_OPT_PERLINK` at `0x00820c20`.  NVIDIA's
[A100 architecture whitepaper](https://www.nvidia.com/content/dam/en-zz/Solutions/Data-Center/nvidia-ampere-architecture-whitepaper.pdf)
independently establishes twelve physical links.  The four owner cards read
global option/status `7/7`, per-link option/control/status `0/0/0`, and twelve
PTOP links, directly demonstrating that the planes are not aliases.

Correct model: retain the three-bit candidate for review, but do not admit it
to an OTP executor until the per-link physical mapping, per-link defects,
MINION/ROM policy and the CMP board's routing, clock, power and terminations are
qualified.  XRAY now enforces that distinction in both independent execution
allowlists.

Certainty: **100%** that the direct planes and widths differ; **94%** that
bits 368..370 are the global field; **0%** for a physical FF coordinate for
the twelve-bit per-link field; **0%** that a global three-bit append alone is a
functional CMP-board NVLink recipe.

### 9. An NVENC-named register is not evidence of an encoder

The public benchmark probes NVENC and the generic GA100 fuse namespace contains
two-bit NVENC-named option/control/defect/status registers.  NVIDIA's
[A100 architecture whitepaper](https://www.nvidia.com/content/dam/en-zz/Solutions/Data-Center/nvidia-ampere-architecture-whitepaper.pdf)
expressly states that A100 does not include NVENC, while current
[NVIDIA decode documentation](https://docs.nvidia.com/dynamo/v1.6.2/multimodal/video-decode-gpu-requirements)
lists five A100 NVDECs and no NVENC.
All four owner cards repeatedly read NVENC option/CP/defect/throttle inputs as
zero and `STATUS_OPT_NVENC=3`.  The later-added `CTRL_OPT_NVENC` and PTOP
instance-count observations are absent from that retained capture and are not
inferred as zero.  Thus the observed fuse inputs cannot turn the status into an
enabled engine, and no isolated physical coordinate or functional
counterexample exists.

Correct model: inventory the aliases and report the architecture absence; do
not advertise NVENC as a permanent-unlock plan.  A future engineering-sample
counterexample would be specimen evidence rather than a reason to reinterpret
the present four cards.

Certainty: **99%** that production A100 has no NVENC from NVIDIA's direct
statement; **97%** for no usable NVENC on the four tested CMP boards from the
architecture statement plus repeated direct status; **0%** for a supported
permanent NVENC target.

## Release conclusion

XRAY covers every defensible read, replay, topology-plan and verification idea
present in this public revision, plus additional formats, planes, profiles and
tests. It intentionally does **not** reproduce the no-op burn, fixed boundary,
warning-only precondition, or split unsealed burn flow. “Coverage” means an
equivalent or stricter evidence path, not byte-for-byte behavioral compatibility.

