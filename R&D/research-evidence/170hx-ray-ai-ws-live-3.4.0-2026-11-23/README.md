# 170HX-RAY 3.4.0 exact-current live validation

Acquisition date: 2026-11-23 (Europe/Rome)  
Host: `ai-ws`, Linux `6.12.116+deb13-amd64`  
Boot ID: `7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`

## Result and boundary

The exact 3.4.0 research edition was built against the running kernel and tested
without unbinding, resetting, suspending, rebooting, or issuing a fuse-controller
command. The four CMP 170HX cards remained owned by the NVIDIA driver and retained
their existing allocations. The helper was loaded only with:

```text
allow_bound_controller=0 allow_bound_read32=1 allow_a100_controller=0
```

The controlling Level-2 artifact is `level2-all-safe-exact.json`. It contains three
passes over all four cards and reports:

- 13,080 allowlisted `readl()` operations;
- zero direct or helper MMIO writes;
- zero controller commands and zero OTP commands;
- 1,066 requested offsets per card/pass;
- all four cards coherent, with no read errors, required-stability changes, or
  within-pass sentinel changes;
- five explicitly volatile I1500 shadow-WDR changes on card `0000:01:00.0`; and
- no new `NVRM: Xid` line.

GPU state CSVs before and after both helper invocations are byte-identical. The
module was removed at the end of each invocation. The dmesg delta contains only the
expected helper map/banner lines.

This proves the exact-current Level-2 observation path on these four `20c2`
specimens. It does not validate controller Level 3, a converted `20b5`, a `2080`
glitch state, electrical programming, feature sufficiency, or cold boot.

## Access-level probes

- `level1-passive-exact.json` is an explicit metadata-only, no-driver-query Level-1
  capture.
- `level2-all-safe.json` deliberately passed `--owner-busy`; the conservative
  policy did not open the helper and returned a zero-read passive artifact.
- `level2-all-safe-exact.json` is the successful fixed-allowlist Level-2 capture.
- `level3-owner-busy-refusal.json` requested semantic-read while declaring active
  owners. It failed closed to passive with zero reads, writes, or controller
  commands. A real Level-3 transaction was not attempted while workloads were
  resident.

## Exact source/build identity

| Item | SHA-256 |
|---|---|
| research Python source | `a2b8c72af86964f464dc26629eb2e869aa12067fc92973b565cb0ac54c568816` |
| kernel source | `e67f39057367096905c39cac305ea80b00f84bdca90b8d1c10f07951a56b3e2d` |
| UAPI header | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| Linux-built module | `459346ba073ff17c6821a3f5e751dfff1cb34cf4d2deb3854960a35da4ac701c` |
| deployed self-test | `fc00a05a46315f1e5d7ee8e69c892dd2b51d4bc92926041503f90ec710ba1c05` |
| deployed registry audit | `114dbdcbd4fd5bb3458cdd4ae1ce7105e6a3dd015e4a6c664f7e88df6c6dad1e` |
| helper info | `d9015cf14c351640236b9726ac5675619c93511d6ba6aabdf5cd422f7f6a9470` |
| Level-1 capture | `01cf05cca203d0e3abb279478f27542f7fdb00fb54676c36f55e61f34ca43e32` |
| owner-busy Level-2 fallback | `4a996b8c5f252a5ed2d489b5a9dafa18667369bccc0ade9515e4253e660f6944` |
| controlling Level-2 capture | `55b150f0c2e80ab60d401ef39a8a76e343007a7ee864a9c8331e13f067d889b4` |
| Level-3 owner-busy refusal | `07bf8677f5c763497d55fa646039a6868952c5687581eea6e4ab674bddbfaf6d` |

The compiled module is retained only to bind the evidence to the exact Linux build;
its presence is not an installation recommendation.
