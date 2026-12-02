# 170HX-RAY credits verification (2026-11-23)

## Scope

This audit checks the requested acknowledgements against public first-party
artifacts, direct timestamped posts in the supplied Discord exports, and the
local dated research corpus. It verifies attribution only; it does not treat a
person's technical statement as proof that the technical statement is correct.

The statuses used below are:

- **Verified** — a first-party artifact or direct, timestamped statement supports
  the narrowly worded credit.
- **Supported** — good evidence exists, but it is an attribution by another
  participant or a community-maintained source rather than direct proof.
- **Partly verified** — part of the requested wording is supported and part is
  not.
- **Unverified** — no adequate source was found. It should not be stated as fact.

Confidence percentages apply to the exact recommended wording, not to every
technical claim made in the cited source. Newer evidence was preferred where it
actually bears on attribution. An old primary artifact remains the right source
for who did an old act; a newer retelling does not automatically supersede it.

## Important corrections before publication

1. **“Kater” is not a separately verified researcher.** In the exports, Discord
   user `onemillionkates` (user ID `510104776374091777`) has nickname `kater`.
   The public blog and repository identify the researcher as Kate Land / GitHub
   `kate-land`. Credit **Kate Land (`kate-land`; Discord `@onemillionkates`,
   nickname `kater`)**, not “Kater and Kate” as two people.
2. **Jon Pry is the sole named author of the paper, but the PoC is described as a
   group product.** Zenodo names only `Pry, Jon`; Petri's direct account says the
   final PoC came from a private group of seven, including Petri, and was
   described in Jon's paper. Do not call Petri a co-author unless a source says
   so.
3. **Opening issue #73 is not the original no-FMA discovery.** `jetcat8848`
   opened the GitHub issue and brought the work to wider attention. A later
   historical correction in that same issue credits ProjectPhysX / Dr. Moritz
   Lehmann with the 2023 no-FMA finding. Credit the two acts separately.
4. **“Danylo Storozhev = @dstoro” is not independently established by a public
   primary source.** The supplied archive directory asserts that mapping and its
   contents/checksums are internally verifiable; the public GitHub account
   `dstoro` exposes no name. Credit `@dstoro` for the supplied dated artifacts,
   and add the real name only as “name supplied by the archive provider” unless
   the person confirms it.
5. **No evidence was found for `mg94301-2007` as a hardware tester.** The exact
   string does not occur in the local research corpus and the corresponding
   GitHub user URL returns 404 as of 2026-11-23. Do not publish this role as a
   verified fact.
6. The public GA100 VBIOS comparison gist has materially changed across
   revisions, including contradictory plaintext and `csecret` interpretations.
   It is useful here only as a dated attribution ledger. It is **not** used to
   validate its cryptographic conclusions.

## Person-by-person findings

### Petri Krohn (`PetriKrohn`; Discord `@petrikrohn_26497`)

**Status: Verified / supported, 97%.**

Recommended wording:

> CMP 170HX researcher and public chronicler; by his own timestamped account, a
> member of the seven-person private group that produced the exploit PoC. Speaker
> for “FACEB13D exploit: Liberating the A100 beast inside Nvidia's CMP 170HX
> e-waste” at MRMCD 2026. cmp.wiki lists him in its “Maintainers and main
> contributors” section.

Evidence:

- Official MRMCD session page names Petri Krohn as speaker and dates the talk to
  2026-09-13:
  <https://talks.mrmcd.net/2026/talk/ZDRJLV/>.
- Public GitHub identity: <https://github.com/PetriKrohn>.
- cmp.wiki credits lists `@petrikrohn_26497 (Petri Krohn)` under “Maintainers and
  main contributors”: <https://cmp.wiki/credits/>. This supports “listed among,”
  but not the stronger claim that he alone maintains the site.
- Direct post, 2026-07-22, message `1529478507048992809`: Petri says the final
  development moved to “a private chat of seven people, me included” and
  resulted in the PoC described in Jon Pry's paper:
  <https://discord.com/channels/1518634379604136178/1518692084729511967/1529478507048992809>.
  Local source: `discord-export/1518634379604136178/1518692084729511967/cmpunlocker - General - general [1518692084729511967].json`, message ID
  `1529478507048992809`.
- The local history's evidence table records Petri's release advocacy, clean-room
  announcements and RIR-plan correction at
  `cmp-wiki/pages/Unlock_history__who_found_what,_and_when/page.md:666`.

“Main public chronicler” is a fair editorial characterization of the volume and
nature of his public history posts, but it is not a formal title. “One of the
people who made the unlock” is supported by his own account; “author of Jon
Pry's paper” is not.

### Jon Pry (`jonpry`)

**Status: Verified with wording correction, 99% for paper authorship; 90% for
the PoC role.**

Recommended wording:

> Sole named author of *A Canary in the Crypto Mine: Defeating Stack Protection
> in a GPU Secure Coprocessor*. Petri Krohn's direct account credits Jon with the
> first working ROP chain and describes the final PoC as the output of a private
> seven-person group, later documented in Jon's paper.

Evidence:

- Zenodo record and API metadata name only `Pry, Jon`, publication date
  2026-06-26, DOI `10.5281/zenodo.20916112`:
  <https://zenodo.org/records/20916112> and
  <https://zenodo.org/api/records/20916112>.
- Public GitHub identity: <https://github.com/jonpry>.
- Petri's direct message `1529478507048992809`, cited above, says Jon got the
  first ROP chain working and distinguishes that act from the seven-person
  group's final PoC.
- Kate Land's first-party VFI article says her work builds on Jon Pry's prior
  research: <https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/#acknowledgements>.

Do not use the requested phrase “author of the paper and proof of concept Petri
built on and helped produce” without qualification: Jon is the paper's sole
named author, while the best direct account attributes the PoC to the group.

### Cab

**Status: Supported, 78%.**

Recommended wording:

> CMP 170HX VBIOS/cryptography contributor. Amogh directly said Cab's and Jon
> Pry's work was especially helpful in development; a revisioned public VBIOS
> research artifact credits Cab with ECB padding-block confirmation, ImHex
> structure labeling and locating the license-region offset.

Evidence:

- Direct Amogh post, 2026-06-25, message `1519801687689269314`: “Especially
  jonpry and cab's work which were really helpful in development”:
  <https://discord.com/channels/1518634379604136178/1518692084729511967/1519801687689269314>.
  Local source: the general-channel JSON cited above, same message ID.
- Revision-pinned public research artifact, contributor line and ECB section:
  <https://gist.github.com/nvlight/fc7479629b0ace094873e58ba7d75eb2/743ca6adaa87034054112936f37e146126b7705c>.

The broad phrase “co-credited with Petri on VBIOS cryptanalysis” is acceptable
only at this level of generality. No public account/profile was found that
independently binds the handle `Cab` to a fuller identity, and the gist's
technical claims must be checked revision by revision.

### BlackSun (`bsun0000`; Discord `@blacksun.0`)

**Status: Supported, 85%.**

Recommended wording:

> Firmware-cryptography and privilege-escalation co-researcher. Public research
> artifacts credit BlackSun with identifying the debug/production key split and
> recovering the debug key; Humvee55 directly credited a firmware trap
> escalation to BlackSun.

Evidence:

- GitHub profile binds `bsun0000` to display name `BlackSun`:
  <https://github.com/bsun0000>.
- Revision-pinned VBIOS artifact attributes the key/debug-production work:
  <https://gist.github.com/nvlight/fc7479629b0ace094873e58ba7d75eb2/fbb4f7b64acf6233bc6b87d2453ddf8ce5fc58e2>.
- Direct Humvee55 post, 2026-08-12, message `1537217080229896333`:
  “using trap escalation that BlackSun had found”:
  <https://discord.com/channels/1518634379604136178/1518692084729511967/1537217080229896333>.
  Local source: the general-channel JSON cited above, same message ID.

“Key-recovery co-researcher” is supported as an attribution, not as an
independent reproduction of the recovery history.

### Humvee55 (Discord `@scallion_9883`)

**Status: Verified as a major researcher, 96%; original-seven membership
unverified, 45%.**

Recommended wording:

> Major early CMP 170HX researcher (`@scallion_9883`, Humvee55), credited in the
> dated record with Gen2 register work, hardware ECC/release work, CMP 100-210
> work and other firmware research.

Evidence:

- cmp.wiki credits and history:
  <https://cmp.wiki/credits/> and
  <https://cmp.wiki/wiki/Unlock_history>.
- Local evidence table:
  `cmp-wiki/pages/Unlock_history__who_found_what,_and_when/page.md:681` and
  `:693`–`:694`.
- His direct BlackSun attribution is message `1537217080229896333`, cited above.

The requested wording “co-researcher in the original group” is too ambiguous.
The evidence clearly establishes early/core research activity, but no primary
source found here enumerates Humvee55 as one of Petri's private seven. Do not
state that membership as fact.

### meatsus

**Status: Verified for a specific VBIOS finding, 90%.**

Recommended wording:

> CMP 170HX contributor who, alongside Petri Krohn in the dated discussion,
> explained why an A100 VBIOS cross-flash fails: the boot path checks the image
> against the device identity fused in the die.

Evidence:

- Direct posts, 2026-07-25, Petri message `1530713700166664434` and meatsus
  message `1530713963506176070`:
  <https://discord.com/channels/1518634379604136178/1518695328008638516/1530713700166664434> and
  <https://discord.com/channels/1518634379604136178/1518695328008638516/1530713963506176070>.
- Local synthesis with the two direct links:
  `cmp-wiki/pages/VBIOS_and_firmware/page.md:163`–`:173`.
- Public page: <https://cmp.wiki/wiki/VBIOS_and_firmware>.

Use this precise cross-flash/device-ID credit rather than the vague “shares
credit with Petri for a VBIOS finding.” It does not establish that meatsus
co-discovered the AES work.

### Rubbra_F (Discord `@rubbra_f`)

**Status: Supported by a direct attribution, 95%.**

Recommended wording:

> Credited by Petri Krohn as the first person to put the pieces together into a
> reproducible compute unlock.

Evidence:

- Petri's direct post, 2026-07-13, message `1526078022371774605` uses that exact
  attribution:
  <https://discord.com/channels/1518634379604136178/1518692084729511967/1526078022371774605>.
- Local source: general-channel JSON, same message ID; history table at
  `cmp-wiki/pages/Unlock_history__who_found_what,_and_when/page.md:675`–`:676`.

This is verified as **Petri's attribution**. It is not independently proven by
a release timestamp that uniquely identifies Rubbra_F as author.

### Amogh Munikote (`amoghmunikote`; Discord `@_j3ns`)

**Status: Verified, 99%.**

Recommended wording:

> Owner and maintainer of the public `cmpunlocker` repository and operator of
> the cmpunlocker Discord community; an active collaborator in the wider CMP
> 170HX effort in which Petri Krohn also participated.

Evidence:

- Repository ownership and active project history:
  <https://github.com/amoghmunikote/cmpunlocker>.
- GitHub profile identifies the account as Amogh Munikote:
  <https://github.com/amoghmunikote>.
- cmp.wiki credits `_j3ns (Amogh)` with cmpunlocker and its Discord server:
  <https://cmp.wiki/credits/>.
- The dated history records Amogh's announcements and publication actions at
  `cmp-wiki/pages/Unlock_history__who_found_what,_and_when/page.md:674` and
  `:678`–`:679`.

“Petri worked with him” is safe in the broad community/research sense. No source
reviewed here establishes an exclusive or formal partnership, so avoid implying
one.

### duggasco

**Status: Verified, 97%.**

Recommended wording:

> Author of public NVIDIA fuse/probe research resources used by the CMP 170HX
> community, including the `probe.sh` gist and the CMP 100-210 research project.

Evidence:

- Direct Amogh post, 2026-06-22, message `1518715470268596284`, asks owners to
  run duggasco's `probe.sh`:
  <https://discord.com/channels/1518634379604136178/1518692084729511967/1518715470268596284> and
  <https://gist.github.com/duggasco/a901279c3e0c9038f789f34badf8992d>.
- Direct Petri post, 2026-09-25, message `1552946855703224360`, points to
  duggasco's GV100/CMP 100-210 fuse work for insight into GA100:
  <https://discord.com/channels/1518634379604136178/1518695328008638516/1552946855703224360> and
  <https://github.com/duggasco/CMP100-210>.
- GitHub profile: <https://github.com/duggasco>.

“Wrote GA100 VBIOS and fuse gists Petri built on” is broader than the evidence.
The verified wording is that duggasco authored probe/fuse resources that Amogh
and Petri explicitly referenced.

### orrorin (Discord `@_orrorin`) and mrpandagod (`@djpandaman`)

**Status: Verified for the public RIR-plan thread, 98%.**

Recommended wording:

> Participants in the public RIR fuse-burn planning thread: orrorin posted the
> proposed plan and encoding questions, Petri Krohn corrected the two-record
> keystone plan, and mrpandagod answered/validated the record-encoding semantics.

Evidence, all in the development-general export:

- orrorin proposal, message `1558179701527154849`, 2026-10-09:
  <https://discord.com/channels/1518634379604136178/1518695328008638516/1558179701527154849>.
- Petri correction, message `1558298536813006952`, 2026-10-10:
  <https://discord.com/channels/1518634379604136178/1518695328008638516/1558298536813006952>.
- orrorin's encoding questions, message `1558460248761831477`:
  <https://discord.com/channels/1518634379604136178/1518695328008638516/1558460248761831477>.
- mrpandagod response, message `1558467099125612639`:
  <https://discord.com/channels/1518634379604136178/1518695328008638516/1558467099125612639>.
- Local source file:
  `discord-export/1518634379604136178/1518695328008638516/cmpunlocker - General - development-general [1518695328008638516].json`.
- Later outcome summary:
  `cmp-wiki/pages/Unlock_history__who_found_what,_and_when/page.md:700`–`:701`.

This precise wording is stronger than simply saying they “worked with Petri”
because it says who did what in the shared thread.

### kostakoff

**Status: Verified, 100%.**

Recommended wording:

> Dumped and publicly attached a CMP 170HX VBIOS using `nvflash`.

Evidence:

- Direct GitHub comment by `kostakoff`, 2026-03-05, explicitly says “vbios, I
  did dump through nvflash” and attaches `cmp170hx.rom.zip`:
  <https://github.com/dartraiden/NVIDIA-patcher/issues/73#issuecomment-4008275628>.
- GitHub API record for the same immutable comment ID:
  <https://api.github.com/repos/dartraiden/NVIDIA-patcher/issues/comments/4008275628>.

### InnovativeOSS117

**Status: Verified with scope qualification, 97%.**

Recommended wording:

> Performed cross-VBIOS experiments on an unreleased GA100 card described by its
> owner as having engineering-sample-like properties, and published the observed
> differences between SXM4/A100 and CMP 170HX VBIOS behavior.

Evidence:

- Direct 2026-03-22 test report:
  <https://github.com/dartraiden/NVIDIA-patcher/issues/73#issuecomment-4105026826>.
- Direct 2026-03-25 clarification that the card was unreleased, had extra cores
  and no BIOS check, and was physically flashed:
  <https://github.com/dartraiden/NVIDIA-patcher/issues/73#issuecomment-4130192750>.
- Earlier owner statement calls it a `PG509 ES`:
  <https://github.com/dartraiden/NVIDIA-patcher/issues/73#issuecomment-3121709079>.
- Related first-party repository:
  <https://github.com/InnovativeOSS117/Gaming-on-A100>.

“Engineering-sample A100 tests” is close, but the safest form preserves the
author's own qualification: an unreleased GA100/PG509 ES-like card, not a unit
whose provenance this audit independently authenticated.

### mg94301-2007

**Status: Unverified, 5%.**

Requested wording: “Hardware tester.”

No exact occurrence was found in the local Discord exports, cmp.wiki mirror,
research sources or evidence files. `https://github.com/mg94301-2007` returned
HTTP 404 on 2026-11-23. This could be a mistyped handle, a private/deleted
account or a person known only in a source not supplied here. Do not publish the
role as verified. If the acknowledgement must be retained, label it
“community-requested acknowledgement; contribution not independently verified”
until a direct post, test log or repository is supplied.

### jetcat8848

**Status: Verified with historical correction, 100%.**

Recommended wording:

> Opened NVIDIA-patcher issue #73 on 2023-12-06 and brought the CMP 170HX FMA
> throttling/workaround discussion to wider attention. Community histories later
> identified that issue as the thread from which cmpunlocker development grew.

Evidence:

- Issue header and original post:
  <https://github.com/dartraiden/NVIDIA-patcher/issues/73>.
- A later correction in the same issue says ProjectPhysX / Dr. Moritz Lehmann
  posted the original no-FMA idea on 2023-10-27 and jetcat8848 brought it to the
  wider community two months later:
  <https://github.com/dartraiden/NVIDIA-patcher/issues/73#issuecomment-4999594287>.
- The local history records Petri's 2026-08-14 statement that issue #73 started
  cmpunlocker development:
  `cmp-wiki/pages/Unlock_history__who_found_what,_and_when/page.md:78`.

The requested “opened the GitHub thread where the work started” is acceptable
with this qualification. It must not be shortened to “discovered the no-FMA
workaround.”

### arabel1a (`arabel1a`)

**Status: Verified, 100%.**

Recommended wording:

> Documented a previously unknown DP4A throttle and published a llama.cpp
> workaround that replaces it with native unpacking, improving token-generation
> performance.

Evidence:

- Direct GitHub comment, 2026-04-17:
  <https://github.com/dartraiden/NVIDIA-patcher/issues/73#issuecomment-4266079160>.
- First-party repository: <https://github.com/arabel1a/ml-on-cmp>.
- GitHub profile: <https://github.com/arabel1a>.

“DP4A emulation patch” is imprecise. The author's own wording is a DP4A
throttle plus replacement by native unpacking.

### Kate Land (`kate-land`; Discord `@onemillionkates`, nickname `kater`)

**Status: Verified, 100%.**

Recommended wording:

> Discovered and published the GA100 voltage-fault-injection route that opens
> fuse programming, together with the original GA100VFI tooling and fuse-map
> research.

Evidence:

- First-party article, dated 2026-11-10:
  <https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/>.
- First-party repository: <https://github.com/kate-land/ga100vfi>.
- The article states the discovery and reports 80 GiB, additional functional
  SMs and feature-unlock results; its acknowledgements separately credits Jon
  Pry and unnamed prior researchers.
- Direct Discord identity mapping in the exports: user ID
  `510104776374091777`, account `onemillionkates`, nickname `kater`; for example
  message `1570194984357990522`, 2026-11-11. Local source:
  `discord-export/1520424135245693040/1527286633643380797/CMP 170hx Clean Room Discussion - Text Channels - technical-only [1527286633643380797].json`.
- The first message in the glitch channel explicitly links “@kater's glitching
  blog” to Kate's URL, message `1571943122097676349`:
  <https://discord.com/channels/1520424135245693040/1571932068181577919/1571943122097676349>.

### Mello Jello (`@mellojello_`; GitHub `JosiahWhite`)

**Status: Supported, 92%.**

Recommended wording:

> Published an RP2040 glitch-control tool and is credited by the Pico GA100VFI
> project with the concurrent 8 GB write-up and with first proving the I2C plus
> `PEX_RST` glitch path.

Evidence:

- Public first-party tool repository:
  <https://github.com/JosiahWhite/rp2040-glitch-tool>.
- Current `pico-ga100vfi` README gives the specific credit:
  <https://github.com/dalzyu/pico-ga100vfi#credits>.
- Local current mirror:
  `research-sources/pico-ga100vfi/README.md:7`–`:11`.
- The console fork repeats the attribution:
  `research-sources/portz3r0-pico-ga100vfi-console/README.md:19`–`:23`.
- Discord export maps user ID `270045030247301134` from account
  `mellojello_` to nickname `Mello Jello`; the same initial glitch-channel
  message `1571943122097676349` contrasts Kate's special hardware with the
  simpler Raspberry Pico route by Mello Jello.

The “first proved I2C + PEX_RST” priority claim is a direct attribution by the
maintainer of the downstream tool, not an independently reconstructed timestamp
race. Preserve “is credited with” unless a first-person dated write-up is added.

### Danylo Storozhev / `@dstoro`

**Status: Verified for supplied artifacts, 99%; public identity mapping
unverified, 45%.**

Recommended wording:

> `@dstoro` — credited, based on the provider-supplied archive attribution, for
> the dated 2026-11-17 fuse captures/portable FF tooling and 2026-11-21 unlock
> tools. The supplied name is Danylo Storozhev; that real-name mapping has not
> yet been independently confirmed from a public first-party profile.

Evidence:

- Public GitHub account exists but exposes no real name:
  <https://github.com/dstoro>.
- Provider-supplied archive root: `cmp-fuses-dstoro-Danylo_Storozhev/`.
- Extracted, checksum-verified sources:
  `research-sources/dstoro-2026-11-17-fuse-dumps/`,
  `research-sources/dstoro-2026-11-17-ga100-ff/`, and
  `research-sources/dstoro-2026-11-21-unlock-tools/`.
- Full integrity and date audit:
  `research-evidence/dstoro-dump-audit-2026-11-23.md:1`–`:28`. All 56 files pass
  embedded checksums; the archives identify the 2026-11-17/21 evidence dates,
  while normalized 1970 member mtimes are correctly treated as non-evidence.

The artifacts are real and auditable; only their attribution to that legal name
remains provider-supplied rather than independently public.

## Suggested release wording

### Short README “Special thanks”

The following is accurate and compact:

> Special thanks to Petri Krohn (`PetriKrohn`, `@petrikrohn_26497`) for CMP
> 170HX research, public history and his work in the group behind the exploit
> PoC; to Jon Pry, Cab, BlackSun, Humvee55 and Amogh Munikote for their respective
> exploit, firmware, cryptography and cmpunlocker work; to Kate Land
> (`kate-land`, Discord nickname `kater`) and Mello Jello (`mellojello_` /
> `JosiahWhite`) for the GA100 voltage-glitch and Pico/I2C paths; and to `@dstoro`
> for the supplied dated fuse captures and tooling (real name supplied as Danylo
> Storozhev, not independently public-confirmed).

Avoid calling Jon's paper co-authored, avoid placing Humvee55 definitively in
the private seven, and omit `mg94301-2007` from a “verified” list pending a
source.

### Detailed `docs/CREDITS.md`

The detailed file can safely include every verified person above with the exact
narrow wording. Put these qualifications next to the names rather than in an
easy-to-miss global disclaimer:

- Cab and BlackSun: role attribution is supported by direct collaborators and a
  revisioned research artifact; it is not a complete independent history.
- Humvee55: major/core researcher verified; private-seven membership unverified.
- Rubbra_F: “first reproducible compute unlock” is explicitly Petri's
  attribution.
- InnovativeOSS117: unreleased/ES-like GA100 card as described by its owner.
- Mello Jello: “first I2C + PEX_RST path” is the downstream maintainer's explicit
  priority credit.
- Danylo Storozhev: artifact contribution verified; legal-name/handle mapping
  provider-supplied.
- `mg94301-2007`: do not state a role until a direct source is provided.

## Evidence limitations

- Discord message permalinks may require membership in the relevant server. The
  local JSON paths and immutable message IDs preserve the evidence available in
  this workspace.
- cmp.wiki is a useful dated index with links to direct posts, but it is a
  community-maintained secondary source. Where possible this report cites the
  underlying post or first-party repository too.
- A repository owner proves authorship/maintenance of that repository, not every
  historical claim made about the person.
- Contributor credits in a mutable gist prove that its maintainer made that
  attribution in that revision. They do not by themselves prove technical
  correctness or priority.

## Attachment-provenance addendum (2026-11-23)

The later complete export/media reconciliation closes two attribution gaps:

- `CMPGlitch.zip` is the exact 3,560,291-byte attachment posted by Discord
  account `._.patrik` (nickname xPatrik) in message `1571680867695464580` at
  2026-11-16 00:18:39 UTC. Credit xPatrik as its uploader/publisher; continue to
  qualify its LLM-generated, one-card technical claims.
- `ff_message3.txt` is byte-identical to the 2,187-byte `message.txt` attached by
  account `port00` (nickname RazK) in message `1572044176890011789` at
  2026-11-17 00:22:18 UTC. Credit RazK as uploader/custodian, not as proven
  author. Its four quoted warnings are direct Samuel Hayden messages
  `1572040341685534783`, `1572040382600974407`, `1572040555687313430` and
  `1572041469873619067`; credit those cautions to Samuel. This attribution does
  not validate the wrapper's rejected incident-specific recovery theory.

Exact hashes, user IDs, attachment IDs and confidence are in
[`credits-attachment-provenance-2026-11-23.md`](./credits-attachment-provenance-2026-11-23.md).
