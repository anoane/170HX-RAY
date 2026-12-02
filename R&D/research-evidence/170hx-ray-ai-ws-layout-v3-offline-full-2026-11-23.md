# 170HX-RAY layout-v3 complete offline four-card bundle

Date: 2026-11-23  
Bundle: `research-evidence/170hx-ray-ai-ws-layout-v3-offline-full-2026-11-23/`

## Result

The current layout-v3 implementation successfully repackaged the retained
helper-certified exact-current Level-3 observation of all four owner CMP 170HX
cards. This was an offline run: no device discovery, MMIO, driver operation,
programming command, or OTP operation occurred.

The sealed result is `COMPLETE`:

- one imported observation containing four cards;
- four deterministic specimen directories;
- 223 `SHA256SUMS` entries and 224 regular files including the manifest;
- approximately 77 MiB total;
- zero requested failures and zero unavailable products;
- zero fabricated rows;
- zero live operational writes, programming writes, or OTP commands; and
- three source/planner bindings.

Every compatible native/public MAIN representation, RIR representation,
register representation, observation representation, and the four inert plan
model representations was produced under its level-local directory. The lossy
public-tool projections were explicitly requested with the empirical `222..511`
bound and are labeled as serialization products, not field authority.

## Independent verification

`170HX-RAY.py verify-full-dump` returned:

```text
valid=true
manifest_entries=223
root_mode=0700
bad_file_modes={}
bad_directory_modes={}
digest_mismatches=[]
errors=[]
```

A standard `shasum -a 256 -c SHA256SUMS` pass also accepted all 223 entries.

Controlling hashes at this freeze:

```text
index.json  1aa1d495d9f9a97e2668b0f5966b8a2b8f92da2f272071cb30d191a7db1b6f70
SHA256SUMS  2275679cc4d5ffdc7cb1545667fc211060ec2d13a21a2945e763b6db10d4dcfd
```

## Evidence boundary

This proves that the layout-v3 offline packaging and strict re-import paths work
on the real four-card Level-3 evidence. It does not replace a live `glitch-read`
capture, a converted `20b5` capture, an electrical OTP transaction, cold
persistence, or functional post-unlock tests. A final post-rename bundle must be
generated again after the project identity migration because its tool/schema
hashes will intentionally differ.

