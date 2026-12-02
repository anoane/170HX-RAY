# Exact-current RAY 3.7.0 experimental v2 manifest matrix

This directory freezes 28 compiler outputs: four exact `10de:20c2`
specimens times the seven field/stage profiles independently admitted by the
experimental VFI append policy. Every file passed both compiler and runtime
policy verification.

These files are offline planning artifacts, not burn authorizations. Every
manifest records `execution_eligible=true`, `execution_authorized=false`, and
`hardware_backend_invoked=false`. No retained run opened the live programming
backend, emitted a pulse, or claimed electrical/cold/feature qualification.

## Exact bindings

| Item | Identity |
|---|---|
| candidate | `170hx-ray-specimen-plans-exact-current-level3-native-v3.7.0-r2-2026-11-23.json`, SHA-256 `d9a7fcbbd6e36bbe84b7c9e98cb1ab7a06056ad5695aab9d7354541d75710d98` |
| native observation | RAY 3.6.1 four-card Level-3 observation-003; each manifest reopens the exact selected card and pass-1 MAIN/RIR bytes |
| RAY decoder | 3.7.0, SHA-256 `0a1a8f03cfb97e0c8298a32966cfbcf6756af128d2b7ec6935d8242ffe27b5ef` |
| candidate planner | 0.3.1, SHA-256 `65286bc83238611f5420fea850c5bd9c876c5974d12fe910d4c19f57279bc316` |
| manifest compiler | 0.3.2, SHA-256 `67434cee43b21fe151ebf1a053b57c7ad729d58c5caca802fe22363151b9db29` |
| VFI runtime policy | SHA-256 `696b4b817145716f0d5762dcb721f66b21fccded45f4f8f2e71e0168e89bb953` |
| legacy independent validator | SHA-256 `a6b2c9f8d7bf915c124e2e31e6ce33e04e7f2f072bb2860d094e40d8b936d039` |
| manifest checksums | SHA-256 `730873ce76e8cd544b3b58d8aaa49c9bbac01b37a113b010591ad8ffcf9adb33` |

The exact profiles are:

- `specimen-80gb-hbm` (canonical historical ID; target is calculated as the
  specimen's 64/80/96-GiB defect ceiling);
- `specimen-more-sm`;
- `ray-common-permanent-topology`;
- `specimen-nvlink-global`;
- `specimen-pcie-gen4-isolated`;
- `specimen-a100-20b5-identity`; and
- `specimen-sys-pipe-to-defect-experimental`.

The combined topology profile is ordered as memory/shared prerequisites,
TPC/PES compute prerequisites, FBP activation, then GPC activation. It excludes
identity, PCIe, NVLink, VBIOS, and software-policy changes so either documented
post-cold branch can be selected afterward.

## Verification

```sh
for manifest in research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.7.0-r2-2026-11-23/manifests/*.json; do
  python3 tools/170hx_vfi_append_manifest.py verify --manifest "$manifest" || exit
done

(cd research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.7.0-r2-2026-11-23 && \
  shasum -a 256 -c SHA256SUMS)
```

The live gates remain unsatisfied in this evidence set: no selected card is in
a fresh held `DSOV=0` state, no review receipt exists, no electrical pulse
source/timing was qualified, no cold persistence capture exists, and no
post-unlock feature/stability result exists.
