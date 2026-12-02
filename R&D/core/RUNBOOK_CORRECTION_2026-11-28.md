# Correction and specimen evidence — response to the 2026-11-28 runbook snapshot

**To:** the author of *CMP 170HX 8 GB: GA100 voltage-fault injection and fuse research runbook* (snapshot 2026-11-28, Sections 1–55).
**From:** an independent operator with two permanently burned and cold-verified GA100 `20c2 → 20b5` conversions.
**Date:** 2026-11-28.

We ran your full 6,447-line snapshot against our own burned-card evidence (signed plans, pre/post dumps, live cold-boot state). Summary: **your document contains no contradiction that threatens our burns — on every point where it touches our burned silicon, our burned values already match your corrected model.** But three of your confidence scores are refuted or under-rated by live specimens we hold, and one of your execution profiles is under-specified. Details and evidence below.

---

## 1. Where the runbook already agrees with our burned silicon

| Runbook claim | Our burned reality | Status |
|---|---|---|
| §35.4: the isolated PCIe chain-2 block-39 transition from the `0x0782` baseline must be `0x0582` (clear bit 9, **preserve bit 1** = `XVE_10B_TAG_REQUESTER_DISABLE`); the public planners' `0x0580` is wrong | Both of our signed burn plans carry chain-2 off-39 data = **`0x0582`** (plan rows 327 and 344 respectively, decoded from the STEP sections). Burned 2026-11-18/19, before your §35.4 reconciliation was written | ✅ match with your corrected value |
| §38.1: `FUSECTRL.CMD` = bits `[1:0]`, `STATE` = bits `[20:16]`, state 4 idle; exact `0xe0040000` is specimen policy, not universal encoding | Matches our official-header decode and every live capture | ✅ |
| §31.4 / §33.2: IFF_RECORD `0x01FB01E8` on stock cards; the all-ones/invalidated bit-5 row is skipped by the sense-time START derivation; FF pool bounded by `IFF.start − 1`; bit-5 is the FF/IFF type discriminator | All live-proven on our cards: our rescue re-created invalidated chain-1 writers at blank rows and retired the mid-array terminator with `0xFFFFFFFF` — post-rescue cold boot restored the masks and moved IFF start past the retired row | ✅ |
| Two-step inert→active FF record pattern (chain-0 inert word first, then chain bits armed) | Our executor has burned every FF record this way since the first plan; our console adopted the same two-step sequence server-side | ✅ |
| Co-resident-bit accounting: a record's 16-bit DATA field can feed several logical fields at once | Independently confirmed by a live incident: a chain-1 block-8 record written with `data = 0x0000` (intending GPC only) also **enabled two defective FBPA partitions** (block-8 bits 0–2 are the `FBPA_DISABLE` tail) → GFW/devinit stall, link degraded to Gen1 x4, probe failure, while the fuse macro stayed fully readable. Fixed by a later block-8 record restoring the FBPA tail (`0x00060201`, last-writer-wins). Your plane-rebuild-before-burn discipline is exactly the gate this incident demands | ✅ (with a concrete specimen in support) |
| Your audit of the glitch console you track (§31.7, §49.1.1): TPC-ceiling correction, default inter-shot cooldown after a reported VRM fatigue event, opt-in classifier write, `attempt` crash fix | Accurate commit-level history of that repository | ✅ fair audit |

---

## 2. Corrections — live specimens against your confidence scores

### 2.1 SS0/SS1 IFF rows 484–487: your "0% portable placement" is refuted on two dies

§48.3/§49.2 rate the reported IFF recipe at 85% exact-recipe confidence and **0% that rows 484–487 are a portable allocation**, exposing them only as non-executable catalog candidates.

We burned exactly that recipe — byte-identical — on **two different dies**:

| Row | Word | Meaning |
|---:|---:|---|
| 484 | `0x082381FD` | WRITE_DW instruction, target `0x0082381C` |
| 485 | `0x88888888` | SS0-style speed-select override value |
| 486 | `0x0823823D` | WRITE_DW instruction, target `0x00823820` |
| 487 | `0x00000008` | SS1-style (IMLA4) override value |

Both cards cold-boot with the overrides applied pre-boot. The mechanism is clean and directly observable: burning bit-5-format records at blank rows **below** the factory IFF start moves the start down (`0x01FB01E8` → start 484), and the boot walk then executes 484→507 — our appended instructions plus the intact factory payload.

Suggested revision: **proven on 2 specimens, conditional on rows 484–487 being blank** (i.e. the card's FF stream ends below 484; ours end at rows 329 and 346). Your "overlaps the shared FF/IFF address space" caution is correct in general and wrong as a blanket 0%.

### 2.2 Row 487 is usable

§31.4 gives row 487 "0% universal-allocation authority; conservative tools reserve it." We burned row 487 (the SS1 data word above) on both cards; both boot normally. Specimen evidence: on a start-488 card with blank 484–487, row 487 allocates fine. Your conservatism is defensible as a *default*, not as an observation.

### 2.3 Your identity profile is under-specified, and "do not burn either conventional ECC bit" is falsified as a survivability claim

Your `specimen-a100-20b5-identity` policy is an atomic two-operation DEVIDA/DEVIDB append (chain-2 FF records). Your proven 20c2→20b5 conversion required **more than that**:

1. chain-2 off-37/off-38 FF records, data `0x416A` (the DEVIDA/DEVIDB value words — note again that the DATA field is not the literal register value);
2. **FPF column rows burned first, before any FF record**: rows 2/3 `+bit 21`, rows 6/7 `+bit 28`, rows 48/49 `+bit 5` (identical on both dies — identity words are card-agnostic, unlike the per-die geometry records);
3. a capacity-matched signed A100 VBIOS.

Point 2 collides with your field ledger: **row 6/7 bit 28 is your `ECC_EN` coordinate (99% confidence)**, and §2 says "do not burn either conventional ECC bit." We burned it. Both cards survive, cold-boot, and enumerate as A100 80 GB PCIe with the driver binding normally. ECC *correction* remains unverified on our side too — so your "ECC sufficiency unproven" stance stands, but the brick-risk framing does not: bit-28 programming is survivable on two specimens, and for the identity-conversion route it appears to be part of the working recipe.

Suggested revisions: (a) extend the identity profile with the FPF column-row stage (or state explicitly that your DEVIDA/DEVIDB conventional aliases already cover rows 2/3, 6/7, 48/49 — if so, name them); (b) downgrade the ECC rule from "do not burn" to "burn is survivable; functional sufficiency unproven."

### 2.4 One clarification about the console you audited

Your note that the console's ordinary dump/planner path "hard-codes 222..487" is true of the ordinary dump warning only. The **burn path** enforces dynamic placement bounded by the live `IFF.start − 1` (with occupied-row refusal, buffer, revert tail and SM re-disable reserves enforced server-side) — consistent with your own §31.4 disposition. Worth one line in TOOL_COMPARISON so the fixed-boundary criticism is not misread as applying to the write path.

---

## 3. An offer: we are the specimen your §55 is missing

Your controlling NO-GO list is one sentence: no held `2080`, no electrically qualified pulse, no cold result, no converted `20b5` capture.

We hold exactly that: a **cold-persisted, converted `20b5`** card with FF + IFF + FPF burns, SHA-pinned pre/post full-array dumps (512 rows + RIR, two passes each, identity-hashed), per-step journals, and live post-cold state. Our burns were executed 2026-11-18/19 through a signed-plan executor with Goldilocks-window gating and GPIO-strobed one-shot programming (no retries).

Proposal: we supply the native captures for your offline replay. Your planner's 24-profile model and independent oracle would then be validated for the first time against a **truly burned** card — your oracle re-derives our topology from raw rows; our dumps exercise your `20b5` input path with real bytes instead of fixtures. Neither side has to take the other's word for anything.

---

## 4. Population caveat (both directions)

Your four retained cards are not our cards. Your per-card ceilings (80 GiB; 112/124/124/126 SM) are your specimens' defect arithmetic; our dies compute different ceilings (110, 124, and 126 SM on a never-burned third die). No number should cross-contaminate between the two populations, and none of the corrections above claims universality — each is stated with its specimen count and condition.

---

## Appendix A — decoded evidence (from the signed plans, not from prose)

Chain-2 FF records (final words, both plans):

```
plan-1: row 325 ch2 off37 data=0x416A   row 326 ch2 off38 data=0x416A
        row 327 ch2 off39 data=0x0582   row 328 ch2 off47 data=0x0051   row 329 ch2 off49 data=0x0024
plan-2: row 342 ch2 off37 data=0x416A   row 343 ch2 off38 data=0x416A
        row 344 ch2 off39 data=0x0582   row 345 ch2 off47 data=0x0051   row 346 ch2 off49 data=0x0024
```

FPF column rows (identical on both plans; burned first):

```
rows 2/3 : 0x23DE954C -> 0x23FE954C   (+bit 21)
rows 6/7 : 0x86500003 -> 0x96500003   (+bit 28)
rows 48/49: 0x000FDFD6 -> 0x000FDFF6 / 0xA62FDFD6 -> 0xA62FDFF6   (+bit 5)
```

IFF rows (identical on both plans; burned last):

```
484: 0x00000000 -> 0x082381FD    485: 0x00000000 -> 0x88888888
486: 0x00000000 -> 0x0823823D    487: 0x00000000 -> 0x00000008
```

Post-burn cold state (both cards): device `10de:20b5`, 80 GB, GFW boots, driver binds, `DSOV=1`, `CRC=0x55`, IFF start = 484, stream 484→507 = appended instructions + intact factory payload.
