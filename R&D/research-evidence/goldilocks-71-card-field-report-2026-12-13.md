<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Reported Goldilocks settings and unlock yield for 71 cards, received 2026-12-13

**Provenance and limit.** The owner supplied a copied community post attributed
only to a CMP 170HX experimenter in South Korea. The original author, Discord
message URL and timestamp, controller/firmware revision, board and VRM profiles,
per-card data, failed-shot logs, and raw post-unlock captures were not supplied.
The retained local Discord export ends on 2026-11-23 and does not contain this
post. This page preserves and checks the *reported aggregate*, not 71 verified
physical outcomes or a portable glitch profile. The post says 71 cards were
unlocked and gives settings for 69; it does not explain the other two.

## Reported successful-setting distribution

The field names are the author's shorthand. A plausible mapping to the public
Pico protocol is `v` = requested dip mV, `vr` = requested restore mV, `p` =
pulse count, `pw` = requested pulse width in microseconds, and `d` = delay in
microseconds. The post does **not** pin that protocol or its version. The
requested values must not be interpreted as measured rail troughs or edges.

| `v` | `vr` | `p` | `pw` | `d` | Reported cards |
|---:|---:|---:|---:|---:|---:|
| 344 | 780 | 1 | 78–93 | 0 | 24 |
| 325 | 780 | 1 | 89–100 | 0 | 10 |
| 325 | 750 | 1 | 93–97 | 0 | 3 |
| 325 | 765 | 1 | 93–99 | 0 | 3 |
| 338 | 810 | 1 | 88–91 | 0 | 2 |
| 338 | 825 | 1 | 90 | 0 | 1 |
| 325 | 795 | 1 | 99 | 0 | 1 |
| 325 | 810 | 1 | 93 | 0 | 1 |
| Other, undisclosed |  |  |  |  | 24 |
| **Total** |  |  |  |  | **69** |

The eight named groups total **45**; the two largest total **34/69 = 49.3%**.
Thus the table proves that at least **45/69 = 65.2%** of the reported settings
have `p=1,d=0`. It does not prove that *exactly* 45 do: the 24 “Other” settings
are unspecified. These are counts *among reported successful settings*, not
per-attempt hit rates. The author explicitly says failed attempts were not
recorded.

The author suggested starting with `(v,vr,p,pw,d)` of `(344,780,1,82,0)`,
`(344,780,1,93,0)`, and `(325,780,1,98,0)`, and stated that these exact
tuples covered 16 successes. That exact count cannot be reconstructed from the
range-binned table. The suggested `pw` trial orders were `82,93,80,78,81,83`
for the first group and `98,95,96,100,89` for the second; the aggregate does
not establish their per-width frequencies or an efficient search order.

Six further tuples were reported as alternatives: `(325,750,1,93,0)`,
`(325,765,1,93,0)`, `(356,750,1,200,117)`, `(338,750,1,197,115)`,
`(362,750,1,197,118)`, and `(362,750,1,197,116)`. The first two fit the
third and fourth named groups; they are not extra records. The remaining four
may be among “Other,” but the post does not assign them to individual cards.

## Reported unlock yield

| GPC | SM | Cards | Fraction of 71 |
|---:|---:|---:|---:|
| 8 | 128 | 1 | 1.41% |
| 8 | 126 | 19 | 26.76% |
| 8 | 124 | 12 | 16.90% |
| 8 | 122 | 8 | 11.27% |
| 7 | 112 | 11 | 15.49% |
| 7 | 110 | 11 | 15.49% |
| 7 | 108 | 9 | 12.68% |
| **Total** |  | **71** | **100%** |

The arithmetic checks: 40 cards have eight GPCs (56.34%), 31 have seven
(43.66%), 32 have at least 124 SMs (45.07%), and 20 have at least 126
(28.17%). The SM total is **8,400**, giving **8,400/71 = 118.31 SM/card**.
The author also reports 71/71 at 80 GiB and none below seven GPCs. These
figures describe this self-selected batch only. The post calls the SM counts
estimates and supplies no complete MAIN/RIR images, cold persistence, full
address/ECC memory test, per-SM health result, or long-term stability record.
It does not establish a general CMP 170HX yield or safe unlock recipe.

## Effect on XRAY

The short tuples omit dip/restore timing, pulse gap, fast/hold/revert mode,
fixture grounding, firmware, VRM calibration, and measured NVVDD/reset traces.
They also differ substantially from the older console's documented 117/198 µs
seed and 150 µs adaptive width floor. XRAY's current campaign grammar has no
restore-voltage or pulse-count axis and has **no live pulse transport**. These
settings remain an unverified, opt-in research prior; none is added to a CLI
default, an automatic sweep, a Goldilocks classifier, or burn eligibility.

To make the report independently useful, obtain the original message and
machine-readable per-card records with the exact five tuple values, other
waveform fields, tool/firmware and VRM identity, all attempted shots, measured
rail/reset telemetry, DSOV/CRC/identity captures, and post-cold functional
results. A higher observed count among successful settings cannot rank search
efficiency without the failed-attempt denominators.

**Confidence:** 100% in the arithmetic above *conditional on the supplied
table*; 0% independent verification of the 69 settings or 71 physical
outcomes; no defensible numeric transferable hit-rate estimate.
