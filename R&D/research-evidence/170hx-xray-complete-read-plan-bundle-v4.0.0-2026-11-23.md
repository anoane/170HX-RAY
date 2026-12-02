# XRAY 4.0.0 complete read-and-plan bundle

Date: 2026-11-23 (Europe/Rome)  
Bundle: `research-evidence/170hx-xray-complete-read-plan-bundle-v4.0.0-2026-11-23/`

This is the controlling hardware-inert package joining the retained four-card
read evidence to every current XRAY offline planning surface. Packaging did not
discover hardware, open BAR space, execute a planner, invoke the OTP backend,
or authorize a write.

## Contents and coverage

- every file and JSON/JSONL/text/raw-binary transport from the verified legacy
  RAY 3.6.1 full-dump bundle, copied byte-for-byte;
- passive, BAR-read and semantic-read observations for all four `20c2` cards;
- an explicit unavailable `glitch-read` record because no independently
  qualified held `2080`/`DSOV=0` specimen was supplied;
- four cards × eleven XRAY candidate profiles = 44 plans;
- each proposed 512-row MAIN image as JSON, JSONL, indexed text and raw u32le;
- four cards × seven admitted v2 profiles = 28 sealed manifests; and
- a strict index, the exact packager source, five exact semantic-verifier
  dependencies, and a 552-entry `SHA256SUMS`.

The bundle deliberately reports `read_level_coverage.complete=false`: the
ordinary three-level ladder is complete, while glitch state remains an external
hardware prerequisite. The unavailable entry has `fabricated=false`.

## Exact identities

| Object | SHA-256 / status |
|---|---|
| bundle index | `3b50f1ded6376a1d9433d8a9efe19d1fd3cbe4248815ed99899b5d9be24ccaeb` |
| bundle `SHA256SUMS` | `5119106993dae7286b2c88168081fd212f1aff51fc693d6ffe24ab681a4acb2f` |
| embedded packager 0.3.0 | `9a9e9bececac8389354df8a7ac78a4eea098a13b99ab52b9a21d34654e5518f0` |
| XRAY candidate | `21716beb9b9b9cb85e55a8f3078ee9c66dc5a843b995e0c26abe6ce92388ed9a` |
| manifest compiler 0.4.0 | `a51651f800740f3aa67a3c9b4adbd6e9986789f80802a547b39d9266af13c6d3` |
| manifest-matrix `SHA256SUMS` | `c81315b15acfa8ece2995b9d00c58a28e356dec55716b14e1e9a7e9122dd6d74`; 28/28 strict verification and `shasum -c` pass |
| verifier | `valid=true`, zero errors, 552/552 entries; relocated copy also passes |
| hardware access / OTP backend | none / not invoked |

## Reproduction

```sh
python3 tools/170hx_full_release_bundle.py build \
  --full-dump-bundle research-evidence/170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/bundle \
  --candidate research-evidence/170hx-xray-specimen-plans-exact-current-level3-native-v4.0.0-2026-11-23.json \
  --manifest-set research-evidence/170hx-xray-otp-v2-manifests-exact-current-v4.0.0-2026-11-23 \
  --output NEW-PRIVATE-DIRECTORY

python3 tools/170hx_full_release_bundle.py verify \
  --bundle NEW-PRIVATE-DIRECTORY
```

The builder refuses an existing output, stale planner/decoder bindings,
missing or extra cards/profiles, a malformed or incomplete canonical manifest
checksum, inconsistent formats/images, symlinks, special files and digest
tampering. Self-consistency is not authenticity: `SHA256SUMS` is unkeyed, and
the bundle does not establish electrical safety, cold persistence, conversion,
or feature stability.

Packager 0.3.0 copies the exact frontend, candidate planner, manifest compiler,
candidate validator and VFI policy used for semantic verification. Verification
resolves only those bundle-local dependencies, so the sealed package verifies
after relocation without the source workspace.

The compatibility-normalized candidate preserves its immutable input producer
as RAY 3.6.1; the bundle contains no impossible XRAY 3.x source identity.
