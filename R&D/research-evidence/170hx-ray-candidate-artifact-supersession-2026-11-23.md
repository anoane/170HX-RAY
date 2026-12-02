# 170HX-RAY candidate-artifact supersession — 2026-11-23

Status: **mandatory quarantine notice**. This notice preserves prior artifacts
as evidence; it does not make them executable.

## Superseded artifacts

The following two files were generated before the corrected GA100 PCIe Gen3
field model and before the current planner/source freeze:

- `170hx-ray-specimen-plans-2026-11-23.json`, SHA-256
  `4fc7f9766a66049e0d8c82bf637de1dd8f4a3bc81d75826598b867c728934985`;
- `170hx-ray-specimen-plans-exact-current-level3-2026-11-23.json`, SHA-256
  `d2a163eed2f9f341ba97d19ba329ebe95850afc8b6b4d0c244169273b39f5f1f`.

They contain the obsolete word `0x058009c2` in PCIe-bearing profiles. That
word changes more than the evidenced Gen3 gate and is rejected by the current
independent oracle and v2 compiler. These files are historical evidence only.
Do not feed them to review, preflight, or execution tooling.

The old directory
`170hx-ray-otp-manifests-exact-current-2026-11-23/manifests/` is also
superseded. It contains 40 inert v1 artifacts; 20 include the obsolete word.
They remain retained solely to make the error and its correction auditable.

## Current replacements

- Cross-date/non-executable comparison bundle:
  `170hx-ray-specimen-plans-v3.5.0-2026-11-23.json`, SHA-256
  `e33d2245aaeb29f1e1aa83b02422c3e6516f6a1a84f224dc72150ed503a93edb`.
- Exact-current same-capture Level-3 bundle:
  `170hx-ray-specimen-plans-exact-current-level3-v3.5.0-2026-11-23.json`,
  SHA-256
  `1c700d69ba005dde9cba2c7d6aa43fac978b8fc2ddab63475ce71ec435887b4c`.
- Current v2 compiler output:
  `170hx-ray-otp-v2-manifests-exact-current-v3.5.0-2026-11-23/manifests/`.
  It contains 24 manifests: four cards times the six profiles that survive
  independent semantic proof. All 24 verify and none contains
  `0x058009c2`.

The corrected isolated PCIe record is block 39, logical `0x0782 -> 0x0582`,
encoded as `0x058209c2`: clear bit 9 while preserving bit 1. Composite profiles
that also contain unexplained `WHOLE_WORD_EMPIRICAL` changes remain refused by
the v2 compiler.

Neither replacement candidate is execution authority. A v2 manifest still
requires exact live gates, a separately reviewed receipt, a held DSOV=0 window,
one-shot journaling, and independent cold verification.
