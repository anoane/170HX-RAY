# Exact-current XRAY 4.0.0 experimental v2 manifest matrix

This matrix contains 28 compiler outputs: four retained `10de:20c2`
specimens times the seven field/stage profiles admitted by the experimental
VFI append policy. Every manifest passed compiler and runtime-policy
verification, and the canonical two-space `SHA256SUMS` passes `shasum -c`.

These are hardware-inert planning artifacts, not burn authorizations. Every
file records `execution_eligible=true`, `execution_authorized=false`, and
`hardware_backend_invoked=false`. No command in this generation pass opened a
GPU, BAR, helper, GPIO, or programming source.

## Exact bindings

| Object | Identity |
|---|---|
| XRAY candidate | `170hx-xray-specimen-plans-exact-current-level3-native-v4.0.0-2026-11-23.json`, SHA-256 `21716beb9b9b9cb85e55a8f3078ee9c66dc5a843b995e0c26abe6ce92388ed9a` |
| immutable source observation | legacy RAY 3.6.1 four-card Level-3 observation-003; each compiler run reopens and digest-checks the selected ABI-5 capture and pass-1 MAIN/RIR bytes |
| XRAY frontend | 4.0.0, SHA-256 `26373c192c92c5f2c00e593d5ee3b17ed519f680852ef3c945d5b40303fdd3df` |
| candidate planner | 0.4.0, SHA-256 `9377843e54e44d62cfee04f281f7682606cac2174eaecf5c896704b1d33ea17f` |
| manifest compiler | 0.4.0, SHA-256 `a51651f800740f3aa67a3c9b4adbd6e9986789f80802a547b39d9266af13c6d3` |
| VFI runtime policy | SHA-256 `093c5cf9aa270dfcda0f87b52e5e5b0a508cf5b7e583e396be3801cdc13fe7dd` |
| independent candidate validator | 0.2.0, SHA-256 `1eb1001af5929fe6421c4d80628bef5297a7a45e9d216216a6b14125fdb45fd2` |
| matrix `SHA256SUMS` | SHA-256 `c81315b15acfa8ece2995b9d00c58a28e356dec55716b14e1e9a7e9122dd6d74` |

The compatibility-normalized candidate keeps the immutable acquisition producer
as RAY 3.6.1. New candidate and manifest envelopes are XRAY 4.0.0; no XRAY 3.x
producer identity is synthesized.

The profiles are:

- `specimen-80gb-hbm` (historical profile ID; the actual target is calculated
  per specimen and supports exact 64/80/96-GiB classes);
- `specimen-more-sm`;
- `xray-common-permanent-topology`;
- `specimen-nvlink-global`;
- `specimen-pcie-gen4-isolated`;
- `specimen-a100-20b5-identity`; and
- `specimen-sys-pipe-to-defect-experimental`.

The common profile orders memory/shared prerequisites, TPC/PES prerequisites,
FBP activation, and GPC activation. Identity, PCIe, NVLink, VBIOS, and
software-policy changes remain separate sessions so the CMP-retaining or A100
conversion branch can be selected only after cold verification.

## Verification

```sh
for manifest in research-evidence/170hx-xray-otp-v2-manifests-exact-current-v4.0.0-2026-11-23/manifests/*.json; do
  python3 tools/170hx_vfi_append_manifest.py verify --manifest "$manifest" || exit
done

(cd research-evidence/170hx-xray-otp-v2-manifests-exact-current-v4.0.0-2026-11-23 && \
  shasum -a 256 -c SHA256SUMS)
```

Unavailable external-state gates remain unavailable: held `2080`/`DSOV=0`,
electrical pulse qualification, OTP execution, cold persistence, converted
`20b5` capture, A100 VBIOS migration, and post-unlock feature/stability proof.
