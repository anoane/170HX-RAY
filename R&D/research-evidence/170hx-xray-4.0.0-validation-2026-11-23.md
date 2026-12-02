# 170HX-XRAY 4.0.0 validation freeze

Date: 2026-11-23 (Europe/Rome)

This record binds the completed RAY→XRAY identity migration, offline tests,
Linux helper build and immutable four-card evidence. It is not electrical
qualification, OTP authorization, or proof of unavailable hardware states.

## Release identity

| Surface | Identity |
|---|---|
| frontend | XRAY 4.0.0; schema `170hx-xray-v1` |
| observation helper | module 4.0.0; ABI 6; ioctl magic `X`; `/dev/170hx_xray` |
| candidate planner / compiler | 0.4.0 / 0.4.0 |
| inert executor / complete packager | 0.2.0 / 0.3.0 |
| live protocol compatibility | intentionally none with retired ABI 5 |
| offline input compatibility | explicit normalization of known immutable RAY envelopes only; paths/prose/raw bytes/digests are not rewritten |

Project-owned Python/C identifiers, functions, variables, classes, defines,
module/device names, fresh schemas and profile names are XRAY/Xray/xray. Legacy
RAY strings remain only as labeled input-compatibility atoms or immutable
historical paths.

## Current test evidence

| Surface | CPython 3.9-slim | CPython 3.14-slim | CPython 3.15.2 |
|---|---:|---:|---:|
| research package | 169/169 | 169/169 | 169/169 |
| sanitized package | 170/170 | 170/170 | 170/170 |
| workspace companion tools | 147/147 | 147/147 | 147/147 |
| frontend self-tests | both pass | both pass | both pass |
| inert OTP host oracle | pass; backend absent | pass; backend absent | pass; backend absent |

The code targets Python 3.9 syntax/APIs. Both package suites pass when launched
from their own directories, closing the pre-freeze cwd-sensitive
source-resolution defect. The container runtimes were official slim images;
3.15.2 was the local runtime. Container runs set
`PYTHONDONTWRITEBYTECODE=1`; reaching and passing the tools suite under `set -e`
also proves that both preceding container frontend self-tests passed.

The exact XRAY helper source built on `ai-ws` against Linux
`6.12.116+deb13-amd64`. Module 4.0.0, ABI-6 layout, `X` ioctl encodings,
vermagic, and the inert OTP oracle passed; the module was never loaded and no
GPU was accessed. See
[`170hx-xray-4.0.0-linux-build-2026-11-23.md`](170hx-xray-4.0.0-linux-build-2026-11-23.md),
SHA-256 `92400218eb46b8cfb31b11f52711129ba4398b335391bc82fd86db4c8ea74e40`.

## Controlling generated evidence

| Object | Exact identity/result |
|---|---|
| immutable live read source | legacy full-dump index `4078f8fa0e08944289dd7073e5b55b334f5dd968b04296f50164313e40491b46`; 249-entry manifest `7399c5ddc24fcaa6fa3b4265282e633f1fb2612fa825fb33917e3bf6af355f92` |
| four-card/eleven-profile XRAY candidate | `21716beb9b9b9cb85e55a8f3078ee9c66dc5a843b995e0c26abe6ce92388ed9a` |
| public-plan reproduction | `0eb245229cbdf7e1947f040609ad30cb4f2ed5a5e0392d4c137c5c6928dcff32` |
| four-card/seven-profile XRAY v2 matrix | 28/28 verify; canonical checksum `c81315b15acfa8ece2995b9d00c58a28e356dec55716b14e1e9a7e9122dd6d74` |
| complete read/plan bundle | `valid=true`, 552/552 plus relocated verification; index `3b50f1ded6376a1d9433d8a9efe19d1fd3cbe4248815ed99899b5d9be24ccaeb`; manifest `5119106993dae7286b2c88168081fd212f1aff51fc693d6ffe24ab681a4acb2f` |
| final four-card active diagnostics | `full.json` `3a6ec00360178ea545fd3e8dee03dfa4b7e41fa9514b147ff73fa5a2dceb2b87`; completed, verified cleanup |

Exact generating/verification tool identities are:

| Tool | Version / SHA-256 |
|---|---|
| XRAY frontend | 4.0.0 / `26373c192c92c5f2c00e593d5ee3b17ed519f680852ef3c945d5b40303fdd3df` |
| sanitized XRAY frontend | 4.0.0 / `e3d86a2e4f0f876b7abeb37b05eba204a15fe67127293685dde1264273a634da` |
| candidate planner | 0.4.0 / `9377843e54e44d62cfee04f281f7682606cac2174eaecf5c896704b1d33ea17f` |
| manifest compiler | 0.4.0 / `a51651f800740f3aa67a3c9b4adbd6e9986789f80802a547b39d9266af13c6d3` |
| inert executor | 0.2.0 / `1eb1001af5929fe6421c4d80628bef5297a7a45e9d216216a6b14125fdb45fd2` |
| complete packager | 0.3.0 / `9a9e9bececac8389354df8a7ac78a4eea098a13b99ab52b9a21d34654e5518f0` |
| public-plan reproduction | `f0fd6422cfe5823edf9bfd400ba6037626499ac244f82f44918094d7a837e25d` |
| diagnostics orchestrator / CUDA source | 1.1.0 / `6efa6d2950736d465b1b7a1e13288b8e33b19f7ec78d15291dfa0900ec611d87`; `91bb7fd9b415f92e07dfacccb9f5da60e98f88ef6115cfd7d12e0243637b6fd6` |
| focused diagnostics tests | 22/22 per edition / `c6a6b22452fab682b5eb989d7802f8635ecf7f30ee10f80ffaa96eabfc9dbd18` |
| VFI append backend | `093c5cf9aa270dfcda0f87b52e5e5b0a508cf5b7e583e396be3801cdc13fe7dd` |

The regenerated compatibility path preserves immutable source provenance:
legacy inputs remain labeled `170HX-RAY` 3.6.1, while new generated envelopes
are XRAY 4.0.0. No impossible `170HX-XRAY` 3.x producer identity remains.

The candidate recomputes per-specimen ceilings from defect masks rather than a
fixed capacity/count:

| BDF | current→target HBM | current SM | defect ceiling | no-override projection |
|---|---:|---:|---:|---:|
| `0000:01:00.0` | 64→80 GiB | 74 | 112 | 108 |
| `0000:41:00.0` | 64→80 GiB | 74 | 124 | 120 |
| `0000:82:00.0` | 64→80 GiB | 74 | 124 | 120 |
| `0000:c1:00.0` | 64→80 GiB | 74 | 126 | 122 |

The same formula supports exact 64/80/96-GiB classes and up to 128 SM for a
specimen whose qualified defect masks permit them. A defect ceiling is not a
stability guarantee; A100 identity/VBIOS/GSP may require EFI/driver floorsweep
work to expose SMs, while the CMP-retaining branch may require software PCIe
Gen4 enablement.

## Recoverability and evidence boundary

The final RAY-named 3.7.0 state was frozen before migration under
`release-backups/pre-xray-3.7.0-2026-11-23/`. All three archives passed
`tar -tzf` and canonical checksum verification. The backup `SHA256SUMS` itself
hashes to `000d117a26d84147e147c710a193da9ae5a0009c670e63a7b7c464478b211ae9`:

- research package: `565ba82a70b012c4bc2bc41db72a2a6dcdac8561a5a354ed4ad55e6e58dc521c`;
- sanitized package: `a50b8314b25e4892dc8fe9c2380445fdfde888dc1b65b66eb4dbae0d55e57282`;
- control surface/evidence: `deca8af39ca5aca9efee079a6b6a73c913058ac7cc48d8933400f723d288b39d`.

Established: deterministic XRAY migration, exact captured stock-`20c2` read
surface, supported conversions, topology arithmetic, planning/manifests,
hardware-inert package construction, Linux buildability and ABI identity.

Unavailable and not fabricated: a live held-glitch `2080`, live converted
`20b5`, official universal GA100 descriptor/official `S/E`, electrical OTP
qualification and interruption recovery, cold persistence, signed A100 VBIOS
migration, and post-unlock feature/stability proof. No XRAY validation run
authorized or executed OTP programming.
