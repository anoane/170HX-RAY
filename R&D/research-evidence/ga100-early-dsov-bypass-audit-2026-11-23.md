# GA100 pre-DevInit persistent-DSOV bypass audit

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-23 (Europe/Rome)  
Scope: reset/fuse hardware, physical IFF, VBIOS DevInit/LS-UDE, FWSEC/HULK,
SEC2/ACR/Booter, GSP, PMU and FB Falcon artifacts available in this workspace.  
Safety boundary: static/offline work only. No GPU was accessed. No firmware was
loaded. No fuse was programmed. The arithmetic IFF observation below is **not an
execution plan**.

Exact anchors are in
[`ga100-early-dsov-bypass-source-map-2026-11-23.tsv`](ga100-early-dsov-bypass-source-map-2026-11-23.tsv).
The narrow capture arithmetic is independently reproducible with
[`ga100_early_dsov_candidate_scan.py`](../tools/ga100_early_dsov_candidate_scan.py).

## Answer first

No inspected artifact establishes an earlier persistent fuse or predicate that,
after one successful glitch, makes later cold boots skip or suppress DSOV
population. Confidence in that **negative evidence statement** is **90%**;
confidence that no undocumented mechanism exists is only **45%**, because the
reset/fuse RTL, immutable boot ROM and a complete GA100 physical-fuse descriptor
are absent.

The evidence supports these narrower conclusions:

1. The owner cards already have `BYPASS_FUSES=1`,
   `BYPASS_FUSES_CONTROL=1`, `RESENSE_DISABLE=1`, and
   `SECURED_BURN_FEATURE_ENABLE=1`, while the live controller still reports
   `BYPASS_FUSES_STATUS=0` and `DSOV=1`. Burning any of those already-one bits
   cannot create the desired transition. Confidence: **100% for the captured
   state**, **80% for the inferred two-bit bypass relation**.
2. Ampere software-fusing policy in the retained implementation asks only whether
   `disable_sw_override` is zero. No GA100 HAL alternate predicate based on bypass,
   resense-disable, debug mode, production mode or secured-burn-enable was found.
   Confidence: **98% for this implementation**, **55% for all proprietary
   hardware/firmware**.
3. The only direct, cold-persistent DSOV repair demonstrated in the evidence set is
   the 10-GB card's two free RIR entries, one for each DSOV alias. The stock 8-GB
   image has fifteen spent `0xffff` entries and one enabled `0x0923` poison entry.
   Exhaustive 0-to-1 arithmetic proves that this remaining word can target neither
   row-0 bit 5 nor row-1 bit 5 and cannot change its force value from one to zero.
   Confidence: **100% under the GA100 linear RIR format and OTP monotonicity**.
4. The target LS-UDE directly consumes
   `OPT_DEBUG_FEATURE_SW_OVERRIDE_ENABLE`, but its proved effect is to write bit 21
   of `OPT_PCIE_MAGIC_BITS_D`. The identical sequence is present in both CMP ROMs,
   the 10-GB ROM and the A100 ROM. This is evidence against treating row-0 bit 6 as
   a CMP-only DSOV bypass. Confidence: **97% for the direct code path**, **55% that
   no additional computed consumer exists**.
5. DevInit condition 147 is exactly a test of `EN_SW_OVERRIDE == 0`, not a write,
   and the complete 158-record condition table is byte-identical in all four ROMs.
   It is therefore a generic template entry, not an 8-GB-to-A100 discriminator.
   Confidence: **100% for bytes/index/table identity**, **99% for predicate
   semantics**, **20% that target boot actually selects it**.
6. Physical IFF is earlier than DevInit and is persistent. The owner image happens
   to contain a consumed data word at physical row 502 (`0x00000008`) that is an
   OTP subset of an encoded `WRITE_DW EN_SW_OVERRIDE` command (`0x0820043d`). A
   stream can be reframed arithmetically by invalidating the preceding command.
   However, no evidence proves that IFF may target the FUSE aperture, that the
   request bypasses DSOV, that reserved bits are harmless, or that the damaged
   original stream remains bootable. Even success would produce `EN_SW=1`, **not
   `DSOV=0`**. This is an **unconfirmed, extreme-brick-risk hypothesis**, not a
   recommended route.

The present verdict is therefore:

| Goal | Verdict | Confidence |
|---|---|---:|
| A persistent fuse that makes future hardware sense produce DSOV=0 | Only direct RIR repair is evidenced; unavailable from the occupied 8-GB RIR image | 98% |
| A persistent earlier predicate that skips DSOV population | No candidate established | 90% negative evidence; 45% global absence |
| A persistent mechanism that might assert EN_SW after sense | Physical-IFF arithmetic candidate only; hardware legality unproved | 8% useful success |
| A later firmware hook that can repair an earlier DSOV decision | No authenticated-stage hook found | 85% negative evidence; 45% global absence |
| Cold-persistent DSOV=0 without OTP | Not demonstrated | 99% |

## Confidence convention

`100%` is exact arithmetic or exact captured bytes. `95–99%` is direct code plus
independent structure/register corroboration. `70–94%` is strong but incomplete
implementation evidence. `30–69%` is a bounded inference. Below `30%` is a lead.
An absence scan always has two confidences: exact-literal absence can be 100% while
semantic absence is much lower because an address can be computed or table-loaded.

## Earliest defensible boot/reset ordering

The retained material does not contain immutable GA100 reset-ROM source or fuse
RTL. The smallest defensible ordering is:

| Order | Stage | What the evidence establishes | Confidence | Missing proof |
|---:|---|---|---:|---|
| 1 | Physical fuse sense and physical IFF engine | IFF records reside at the end of the fuse block and hardware performs their writes “very early in the reset sequence” | 98% that both precede DevInit | Exact internal order of conventional/FPF sense, DSOV status generation and individual IFF writes |
| 2 | VBIOS LS-UDE / DevInit | Target descriptor bounds a deployed Falcon/fuc5 app; it consumes option aliases and DevInit tables | 99% | Immutable-ROM handoff and every table selector |
| 3 | VBIOS FWSEC/HULK | Target FWSEC gates on fuse CRC and consumes device-ID/NVLink fields | 99% | Full signed-production equivalence and indirect accesses |
| 4 | SEC2/ACR and Booter | Authenticated firmware/revocation and GSP boot lifecycle | 95% | Every proprietary task and immutable-root decision |
| 5 | GSP/PMU/FB firmware | Runtime management and memory initialization | 95% | Undocumented computed consumers |

Ampere's retained fuse accessor independently says a clean resense requires a
fundamental reset and that hot and fundamental resets are decoupled. Its generic
latch path first disables EN_SW, issues `SENSE_CTRL`, pulses `PRIV2INTFC`, and
waits for `FUSE_SENSE_DONE`. This makes a late DevInit/FWSEC predicate an implausible
source of the already-latched DSOV state. Confidence: **90% for that ordering
inference**, not RTL proof.

## Exact owner-card state: the obvious “earlier fuses” are already burned

All four exact physical captures contain:

```text
physical row 0 = 0x53557c3d
physical row 1 = 0x53557c3d
set bits        = 0,2,3,4,5,10,11,12,13,14,16,18,20,22,24,25,28,30
```

The GA100 header assigns the relevant conventional aliases as follows:

| Physical aliases | Field | Owner value | Live status / interpretation | Certainty |
|---|---|---:|---|---:|
| row 0/1 bit 0 | `ENABLE_FUSE_PROGRAM` | 1 | live enable-program status 1 | 99% mapping, 100% captured bit |
| row 0/1 bit 1 | `DISABLE_FUSE_PROGRAM` | 0 | live disable-program status 0 | 99%, 100% |
| row 0/1 bit 2 | `BYPASS_FUSES` | 1 | live bypass status remains 0 | 99%, 100% |
| row 0/1 bit 3 | `BYPASS_FUSES_CONTROL` | 1 | consistent with an irreversible undo/control bit | 99% mapping; 80% semantics |
| row 0/1 bit 5 | `DISABLE_SW_OVERRIDE` / DSOV source | 1 | live DSOV status 1 | 99%, 100% |
| row 0/1 bit 6 | `OPT_DEBUG_FEATURE_SW_OVERRIDE_ENABLE` | 0 | LS-UDE direct consumer described below | 99%, 100% |
| row 0/1 bit 28 | `OPT_SECURE_FUSE_RESENSE_DISABLE` | 1 | does not prevent the FUB's explicit FPF resense path | 99%, 100% |
| row 0/1 bit 30 | `OPT_SECURED_BURN_FEATURE_ENABLE` | 1 | card remains locked | 99%, 100% |

The exact-current entry and exit registers are stable at:

```text
BYPASS_FUSES_STATUS          = 0
DISABLE_SW_OVERRIDE_STATUS   = 1
EN_SW_OVERRIDE               = 0
ENABLE_FUSE_PROGRAM_STATUS   = 1
DISABLE_FUSE_PROGRAM_STATUS  = 0
CRC_STATUS                   = 0x55
IFF_RECORD                   = 0x01fb01e8  (start 488, last 507)
```

Legacy Fermi/Kepler source explicitly defines bypass bit 0 as enable and bit 1 as
an undo bit that disables software fusing irrespective of bit 0. GA100 exposes
separate one-bit `BYPASS_FUSES` and `BYPASS_FUSES_CONTROL` aliases in adjacent
positions, and the captured `1/1 -> status 0` state matches the same relation.
This is strong cross-generation inference, **not GA100 RTL proof**. Confidence:
**80%**. The decisive practical fact is independent of the formula: both bits are
already one, and OTP cannot clear the control bit.

### Why the other names do not rescue this route

- `RESENSE_DISABLE=1` is already present. GA100 FUB source nevertheless writes
  `DEBUGCTRL.RESENSE_FPF=1`, polls it to zero, and uses this path after burning.
  Therefore the field does not mean “skip every initial or explicit fuse sense.”
  Its secure subset/requester scope is unresolved. Confidence: **90% negative for
  the broad interpretation**, **35% for exact scope**.
- `SECURED_BURN_FEATURE_ENABLE=1` is already present and is not a bypass. Its
  precise interaction with FF-space programming remains contested in community
  reports. Captured-state conclusion: **100%**; complete semantics: **35%**.
- `DISABLE_FUSE_PROGRAM` is currently zero. Burning it would be monotonic in the
  direction named “disable,” with no evidence it suppresses DSOV population.
  Candidate value: **1%** and potentially irreversible lockout.
- `DEBUGCTRL.SKIP_RECORDS` is a volatile RW debug-control bit, not a physical
  conventional alias. No persistent consumer or reset-latched source was found.
  It cannot be promoted to a cold-persistence fuse. Confidence: **95%**.

## Ampere HAL: DSOV is the policy gate, not a menu of alternate predicates

`private recovered source (location withheld)` reads only
`disable_sw_override` and returns true iff the value is zero. The same source's
resense method is reset-centric, not a bypass-fuse branch. The older bypass scheme
is explicit only in the legacy accessors.

This establishes the software implementation used by MODS in the retained tree;
it does not prove hidden RTL has no separate manufacturing override. Confidence:
**98% implementation**, **55% universal semantic absence**.

A Pascal SEC2 comment gives an important terminology warning. It says an ideal
production check should consult the physical `sw_override_fuse` before EN_SW; if
that physical fuse disables override, checking the live EN_SW register alone can
yield a false positive. The check was commented out because GP10x lacked a mapping.
Thus `EN_SW=1` and `DSOV=0` are not interchangeable states. Confidence: **98% for
the distinction**.

## RIR: why the demonstrated 10-GB persistence route does not transfer

The GA100 RIR format in the retained implementation is linear:

```text
bits 15:2 = absolute conventional-fuse bit address
bit 1     = forced data
bit 0     = enable
```

The 8-GB owner image on every card is:

```text
ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffff0923
```

`0x0923` decodes to address 584 (row 18 bit 8), data one, enabled. There are eleven
zero bits, hence exactly 2,048 monotonic superwords. Exhaustive enumeration gives:

| Required target | Address | Reachable from `0x0923`? | Why |
|---|---:|---:|---|
| DSOV primary | 5 (row 0 bit 5) | no | target address needs one-to-zero record-bit transitions |
| DSOV redundant | 37 (row 1 bit 5) | no | same |
| force either DSOV alias to zero | — | no | current RIR data bit is already one and cannot be cleared |

This is **100% arithmetic** under the linear format and OTP 0-to-1 rule. The public
`0x0923 -> 0x8fa7` redirect is reachable, but it targets address 9193 (row 287 bit
9); it is not a DSOV repair.

The 10-GB route is materially different: blank RIR words permit two records that
force row-0 bit 5 and row-1 bit 5 to zero, and the evidence set reports cold-power
reproduction. That is direct repair of the physical DSOV aliases, not an earlier
skip predicate. Do not generalize a blank-slot result to the spent 8-GB image.

## DevInit/LS-UDE findings

### Direct consumer of row-0 bit 6

The target LS-UDE IMEM is descriptor-bounded at ROM `0x3404c`, size `0xd384`.
Falcon/fuc5 disassembly at IMEM `0x3adb` shows:

```text
mov r9, 0x14820148       ; BAR0 form of 0x00820148
ld  r9, D[r9]
and r9, 1
bra e, 0x3af3
mov r15, 0x00200000
mov r9, 0x14820520       ; BAR0 form of 0x00820520
st  D[r9], r15
```

So when `OPT_DEBUG_FEATURE_SW_OVERRIDE_ENABLE` is one, this direct path writes
`0x00200000` to `OPT_PCIE_MAGIC_BITS_D`. The header calls bits 24:0 reserved and
bit 25 `GEN4_SPEED_DISABLE`; the exact meaning of bit 21 remains undocumented.
The byte sequence occurs in both copies of every ROM:

| ROM | First-copy read literal | First-copy destination literal |
|---|---:|---:|
| CMP 1585 target | `0x37b27` | `0x37b38` |
| CMP 1586 | `0x37b27` | `0x37b38` |
| CMP 10-GB | `0x37927` | `0x37938` |
| A100 80-GB | `0x3825d` | `0x3826e` |

The target also has another `PCIE_MAGIC_BITS_D` read/OR/write at IMEM `0xcd7f`.
No direct Falcon BAR0 immediate for EN_SW, DSOV status, bypass status,
IFF_SW_FUSING, resense-disable or secured-burn-enable occurs in the bounded target
IMEM. Exact-literal absence: **100%**. Semantic absence: **35%**, because DevInit
can consume table addresses and computed register bases.

This direct result lowers the probability that burning row-0 bit 6 is a useful
DSOV bypass to **5%**. It is a generic debug/PCIe behavior present in A100 as well,
not an observed manufacturing-mode switch.

### Condition 147 is generic and is not a writer

The complete condition-table interval `[0x3b2,0xb1a)` is 1,896 bytes / 158
12-byte records. All four ROMs have the same table SHA-256:
`038e12f49852fb9e4596cb81d3e054ab2d005f5fe7784b545f4e72f0b1083095`.
At index 147 each contains:

```text
40 00 82 00  01 00 00 00  00 00 00 00
address=0x00820040, mask=1, compare=0
```

The source-backed DevInit handler reads the address, ANDs the mask and compares to
the third dword. This is exactly an `EN_SW_OVERRIDE == 0` predicate. The classic
script table terminates at its first word and no direct `INIT_CONDITION,147`
selector exists in the bounded image. A compiled, indirect or external selector
is still possible. Even if selected, the gated action remains unknown.

Consequences:

- “entry 147 writes EN_SW” is **disproven (100%)**;
- “entry 147 is a CMP/8-GB discriminator” is **disproven (100%)** by complete-table
  identity;
- “entry 147 is evaluated on every boot” is **unconfirmed (20%)**;
- “it gates a DSOV-persistence action” is **unconfirmed (5%)**.

## Physical IFF: the sole genuinely earlier persistent lead

IFF is the only captured persistent structure whose documented execution is “very
early in the reset sequence.” GA100's command format is source-backed:

```text
bits 4:0   opcode: MODIFY=0x1c, WRITE=0x1d, SET_FIELD=0x1e, INVALID=0x1f
bit 5      IFF marker
bits 27:6  dword address for WRITE/MODIFY
```

The owner controller range is rows 488–507. The relevant suffix is:

```text
row 499  01224b7d   WRITE ...
row 500  fc001fff   data
row 501  0122637d   WRITE 0x00122630
row 502  00000008   data
row 503  000020fc   MODIFY 0x0000020c
row 504  dffffff3   AND mask
row 505  2000000c   OR mask
row 506  008d173d   WRITE 0x0008d170
row 507  a0802007   data
```

An IFF WRITE to `EN_SW_OVERRIDE` (`0x00820040`) encodes as `0x0820043d`.
Unexpectedly:

```text
row 502 current       0x00000008
EN_SW WRITE command   0x0820043d
current & ~target     0
```

Therefore row 502 is a monotonic subset of the command. The standard encoder also
proves the general mechanism of invalidating mismatched rows and appending/reusing
later rows. Invalidating row 501 would make row 502 the next potential command in
the stream. This is a real arithmetic observation, independently regression-tested.

It is **not** a viable plan with present evidence:

1. The original row-501 write and row-503 modify would be destroyed. Their boot
   functions are not semantically named.
2. Row 503 is not blank; asserting EN_SW bit 0 would preserve other set bits and
   write undocumented/reserved values.
3. Rows 504/505 would have to parse safely or be invalidated before the known
   row-506 command. Recovery of every interrupted OTP prefix is unproved.
4. No address allowlist was recovered. `PBUS_IFR_ERROR` explicitly has
   `IFF_PRI_ERROR`, `IFF_BADSPACEID`, `IFF_BADCMDOP`, and related faults. A FUSE
   target may be rejected.
5. No source establishes that an IFF-originated EN_SW write bypasses DSOV. The
   ordinary software write is precisely what DSOV gates.
6. `EN_SW=1` is not `DSOV=0`; later security policy can distinguish them.
7. Relative hardware timing—whether DSOV status is finalized before this specific
   IFF write—is not in the retained RTL.

Probability decomposition (judgment, not measured frequency):

| Claim | Confidence |
|---|---:|
| Row-502 command encoding is OTP-reachable | 100% |
| Generic invalidation/reframing is part of the encoder model | 98% |
| This damaged captured stream would parse through to row 507 | 55% |
| PBUS IFF accepts the FUSE-aperture target | 20% |
| EN_SW accepts/effects the write while physical DSOV is one | 15% |
| Result is useful across a cold reset | 8% |
| Result makes DSOV status itself zero | 0% |
| Safe to execute on a wanted card | 0% established |

This lead should be treated as a request for RTL/emulator evidence or a sacrificial
instrumented specimen, not as authorization to alter rows 501–505.

## Later authenticated stages: no repair hook found

### FWSEC/HULK

The target FWSEC directly reads `CRC_STATUS` and separately checks H0/H1; it also
has direct device-ID and NVLink option consumers. No direct DSOV, EN_SW,
IFF_RECORD, IFF_SW_FUSING or resense-disable immediate occurs in target FWSEC or
HULK. Exact literal absence is **100%**; semantic absence is **45%**. These stages
are after DevInit/fuse sense and so cannot be an earlier population-skip predicate
without an undocumented reset/replay action.

### SEC2/ACR/Booter

The named SEC2 production DSOV check recovered in source belongs to PlayReady and
dispatches to GA102-and-later; GA100 uses a success-returning stub. It must not be
projected onto GA100. SEC2/ACR artifacts expose fuse-version revocation functions,
not a DSOV population bypass. Current decrypted Booter has no direct DSOV or EN_SW
immediate. Exact/static results are strong; computed/proprietary consumers remain
possible.

### PMU/GSP

The PMU symbol `pmuPreInitVbiosSecurityBypassRegisterCache_GP100` is misleading for
this problem. Its source only caches `NV_CPWR_THERM_SECURE_WR_SCRATCH(0)` into
`PmuVSBCache`; downstream uses protect PMU APIs/test/I2C/SMBPBI behavior. It is not
the fuse DSOV gate and is late. Confidence: **98%**.

The inspected GA100 GSP ELF has no named fuse/devinit/bypass symbol capable of
supplying an earlier reset predicate. GA100's RM path also reports FRTS size zero,
so later GSP initialization does not rerun VBIOS FWSEC for FRTS. This does not
exclude immutable-ROM logic. Confidence: **90% bounded negative evidence**.

### FB Falcon

The GA100 HBM FB Falcon image and symbols contain strap/DRAM-clock bypass behavior,
but no direct Falcon BAR0 immediate for EN_SW, DSOV status, bypass, IFF,
debug-feature override, resense-disable or secured-burn-enable. Exact-literal
absence: **100%**. Semantic absence: **35%** because computed or table access is
possible. The stage is also too late to suppress initial DSOV population.

## Candidate matrix

| Candidate after one successful glitch | Evidence for persistence | Evidence against | Useful-DSOV confidence | Status |
|---|---|---|---:|---|
| Direct RIR force-zero of both DSOV aliases | Proven architecture/10-GB route | 8-GB slots spent; poison cannot reach either alias or force zero | 0% on stock owner image | disproven for this image |
| Retarget `0x0923` indirectly | 2,048 monotonic targets exist | no direct DSOV target; no recovered indirect predicate | 2% | unconfirmed lead only |
| Burn `BYPASS_FUSES` | persistent conventional alias | already one; control is one; live bypass status zero | 0% | disproven |
| Burn `BYPASS_FUSES_CONTROL` | persistent conventional alias | already one; likely undo direction | 0% | disproven |
| Burn `RESENSE_DISABLE` | persistent conventional alias | already one; FUB still has explicit FPF resense | 0% | disproven |
| Burn `SECURED_BURN_FEATURE_ENABLE` | persistent conventional alias | already one; card locked | 0% | disproven |
| Burn debug-feature override bit 6 | persistent and direct LS-UDE consumer | direct effect is PCIe-magic write; same path in A100 | 5% | not supported |
| Burn `DISABLE_FUSE_PROGRAM` | persistent | named disable direction; no skip evidence | 1% | reject |
| `DEBUGCTRL.SKIP_RECORDS` | can alter a live controller | volatile, no physical alias; too late to change initial sense | 0% cold | disproven as persistence |
| Physical IFF writes EN_SW | persistent, early, arithmetic row candidate | privilege/DSOV/address legality and stream safety unknown; EN_SW != DSOV | 8% useful EN_SW; 0% DSOV0 | extreme-risk research lead |
| Condition 147 | real EN_SW predicate | generic table; selection/action unknown; not a write | 5% relevant action | unconfirmed |
| Skip DevInit entirely | could avoid DevInit actions | DSOV is already sensed; no persistent skip fuse recovered | 0% DSOV population | wrong stage |
| Debug/production/security mode | such modes exist for Falcons | no GA100 persistent predicate tied to DSOV population found | 5% | unconfirmed |
| Patch VBIOS/firmware | persistent flash medium | early stages authenticated/signed; no unsigned pre-sense hook found | 3% | unsupported |

## Explicitly disproven, corrected, and unconfirmed claims

### Disproven or corrected

- **“The ROM tuple `<0x820040,1,0>` writes EN_SW.”** False. It is DevInit
  condition entry 147.
- **“Condition 147 distinguishes CMP from A100.”** False. The complete condition
  table is byte-identical in all four ROMs.
- **“Burn BYPASS_FUSES to make the owner cards bypass.”** The bit is already one,
  paired with control one, and live status is zero.
- **“RESENSE_DISABLE prevents all future sensing.”** The bit is already one and
  GA100 FUB explicitly resenses FPF through DEBUGCTRL.
- **“The occupied `0x0923` RIR slot can be redirected to clear DSOV.”** Impossible
  by exact address/data monotonicity.
- **“EN_SW=1 proves DSOV=0.”** False; they are separate live-control and physical
  policy states.
- **“VBIOS security bypass” in the PMU symbol is the fuse bypass.** False; it
  caches a thermal secure scratch register for late PMU policy.

### Still unconfirmed

- The exact GA100 RTL expression for `BYPASS_FUSES_STATUS`.
- The exact scope/requester semantics of `OPT_SECURE_FUSE_RESENSE_DISABLE`.
- Immutable reset-ROM consumers and the internal order of DSOV status generation
  relative to each physical-IFF transaction.
- Any IFF address allowlist/denylist, especially FUSE-domain writes.
- Whether a physical-IFF requester can write EN_SW while DSOV is one.
- Any compiled/table consumer of condition 147 and its gated operation.
- Any debug/production strap that suppresses physical DSOV population.
- Any safe way to reframe occupied rows 501–505 or recover every interrupted
  prefix.
- Any cold-persistent non-OTP DSOV-zero mechanism.

## Why no firmware emulation was promoted

No emulation result is reported. This is deliberate, not an omitted shortcut:

- LS-UDE entry/auth state, DMEM relocations, reset-time MMIO values, privilege
  masks and mailbox handoff are not fully known. Static instruction semantics are
  sufficient for the direct bit-6 branch; inventing the rest would lower quality.
- Physical IFF is a hardware state machine. No GA100 RTL or trustworthy executable
  model is present, so CPU/Falcon emulation cannot answer its privilege/timing
  behavior.
- FWSEC/HULK/Booter secure entry state includes authentication and hardware policy
  that cannot be reconstructed defensibly from the plaintext code slice alone.

The required next evidence is either register-transfer documentation, an NVIDIA
simulator/model whose identity is known, or a sacrificial card with power, PBUS
IFR error, reset and per-prefix instrumentation. None of those requirements should
be silently replaced with guessed MMIO returns.

## Reproduction

The offline tool reads a completed Level-3 JSON only; it has no MMIO or GPU code:

```bash
python3 tools/ga100_early_dsov_candidate_scan.py \
  research-evidence/170hx-ray-ai-ws-level3-3.4.0-2026-11-23/c1-level3-core-retry2.json

python3 -m unittest \
  tools.tests.test_ga100_early_dsov_candidate_scan -v
```

The regression proves:

- `0x0923 -> address 584, data 1, enable 1`;
- exactly 2,048 OTP superwords;
- addresses 5 and 37 are unreachable;
- EN_SW WRITE command encoding is `0x0820043d`;
- captured row 502 is a monotonic subset of that command.

It does **not** produce an OTP command, access hardware, or certify the IFF
hypothesis as executable.

## Final research position

The persistent-DSOV problem has not moved from “find a magic earlier fuse” to a
validated bypass. Instead, this audit narrows the field:

- the obvious conventional candidates are conclusively closed on the owner cards;
- the spent RIR shape conclusively closes direct DSOV repair;
- the only directly recovered LS-UDE debug predicate has a generic PCIe-magic
  effect;
- condition 147 is demoted from suspected action to generic read predicate;
- later firmware symbols do not supply an earlier repair path;
- physical IFF remains the sole early persistent mechanism worth deeper RTL-level
  study, but the EN_SW-shaped row coincidence is currently unsafe, unvalidated,
  and cannot honestly be called DSOV persistence.

Until the IFF privilege/timing questions are answered, the only validated 8-GB
route remains a successful glitch per cold initialization followed by tightly
bounded same-session work. Any stronger claim is unsupported by the present
evidence.
