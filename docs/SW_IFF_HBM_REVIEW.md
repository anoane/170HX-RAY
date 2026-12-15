<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Offline HBM SW-IFF review

`tools/170hx_sw_iff_hbm_review.py` checks one proposed volatile HBM pair experiment against complete captured images. It **does not access a GPU**, load a driver, write a register, trigger FLR, or burn a fuse. Its output is a diagnostic preview and consistency report, never permission to execute. The existing permanent IFF grammar still accepts only its original SS0/SS1 targets.

```bash
python3 170HX-XRAY.py sw-iff-hbm-review \
  --request /path/to/canonical-hbm-review-request.json \
  --output /path/to/new-hbm-review-report.json
```

The standalone equivalent is `python3 tools/170hx_sw_iff_hbm_review.py --request … --output …`.

Input must be canonical XRAY JSON (`xray-ascii-integer-json-v1`), with lowercase `0x` plus eight hex digits for every word. The CLI refuses an existing output path. `--request -` reads standard input; `--output -` writes standard output. It cannot read PCI BARs, `/dev` nodes, or ioctls.

## Required request

Top-level schema: `170hx-xray-hbm-swiff-review-request-v1`. The exact keys are `schema`, `card`, `baseline`, `selection`, `post_flr`, and `post_cold`.

| Object | Required data |
|---|---|
| `card` | Caller-supplied `card_identity_sha256`, `board_identity_sha256`. These identify the submitted specimen but are not independently authenticated. |
| `baseline` | Complete 512-word `main_words`, eight-word `rir_words`, all eight named option registers, `capture_id`, `gfw_boot`, `status_opt_fbp`, live/physical IFF descriptor, and `stock_iff_words` copied exactly from the active physical IFF interval. |
| `baseline.iff` | `fuseless_start`, `fuseless_end`, `active_start`, `active_last`, `live_start`, `live_last`, full MAIN and suffix SHA-256 digests, `source`, `sw_override_active=false`, `sw_fusing_active=false`. Physical and live bounds must describe the same epoch. |
| `selection` | One fixed `pair_id` plus explicit `fbp_mask` and `companion_mask`; the masks must match the selected pair. No raw target address or arbitrary target value is accepted. |
| `post_flr` | `null`, or a complete 512-word **volatile SW-IFF readback** (`visible_swiff_image_words`), eight-word RIR read, all eight option values, IFF interval, GFW boot, FBP status, active LTC count, MMU LMR, card/board digests and distinct capture ID. `physical_main_words` is `null` or a separate complete 512-word physical MAIN capture. |
| `post_cold` | `null`, or complete physical MAIN/RIR, eight option values, live IFF start/last, EN_SW and SW_FUSING state, GFW boot, FBP status, card/board digests and distinct capture ID. |

The eight option names are `OPT_FBP_DISABLE`, `OPT_FBPA_DISABLE`, `OPT_FBIO_DISABLE`, `OPT_ROP_L2_DISABLE`, and the corresponding four `*_DEFECTIVE` fields. The fixed addresses are `0x00820364`, `0x00820368`, `0x0082036c`, `0x008202c4`, `0x008205cc`, `0x008205d0`, `0x008205d4`, and `0x008205e8` in that order. Address names are limited to this diagnostic model; they are **not** added to XRAY's permanent IFF allowlist.

## Pair masks and companion check

An FBP bit `b` expands to companion bits `(3 << 2b)` in each of FBPA, FBIO and ROP/L2. This is a **deliberately narrow full-pair model**, not a generic GA100 defect decoder: a real card may contain independent partial companion defects and will be refused. The baseline must have complete two-bit companion expansion for both DISABLE and DEFECTIVE. The selected pair must be disabled and marked defective in both FBP fields. The reviewer clears only that pair in all eight target values and preserves every other bit. It rejects a supplied pair or companion mask that differs from the computed mask. This catches the published `{7,8}`/`{9,10}` companion mask swap.

| Pair ID | FBP mask | Companion mask | Interpretation |
|---|---:|---:|---|
| `0-3` | `0x00000009` | `0x000000c3` | Candidate physical pair; role must be established per card. |
| `1-4` | `0x00000012` | `0x0000030c` | Present in the reported `0x852 → 0x840` specimen. |
| `2-5` | `0x00000024` | `0x00000c30` | Candidate physical pair; role must be established per card. |
| `6-11` | `0x00000840` | `0x00c03000` | Often described as the dummy site; never infer functionality from mask arithmetic. |
| `7-8` | `0x00000180` | `0x0003c000` | Corrected companion mask. |
| `9-10` | `0x00000600` | `0x003c0000` | Corrected companion mask. |

This six-pair topology and the `8 GiB × active FBP` capacity number are **arithmetic hypotheses**. An 80 GiB result is not established by the mask alone. A candidate may represent an unpopulated stack or a hidden defect.

## Preview and observation gates

The preview models **EN_SW first, then the captured active physical IFF stream, then the eight fixed HBM option writes**. The word “stock” in the request means the caller claims this active stream is the original boot sequence; byte equality and a digest do not prove factory provenance. The reviewer derives the software interval from the captured live IFF bounds, verifies the physical gap is blank, and emits the preview words and digest for offline comparison. It does not silently assume rows `488–507` or a fixed FF frontier. If the active stream has a different length, the interval is recomputed.

The post-FLR consistency gate compares the **entire** caller-supplied volatile SW-IFF readback with the overlay preview, checks the separate RIR read, confirms the reported IFF interval and eight option values, checks `GFW_BOOT=0x3ff`, compares `STATUS_OPT_FBP` with the target, and checks LTC count against two per active FBP. Exact status equality and two LTCs per FBP are **specimen-model checks**, since other floorsweep contributors could change them; they are not universal GA100 rules. If a separate physical MAIN capture is supplied, the reviewer compares it with baseline and reports that result independently. The volatile readback is **never** called a physical fuse image. MMU LMR is retained in the report but not promoted into a universal formula. A mismatch is reported as an issue. A match means only that the supplied observations are internally consistent; it does not prove a successful FLR or a healthy memory stack.

The post-cold gate compares complete MAIN/RIR, all eight options, IFF pointer, override controls, GFW boot and FBP status to the baseline. This tests the **claim** that a zero-burn volatile experiment restored on cold power. It is not proof of a real power cycle. The submitted images and identities have no independent acquisition attestation. `execution_authorized`, `physical_validation_proven`, `volatile_write_performed`, and `otp_write_performed` remain `false` for every report.

Before interpreting a live experiment as healthy, independently collect: same-die identity and boot IDs, the untouched baseline and post-FLR full reads, driver-visible capacity, full address/data tests across the added HBM range, ECC counters and Xid logs, repeated cold-boot restoration, and a long stability soak. The reviewer intentionally does not generate a permanent FF/IFF burn plan from these inputs.

## SM follow-up

Unlocked SM count is a separate experiment. An offline SM health report should bind pre/post topology masks to the same die, enumerate each newly visible SM ID, run operation-class stress on each ID, record clocks/power/ECC/Xid and driver masking, and distinguish factory defective bits from disabled-but-good bits. The HBM reviewer does not infer SM health or supply a generic MMIO writer for SM overrides.

Evidence basis: the user-supplied December 15 SW-IFF + GPU-only FLR note and [scrameta/iff_apply](https://github.com/scrameta/iff_apply) for the reported stock-first composition. Both are treated as experimental reports; the reviewer validates the arithmetic and submitted byte images, not the physical outcome.
