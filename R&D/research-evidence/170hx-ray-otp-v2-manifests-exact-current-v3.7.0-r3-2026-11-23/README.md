# Exact-current RAY 3.7.0 experimental v2 manifest matrix (r3)

This directory freezes 28 compiler outputs: four exact `10de:20c2`
specimens times the seven field/stage profiles independently admitted by the
experimental VFI append policy. Every manifest passed both compiler and
runtime policy verification. The r3 supersession fixes cwd-independent sealed
capture resolution and uses a standards-compliant, directly checkable
`SHA256SUMS` file.

These are planning artifacts, not burn authorizations. Every manifest records
`execution_eligible=true`, `execution_authorized=false`, and
`hardware_backend_invoked=false`. No retained run opened the live programming
backend or emitted an OTP command.

## Exact bindings

| Item | Identity |
|---|---|
| candidate | `170hx-ray-specimen-plans-exact-current-level3-native-v3.7.0-r2-2026-11-23.json`, SHA-256 `d9a7fcbbd6e36bbe84b7c9e98cb1ab7a06056ad5695aab9d7354541d75710d98` |
| native observation | RAY 3.6.1 four-card Level-3 observation-003; each manifest reopens the exact selected card and pass-1 MAIN/RIR bytes |
| RAY decoder | 3.7.0, SHA-256 `0a1a8f03cfb97e0c8298a32966cfbcf6756af128d2b7ec6935d8242ffe27b5ef` |
| candidate planner | 0.3.1, SHA-256 `65286bc83238611f5420fea850c5bd9c876c5974d12fe910d4c19f57279bc316` |
| manifest compiler | 0.3.3, SHA-256 `e66a2fca80ccc718eb08be9dd989bfac1728b30e8c2efff9ebf71dc011646de2` |
| VFI runtime policy | SHA-256 `696b4b817145716f0d5762dcb721f66b21fccded45f4f8f2e71e0168e89bb953` |
| independent candidate validator | SHA-256 `a6b2c9f8d7bf915c124e2e31e6ce33e04e7f2f072bb2860d094e40d8b936d039` |
| manifest checksums | SHA-256 `4be93bf9afa1a61daab8e0660ffb753bb5e926579a708d8b13edc546e499a08b` |

The exact profiles are:

- `specimen-80gb-hbm` (the historical ID; the actual target is the calculated
  specimen-specific 64/80/96-GiB defect ceiling);
- `specimen-more-sm`;
- `ray-common-permanent-topology`;
- `specimen-nvlink-global`;
- `specimen-pcie-gen4-isolated`;
- `specimen-a100-20b5-identity`; and
- `specimen-sys-pipe-to-defect-experimental`.

The combined topology profile is ordered as memory/shared prerequisites,
TPC/PES compute prerequisites, FBP activation, then GPC activation. Identity,
PCIe, NVLink, VBIOS, and software-policy changes remain separate so either
documented post-cold branch can be selected afterward.

## Verification

```sh
for manifest in research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.7.0-r3-2026-11-23/manifests/*.json; do
  python3 tools/170hx_vfi_append_manifest.py verify --manifest "$manifest" || exit
done

(cd research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.7.0-r3-2026-11-23 && \
  shasum -a 256 -c SHA256SUMS)
```

The unavailable external-state gates remain explicit: no held `DSOV=0`
specimen, electrical pulse qualification, cold-persistence capture, converted
`20b5` capture, VBIOS migration, or post-unlock stability proof exists here.
