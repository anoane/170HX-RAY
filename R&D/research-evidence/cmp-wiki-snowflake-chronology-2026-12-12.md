<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP Wiki source chronology from Discord message IDs, 12 December 2026

The verified 456-page Wiki archive has 49,707 `Source` occurrences and
27,302 normalized linked sources. The offline catalog now derives Discord
message creation time using the [official Snowflake rule](https://docs.discord.com/developers/reference#snowflakes):
`(message_id >> 22) + 1420070400000` milliseconds in UTC. It stores that
time and the signed day offset of any valid cited `date` in each occurrence
and grouped source. The wiki edit time remains a separate field. The
Snowflake gives **message creation time**, not necessarily the date of the
experiment or event discussed; a cited-date difference is a review flag,
not an automatic correction.

On the archived snapshot, **27,118 distinct Discord message links** have a
derivable timestamp. **24 distinct linked messages** have at least one cited
date more than one UTC day away from message creation. The earlier catalog's
29 immutable-source date conflicts remain 29; a conflict counts two or more
different cited dates for one underlying ID, which is a different condition
from an offset against the message timestamp. The new summary JSON has
SHA-256 `0f9d48a715e995374bfd4db87d0e470c694f932fd8985b341ff064d7efa8c294`.
It was regenerated offline from the verified full archive with
`tools/catalog_cmp_wiki_sources.py` into a fresh local research directory.
All 24 flagged linked messages were created between July and October 2026;
none moves a November or December message into an older chronology class.

Two checked examples show why the distinction matters:

| Message | Derived UTC creation | Wiki cited dates | Interpretation |
| --- | --- | --- | --- |
| [Petri RIR discussion](https://discord.com/channels/1518634379604136178/1518695328008638516/1558298536813006952) | 2026-10-10 02:02:02.963 | 9 and 10 October | A one-day difference can be a time-zone or editorial convention; the message chronology is 10 October UTC. |
| [Samuel A100/CMP CSV](https://discord.com/channels/1518634379604136178/1518695289278566450/1531356644498346024) | 2026-07-27 17:44:35.279 | 27 July | The attachment is July evidence even though a later Wiki edit cited it. |

The December 6 [volatile HBM report's linked message](https://discord.com/channels/1518634379604136178/1518695289278566450/1579184355190906972)
derives to 2026-12-06 17:14:50.104 UTC, agreeing with the Wiki cited day.
That confirms the link's chronology, **not** the report's technical outcome;
its original artifacts remain unavailable in this archive. The chronology
fields do not change a fuse coordinate, planner policy or execution gate.
