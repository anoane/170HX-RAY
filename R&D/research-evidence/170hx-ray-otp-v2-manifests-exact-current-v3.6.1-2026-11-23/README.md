# Exact-current v3.6.1 experimental v2 manifest matrix

This directory contains 24 compiler outputs: four exact `20c2` specimens times
the six field/stage profiles admitted by the experimental VFI append policy.
Every file passed both compiler and runtime-policy verification.

These are **not burn authorizations**. Each manifest says:

- `execution_eligible=true`: its schema, source binding, replay, rows and policy
  are accepted by the narrow experimental backend;
- `execution_authorized=false`: no review receipt, held glitch, live gate,
  electrical qualification, OTP pulse, cold result or feature result is implied;
- `hardware_backend_invoked=false`: generation and verification were offline.

## Bindings

| Item | Identity |
|---|---|
| candidate | `170hx-ray-specimen-plans-exact-current-level3-native-v3.6.1-r2-2026-11-23.json`, SHA-256 `95552f739b016f17cc65146462bd6ceee9b10d01032dd42777afb68d5452e4a6` |
| native capture | v3.6.1 four-card semantic observation, SHA-256 `a33a8d25d7c874ffffa48fa7222e00e171236d074822f028fe990fd1cb6437b2` |
| compiler | `170hx_vfi_append_manifest.py` 0.3.1, SHA-256 `1a6741f5035752e2df0aecd63d4c1a773bb559da13f2bbdfc62c79fd9125159e` |
| backend policy | `otp_vfi_append.py`, SHA-256 `dc146ed3373ff2ede1cfdc464e2f3ec4f53d1fb165409a9b4af073d4d9e0fe81` |
| legacy independent validator | SHA-256 `a6b2c9f8d7bf915c124e2e31e6ce33e04e7f2f072bb2860d094e40d8b936d039` |

The admitted profiles are `specimen-80gb-hbm`, `specimen-more-sm`,
`specimen-nvlink-global`, `specimen-pcie-gen4-isolated`,
`specimen-a100-20b5-identity`, and
`specimen-sys-pipe-to-defect-experimental`. Their names describe research
intent, not a proven functional outcome.

The identity profile has the special sealed commit policy: no test-row-only
mode, no optional first-row pause, and a minimum two-operation DEVIDA/DEVIDB
group. Every other admitted profile permits the one-row/cold/replan shape.
Neither policy eliminates crash, partial-prefix, electrical or boot risk.

## Runtime gates not satisfied here

A real execute attempt would still require, among other checks, a uniquely
selected BDF/profile; exact canonical ownership; a fresh native two-pass DSOV=0
held-state capture no older than 300 seconds; equal hard/FF rows 0..487; exact
live RIR; bound IFF suffix; initial EFP branch selection; an armed-plane
two-pass recapture; a separately reviewed receipt; controlling-TTY phrases;
create-only durable journal; two complete expected-image passes after each row;
and a native post-cold capture plus physical-power attestation. No retained card
currently meets those live prerequisites.

Verify the complete matrix with:

```sh
for manifest in research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.6.1-2026-11-23/manifests/*.json; do
  python3 tools/170hx_vfi_append_manifest.py verify --manifest "$manifest" || exit
done

(cd research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.6.1-2026-11-23 && \
  shasum -a 256 -c SHA256SUMS)
```
