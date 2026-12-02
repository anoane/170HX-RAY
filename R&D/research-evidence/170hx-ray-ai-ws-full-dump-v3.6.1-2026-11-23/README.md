# Exact-current 170HX-RAY 3.6.1 four-card full dump

Date: 2026-11-23  
Host: `ai-ws`, Linux `6.12.116+deb13-amd64`  
Boot ID: `7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`

This directory is the controlling exact-current observation bundle for the four
installed CMP 170HX devices. It moves the covered `20c2` Level-1, Level-2 and
Level-3 acquisition paths to **GO for this exact host/card state**. It does not
authorize or prove OTP programming, conversion, or every decoded field semantic.

## Exact implementation identity

| Component | SHA-256 |
|---|---|
| `170HX-RAY.py` 3.6.1 | `25c88f47f3793cd95e959c67871d603e6de887dd80df0167032ba4a27ab97dca` |
| helper source 3.6.1 | `c7e43f4f5ee445089ee405eeea7dff40c700a28fecea44c35bc29554997a4690` |
| helper UAPI ABI 5 | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| remotely built helper module | `6246744f971defdcbd498d3db13b229298003823d29f5b95d6290b00e1cefb9e` |
| candidate planner bound by the bundle | `1c8f2fbf66bb057cbc07cb8808b539ff7f35ea8aaa684f24f8a2dfae8ccf1ce5` |

The module was built on the target host with `W=1 KCFLAGS=-Werror`; the ABI
layout test passed before loading. It was loaded with
`allow_bound_controller=0`, `allow_bound_read32=1`, and
`allow_a100_controller=0`, then unloaded immediately after acquisition.

After acquisition, the exact same helper source was rebuilt without loading it
under GCC `W=1 -Werror`, sparse `C=2`, Clang `W=1 -Werror`, and GCC
`-fanalyzer`; the ABI oracle also passed. The retained logs are in
[`static-analysis/`](static-analysis/README.md). Dynamic KASAN/KCSAN/lockdep
coverage is not inferred because those facilities are absent from this boot.

## Acquisition result

The full-dump invocation selected all four BDFs explicitly, used three ordinary
register passes with profile `all-safe`, disabled driver queries, captured all
levels through `semantic-read`, requested all supported projections, and bound
the empirical `S=222,E=511` interval with an explicit non-official provenance
warning.

| Observation | Cards | Direct MMIO reads | Controller reads | Operational helper writes | OTP commands |
|---|---:|---:|---:|---:|---:|
| passive | 4 | 0 | 0 | 0 | 0 |
| BAR/all-safe | 4 | 13,080 | 0 | 0 | 0 |
| semantic MAIN/RIR | 4 | 13,080 | 4,160 | 8,336 | 0 |

The index reports `completion.status=COMPLETE`, zero fabricated rows, zero
requested failures, zero programming writes and zero OTP commands. Its 16
unavailable records are the expected MAIN/RIR exports for the passive and BAR
specimens, which do not claim controller rows. The semantic specimens export
all compatible MAIN and RIR transports.

The sealed bundle contains three observations, twelve specimens, 248 indexed
artifacts, and 249 entries in `SHA256SUMS` including `index.json`.

| Artifact | SHA-256 |
|---|---|
| `bundle/index.json` | `4078f8fa0e08944289dd7073e5b55b334f5dd968b04296f50164313e40491b46` |
| `bundle/SHA256SUMS` | `7399c5ddc24fcaa6fa3b4265282e633f1fb2612fa825fb33917e3bf6af355f92` |
| semantic capture | `a33a8d25d7c874ffffa48fa7222e00e171236d074822f028fe990fd1cb6437b2` |
| target-host verification | `48cee77f5cdf3d904964e07c72c280803e05cb0596a84226a78d5e0f1e07499f` |
| local normal verification | `d9115960b6402233f2d574aca20cd1b7723109efaa4d4b29f31666d70ff3bcdc` |
| local sanitized verification | `d9115960b6402233f2d574aca20cd1b7723109efaa4d4b29f31666d70ff3bcdc` |

All three verifiers report `valid=true`, zero errors, private file/directory
modes, no symlinks, no extra files, and 249 matching manifest entries. A
separate `shasum -a 256 -c` pass also succeeds.

## MAIN and RIR identity

| BDF | MAIN u32le SHA-256 | RIR u32le SHA-256 |
|---|---|---|
| `0000:01:00.0` | `742e092933db82c9d55ee4fa4012feb31c99dc098c5cb3c593ffa7427c6b28d3` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |
| `0000:41:00.0` | `e09528d4b848bc3b0300ed6862a117c8b9ce35a5afab0a9a0d9475ccad452c37` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |
| `0000:82:00.0` | `d85433334f4bfe7997ebb90424275b3c4ed11cc6e65b6e21df53151652819a8b` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |
| `0000:c1:00.0` | `feb8d4bc9fa78c1ddf0a096af12264237afe1ab6e9c28f14b672142938f549c9` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` |

Each semantic card has two identical complete MAIN passes and two identical
complete RIR passes, exact idle `FUSECTRL=0xe0040000`, checked entry/exit
restoration, and full helper/card identity binding.

## Post-acquisition state

After unloading the helper, all four devices remained `10de:20c2`, unbound,
runtime-active, PCI command `0x0002`, and protected by
`driver_override=170hx-ray-observe-lock`. Display-manager and inference services
remained inactive as requested. The boot log contained zero NVIDIA XIDs and no
helper error/failure/timeout/warning records. No service was restored and the
host was not rebooted.

## Limits

This establishes exact-current observation and covered conversions only. It
does not provide a live converted `20b5` or held-glitch `2080` specimen,
KASAN/KCSAN/lockdep runtime coverage, an official universal physical descriptor
or S/E, a persistent DSOV bypass, electrical fuse-write qualification, cold
persistence, VBIOS migration, or post-unlock workload stability. Those remain
separate evidence gates, not failures hidden by this bundle.
