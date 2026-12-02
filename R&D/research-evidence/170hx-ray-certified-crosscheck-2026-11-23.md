# 170HX-RAY 3.2.0 certified four-card cross-check

Synchronization date: 2026-11-23 (Europe/Rome)

## Scope and result

This report replays the four immutable 2026-11-17 `ai-ws` MAIN/RIR artifacts
through 170HX-RAY 3.2.0 under explicit empirical bounds `S=222,E=511`. It is an
offline verification pass: no GPU, driver, helper, controller or remote host was
accessed.

All four artifacts pass the native ABI-5 envelope checks: identity and capture-kind
binding, two complete and coherent passes, recomputed pass hashes/counts, successful
transaction status, quiescent entry/exit controller state, inactive software-IFF
controls, stable `IFF_RECORD`, and exact restoration. Each embedded RIR capture also
passes the same-artifact and same-specimen binding checks.

The certification is deliberately scoped:

- conventional rows `0..221` and empirical FF rows beginning at 222 are certified
  physical-controller observations in these captures;
- rows `488..507` are certified as the locked, software-redirection-excluded
  controller-IFF view (`EN_SW_OVERRIDE=0`, `IFF_SW_FUSING=0`), not as an immutable
  OTP image across unlike DSOV or override states;
- `exact_physical_decode=false` is therefore the correct whole-array result;
- unsigned JSON authenticity is not created by structural verification. The artifact
  hashes below must still be compared with the hashes independently recorded at
  acquisition.

## Exact inputs and replay products

The replay used Python source SHA-256
`65d41ea8bb2d527cfad0d8324d4d97ef7ebb4faebc42c03bf5b40c92ded9dd01`.

| BDF | immutable artifact SHA-256 | recomputed MAIN word hash | `F` | zero gap `B-F` | 3.2.0 analysis SHA-256 |
|---|---|---|---:|---:|---|
| `0000:01:00.0` | `0aad1e3c9e13e35344181e846f46e0d9e6c1763790ad5e103af8a306b5807049` | `742e092933db82c9d55ee4fa4012feb31c99dc098c5cb3c593ffa7427c6b28d3` | 296 | 192 | `763b125c2241815324eecc535f708f699b08b4a365fe8a4c678a09719fa98df5` |
| `0000:41:00.0` | `295814dae93b741ecd26d34b56978dc81455f8b3ff60ee3a139eedd6b538bc87` | `e09528d4b848bc3b0300ed6862a117c8b9ce35a5afab0a9a0d9475ccad452c37` | 297 | 191 | `d251bb102b2b55508aaa6f3c5359fadd4fface5f44426a8f6fecf849ac0c8e57` |
| `0000:82:00.0` | `1a57fec039d4a10c094cb589e7c764c91561214e34bbc4e0dc75d3c95df6f393` | `d85433334f4bfe7997ebb90424275b3c4ed11cc6e65b6e21df53151652819a8b` | 298 | 190 | `f8a2a67bbda4ef4b28e4d6faa71d45a97fac97db079258495f3a50d1f2001422` |
| `0000:c1:00.0` | `b30b7c316d1d53ae39a2de2bca38839eea6e3de8bc56af6ae1cd99a8dfbd85ac` | `feb8d4bc9fa78c1ddf0a096af12264237afe1ab6e9c28f14b672142938f549c9` | 297 | 191 | `48f0042f2b6f7c290de54c9dbfe8724b4e75cf50434667da7251f389b542f268` |

The products are in
[`analysis-3.2.0-locked-controller-S222-E511/`](170hx-ray-ai-ws-physical-2026-11-17/analysis-3.2.0-locked-controller-S222-E511/).
Every analysis reports `certified_controller_main_decode=true`,
`conventional_ff_physical_region_certified=true`, complete rows, no envelope
errors, `B=488`, active last `507`, and tail last `511`.

## Region-by-region hashes

Hashes are SHA-256 over RAY's tagged known/unknown little-endian `u32` vector, not
raw JSON text. Both passes have the listed hash in every case.

| BDF | conventional `0..221` | occupied FF `222..F-1` | zero gap `F..487` |
|---|---|---|---|
| `01:00.0` | `074decef45bb9b209cc8a7dac17bde018447b277ba37f0b5b1ebd0fdef3b8c6d` | `25ef5a220044535993cc03ffee95d4fdcbf50671888b5e7f83a7e80f15f41276` | `e5824c7871470429cddd4ec3513436a06f087f8e720ed1aa2b7d49342d3e7288` |
| `41:00.0` | `445df935b53a09eb8144117a05c57e70d2a1db3af0752156c4a65adc7bd25f7a` | `a3a67fe6f4bafaaacfa0f1cbb0f1719256e5fd0bab559210adbea0588f361ebe` | `d04847bf234b2595a6051c55b110bacfe86ae0a3e5fdbe723c0eb92b90011222` |
| `82:00.0` | `8fa2710690209417568b9e0bb79417eacf4fda0613b3ad38637984f9cb8bb710` | `a215afb03eac1d0ccde898e538c780dd808a8cffdeed3ecbe9e07a136aac027a` | `777723cc50404b481dc3b16a030d61061ae4eb835734a7155aa814c497b709c4` |
| `c1:00.0` | `68a9083d214bdda725e26197f2d523d233dc5c607cda9e75075a5667bb755d2b` | `a99c5cc7b7fa9c225dabc2185c41c76d0994ee78d16f4e9bf66e62811c76e039` | `d04847bf234b2595a6051c55b110bacfe86ae0a3e5fdbe723c0eb92b90011222` |

The locked active-IFF hash for rows `488..507` is identical on all four cards:
`d9645d9f5174a71751a81731a45bc33e325971be686b6b821ff09b48fc61a4a8`.
The observed all-one tail hash for rows `508..511` is also identical:
`ef417d2b6a008994e5b82f3db58b1235a7ba1ad6c0987e4f15ab7edfb24140e7`.

This five-region split prevents a state-dependent IFF-plane change from being
misreported as a conventional/FF OTP change. It also shows why a whole-512 hash is
an identity for one qualified controller view, not a cross-plane OTP invariant.

## RIR cross-check and conditional replay

All four cards have two coherent RIR passes with word hash
`2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928`:

```text
ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffff0923
```

The 16 half-word slots contain 15 all-one spent records and one enabled record,
slot 14 (`0x0923`). Under the recovered GA100 linear interpretation it targets
absolute bit address 584, conventional row 18 bit 8, and forces it to one. The bit
is already one on every captured card, so conditional replay changes no word:

| BDF | row 18 before | row 18 after | changed |
|---|---:|---:|---|
| `01:00.0` | `0xfccc05f9` | `0xfccc05f9` | no |
| `41:00.0` | `0xfcc805f9` | `0xfcc805f9` | no |
| `82:00.0` | `0xfcc805f9` | `0xfcc805f9` | no |
| `c1:00.0` | `0xfcc805f9` | `0xfcc805f9` | no |

This establishes the decode and the no-op result for these exact images. It does
not establish a universal RIR duplicate-record precedence rule, nor does it make
all-one slots reusable.

## Cross-population comparison with the Danylo specimen

The independent Danylo cold locked capture has the same rows `488..511` and the
same pre-burn RIR vector as all four owner cards. That is five-card evidence for the
observed locked view and supports `B=488,L=507` on this population. It is not an
authoritative descriptor or a universal GA100 boundary.

The Danylo immediate post-program capture is in a different plane
(`DSOV=0,EN_SW_OVERRIDE=1`) and changes every row in `488..507` bidirectionally while
the persistent ordinary FF append at `294..309` remains monotonic and survives cold
boot. Therefore the cross-plane IFF difference is evidence *against* treating that
window as immutable OTP, not evidence that either capture is corrupt. See
[`dstoro-dump-audit-2026-11-23.md`](dstoro-dump-audit-2026-11-23.md).

## What remains unmeasured

- The expanded 3.2.0 TPC-layer allowlist was added after the historical Level-2 and
  Level-3 acquisitions. Those artifacts cannot retroactively contain the new
  physical-defect/disable/RECONFIG/control/override/disable-extend/status values.
- `S=222` (95% empirical), `E=511` (85% empirical), and row-allocation policy are not
  promoted to descriptor facts by this replay.
- The replay establishes no 80-GiB HBM functionality, additional healthy SMs, Gen4,
  NVLink, identity migration, VBIOS compatibility, ECC or MIG behavior.
- No target image or executable permanent plan was produced. RAY's OTP backend
  remains absent and `full-write --execute` remains an unconditional refusal.

## Generated regression identities

- [`170hx-ray-self-test-2026-11-23.json`](170hx-ray-self-test-2026-11-23.json):
  SHA-256 `8dd34eb464e0597d5775faa9f23bc27d538f31184e6c663804748aac71a414a6`,
  `PASS`, 21 checks.
- [`170hx-ray-schema-2026-11-23.json`](170hx-ray-schema-2026-11-23.json):
  SHA-256 `eb4ebb74686ce3952de8a40091fb3946cc1561c8d1c631677c53a92c13814fbe`,
  five access modes, 165 curated live-register observations, 30 logical fields and
  11 goal assessments.

These generated files identify RAY source hash `65d41e...`; they do not certify a
kernel build or a live 3.2.0 acquisition.
