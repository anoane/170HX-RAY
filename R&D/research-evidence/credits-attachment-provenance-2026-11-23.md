# CMPGlitch and `ff_message3` attachment provenance

Audit date: 2026-11-23 (Europe/Rome)

## Result

| Item | Finding | Certainty |
|---|---|---:|
| Original `CMPGlitch.zip` | Uploaded by Discord account `._.patrik` (user ID `430682863546007553`, nickname `xPatrik`) in message `1571680867695464580`, `#testing-general`, at 2026-11-16 00:18:39.277 UTC. Attachment ID `1571680867405926430`, name `CMPGlitch.zip`, size 3,560,291 bytes. | 100% for uploader, message and attachment identity |
| Local `CMPGlitch.zip` | SHA-256 `e395005c6f163ff858d5902b4ce8025ce80b58dc8994f5d3826608f7eced21f5`; size and hash match the original retained attachment/publication record. | 100% byte identity |
| cmp.wiki archive | `CMPGlitch-20261115-cmpwiki.zip`, SHA-256 `2ab2e92effeca688acf59cfc04ae587cf3d01f16795d50fcbdbeade13e4a5e76`, is a deliberately modified publication copy, not the original ZIP. Its publication note documents omissions, metadata removal, a placeholder edit and added licensing/manifest material. | 100% distinct-copy identity; 99% change provenance |
| Local `ff_message3.txt` | SHA-256 `7ca85220d8de760b06d53de7d2c8e19d35fd7c5be4d6e2eda7ca6ecaf2d91833`; byte-for-byte identical to exported media file `message-d867b87614512b1c.txt`. | 100% byte identity |
| Discord upload of that text | Uploaded as `message.txt` by account `port00` (user ID `826940830488592394`, nickname `RazK`) in message `1572044176890011789` at 2026-11-17 00:22:18.939 UTC. Attachment ID `1572044176579625060`, size 2,187 bytes. | 100% for uploader, message and attachment identity |
| Author of the `ff_message3` wrapper narrative | The export proves RazK uploaded it but does not state who composed it. Credit RazK as uploader/custodian, not as author. | 0% attributable authorship beyond uploader identity |
| Four warnings quoted inside `ff_message3` | Direct messages by `samuel_hayden.` (user ID `196075752125497344`, nickname `Samuel Hayden`) at 2026-11-17 00:07:04–00:11:33 UTC. | 100% quotation-source attribution |

## Primary records

### `CMPGlitch.zip`

- Discord permalink:
  <https://discord.com/channels/1518634379604136178/1518695289278566450/1571680867695464580>
- Local export:
  `discord-export/1518634379604136178/1518695289278566450/cmpunlocker - General - testing-general [1518695289278566450].json`, message ID `1571680867695464580`.
- Message text begins “cmp ff info, the data i had for burns, notes and fuse research” and includes the one-card/LLM-generated/no-warranty warning.
- The local cmp.wiki mirror independently records the same author, message,
  timestamp, original size/hash and the publication-copy changes at
  `cmp-wiki/pages/CMPGlitch_fuse_research_archive/page.md`.
- Existing full delta audit:
  [`cmpglitch-xpatrik-comparison-2026-11-17.md`](./cmpglitch-xpatrik-comparison-2026-11-17.md).

Conclusion: **credit xPatrik for supplying/publishing the original archive**.
That direct attachment attribution is stronger than the earlier generic
“owner-supplied” label. It does not make every archive claim correct.

### `ff_message3.txt`

- Discord permalink:
  <https://discord.com/channels/1518634379604136178/1518695289278566450/1572044176890011789>
- Local export: same testing-general JSON, message ID `1572044176890011789`.
- Exported media:
  `discord-export/1518634379604136178/1518695289278566450/media/message-d867b87614512b1c.txt`.
- `cmp -l` reports no difference between that media file and root
  `ff_message3.txt`; both hash to
  `7ca85220d8de760b06d53de7d2c8e19d35fd7c5be4d6e2eda7ca6ecaf2d91833`.

The four source warnings are:

| Message ID | UTC time | Direct author | Narrow content |
|---|---|---|---|
| `1572040341685534783` | 00:07:04.555 | Samuel Hayden | Burn new records only in empty space with a buffer above them to avoid boot FFs. |
| `1572040382600974407` | 00:07:14.310 | Samuel Hayden | Preserve a clear empty tail for reverts. |
| `1572040555687313430` | 00:07:55.577 | Samuel Hayden | An incorrect append requires later corrective records, so attempts are finite. |
| `1572041469873619067` | 00:11:33.536 | Samuel Hayden | Reserve capacity to re-disable SMs that prove bad. |

Those four general placement/lifecycle cautions are credited to Samuel Hayden.
The uploaded wrapper's claims about row 303, a shifted boundary, zeroed masks,
specific defective units, restoring `IFF_RECORD.START`, and reopening rows
306–487 are separate assertions. The existing line-level audit rejects or leaves
them unconfirmed because they lack a bound capture and conflict with retained
plane/physical-row evidence:
[`ff-message3-audit-2026-11-17.md`](./ff-message3-audit-2026-11-17.md).

## Publication rule

Use the following exact attribution:

> xPatrik supplied the original `CMPGlitch.zip`. RazK/`port00` uploaded the
> exact text preserved as `ff_message3.txt`; the four warnings it quotes were
> written by Samuel Hayden. The uploader identity does not establish authorship
> of the wrapper, and neither attribution validates its rejected recovery theory.

Do not say that RazK authored the wrapper, that Samuel endorsed its row-specific
interpretation, or that the cmp.wiki ZIP is byte-identical to xPatrik's original.
