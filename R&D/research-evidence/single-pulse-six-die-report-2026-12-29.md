<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Six-die single-pulse report, received 29 December 2026

## Provenance and scope

The owner supplied a copied community report saying six stubborn CMP 170HX
dies clustered near one pulse, `t_dip=+50 µs`, `delay≈117 µs`, `pw≈196 µs`
and requested `v_dip≈355 mV`. No original author, message date, six per-die
logs, failures, firmware hash, VRM/board profile, reset/NVVDD traces or
complete Pico parameters accompanied it. **Received on 29 December is not
the original publication date.** This report is a candidate search prior,
not an independently reproduced success rate, safe voltage limit or default.

The publicly pinned [dalzyu Pico firmware](https://github.com/dalzyu/pico-ga100vfi/blob/f342d996c02b63a09430febb7a725c271ef13591/firmware/pwmvid.c)
schedules each dip `VOUT_COMMAND` at `t_dip − delay` and its restore command
at `t_dip + pw − delay`, with requested reset release at `t=0`. On that
firmware, the copied tuple schedules the **first dip command at −67 µs** and
the **restore command at +129 µs**. Thus “fired after release” cannot mean
that the dip command is issued after release. It may refer to an intended
physical rail effect; the actual rail edge and actual reset edge require a
scope trace. The source's 50–80 µs response comment is an estimate, not a
measurement of these six dies. For requested 355 mV, this firmware's VID
rounding requests code 57, nominally 356.25 mV; that is not measured NVVDD.
`pw` separates command starts and is not proven rail-below-threshold duration.

The [public console revision](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/gui.py)
already labels a Lab one-pulse, `t_dip=+50`, `pw=196` preset **unverified**
there; its requested voltage is 365 mV, distinct from this report's roughly
355 mV. The current [CiMP method](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/00ae163296bfd2f23e58e493fc73ee523fb99a0b/docs/METHOD.md)
notes that `t_dip` and delay enter command placement through their
difference. Sweeping both together can repeat the same command timing.

## Chronological reconciliation

The [current Allspark revision](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/00ae163296bfd2f23e58e493fc73ee523fb99a0b/docs/ALLSPARK.md)
retains a 19 November single-card result with a similar +50 µs, 196–204 µs,
one-pulse family. Its later 12 December 43-card model expressly corrects
the early “single pulse only” inference: three-pulse trains can also arm when
one low interval overlaps the critical instant. [PUSH3](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/00ae163296bfd2f23e58e493fc73ee523fb99a0b/docs/PUSH3.md)
reports an overlapping-pulse result on another card. The 13 December
[71-card aggregate](goldilocks-71-card-field-report-2026-12-13.md) contains
many one-pulse reported winners, but no failed-attempt denominator or bound
firmware profile. These observations support testing a one-pulse family on
some cards, not replacing all three-pulse branches.

| Claim | Confidence | Reason |
|---|---:|---|
| The pasted six-die claim was received | 100% | Exact owner-supplied text is retained in this session. |
| Six distinct dies reached a measured Goldilocks state at this tuple | 45% | Plausible against the older single-card account, but no author, identities, logs or traces were supplied. This is a subjective evidence grade, not a population probability. |
| One-pulse post-release **rail effect** is a useful candidate family | 75% | Older single-card account, unverified console preset and newer outlier route; electrical edge not measured here. |
| One pulse is necessary across cards | 15% | Contradicted by the newer 43-card model and PUSH3 overlap account. |
| Delay matters more than requested voltage across cards | 35% | No controlled A/B or denominator; FF population and VRM slew can alter the voltage window. |
| Temperature only needs to be in-band | 25% | No controlled temperature series or per-shot thermal telemetry accompanies the report. |
| The pinned firmware's nominal command schedule above is calculated correctly | 100% | Direct arithmetic from the pinned source with the specified tuple; no claim about physical rail timing. |

## XRAY treatment

The generic XRAY campaign grammar has `delay_ns`, width and voltage axes,
but lacks Pico pulse count, `t_dip`, rail-lead delay, restore voltage and gap.
Its generic delay must **not** be substituted for the Pico compensation
parameter. A separate hardware-inert timing review can calculate nominal
source commands while labeling omitted parameters and bindings. It cannot
issue a pulse or establish Goldilocks or burn eligibility.

“Pin and repeat” is acceptable only within a bounded, logged campaign whose
ordinary shots return to a known state. Partial, poisoned, controller-off,
timeout and link-loss outcomes remain stops; no unlimited repeat is implied.
For stronger evidence, retain each die's firmware/board/VRM digests, requested
and echoed full Pico fields, measured PEX_RST and NVVDD traces, shot-by-shot
DSOV/CRC/privilege and link outcomes, temperature, failed-attempt denominator,
and recovery records. None was provided with this report.
