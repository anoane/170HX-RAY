# 170HX-RAY 3.4.0 validation and residual-risk record

Date: 2026-11-23 (Europe/Rome)  
Disposition at this retained freeze: **read/decode/offline planning and Level 2
validated; Level 3 had not yet run.** Exact-current four-card `20c2` Level 3 and
the final full-dump release were completed later the same day. The controlling
record is now
[`170hx-ray-final-release-audit-2026-11-23.md`](170hx-ray-final-release-audit-2026-11-23.md).
Live `20b5`/`2080`, electrical programming, volatile/OTP execution, cold
recovery and post-unlock stability remain unvalidated.

## What changed

3.4.0 is a correctness release, not a fuse writer. It closes six parser/conversion
failures, mechanically audits the complete read registry and ABI boundary, corrects
the TPC-layer expression, hardens FF/IFF/RIR/capacity decoding, and adds a separate
non-executable four-card candidate-plan generator plus an independent oracle.

The corrected restricted TPC expression is:

```text
disable | (reconfig & ~reconfig_override)
```

It matches 32/32 retained GPC samples; the former
`(disable | reconfig) & ~reconfig_override` matches only 8/32. This remains
unassessable when control or disable-extend is nonzero. GA100 RIR remains the
Ampere-specific linear form: bits 15:2 are address, bit 1 is forced data and bit 0
is enable. `0x0923` therefore means slot 14, address 584, data 1. The generic
permuting RIR encoder is not wired on Ampere.

## Exact identities at the pre-Level-3/full-dump freeze

| Item | SHA-256 |
|---|---|
| research `170HX-RAY.py` | `a2b8c72af86964f464dc26629eb2e869aa12067fc92973b565cb0ac54c568816` |
| sanitized `170HX-RAY.py` | `efbeefac5070c070dedb2bfb6b7f4cf417cad2f117bd25af64f15bc63a8d4f1b` |
| kernel source | `e67f39057367096905c39cac305ea80b00f84bdca90b8d1c10f07951a56b3e2d` |
| Linux-built helper used for live capture | `459346ba073ff17c6821a3f5e751dfff1cb34cf4d2deb3854960a35da4ac701c` |
| candidate planner | `626d92f782fa29b189b41b57127decff5b6fe9b482df65f5e09a1ef5ca2d5936` |
| independent candidate oracle | `6b1d89d222f06f6fc4b89bac1bf25e33f04a82b70e6a4c470d4ac1f2a16b5415` |
| four-card candidate artifact | `ea4d112614435734ff5f2ebcbf229f763b8d73dcfde407bb6be7ec092e371641` |
| public-source auditor | `b40080ee701eecc820195fa53979affb5ba2575d05dc764505b2bd68623cfded` |
| public-faithful audit | `a57bcb6ece059c126ff4c1dfe379f6fc42d492e9779d894d78ee7322ff1bd55e` |

The public-faithful auditor normalizes four retained histories. PLAN-01 is now
closed separately by the offline executable-planner reproducer: tool SHA-256
`db3c0a8445e1ef84b923d4464428ae811417085d1e230e02f827a2168ccafd77`,
test SHA-256 `16f6a3830820487de05bba606c9c166486e0951198593e4d2ec198be990688ce`,
machine artifact SHA-256
`828e63f86f94b2f31c32bc8611bedfadf0b4557232c7072e15406eb9e53b7b6b`.
It executes every distinct retained offline planner lineage on all four captures;
the decoder-only ga100-fuse-re corpus is inventoried rather than misclassified as a
planner.

## Automated and compatibility validation

| Gate | Result |
|---|---|
| research unit suite | 30/30 PASS on Python 3.14.8 and 3.15.2 |
| sanitized unit suite | 28/28 PASS on Python 3.14.8 and 3.15.2 |
| candidate-planner adversarial oracle | 11/11 PASS on Python 3.14.8 and 3.15.2 |
| public-planner reproduction | 16/16 machine assertions and 12/12 tests PASS on Python 3.14.8 and 3.15.2 |
| built-in self-test | PASS for both editions on both interpreters; generated artifact has 27 checks |
| Python 3.9 compatibility | grammar/API parse PASS; no real 3.9 runtime was available, so runtime support is unclaimed |
| import/export | all eight declared MAIN outputs re-import; real xPatrik, ga100-fuse-re and four Danylo fixtures pass |
| registry | 1,066/1,066 Python/kernel allowlist equality; 25 stateful I1500 DATA ports excluded |
| kernel build | exact source builds on `ai-ws` Linux 6.12.116; `W=1` build completes without a warning |
| helper lifetime/exclusive-open probe | PASS: a second privileged open returned `EBUSY`; removal while the first fd remained open was refused as in-use; close then removal succeeded and the module was absent |
| sanitization | exact forbidden internal names/paths absent; public/synthetic sanitized decoder tests are self-contained |

The property corpus includes 200 generated row mappings, 64 alias collisions, 250
FF differential vectors, exhaustive 14-bit RIR address/data round trips, malformed
IFF/RIR/JSON cases, and re-signed planner tamper cases. This is strong regression
coverage, not a proof over every byte string.

Generated machine records:

| Artifact | SHA-256 |
|---|---|
| self-test | `7ed15608ebfc41b913fd315eb86aed0a7b9c0a760583a27dc591e3633b1fa524` |
| registry audit | `a0a7ec24f267c996508c5af3d54ddbc1870c51663d8d55dec6c618425d208756` |
| schema | `3551552e104ca9ee614ac4f9ae96588e586041493227592704c6d334dcb1b6c8` |
| dump-format contract | `6121b2ba8f9d27e4d04ae5809d0566d7da386d18662882881cb233c94b9e209c` |

## Exact-current hardware result

The exact 3.4.0 helper was loaded with bound controller access disabled,
allowlisted READ32 enabled, and the `20b5` controller gate disabled. NVIDIA stayed
bound and the existing allocations remained. The controlling artifact
`170hx-ray-ai-ws-live-3.4.0-2026-11-23/level2-all-safe-exact.json` has SHA-256
`55b150f0c2e80ab60d401ef39a8a76e343007a7ee864a9c8331e13f067d889b4`.

It records four cards, three passes, 1,066 requested offsets per card/pass and
13,080 allowlisted reads. All four are coherent: no read errors, required-stability
changes or sentinel changes; zero device-MMIO writes, controller commands and OTP
commands; no new Xid; identical before/after allocation snapshots. Five I1500
shadow-WDR changes on card 01 are explicitly classified volatile. The module was
removed afterward.

The explicit Level-1 metadata artifact is SHA-256
`01cf05cca203d0e3abb279478f27542f7fdb00fb54676c36f55e61f34ca43e32`.
A Level-3 request declaring active owners failed closed to passive with zero reads,
writes or commands, SHA-256
`07bf8677f5c763497d55fa646039a6868952c5687581eea6e4ab674bddbfaf6d`.
This is a refusal test, not a current Level-3 transaction test.

## Candidate plans and what they mean

The separate candidate artifact emits ten profiles per card across
`public-corrected`, `specimen-derived` and `ray-best-evidence`, and binds separate
`public-faithful`, `comparison` and `recovery` models. It contains complete old and
proposed 512-row images, every append operation, all `n+1` prefixes, exact RIR
preservation, active-IFF preservation, append-only logical recovery, quarantine of
row 487, recovery reserve, field evidence and post-operation validation design.
The independent oracle reconstructs those properties without importing the planner.

For the four specimens, the empirical frontiers are `F=296/297/298/297`, `B=488`;
defect-bounded projections are 80 GiB and SM ceilings of 112/124/124/126. Those are
topology ceilings, not proof that memory, SMs, PCIe, NVLink or firmware will work.
Every profile remains `executable=false` and `execution_authorized=false`.

The public execution matrix establishes several exact corrections: ffcalc default
emits no PCIe records when current option words are present; Ethan adds only the
isolated PCIe trio and remains fail-open on missing defect keys; kprinssu consumes an
extra same-value no-op row while ending at Danylo's final block map; Danylo's two
retained versions are planner-identical but its SM display is four low per card
because it omits the observed reconfiguration override; public ffplan v2 defensibly
refuses the reserved-chain specimen; and CMPGlitch's primary+PES staging works only
when chained, while naive four-script concatenation collides at row 305 and its PES
script would omit card 01's known `0x7` PES defect. These are 100%-reproduced source
behaviors, not hardware validation.

The built-in RAY comparison plan remains a zero-operation evidence report
(`16ae67333a0b0337600c3193fd93515da61607a9793eaaf4dba3fb90e6a5e7db`).
Its apply artifact is `INTEGRITY_ONLY_BLOCKED`, zero writes
(`fce47ad059d52f6f981197c07603504e9399ed2f57ecf777606916c333e4832a`).
The full-write readiness artifact is `BLOCKED`, backend absent, `EOPNOTSUPP`, zero
writes (`629cc219ff14a69c1acb3bd9888bb3f035ee502cf3111ce8af3f9199241b9730`).

## Firmware and DSOV correction

The bounded firmware scan covers 470 artifacts with zero scanner errors and 36
ELFs. The decisive ROM tuple at absolute `0x6896` is condition-table entry 147,
`<0x00820040,1,0>`, testing `(EN_SW_OVERRIDE & 1) == 0`. It is a read predicate,
not an EN_SW write. Its bytes/index are exact; predicate semantics are 99%; whether
executed DevInit selects it and what operation it gates remain unresolved.

The named SEC2 production DSOV check dispatches only on GA102-and-later in the
retained tree and is a success stub on GA100 (99% for that tree). Target FWSEC has
a validated CRC-status integrity gate and other fuse consumers, but no direct
DSOV/EN_SW/IFF immediate. That literal absence is not proof that no computed or
table-driven consumer exists. No inspected artifact proves cold-persistent non-OTP
`DSOV=0`.

No emulator was run: exact IMEM entry/base, DMEM relocation/state, MMIO model,
privilege/authentication, mailbox and reset state are incomplete. Executing raw
slices under invented state would create false reachability rather than evidence.

## Unverified at this retained freeze

- a real exact-current Level-3 MAIN/RIR transaction and restoration run;
- Level-3 timeout, signal, poison, hot-remove and transaction-race injection (only exclusive-open/module-lifetime behavior was exercised);
- live `20b5` Level 2 or its default-off Level-3 gate;
- any live `2080` glitch-state path;
- current live sysfs/gpcprobe backend parity;
- KASAN, KCSAN, lockdep and long-running kernel stress;
- official GA100 numeric S/E or physical field descriptor authority;
- RIR duplicate precedence and arbitrary non-poison programming;
- controller preparation, program-source voltage/timing, partial pulses or an OTP executor;
- same-session post-glitch recapture, cold boot, recovery, VBIOS migration or feature stability;
- any actual volatile or OTP write.

Therefore 170HX-RAY is not “fully verified in every part.” Its declared read,
decode, conversion and offline-planning boundaries are strongly tested and fail
closed; the unavailable hardware states and irreversible lifecycle remain explicit
blockers rather than inferred success.

The first bullet above is superseded by the later exact-current `20c2` Level-3
evidence. The other identity, sanitizer, descriptor, electrical, write, cold and
feature-stability limitations remain in force as recorded in the final audit.
