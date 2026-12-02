# RAY 3.7.0 complete read-and-plan bundle

Date: 2026-11-23 (Europe/Rome)  
Bundle: `research-evidence/170hx-ray-complete-read-plan-bundle-v3.7.0-r5-2026-11-23/`

This is the controlling hardware-inert package that joins the exact-current
four-card read evidence to every current offline planning surface. It does not
execute a planner, discover hardware, open BAR space, invoke the OTP backend,
or authorize a write.

## Contents and coverage

- all files and all JSON/JSONL/indexed-text/raw-binary transports from the
  verified RAY 3.6.1 full-dump bundle;
- passive, BAR-read and semantic-read observations for all four `20c2` cards;
- an explicit unavailable `glitch-read` record because no independently
  qualified live `2080`/`DSOV=0` specimen was supplied;
- four cards × eleven candidate profiles = 44 plans;
- each proposed 512-row MAIN image as JSON, JSONL, indexed text and raw u32le;
- four cards × seven admitted v2 profiles = 28 sealed manifests; and
- a 547-entry `SHA256SUMS` manifest plus a strict index and the exact packager
  implementation whose hash is recorded by that index.

The bundle deliberately reports `read_level_coverage.complete=false`: the
ordinary three-level ladder is complete, but a glitch-state specimen is an
external-state prerequisite. The unavailable entry has `fabricated=false`.
Skipping that hardware-dependent campaign means preserving this negative fact,
not converting it into a synthetic GO.

## Identities

| Object | SHA-256 / status |
|---|---|
| index | `8dbd3db84dcb281fdc7795e2411f529a2c5161a615bba5a999f181d77ff70283` |
| `SHA256SUMS` | `bafb3cba4a8dd43e98d577d4417b62f8904984617313560bc6931ed1f59cf6fd` |
| embedded packager 0.1.1 | `7695127fe7bb51af669cce1d2eafa02b2d93eec2664b5aea147685606ddc05d5` |
| candidate | `d9a7fcbbd6e36bbe84b7c9e98cb1ab7a06056ad5695aab9d7354541d75710d98` |
| manifest compiler 0.3.3 | `e66a2fca80ccc718eb08be9dd989bfac1728b30e8c2efff9ebf71dc011646de2` |
| r3 manifest-matrix `SHA256SUMS` | `4be93bf9afa1a61daab8e0660ffb753bb5e926579a708d8b13edc546e499a08b`; standard two-space format; 28/28 pass |
| verifier | `valid=true`, zero errors, 547/547 entries |
| hardware access during packaging | none |
| OTP/programming commands during packaging | zero |

## Reproduction

```sh
python3 tools/170hx_full_release_bundle.py build \
  --full-dump-bundle research-evidence/170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/bundle \
  --candidate research-evidence/170hx-ray-specimen-plans-exact-current-level3-native-v3.7.0-r2-2026-11-23.json \
  --manifest-set research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.7.0-r3-2026-11-23 \
  --output NEW-PRIVATE-DIRECTORY

python3 tools/170hx_full_release_bundle.py verify \
  --bundle NEW-PRIVATE-DIRECTORY
```

The builder refuses an existing output, stale planner/decoder bindings,
missing/extra cards or profiles, an incomplete manifest matrix, malformed
images, cross-format disagreement, symlinks, special files and digest tampering.
Its 8-test focused suite includes checksum-format enforcement, format round
trips, and those failure modes.
