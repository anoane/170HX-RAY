# 170HX-RAY 3.3.0 final validation

Date: 2026-11-23 (Europe/Rome)  
Normal Python SHA-256: `9631ecb7b2944f2acc0e0dc4d292dfbc1619bdd54547e4185955cc1c5faedf56`  
Sanitized Python SHA-256: `9c0ed7f62f4392feac59063678a306585ed43dcc362ad31b9e5cf03b1c49e5b6`  
Kernel SHA-256 (both editions): `003513e974c961aebfe27639a280bc1aba2aae74f2fd161c2591878b0833f4c0`

## Result

The normal and sanitized releases pass their offline suites, the generated safe-read
registry exactly matches the kernel allowlist, all six access names fail closed at or
below their implemented capability, real public-tool fixtures round-trip without
inventing controller/identity claims, every plan remains zero-operation and the exact
normal release source completed a final non-disruptive four-card Level-2 capture.

No volatile or OTP write was executed. No card was unbound, reset, power-cycled or
rebooted during the final live test.

## Runtime and grammar matrix

| Edition/runtime | Result |
|---|---|
| Normal, Python 3.14 | built-in self-test `PASS`, 25 checks |
| Normal, Python 3.15 | built-in self-test `PASS`, 25 checks |
| Sanitized, Python 3.14 | built-in self-test `PASS`, 25 checks |
| Sanitized, Python 3.15 | built-in self-test `PASS`, 25 checks |
| Both, Python 3.9 grammar | `ast.parse(feature_version=(3,9))` `PASS` |
| Both, `py_compile` | `PASS` |

A real Python 3.9 runtime was unavailable, so 3.9 remains a grammar/API baseline,
not a runtime claim.

## Registry and profile invariants

- kernel/Python audit: `PASS`, 1,066 unique offsets on each side;
- duplicate offsets: none; Python-only/kernel-only: none;
- generated shadow manifest: 771 names, 770 primary addresses;
- profiles: core 209, fuse-reference 250, shadow-full 874, hbm-static 322,
  hbm-i1500-latches 442, all-safe 1,066;
- all 25 I1500 `DATA` read-to-advance ports excluded from every ordinary profile and
  the kernel allowlist;
- alias collisions fail closed; expected availability sentinels do not become fuse
  data.

Final generated artifacts and SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `170hx-ray-self-test-3.3.0-2026-11-23.json` | `0978a424c6a559dfec27aa6e09e356de99eb2fc29940bc0743006b1a02936fde` |
| `170hx-ray-registry-audit-3.3.0-2026-11-23.json` | `a3237f2aa2318ee5a105190b22d9c2e5676886f478c6ebf31b50f6618d1c744f` |
| `170hx-ray-schema-3.3.0-2026-11-23.json` | `bd0ce2229545c2923e73ca71b1ff449ecb4ea29002a7b2cfc783b448f8e60cc0` |
| `170hx-ray-dump-formats-3.3.0-2026-11-23.json` | `535d6ddb478ccd7a1191deb3be352ab1da06daf5e6fa8a70536d32f7be70317c` |

## Access-level matrix

The six canonical names were invoked with the metadata backend and driver queries
disabled. This deliberately supplies no BAR helper, so every request above Level 1
downgraded to passive rather than simulating a capability. Each invocation exited 0,
contained zero cards on the macOS test host, and reported zero writes/controller
commands:

| Requested | Effective | Expected disposition |
|---|---|---|
| passive | passive | implemented |
| bar-read | passive | safe fallback: no helper |
| semantic-read | passive | safe fallback: no controller helper/target |
| plan | passive | live capture does not perform plan access; dedicated plan command tested separately |
| volatile-write | passive | no executor; observation-only fallback |
| otp-write | passive | no executor; observation-only fallback |

`apply --execute` exited 2 and created no artifact: no volatile/OTP backend.
Noninteractive `full-write --execute` exited 3, recorded
`refused_non_interactive`, `backend_invoked=false`, zero `FUSEWDATA`/`CMD_WRITE`/
program-source actions, and `EOPNOTSUPP`.

## Real-fixture import/export tests

### xPatrik/CMPGlitch

`ff.json → ray-json → xpatrik-json` preserved all 266 rows and exact `bdf`,
`read_only`, `shadow_only`, `fusectrl`, `crc_status`, `controller_idle` and
`read_errors`. Export required `--allow-unsafe-projection`. Omitting it exited 2,
created no output and explained that the acknowledgement permits serialization only.

### ga100-fuse-re

GPU2 `ga100-fuse-re → ray-json → ga100-fuse-re-json` preserved all 512 MAIN words,
all eight RIR words and exact `card`, `pci` and `desc` identity.

### Danylo backups

All four supplied backup profiles are recognized: three current profiles and one
legacy profile without `rir_observation`. MAIN/RIR hashes are recomputed. RAY's own
`170hx-ray-dstoro-projection-v1` is never detected as an authentic backup and is
rejected by the upstream validator. Its loss report says
`authority_created=false`.

### Other conversion invariants

- raw-u32le is never auto-guessed;
- unknown/failed rows never become zero;
- sparse input cannot become a complete image;
- JSON outputs include exact loss reports;
- ffcalc/xPatrik/Danylo-shaped actionable exports require the unsafe-projection
  acknowledgement but still grant no plan/write authority;
- external reference plans are inventoried only by hash/schema/declarations and are
  never used to construct operations.

## Four-card planner tests

The controlling compare-model artifact is hash-bound to the final coherent Level-2
capture (`2d2b063f...26d65`), covers four specimens × all 11 goals and imports the
historical RAY plan only as a comparison reference. All four specimen evidence
states record `capture_coherent=true`. The artifact declares `executable=false`,
contains zero physical operations and retains every missing proof.

| Artifact | SHA-256 | Result |
|---|---|---|
| compare plan | `837184ceda4dba1b8141853ac40182247148340a92bde5b10b0adb3c8a1f0f99` | four coherent cards, all goals, zero operations |
| apply dry-run | `a9c31999fd18186fd42e6b62a24462ac3e81e09d01afe217739826187fa65419` | `INTEGRITY_ONLY_BLOCKED`, zero writes |
| OTP readiness | `fd02c073c4805b694dd326dda1115e042786fb45911746feb239c6b492b2bca1` | `BLOCKED`, `EOPNOTSUPP`, backend absent |

The plan's absent old/proposed complete images, official descriptor, monotonicity,
prefix, RIR, IFF-frontier, recovery-reserve and source-hash proofs remain explicit.

The Level-2 artifact intentionally has no fresh physical rows. A separate
[`four-card physical-evidence plan set`](./170hx-ray-physical-plan-3.3.0-2026-11-23/)
therefore exercises the same RAY 3.3.0 compare planner against each certified
locked-controller analysis. Every per-card input reports a coherent complete
512-row MAIN image, exact repeated RIR capture and GA100-semantic validity; every
result still assesses 11 goals, declares `executable=false` and emits zero
operations. The empirical `S=222,E=511` bounds remain non-authoritative.

The former three artifacts, which were accidentally bound to the earlier
classifier-chronology capture (`9e0eed...f94e7`, `coherent=false`), are retained
with `-pre-final-capture-` in their filenames. They are historical regression
evidence only and are not the controlling plan/apply/readiness set.

## Final live Level-2 result

On `ai-ws`, kernel `6.12.116+deb13-amd64`, boot ID
`7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`, the exact normal release source was
deployed and its helper compiled:

- module SHA-256
  `a6f721a30389a6fd8899ef1758a4e23ff3bb59114c64f120997106b842998982`;
- deployed 25-check self-test `PASS`;
- deployed 1,066/1,066 registry audit `PASS`;
- helper loaded with `allow_bound_controller=0 allow_bound_read32=1` and removed
  after capture.

The final artifact
`170hx-ray-ai-ws-live-2026-11-23/final-bound-all-safe-root.json`, SHA-256
`2d2b063f112faaff6c35527132df6bc0b61e72b18e340b73843a52075a826d65`,
reports:

- four `10de:20c2:1585` cards, three passes, 1,066 addresses/pass;
- 13,080 direct allowlisted reads;
- zero direct MMIO writes, controller commands, PCI-config/runtime-PM writes and OTP
  commands;
- all four `coherent=true`, zero read errors, required-stability changes and
  within-pass sentinel changes;
- five explicitly volatile I1500 shadow-WDR changes on card 01, none on the other
  three;
- module unloaded, all five pre-existing `anemone` allocations retained and no new
  Xid observed.

This final capture proves the release Level-2 path and corrected availability
classification. It acquired no physical rows and does not replace the certified
2026-11-17 MAIN/RIR captures.

## Sanitized boundary

Case-insensitive scans find no forbidden internal project/path/file/class names in
the sanitized tree. Kernel/UAPI/Makefile are byte-identical. Normalized operational
AST/constants/register semantics match the research edition. The only intended
functional delta is disabled workspace-specific automatic header discovery; an
explicit compatible `--header` still works.

## Final decision

Observation, offline decode, strict conversion and zero-operation planning are
validated. Live volatile and OTP execution remain unsupported and untested by
design. No artifact here authorizes glitching or a permanent write.
