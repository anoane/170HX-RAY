# 170HX-RAY 3.7.0 pre-XRAY validation freeze

Date: 2026-11-23 (Europe/Rome)

This record freezes the last `RAY`-named implementation before the ordered
`XRAY` identity migration. It binds software tests and immutable retained
evidence; it is not electrical qualification, OTP authorization, or proof of a
hardware state that was not observed.

## Release identity

| Surface | Identity |
|---|---|
| frontend | RAY 3.7.0; schema `170hx-ray-v1` |
| observation helper | module 3.7.0; ABI 5 |
| candidate planner | 0.3.1 |
| v2 manifest compiler | 0.3.3; `e66a2fca80ccc718eb08be9dd989bfac1728b30e8c2efff9ebf71dc011646de2` |
| complete-bundle packager | 0.1.1; `7695127fe7bb51af669cce1d2eafa02b2d93eec2664b5aea147685606ddc05d5` |
| normal source ledger | [`../170HX-RAY/RELEASE_HASHES.md`](../170HX-RAY/RELEASE_HASHES.md) |
| sanitized source ledger | [`../170HX-RAY-SANITIZED/RELEASE_HASHES.md`](../170HX-RAY-SANITIZED/RELEASE_HASHES.md) |

The two package ledgers hash every regular release file other than themselves,
exclude bytecode/cache files, and explicitly avoid a self-reference cycle.

## Test matrix

| Surface | CPython 3.9 | CPython 3.14 | CPython 3.15.2 |
|---|---:|---:|---:|
| research package | 154/154 | 154/154 | 154/154 |
| sanitized package | 155/155 | 155/155 | 155/155 |
| workspace companion tools | 123/123 | 123/123 | 123/123 |

The final local 3.15.2 replay on 2026-11-23 passed 154, 155, and 123 tests
respectively. The official `python:3.9-slim` and Python 3.14 container runs
passed the same counts. The earlier 3.9 failure
from use of `int.bit_count()` was corrected by a local popcount implementation
before the controlling artifacts below were regenerated.

The integration tests deliberately bind retained evidence outside each package.
Compiler 0.3.3 resolves candidate-internal repository paths from the candidate
location rather than the process working directory. The complete research and
sanitized suites pass both from the workspace root and from inside their package
directories; a dedicated companion-tools regression covers the cwd-independent
resolver. The conventional workspace-root invocation is:

```sh
python3 -m unittest discover -s 170HX-RAY/tests -p 'test_*.py'
python3 -m unittest discover -s 170HX-RAY-SANITIZED/tests -p 'test_*.py'
python3 -m unittest discover -s tools/tests -p 'test_*.py'
```

The sanitized package remains operationally self-contained for its shipped
CLIs; its exact-current integration fixture is intentionally not embedded
because that fixture is private retained card evidence.

## Controlling evidence and generated products

| Object | Exact identity/result |
|---|---|
| immutable live read bundle | index `4078f8fa0e08944289dd7073e5b55b334f5dd968b04296f50164313e40491b46`; 249-entry manifest `7399c5ddc24fcaa6fa3b4265282e633f1fb2612fa825fb33917e3bf6af355f92` |
| four-card/eleven-profile candidate | `d9a7fcbbd6e36bbe84b7c9e98cb1ab7a06056ad5695aab9d7354541d75710d98` |
| public-plan reproduction | `fcdf41a274191a8de6d618f4417298434eaad001dd9b84d3f7b13901a1892903` |
| four-card/seven-profile v2 matrix r3 | 28/28 JSON manifests pass strict compiler/runtime verification; standard two-space `SHA256SUMS` passes `shasum -c`; checksum-file SHA-256 `4be93bf9afa1a61daab8e0660ffb753bb5e926579a708d8b13edc546e499a08b` |
| complete read/plan package r5 | verifier `valid=true`, 547/547 entries; index `8dbd3db84dcb281fdc7795e2411f529a2c5161a615bba5a999f181d77ff70283`; manifest `bafb3cba4a8dd43e98d577d4417b62f8904984617313560bc6931ed1f59cf6fd` |
| Linux helper build | exact source built on `ai-ws`, kernel `6.12.116+deb13-amd64`; module 3.7.0, ABI 5 oracle and vermagic pass; no load/device access; [build record](170hx-ray-3.7.0-linux-build-2026-11-23.md) |

The superseded r2 matrix exposed a generator defect: its checksum lines omitted
the path delimiter. The r2 directory was preserved rather than rewritten.
Compiler 0.3.3 and the r3 matrix add cwd-independent source resolution and emit
a standard two-space checksum manifest; all 28 strict verifications and
`shasum -c` pass. Packager 0.1.1 independently validates that exact canonical
matrix checksum before copying anything; the r5 complete package was rebuilt
from r3 and independently revalidates every manifest.

The complete-package narrative previously retained the pre-3.9 candidate hash
`e603305d...`; it is corrected in the current report to the `r2` source digest
`d9a7fcbb...`, which already matched the package's embedded `index.json`.

## What is established

- Exact-current observation of four `10de:20c2` cards at the retained state:
  passive, BAR-read, semantic MAIN/RIR, with no OTP command.
- Strict covered format round trips, 1,091-candidate/1,066-safe register census,
  and explicit exclusion of 25 stateful ports from the safe registry.
- Defect-preserving 64/80/96-GiB HBM closure and up-to-128-SM topology
  arithmetic, independently replayed for all four card specimens.
- Four cards times eleven non-executable candidate profiles and four cards times
  seven sealed-v2 policy manifests.
- Both `public-direct-compat` and `evidence-led-guarded` host state machines,
  including post-SENSE `RESENSE_DISABLE==1` refusal logic.
- An isolated Level-2G glitch-read contract that refuses unless the held-state
  predicates are satisfied and never substitutes ordinary MAIN/RIR evidence.
- Complete offline packaging of the three observed read levels, all 44 current
  plans in all declared formats, and all 28 manifests.

## Explicit unavailable specimens and qualifications

The following are not converted to GO by user authorization because their
required physical states were unavailable and were not fabricated:

- no live held-glitch `10de:2080`, `DSOV=0` Level-2G specimen;
- no live converted `10de:20b5` specimen;
- no authoritative universal GA100 physical descriptor or official `S/E`;
- no dynamic KASAN/KCSAN/lockdep campaign for this exact release;
- no electrically instrumented OTP pulse, interruption-prefix electrical test,
  cold-boot recovery, or persistent fuse result;
- no capacity-matched signed A100 VBIOS migration; and
- no post-unlock HBM, all-SM, Gen4, NVLink, media, GDS, P2P, or long-duration
  stability proof for a converted/glitched card.

Software parsers, planners, refusal paths, fixtures, and host transaction models
for those states can be GO while specimen-level conclusions remain unavailable.
No retained 3.7.0 run authorized or executed OTP programming.
