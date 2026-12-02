# XRAY planner, NVLink/NVENC and report-mode correction — 2026-11-26

This is the controlling correction layer for the post-4.2 working tree. It
does not rewrite immutable 2026-11-23/24 captures or the accepted 0.4.1 report.
It records current source behavior and the evidence boundary that the next
release must preserve.

## Public-tool comparison

The audited `kprinssu/ga100-ff-tools` revision is
`594e83ddd336469aea303d466d0c1d2a1edb2d05` (2026-11-20). It contributes useful
per-card planning, journaling, readback and benchmark ideas, but it is not a
superset of XRAY:

- its `planner/ff_dump.py` contract says bad-CRC/non-idle raw reads are refused,
  while lines 183–192 only add a warning and continue into the row loop;
- the reader, planner and burner use the fixed interval 222–487 rather than a
  complete 512-word image and specimen-local `F/B/gap/S/E` classification;
- structured IFF state, RIR, repair provenance and variable boundaries are not
  represented;
- its optional mechanism-test record consumes OTP space without changing the
  logical target;
- its plans cover SM/HBM, PCIe and a three-bit global NVLink value, not the
  complete media/MIG/ECC/identity/per-link model;
- its benchmark does not supply the requested/enforced/restored limit and
  sampled minimum/maximum/mean power envelope required by XRAY.

These are source-level contradictions or retained coverage gaps, not a claim
that the upstream project is useless. The full table and links live in
`170HX-XRAY/docs/TOOL_COMPARISON.md`.

## Correct NVLink model

GA100 exposes distinct topology/control planes:

| Plane | Address | Width | Current four-card value | Meaning boundary |
|---|---:|---:|---:|---|
| `OPT_NVLINK_DISABLE` | `0x00820684` | 3 | `7` | Three global IOCTRL-group option bits, not 12 links. |
| `OPT_NVLINK_DISABLE_CP` | `0x00820688` | 3 | `0` | Copy/protection companion. |
| `OPT_NVLINK_DEFECTIVE` | `0x0082068c` | 3 | `0` | Global-group defect plane. |
| `CTRL_OPT_NVLINK` | `0x008209b8` | 16 | `0` | Control result field; do not truncate it to the option width. |
| `STATUS_OPT_NVLINK` | `0x00820db8` | 16 | raw `7` | Status field; the observed value is 7, but the field is 16 bits. |
| `OPT_PERLINK_DISABLE` | `0x008207f0` | 12 | `0` | Per-link option plane for links 0–11. |
| `CTRL_OPT_PERLINK` | `0x00820820` | 12 | `0` | Per-link control result. |
| `STATUS_OPT_PERLINK` | `0x00820c20` | 12 | `0` | Per-link status result. |
| `PTOP_SCAL_NUM_NVLINK` | `0x0002246c` | 5 | `12` | Topology count, not board-level routing proof. |

The four retained exact-current cards agree on the values above. GA100
implementation behavior also constructs three IOCTRL units and adds separate
PERLINK elements up to the reported link count. NVIDIA documents 12 third-
generation links for production A100, but neither that architecture fact nor a
zero per-link disable word proves that a CMP board has the required pads,
routing, power, clocks, terminations, firmware policy or connector.

Consequently `specimen-nvlink-global` remains an offline candidate for
comparison only. It was removed from the v2 compiler and runtime allowlists.
`review-nvlink-per-link-unsupported` is a zero-operation profile that states
the missing physical per-link coordinate and board-path evidence explicitly.
Confidence: 100% for the register identities/widths, 99% for the four-card raw
values, 94% for the Chain-1 368..370 global-group candidate, 0% for a supported
per-link physical write plan, and 0% direct functional CMP-board proof from
those facts alone. A separate 5–10% hypothesis remains that global clearing
could become sufficient only with the still-unknown board and firmware
prerequisites satisfied.

## NVENC conclusion

The GA100 register namespace contains NVENC-named option, CP, defect, throttle
and status aliases. This does not establish a populated encoder. NVIDIA's A100
architecture material explicitly describes five NVDEC blocks and no NVENC.
All four retained CMP cards read option `0`, CP `0`, defect `0`, throttle `0`
and status `3`; the obvious disable and defect inputs therefore do not explain
or change the status.

XRAY inventories the aliases but exposes `review-nvenc-unsupported` with zero
physical operations. It has no NVENC OTP target. Confidence is 99% that the
documented production A100 configuration has no NVENC, 97% that these four CMP
boards have no usable NVENC, and 0% for a supported permanent NVENC coordinate.
An independently demonstrated engineering-sample exception would be new
specimen evidence, not a reason to reinterpret the present cards.

Primary public references:

- [NVIDIA A100 Tensor Core GPU Architecture whitepaper](https://www.nvidia.com/content/dam/en-zz/Solutions/Data-Center/nvidia-ampere-architecture-whitepaper.pdf);
- [NVIDIA, “NVIDIA Ampere Architecture In-Depth”](https://developer.nvidia.com/blog/nvidia-ampere-architecture-in-depth/);
- [NVIDIA Dynamo, “Video Decode GPU Requirements”](https://docs.nvidia.com/dynamo/v1.6.2/multimodal/video-decode-gpu-requirements).

## Current planner contract

The candidate language has 18 profiles:

- 12 physical-candidate/comparison profiles;
- six categorical review-only profiles for SS0 IFF, SS1/IMLA4 IFF, DP
  conventional rows, ECC conventional rows, unsupported NVENC, and unsupported
  NVLink per-link mapping;
- seven independently allowlisted FF profile classes accepted by both the v2
  compiler and runtime: HBM, SM, combined topology, isolated CMP PCIe, A100
  identity, SYS_PIPE experimental, and media/MIG experimental.

The global NVLink candidate, A100-exact PCIe-only comparison, corrected-public
profiles and composite A100 route remain outside execution. Review-only
profiles have no stages or physical operations and are categorically absent
from compiler/runtime allowlists.

Physical input is either `auto` or native XRAY Level-3 JSON; live input is
either `auto` or XRAY Level-2 JSON. Every candidate can be emitted as canonical
JSON, one-document JSONL, a marked text wrapper, and canonical-JSON bytes with
a `.bin` transport. The last format is not an OTP-native bitstream. Public
compatibility projections remain explicitly lossy/unsafe where their source
format cannot carry XRAY's evidence.

`170HX-XRAY/UNLOCK_PLAN.md` is generated/checked against the planner,
compiler and runtime registries. In addition to the digest, it embeds a
canonical JSON appendix generated from the complete normalized contract. The
test parses that appendix and requires exact object equality, including every
profile/stage/field association, format, goal and allowlist; token presence is
not treated as a 1:1 proof.

## Report-mode split

`full-report` is now the fast inventory/read/dump/plan contract. It performs no
workload benchmark and refuses benchmark-only options before host access.
Benchmark components remain visible as `not-requested`.

`full-report-bench` (alias `full-report+bench`) produces the same report plus
diagnostics, ArchBench, transient power-limit control and sampled power
envelopes. The accepted 0.4.1 four-card report is immutable historical evidence;
the command split does not relabel or regenerate that capture.

## Current safety boundary

- Source support is not electrical qualification.
- Candidate generation is not compiler admission.
- Compiler admission is not runtime authorization.
- A typed owner receipt is not a qualified programming rail or recovery path.
- No NVLink or NVENC physical operation is execution-admitted by this
  correction.
- No statement here claims a live OTP pulse, cold persistence, converted
  `20b5` validation or post-unlock stability result.
