# GA100 OTP/FF programming sequence: adversarial reconciliation

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Date: 2026-11-23 (Europe/Rome)  
Scope: retained public CMP 170HX programmers, current 170HX-RAY VFI append
backend, recovered GA100 register definitions and diagnostic fuse-access code.
No GPU access, voltage action, reset, or OTP command was performed for this
audit.

## Executive decision

There is no single sequence in the evidence called “the NVIDIA sequence.”
There are at least three related but non-interchangeable lifecycles:

1. **CMP VFI blank-FF append.** A glitched `DSOV=0` window is used to append a
   complete last-record-wins FF record to a verified-zero main-array row.
   November 2026 lab evidence says this works through BAR0 without an explicit
   GPU-GPIO19 operation. This is the only live programming model that RAY can
   reasonably expose for the present card class.
2. **Generic Ampere physical-image programming.** Recovered diagnostic code
   clears software-IFF selection, computes physical `0 -> 1` row deltas,
   raises GPU GPIO19, programs rows, lowers GPIO19, verifies the whole physical
   image, then senses/resets. It is useful evidence for controller semantics,
   but it is not proof that those electrical or reset operations should be
   transplanted into the VFI append transaction.
3. **Software-IFF programming.** `EN_SW_OVERRIDE=1`, IFF start/last indices,
   `FUSEWDATA`, and `IFF_SW_FUSING` write volatile IFF RAM. That is not OTP and
   is not the same operation as main-array command 2.
4. **Privileged rework-binary executor.** The later recovered `FuseSku()` path
   routes a privilege-locked device to a SEC-falcon `fuserework.bin`, raises
   the fuse source around that binary, checks mailboxes, then hot-resets. The
   host source does not reveal the binary's internal controller sequence. This
   is a privileged executor branch of physical programming, not a fourth fuse
   plane and not a substitute for a held VFI transaction.

The correct RAY design is therefore two highest-risk **VFI append** strategies,
not a hybrid of all three lifecycles:

- `public-direct-compat`: reproduce the public/lab controller transaction for
  comparison, inside RAY's identity, manifest, poison, journal, and cold-boot
  safety shell. It must not reproduce `--force`, blind resume, or target-only
  matching.
- `evidence-led-guarded`: retain the current sealed, one-shot, complete-image
  transaction and add the missing explicit distinctions and verification
  described below.

The generic diagnostic GPIO19/resense lifecycle should remain a third
**non-executable reference model** until GPIO routing, program-source
electrical behavior, and reset behavior are measured on this board. A newer
live CMP blank-row result outweighs an older generic diagnostic implementation
for the question “what works on this board,” while the generated GA100 header
is stronger evidence for field widths and command values.

## Evidence ordering and source identity

Freshness is not used mechanically: a new repository can contain an older
transaction core. Evidence is ranked by closeness to the claim being made.

| Evidence | Date / revision | Best use | Limits |
|---|---|---|---|
| Current `cmp170hx-ffcalc` | commit `22f117e0f420ef1d4a2be16eac83220006e502fa`, 2026-11-23 10:15:31 +08:00 | Visible transaction corresponding to the Nov. 19–22 CMP lab series | Several safety fixes used in the lab are not in the released code; reports are not a complete independent electrical qualification |
| Current `portz3r0/pico-ga100vfi-console` | commit `1c62ac0da6898b5677f1c0b4b5140c892fa174c8`, 2026-11-23 23:31:12 +11:00 | Locking, journaling, UI and fake-fault ideas | Burn core combines two programming models and predates the newest lab interpretation |
| `EthanZhangCN/cmp170hx-final-crack` | commit `feb61e250b357cae5acd424a6685b2f27c1e806a`, 2026-11-21 13:27:01 +08:00 | A distinct lean all-in-one burner plus an unattended campaign wrapper | It is not the Danylo guarded tool despite a similar filename; it removes most complete-image and poison interlocks |
| Danylo Storozhev 2026-11-21 bundle | local validated bundle dated 2026-11-21 | Strong complete-image, RIR, identity, durable-ledger, conditional-sense implementation | Not an upstream Git history here; no raw live electrical qualification bundled |
| Danylo Storozhev 2026-11-17 predecessor | local retained bundle dated 2026-11-17 | Lineage check for the guarded transaction | Superseded by the 2026-11-21 copy for this audit |
| `kprinssu/ga100-ff-tools` | commit `594e83ddd336469aea303d466d0c1d2a1edb2d05`, 2026-11-20 | Early public sense/arm/single-row implementation | Target-only, weak poison behavior, split scripts, no complete transaction binding |
| 68x public `ffburn.py3` attachment | Discord message `1571945368931803227`, 2026-11-16 17:49:41Z | Strong pre-armed transaction wrapper, full double reads, durable journal | Requires setup outside the tool; no cold verifier; idle and poison handling incomplete |
| `lixiangwuxian/170hx-rir-tool` | commit `03a612af5f6ebfdd8df50fe9e88cacce7c512a54`, 2026-10-21 | Distinct physical RIR-macro writer and cold-persistence report | Older, different macro/path; cannot validate the VFI blank-FF sequence |
| Recovered GA100 generated header and diagnostic accessors | implementation copyright/history principally 2019–2022; snapshot date is not evidence of silicon revision | Register offsets, field widths, command/state names, generic physical/volatile-IFF control flow | Diagnostic environment and board power plumbing differ from a CMP VFI window |

Reviewed SHA-256 identities:

| File | SHA-256 |
|---|---|
| `research-sources/cmp170hx-ffcalc/ffcalc/burntool.py` | `3158dabc9316dff7f2135b03a028c73364f4b49276c033d3be6406e73549a33a` |
| `research-sources/cmp170hx-ffcalc/ffcalc/ffmacro.py` | `353926dabbc72ce9c0a6d4a1c5487e40ff262d6d547b002ea5ab2a88de6b3b66` |
| `research-sources/cmp170hx-ffcalc/docs/BURNING.md` | `a9d134e426ad8d3c2c2023d44bce02b0576ce643a778e0c37a2a8452a8110d43` |
| `research-sources/kprinssu-ga100-ff-tools/burn/ff_burn.py` | `2f608b2f1c5b41d20ba59560cad9fb022c93d9fc58d695c27648d6f229f5242b` |
| `research-sources/kprinssu-ga100-ff-tools/arm/arm_sense_ctrl.py` | `55837a4cb999231377df9180631dba76d209abb5c5e0e23ad96d17b727f3df5c` |
| `research-sources/kprinssu-ga100-ff-tools/arm/open_wdata_plm.py` | `873fc1c4cf8a9bf2fe9d6426aa1fe9c07c4cdd8e502a8d6fcc8b3bb1aa550091` |
| archived CMPGlitch `tools/ff_burn.py` | `4cee4d5c821d161ef90c0f3e0db0b8fabd3af37acdd2719bbac08fafb0a70491` |
| current `170hx-rir-tool/ga100_rir.c` | `f618773079300f92192a317b5bcaf632df71c906113ba87c779148176c3763a1` |
| Danylo 2026-11-21 `ga100_ff.py` | `04c13b043a7003a13306c55e99b4585a4aa7bde2a97641dc91df5d06cb331a01` |
| current console `service.py` | `39732d0a3f0252ab37d30191efacb10664b528daae38aec1497490fc980d777b` |
| EthanZhang `utils/ga100_ff.py` | `17a6b968360725bd9613d4ad8a9f180232eb3901a719b1180b9f7cbed341d015` |
| EthanZhang `utils/ff_burn_flow.py` | `718b094b3e01f3ff7f5f69ef1e646a9e977a44c76767f2810c215b54f9e6d547` |
| 68x Discord `ffburn.py3` | `e15e3071fcac1545ecc70e2bee0ddc83bd0b8271d4674de118efcfcf42d47a38` |
| Danylo 2026-11-17 `ga100_ff.py` | `74b0b0fecdb5cd44cbcf8615baaf73005be17cd0a55568a72c9afb3afd27597f` |
| generated GA100 `private recovered source (location withheld)` | `6eeb4a186bbe356c7404dab3acc4c5ec5b9aed097ce984dce87745b8d24b66c3` |
| selected `private recovered source (location withheld)` | `158f957f805d0a9af4e9e536e9c7c30f7e8737d73cef9337b1aae667a19f5344` |
| selected `private recovered source (location withheld)` | `c95f9796f614b389515bd63af7975d5ee74d9e598e81b6a828ec20ba2074718e` |
| selected `private recovered source (location withheld)` | `e087f79a46543a1268324034fc983879abe9a7b2b714ae55d9a4fef0765d2e63` |
| selected `private recovered source (location withheld)` | `7ce6ae71a64bfdfa38a160668654daa79c110b21abddb45702eb5db540ed34ba` |
| later-copyright `private recovered source (location withheld)` | `03b55a069a3649315cc4dc80af98aaa955aaaae2821b65bfa972bb55a6b9610f` |
| later-copyright `private recovered source (location withheld)` | `68431fd71eb917148dd0208d2aa92f18cf5f615c9b5971c7bdc9ea643b258d11` |
| later-copyright `private recovered source (location withheld)` | `4b884fd6cf27398ad4335d62d1d809f0fb45536b6ab7a9c0f8b50d7321d19821` |
| later-copyright `private recovered source (location withheld)` | `54f34e115054ca6b967ffd77f5c3b3084bd6e55dfb766eaf5d202cb081b5bb1f` |
| later-copyright `private recovered source (location withheld)` | `1a1b21b022dfaceab00f72c9f6eadf17ed5d499c83af559baa30c7ed530e93ce` |
| GA100 `private recovered source (location withheld)` | `b422754fb3188392c64cb13720fb68efc6ac5a8c74fe20fe4b3859ba8dcacdb8` |
| `private recovered source (location withheld)` | `33298acaedee5701527cf28bbc8745f29cae4b8317f895f4ef1af9b77b26da3a` |
| current normal-tree `otp_vfi_append.py` at audit time | `dc146ed3373ff2ede1cfdc464e2f3ec4f53d1fb165409a9b4af073d4d9e0fe81` |
| settled post-audit normal-tree `otp_vfi_append.py` | `fdf3d93630cb28a2fbde2d83355dcbc912e4b844da5661586fa1be955a10bd38` |
| Discord `gen3_sku_probe` exclusion specimen | `089637bf30362aeaa70109b667cc40650c90d7b955d3fb3e1c34f152f202e170` |
| Discord `ff_calc` exclusion specimen | `dcd499b566a407c53b518e98bdcd56caf072a3a2148ad369cfa89aa18def5e85` |
| duplicated Discord `ga100_fuse_dump` reader | `3b1b00cc875fe7fd7ec9b729d43c3f949eb34f31ff2ef5a86ea6cb2e26bf02ac` |
| Discord volatile-IFF message specimen | `63cc8aeaad5ed38645d66c285fac7ffc37912d011d6106c1aaf940a80565b5b8` |
| Discord volatile-IFF README specimen | `1df47804d263a0c860df976cf90daf041b424e2a1a88cebdc7b9e6a21db362b7` |
| `FF-BURN-MAP-2026-11-17.md` | `3d1a55b1b4e61a0de1553159eb2654990a9eecc2fbfea15f575ccee35afec25f` |
| Oct. 7 Discord `r38x_ff_burn_answer` | `4fe046fc7db5d61820b64a9e6e2b6863428a86cd5e2cad2f8868a0e005df983b` |
| Oct. 7 Discord `r38x_ff_burn_recipe_w1` | `a56f056b30493cfac6d2290fd9fe997c498da4d6710d79e09c64b64298670db0` |
| Nov. 2 Discord `REPORT_fuse_append` | `de0972edbdf9bed3b362cfe4e1393fb173e2bc827db20bfac982cb3daa682ecd` |
| Nov. 2 Discord `BURN_NOTE` | `8b0dd4d7cece78a01c9c7a68ff7e52a312670fa4e55257dc1d89e59998c59323` |

Line-anchored implementation ledger:

| Implementation / evidence | Retained path and principal ranges |
|---|---|
| current ffcalc | `research-sources/cmp170hx-ffcalc/ffcalc/burntool.py:44-134`; `ffcalc/ffmacro.py:116-253` |
| kprinssu split tools | `research-sources/kprinssu-ga100-ff-tools/arm/arm_sense_ctrl.py:95-210`; `arm/open_wdata_plm.py:32-67`; `burn/ff_burn.py:73-190` |
| archived CMPGlitch | `research-sources/cmpglitch-archive/CMPGlitch/tools/ff_burn.py:73-190`; restore plans feed the same burner at `tools/ff_restore.py:1-12,52-95` |
| 170hx RIR writer | `research-sources/170hx-rir-tool/ga100_rir.c:207-227,419-443,669-829`; public cold-result statements at `README.md:1-20,89-94,121-146` |
| 68x attachment | `discord-export/1518634379604136178/1518692084729511967/media/ffburn-109aeadba86c6bbd.py3:42-66,163-195,223-285` |
| Danylo guarded copies | `research-sources/dstoro-2026-11-17-ga100-ff/ga100_ff.py:322-540,688-745,880-958`; `research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py` at the same principal ranges |
| EthanZhang lean backend/wrapper | `research-sources/EthanZhangCN-cmp170hx-final-crack/utils/ga100_ff.py:117-138,186-292,320-346`; `utils/ff_burn_flow.py:130-157,236-297,347-442,445-539` |
| portz3r0 backend | `research-sources/portz3r0-pico-ga100vfi-console/host/ga100vfi/console/service.py:611-864` |
| recovered generic accessors | `private recovered source (location withheld)`; `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| second recovered accessor snapshot | `private recovered source (location withheld)`; `private recovered source (location withheld)`; `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| generated register definitions | `private recovered source (location withheld)` |
| reset-domain definitions | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| audit-time normal-tree guarded backend (`dc146ed...`) | `170HX-RAY/otp_vfi_append.py` as hashed above; the audit's original line ranges were `1977-2626` |
| settled post-audit backend (`fdf3d936...`) | `170HX-RAY/otp_vfi_append.py:57-188,1177-1211,1269-1305,2100-2239,2287-2535,2588-2651,2876-2970,3117-3137`; focused checks at `170HX-RAY/tests/test_vfi_append.py:531-590` and throughout that test module |

### Post-audit integration disposition

The adverse findings in this report were made against the explicitly retained
audit snapshot `dc146ed3373ff2ede1cfdc464e2f3ec4f53d1fb165409a9b4af073d4d9e0fe81`.
They must not be read as a claim that the later normal tree still lacks those
fixes. The settled integration reviewed after the audit is
`fdf3d93630cb28a2fbde2d83355dcbc912e4b844da5661586fa1be955a10bd38`.
Local `shasum -a 256` reproduced that identity, and
`python3 -m unittest discover -s 170HX-RAY/tests -p 'test_vfi_append.py' -v`
completed **74/74 tests successfully** in 8.568 seconds on 2026-11-23.

That integrated snapshot adds explicit `public-direct-compat` and
`evidence-led-guarded` selections and non-executing traces; describes
`FUSECTRL.CMD[1:0]`; snapshots but never writes the five timing registers;
reads and canonically validates `RESENSE_DISABLE`, requires zero before a
permitted sense, and never writes it; requires sense-done bit 30; and binds the
selected strategy through authorization and the durable journal
(`otp_vfi_append.py:57-188,1177-1211,1269-1305,2317-2351,2438-2535,2880-2970`).
The focused tests exercise both strategy traces, public sense-before-EN,
conditional skip-sense, re-sense refusal/no-write, timing no-write, and
strategy authorization (`tests/test_vfi_append.py:531-590` plus the complete
74-test module).

At the settled audit snapshot, two limits remained explicit. First, the backend recorded the post-sense
`RESENSE_DISABLE` value but did not require it to equal the present
specimen expectation of one (`otp_vfi_append.py:2460-2466,2497-2507`); the
stronger profile-bound post-sense predicate in this report remains a
recommendation at that snapshot. Second, these are host/fake functional tests: they performed
no OTP command and provide **0% electrical qualification**.

### Final fail-closed post-sense closure

The preceding paragraph describes the settled audit snapshot, not the final tree.
The final integration now requires `RESENSE_DISABLE==1` immediately after every
performed sense in both strategies, while retaining the existing zero-before-sense
gate and absolute prohibition on writing `0x821058`. A negative fake-controller
test holds the bit at zero after command 3 and proves terminal refusal; the focused
backend suite passes 76/76 tests. The electrical qualification remains 0% because
no real command was issued.

### Chronology does not erase different preconditions

The October 7 `r38x_ff_burn_answer` and explicitly unexecuted
`r38x_ff_burn_recipe_w1` (Discord messages `1557353354399846430` and
`1557415107061882982`) describe direct host/GPIO19 programming and report or
anticipate zero-bit landings. The November 2 `REPORT_fuse_append` and
`BURN_NOTE` (messages `1566754156553961652` and `1566881311942250586`)
likewise describe L0 host-class experiments, including GPIO19 and timing
experiments, in which command 2 returned idle but the row remained zero. Those
are real negative evidence for those card states; they are not proof that the
controller command is fictitious.

The November 23 ffcalc commit and `docs/BURNING.md:38-68` report a different
precondition: a held voltage-glitch window with DSOV0, SBFE shadow cleared and
WDATA security cleared, followed by 17 exact row landings and a cold-persistent
image. Its newer date and closer state match make it stronger for the held VFI
append model, but its prose is not a raw logic-analyzer/electrical trace and
contains the command-width and state-decode mistakes documented below. The
correct synthesis is therefore conditional: older L0/GPIO19 failures and the
newer held-window success are not interchangeable experiments. Confidence:
99% on chronology/source content; 90% that the reported held-window sequence
is repeatable; 0% that either corpus qualifies arbitrary pulse timing or
arbitrary GA100 boards.

## GA100 controller facts, corrected

The generated GA100 header at
`private recovered source (location withheld)`
is direct evidence for the following definitions:

| Register / field | Offset / bits | Meaning | Source lines | Confidence |
|---|---:|---|---:|---:|
| `FUSECTRL` | `0x00820000` | command/status register | 15 | 100% definition; 98% live behavior |
| `FUSECTRL.CMD` | **bits `[1:0]`** | `0=IDLE`, `1=READ`, `2=WRITE`, `3=SENSE_CTRL` | 17–21 | 100% |
| `FUSECTRL.STATE` | bits `[20:16]` | state `4=IDLE`; write states `9..14`; RIR load `15` | 22–38 | 100% definition |
| sense flags | bits 29, 30, 31 | init-sense-done, sense-done, record-shift-done | 39–47 | 100% definition |
| `FUSEADDR` | `0x00820004`, bits `[8:0]` | physical row address 0–511 | 48–51 | 100% |
| `FUSERDATA` | `0x00820008` | read-only 32-bit row data | 52–55 | 100% |
| `FUSEWDATA` | `0x0082000c` | write-only 32-bit program data | 56–59 | 100% |
| read timings | `0x820010`, `0x820014`, `0x820054` | controller read timing parameters | 60–75, 116–120 | 100% existence; 0% permission to retune |
| program timings | `0x820018`, `0x82001c` | address/program/source timing parameters | 76–97 | 100% existence; 0% permission to retune |
| `PRIV2INTFC` | `0x00820028`, bit 0 | interface start toggle used after sense | 98–101 | 100% definition; 75% exact post-sense role on CMP |
| `EN_SW_OVERRIDE` | `0x00820040`, bit 0 | choose/enable software override path | 102–107 | 100% definition; plane consequences handled separately |
| `IFF_RECORD` | `0x00820050` | start `[8:0]`, last `[24:16]` | 108–115 | 100% |
| `DEBUGCTRL` | `0x00820060` | margin/read routing; `RWL` is bit 1 | 121–156 | 100% |
| CRC status | `0x00820070` | two 3-bit CRC statuses; `0x55` means both “present/no errors” | 165–178 | 100% definition; 98% observed gate |
| EFP / DFP / bypass / DSOV | `0x820078/7c/80/84`, bit 0 | enable-program, disable-program, bypass, disable-software-override status | 179–194 | 100% |
| `IFF_SW_FUSING` | `0x00820088`, bit 0 | triggers volatile IFF write | 195–200 | 100% |
| secure re-sense disable | `0x00821058`, bit 0 | `0=NO`, `1=YES`; option shadow that gates another sense | 3314–3319 | 100% definition; 90% observed one-sense transition |
| WDATA / CTRL / OPT PLMs | `0x008200f4`, `0x008200f8`, `0x008200fc` | access masks for WDATA/controller/option families | header lines 16, 57, 446, 640, 881 | 100% offsets; exact `0xffffffff` host-open interpretation 95% |

### Important correction: there is no three-bit command field

Earlier RAY prose said an idle predicate must test command bits `[2:0]` and
criticized public tools for testing `ctrl & 3`. That conclusion is wrong. The
GA100 header explicitly defines `CMD` as `[1:0]`. Therefore:

```text
architectural idle predicate = STATE[20:16] == 4 AND CMD[1:0] == 0
```

The current RAY backend's exact comparison with `0xe0040000` is still a useful
**exact-current 20c2 specimen policy**, because it also requires the three
observed done flags. It must be documented as an exact observed state, not as
the architecture's command width. A future 20b5/2080 profile must first record
its valid exact idle word instead of inheriting `0xe0040000` silently.

Certainty: 100% on field width; 99% that old three-bit prose must be corrected;
90% that exact-word matching remains a conservative 20c2 gate.

### Sense availability is a separate one-shot gate

`OPT_SECURE_FUSE_RESENSE_DISABLE 0x821058` is not redundant with EFP. The GA100
header defines it as a one-bit option shadow (`private recovered source (location withheld)`). The
kprinssu sense tool requires it to be zero before command 3
(`arm_sense_ctrl.py:104-113`) and its README says it becomes one after the one
allowed sense (`README.md:138-144`). The retained Danylo captures independently
fit that sequence: `pre-burn-rir/backup.json:1006` records zero, while
`before`, `after-program`, and `after-cold-boot` each record one at the same
entry. This is observational support, not proof that every stepping has the
same transition.

The audit-time `dc146ed...` `otp_vfi_append.py` had no `0x821058` read or gate
even though the main RAY register catalog knew the field. The settled
`fdf3d936...` integration now reads it, validates a canonical bit, requires
zero before command 3, and forbids writes; the post-sense profile-value binding
called out below is still stronger than the integrated check. Correct branch
policy is:

- initial EFP0: require re-sense-disable=0, issue command 3 exactly once, then
  require EFP1, sense-done, and the exact profile's expected post-sense value
  (one is the present specimen expectation);
- initial EFP1: skip command 3; record re-sense-disable but do not demand zero;
- never write `0x821058` and never issue a second sense in the held session.

Confidence: 100% on address/bit definition and the audit-time missing gate;
100% that the settled integration added the pre-sense gate/no-write policy;
90% on the zero-to-one observed transition; 0% that writing the option shadow
to re-enable sense is safe.

### Do not modify timing registers

The header publishes default read/program timing fields, but neither the
current public blank-FF lab transaction nor the recovered normal
`private recovered source (location withheld)` path rewrites them. Their existence is not a
license to tune them. RAY should snapshot `0x820010..0x82001c` and `0x820054`
for evidence, require them to match an approved specimen profile if desired,
and never expose caller-selected timing values. Confidence: 99% that writes
are unnecessary in the observed path; 0% that arbitrary alternatives are
electrically safe.

There is a separate diagnostic API, `private recovered source::SetFuseBlowTime()`, which, when
called with a nonzero duration, reads `FUSETIME_PGM2 0x82001c`, computes
`ticks = blowTimeNs / GetFuseClockPeriodNs()`, replaces `TWIDTH_PGM[15:0]`,
and writes the register (selected `private recovered source (location withheld)`; later-copyright
`private recovered source (location withheld)`; header `private recovered source (location withheld)`). Zero explicitly
preserves the hardware default (`dev:879-884`; `integ:974-979`). The ordinary
`private recovered source::BlowFuseRows()` route (`dev:92-123`; `integ:135-183`) does **not**
call this API; the visible caller is an explicit script binding at
`js_fuse.cpp:1833-1842`. Therefore the older
`r38x_ff_burn_recipe_w1-42cb2fab71da62d7.md:40-41` claim that the vendor path
“recomputes pulse width before every burn” is too broad. The code
proves that an authorized diagnostic caller *can* request a different width,
not that it is mandatory, automatic, or qualified for this card. Confidence:
100% on call-graph and register behavior; 0% on a safe nondefault duration.

The same recipe at `:41,84-92` selects the wrong virtual clock implementation. The
generic `private recovered source (location withheld)` default is 40 ns (`private recovered source (location withheld)`),
but `private recovered source (location withheld)` overrides it with 20 ns / 50 MHz
(`private recovered source (location withheld)`; `integ:36-37`). Because
`SetFuseBlowTime()` calls through the actual Ampere accessor, its software
calculation uses 20 ns. With the generated default `TWIDTH_PGM=0xfb`, the
source model is nominally `251 * 20 ns = 5.02 us`, not 10.04 us. That is a
call-graph correction, not a measurement of the die's analog pulse. Both VFI
strategies still prohibit changing the register. Confidence: 100% on C++
dispatch and arithmetic; 80% that the hard-coded period matches the physical
clock on every GA100 stepping; 0% electrical qualification.

### Recovered-source snapshot reconciliation

Two supplied source snapshots are relevant. The selected `dev` snapshot's
Ampere accessor carries a 2019 copyright; the parallel `integ` snapshot carries
2019–2021 and has extra prompt/RIR/rework interfaces. Extraction mtimes are not
commit dates, so neither directory name nor mtime is treated as authoritative
history. The report cites each path explicitly and uses only behavior present
in both for the generic reference state machine.

The shared core is strong: clear EN/IFF selection, clear FUSECTRL, inspect
privilege, read a complete physical image, compute `target & ~current`, raise
GPIO19, write address/WDATA/command 2, poll, lower GPIO19, verify a complete
image, resense non-main macros then main last, pulse `PRIV2INTFC`, and reset.
The later-copyright snapshot places that core at
`private recovered source (location withheld)`, generic sense at
`private recovered source (location withheld)`, and macro ordering at
`private recovered source (location withheld)`. The selected snapshot places the equivalent core at
`private recovered source (location withheld)`, generic sense at
`private recovered source (location withheld)`, and ordering at `private recovered source (location withheld)`.

Material differences are retained as differences, not blended into a new
fictional sequence:

- the later-copyright accessor exports `SetupFuseBlow()` and
  `CleanupFuseBlow()` wrappers (`integ:37-50`), but its own `BlowFuses()` still
  toggles GPIO19 inline (`integ:101-119`) and can return at `CHECK_RC` before
  the low transition;
- reset-coupling register abstractions and `HotReset()` option names differ
  (`dev:175-203`; `integ:191-224`), while both still require a reset-class
  closure after sense;
- the later-copyright `private recovered source` adds a user prompt and RIR invalidation route,
  but neither snapshot automatically calls `SetFuseBlowTime()` from the burn
  path;
- the later-copyright high-level `FuseSku()` avoids that direct accessor when
  privilege security is already enabled and instead runs a SEC-falcon rework
  binary (`private recovered source (location withheld)`). This does not implement
  `LowerFuseSecurity()`; it selects a different, opaque executor;
- neither snapshot exposes enough board routing/electrical data to translate
  `GpioSetOutput(19, ...)` into a qualified CMP board sequence.

Confidence: 100% on this static two-snapshot comparison; 95% on the shared
controller lifecycle; 0% that snapshot reconciliation supplies missing
electrical qualification.

## Recovered generic Ampere lifecycle

The generic physical-image flow is directly visible in the recovered source:

1. `SetupHwFusing()` disables `EN_SW_OVERRIDE` and zeros IFF start/last
   (`private recovered source (location withheld)`).
2. It writes `FUSECTRL=0` (`49-50`).
3. If fuse privilege security appears enabled, it calls
   `LowerFuseSecurity()` (`52-55`). The base implementation only logs “not
   implemented” and returns OK (`private recovered source (location withheld)`). The declaration
   is nonvirtual (`private recovered source (location withheld)`) and no second implementation exists
   in the retained fuse tree, so this snapshot contains no working privilege-
   lowering step despite the method name.
4. It reads/caches the complete physical fuse block, checks equal image sizes,
   and computes `target[row] & ~cached[row]` so only physical 0-to-1 bits are
   sent (`private recovered source (location withheld)`).
5. It polls idle, raises GPU GPIO19 once, writes address/delta/command 2 for
   each changed row, and polls after each (`70-97`; GPIO number in
   `private recovered source (location withheld)`).
6. It lowers GPIO19, invalidates cached reads, and verifies the complete target
   physical image (`99-107`).
7. The higher-level `private recovered source` flow latches non-main macros first and main fuse
   last (`private recovered source (location withheld)`).
8. Generic latching disables EN, issues sense, toggles `PRIV2INTFC` 1 then 0
   with delays, and polls `FUSE_SENSE_DONE` (`private recovered source (location withheld)`).
9. Ampere first couples a following hot reset to fundamental reset, invokes the
   generic latch, then hot-resets (`private recovered source (location withheld)`). In the
   later-copyright snapshot, RegHal aliases `XTL_EP_PRI_RESET` to the XVE reset
   control (`private recovered source (location withheld)`): XVE-domain offset `0x700`, bit 17 is
   `ASSERT_FUNDAMENTAL_RESET_ON_HOT_RESET`, and its privilege mask is at
   XVE-domain offset `0xff8` (`private recovered source (location withheld)`). These are XVE/
   PCI configuration-domain offsets, not FUSE BAR0 offsets.

This longer flow proves that sense completion is more than “state became
idle”: the internal implementation also toggles `PRIV2INTFC` and waits for
bit 30. It also proves that hardware application of newly programmed physical
fuses is reset-sensitive.

It does **not** prove that RAY should execute those post-write actions inside a
held VFI session:

- `SetupHwFusing()` deliberately clears EN/IFF state, whereas the successful
  VFI append transaction deliberately holds `EN_SW_OVERRIDE=1`.
- A sense/fundamental reset can close the glitched window, raise privilege
  masks, and activate a partially appended plan.
- the diagnostic code operates on a physical target image and GPIO19 source;
  a blank FF row is a record append, not an arbitrary full-image edit;
- on an exception inside the Ampere programming loop, `CHECK_RC` can return
  before the later GPIO-low block. There is no visible RAII/finally guarantee
  in this function. It is a functional reference, not a fail-safe transaction
  oracle.

Certainty: 100% that the listed source flow exists; 95% that it must remain a
separate model; 20% that the GPIO19/reset sequence as written is electrically
appropriate for the CMP VFI blank-row path without board qualification.

### Generic physical-image reference state machine (non-executable)

This is retained to prevent the phrase “longer sequence” from becoming vague.
It is an evidence model only; RAY must serialize it with `executable=false`.

| State | Exact action visible in source | Completion / next state | Unknown or risk |
|---|---|---|---|
| C0 authorize | require diagnostic security level `SUL_NVIDIA_NETWORK` (`private recovered source (location withheld)`) | otherwise return unsupported | This software authorization says nothing about board electrical qualification |
| C1 select hardware plane | write `EN_SW_OVERRIDE 0x820040=0`; set both fields of `IFF_RECORD 0x820050` to 0 (`229-239`) | hardware rather than SW-IFF plane selected | Incompatible with the held VFI EN1 plane |
| C2 initialize/control security | write `FUSECTRL 0x820000=0`; test OPT privilege plus WDATA/CTRL PLMs; call `LowerFuseSecurity()` if locked (`49-55`; `private recovered source (location withheld)`) | the no-op returns OK, so the caller continues | `LowerFuseSecurity()` is nonvirtual and unimplemented in the retained tree (`private recovered source (location withheld)`; `.cpp:260-264`); this is not an unlock |
| C3 compute physical delta | obtain complete cached image; require target length equality; for each row compute `target & ~cached` (`57-80`) | skip zero deltas | This is 0-to-1 physical-image logic, not last-record-wins FF append logic |
| C3T optional caller timing, not part of `BlowFuseRows` | only a separate explicit `SetFuseBlowTime(nonzero_ns)` request reads `0x82001c`, replaces `TWIDTH_PGM[15:0]` with `ns / fuseClockPeriodNs`, and writes it (`private recovered source (location withheld)`; Ampere override is 20 ns at `private recovered source (location withheld)`) | API returns OK after the register write; zero leaves the default unchanged | No value is selected or qualified by the normal burn call; both VFI strategies prohibit this write |
| C4 enable source | call `GpioSetOutput(19,true)` once before the first nonzero delta (`72-90`; header `35-36`) | `isFuseEnSet=true` | GPIO19's board route, voltage/current and underlying MMIO sequence are absent from this evidence |
| C5 program each delta | write `FUSEADDR 0x820004=row`; `FUSEWDATA 0x82000c=delta`; `FUSECTRL 0x820000=2`; call `PollFusesIdle()` (`92-96`) | repeat until all changed rows handled | Poll timeout is the runtime `private recovered source::GetTimeoutMs()`, not a constant proven in these files |
| C6 source off / verify | call `GpioSetOutput(19,false)`; invalidate cache; compare every row against complete target (`99-107`; `private recovered source (location withheld)`) | physical image verified | `CHECK_RC` at C5 can return before C6, so this code is not proof of guaranteed source-off cleanup on every fault |
| C7 resense non-main then main | higher layer invokes `LatchFusesToOptRegs()` on every non-main macro, then main fuse last (`private recovered source (location withheld)`) | main security is deliberately activated last | Macro ordering is strong evidence; it does not identify a safe VFI partial-prefix activation point |
| C8 generic main latch | write `EN_SW_OVERRIDE=0`; `FUSECTRL=3`; write `PRIV2INTFC 0x820028=1`, call `Platform::Delay(1)`, write it 0, call `Platform::Delay(4)`, poll sense-done bit30 (`private recovered source (location withheld)`) | sense done | The delay API arguments are exact; their physical time unit and adequacy for this board were not independently qualified here |
| C9 Ampere reset closure | before C8, set XVE-domain reset control offset `0x700` bit17 when privilege at XVE offset `0xff8` permits; after C8 request fundamental hot reset (`private recovered source (location withheld)`; `private recovered source (location withheld)`; `private recovered source (location withheld)`) | option registers consume the new physical image | These are PCI/XVE-domain offsets, not FUSE BAR0; the downstream hot-reset implementation and board effects are not reduced to a safe user-space write here |

The exact source-visible controller writes in C1/C2/C5/C8 agree with the
generated register header. The electrical source enable, privilege lowering,
runtime timeout value and reset safety do not have equivalent CMP board
qualification. This is why “copy every internal step” is not the
evidence-led guarded strategy.

### Privileged rework-binary reference state machine (non-executable)

The later-copyright snapshot adds a second executor for the locked case. It is
important because it explains why the no-op `LowerFuseSecurity()` is not the
whole high-level story. It still cannot be copied into RAY: the signed binary
is an opaque part of the transaction, the route deliberately resets active
engines, and no CMP electrical qualification accompanies it.

| State | Exact host-side action visible in source | Completion / next state | Unknown or risk |
|---|---|---|---|
| R0 select executor | `FuseSku()` tests `IsFusePrivSecurityEnabled()`; true routes to `RunFuseReworkBinary`, false to direct `BlowFuses` (`private recovered source (location withheld)`) | one mutually exclusive path selected | Direct `BlowFuses(map)` remains separately callable and can still reach the no-op lowering method |
| R1 construct request | include only changed floorsweep fuses that the encoder marks FS and SKU metadata marks tracking/`DONTCARE`; encode `ReworkFFRecord` (`292-320`) | vector of chain/lsb/msb/value records | This is not arbitrary raw-row, device-ID, key or general OTP programming |
| R2 prepare SEC | choose GA10x SEC falcon for device IDs `>= GA102`, otherwise GM20x SEC; reset it (`322-331`) | falcon reset succeeds | Device enum comparison is framework-specific; binary/device compatibility is not established for public CMP use |
| R3 load input | write EMEM word count followed by `{ChainId,Lsb,Msb,val}` tuples at offset 0 (`333-343`) | EMEM input staged | Binary-side validation and exact FF row allocation are not visible here |
| R4 quiesce engines | halt/exit pre-OS PMU; assert PMU and GSP falcon engine reset (`345-350`) | both reset writes complete | This is intentionally disruptive and incompatible with an occupied GPU |
| R5 enable source | `SetupFuseBlow()` calls Ampere `GpioSetOutput(19,true)`; write SEC mailbox0=`0xab` (`352-355`; accessor `37-42`) | source high and progress sentinel staged | No cleanup guard surrounds failures after source-high but before the later cleanup call |
| R6 execute opaque binary | load `m_ReworkBinaryFilename` as `GFW_Vx`, start, wait for halt for 5000 ms (`357-361`); default filename is `fuserework.bin` (`private recovered source (location withheld)`) | halt or timeout recorded in `StickyRC` | Comment says 5000 ms is arbitrary; command sequence, authorization and polling inside the binary are absent |
| R7 source off | call `CleanupFuseBlow()` -> `GpioSetOutput(19,false)` (`362-363`; accessor `45-50`) | cleanup RC accumulated | A `CHECK_RC` failure at load/start can return before R7; this is not a universal finally/RAII guarantee |
| R8 verify/close | require mailbox progress `0x0f` and error `0`; hot reset; mark decode/read caches dirty (`365-384`) | framework returns accumulated `StickyRC` | Mailboxes prove only the binary's reported result; no host complete-image compare or cold persistence check is present in this branch |

Confidence: 100% on the host call graph and visible actions; 0% on the opaque
binary's internal burn sequence, its availability/signature policy in this
workspace, or electrical qualification on CMP 170HX.

## Public implementation matrix

This summary is deliberately about transaction behavior, not repository
marketing. Exact paths, hashes and line ranges are in the ledgers above.

| Implementation | Plane / preparation | Program core | Verification / closure | Adversarial disposition |
|---|---|---|---|---|
| current ffcalc | held main-FF; insists EFP1, senses unconditionally; SBFE0/WSEC0; omits explicit EN1 | blank row, complete FF word, command 2 | target rows only live; immediate row readback; documented cold result | strongest minimal live evidence; weak binding/poison cleanup; never use `--force` or same-plan resume |
| kprinssu + CMPGlitch core | split scripts: sense, EN/SBFE/WSEC; no single locked transaction | caller row/word; writes FUSECTRL0/RWL then command 2 | target-only immediate read; no durable intent/cold verifier | historical compatibility only; WDATA readback is not a valid gate |
| 68x `ffburn.py3` | requires externally pre-armed EN1/EFP1/SBFE0/open PLMs | sealed planner row/word; command 2 | two complete 512-row inputs, journal, final double image; no cold verifier | strong pre-armed writer shell; setup and terminal-poison lifecycle incomplete |
| Danylo 2026-11-21 | exact unbound card; stable MAIN/RIR; conditional EFP sense; EN/SBFE/WSEC | exact blank row/word; command 2 | durable binding, full-image/RIR verify, separate cold verifier | best retained guarded architecture; no raw electrical qualification |
| EthanZhang lean + wrapper | one partial capture; unconditional sense before EN; incomplete gates | row allocation through 487; command 2; unattended continuation | immediate read; mutable resume and `ff_restore` recommendation | do not execute; missing keys can mean enable-all and compensating append is not rollback |
| portz3r0 console | mixes conditional sense, EN setup and GPIO19 physical model | target delta/word, command 2 | fsynced intent and touched-row verify; `finally` cleanup/ack-uncertain paths | do not execute as-is; hybrid lifecycle and post-poison cleanup risk |
| 170hx-rir-tool | RIR macro via DEBUGCTRL.RWL; no held main-FF gates | 0-to-1 RIR half-slot delta, command 2 | same-session RIR read plus reported cold persistence | useful distinct RIR evidence; not a main-FF template; never retry after mismatch |
| normal RAY (`dc146ed...` audit core; `fdf3d936...` settled integration) | held main-FF; exact policy, complete image/RIR, named public-direct and evidence-led setup variants, SBFE/WSEC | sealed one-shot blank row/complete FF word, command 2 | poison token, strategy-bound authorization/journal, complete-image prefix, cold closure | strongest evidence-led software candidate; static/host tests are not electrical qualification |
| recovered diagnostic reference | generic physical plane; EN/IFF0, privilege check, GPIO19 | full-image 0-to-1 deltas, command 2 | complete physical verify, sense/PRIV2INTFC, macro order, reset | non-executable reference only for CMP VFI; do not splice into either VFI strategy |

### Current `cmp170hx-ffcalc`

Core transaction (`ffmacro.py:168-253`, `burntool.py:69-134`): require an idle,
CRC-valid, EFP1, DSOV0 window; issue sense; compare target rows; clear SBFE and
WDATA security; for each blank row stage the complete record, command 2, poll,
and read back; print a cold-boot instruction.

Good evidence:

- correct DATA/WDATA distinction and command values;
- complete word into an exact blank row;
- immediate readback and no retry after controller exception;
- public documentation reports a cold-persistent 17-row transaction.

Contradictions/defects:

- initial `in_write_window()` requires EFP=1 before its own recovery sense
  (`ffmacro.py:141-145`, `burntool.py:69-81`), while Goldilocks often yields
  EFP=0;
- its unconditional sense never checks re-sense-disable `0x821058` first;
- it does not set/read back EN before sense;
- `status()` reads all fields even after a poison controller read
  (`ffmacro.py:131-138`);
- `is_poisoned()` recognizes only high tag `0xBADF` (`110-113`), not BAD0 or
  all-ones/unreachable reads; timeout messages perform another controller read
  (`159-162,243-247`);
- read paths restore FUSEADDR in `finally`, even after a poisoned/uncertain
  command (`56-107`, `148-165`);
- live matching covers planned target rows, not the complete required image
  (`burntool.py:83-104`);
- `--force` bypasses the live snapshot match (`148-166`);
- a row already equal to the record is auto-skipped/resumed in the same old
  plan (`90-98`, `111-117`), rather than requiring a new cold capture/replan;
- it does not restore/record the original volatile setup state, yet its output
  does not clearly distinguish “intentionally parked for cold power-off” from
  a completed cleanup;
- `docs/BURNING.md:11,22` describes the command as the low five bits. The
  generated GA100 definition is `[1:0]`;
- `docs/BURNING.md:25` correctly records transient word `0xe00c0000` but calls
  its state 3. Bits `[20:16]` decode to 12, which the generated header names
  `WRITE_PROGRAM`; the observation may be valid while its explanation is not;
- “PEX_RST equivalent to cold boot” in `docs/BURNING.md:28` is too strong for
  feature/application proof.

Verdict: strongest public evidence for the *minimal controller operation*, not
a safe execution wrapper. Confidence 98% command/interface, 90% repeatability,
55% as-released fail-closed safety.

### `kprinssu/ga100-ff-tools` and archived CMPGlitch copy

The archive and current burner differ only in example-plan wording; the code
core is the same. The split workflow is `arm_sense_ctrl.py`,
`sw_override.py`, `open_wdata_plm.py`, then `ff_burn.py`.

Good evidence:

- explicit EFP recovery sense and DSOV/CRC checks;
- uniquely among the compared public setup tools, requires
  re-sense-disable=0 before command 3 (`arm_sense_ctrl.py:104-113`);
- explicit EN/SBFE/WDATA setup helpers;
- dry-run default plus typed `BURN`;
- target row range and immediate readback.

Contradictions/defects:

- `arm_sense_ctrl.py:10-12` admits command 3 was not confirmed by evidence in
  that repository at the time; later sources now confirm it;
- its pre-sense safety latch writes and then reads `FUSEWDATA`
  (`arm_sense_ctrl.py:180-183`), although the GA100 header defines that port as
  write-only. A zero write may be conservative, but its readback is not a
  reliable architectural proof;
- split scripts do not bind setup and programming into one locked session;
- target-only check, no complete image, no RIR identity, no durable intent;
- no universal poison token; polling merely waits for state 4;
- the burner writes `FUSECTRL=0`, changes RWL if needed, and has no exact
  restoration/no-more-access policy on failure (`ff_burn.py:168-188`);
- it accepts a caller-supplied raw row/value or plan record without an
  independent live semantic re-plan.

Verdict: historical reference only. Confidence 95% on offsets and basic arm
shape; 35% as a complete safe transaction.

### `170hx-rir-tool` physical RIR writer

This is a real retained OTP implementation, but it targets the RIR macro by
setting `DEBUGCTRL.RWL`, not the main FF-record region. The October 21 commit
does: one RIR read/backup, blank-or-identical half-slot checks, `new_bits =
requested & ~current`, two textual confirmations, `FUSECTRL=0`, RWL1,
`FUSEADDR=row`, `FUSEWDATA=new_bits`, command 2, RWL0, then a full RIR read and
target-row comparison (`ga100_rir.c:669-829`). Its README reports that writes
landed and survived cold boot (`README.md:128-139`). Those reports are useful
evidence that the controller can address and program the GA100 RIR macro
without the external VFI setup used for main FF appends.

It is not a safe template for RAY's main-array path:

- `poll_fuses_idle()` tests state only, not CMD, has no BADF/BAD0/all-ones
  poison latch, and performs another controller read while reporting a timeout
  (`ga100_rir.c:207-217`);
- both RIR read and write begin with `FUSECTRL=0`, and read/error paths restore
  DEBUG routing after an uncertain controller outcome (`419-443,781-815`);
- no EFP, DFP, DSOV, CRC, bypass, PLM, exact identity, driver ownership,
  complete MAIN image, two-pass RIR stability, durable intent, or unresolved
  transaction gate is checked;
- backup creation can fail with a warning and execution continues
  (`672-689,755-778`);
- the verify failure text says re-writing is harmless (`816-821`). That is an
  invalid generic rule: a timeout or mismatched readback makes the OTP outcome
  uncertain, and command 2 must not be retried before cold capture and re-plan;
- same-session RIR equality proves row content only. The README's separate
  cold-persistence report is stronger, but is not a raw per-command trace or
  an electrical qualification for arbitrary cards/rows.

Verdict: evidence for a distinct RIR programming path and for RWL routing,
not evidence for omitting the VFI append gates or for retry safety. Confidence
100% on static action sequence, 80% that the reported tested payload persisted,
0% that it electrically qualifies arbitrary RIR or main-FF programming.

### 68x public `ffburn.py3`

The attachment was posted with “Use at your own risk” by 68x in Discord
message `1571945368931803227`. It requires setup to have already produced EN1,
EFP1, SBFE0, open WDATA/CTRL PLMs, DSOV0 and CRC55 (`lines 163-189`). It binds a
planner and baseline, requires two complete matching 512-row reads, durable
intent, blank target, complete record, immediate readback and final double
full-image verification (`42-66`, `223-285`). Its exception path explicitly
avoids cleanup MMIO.

Remaining defects:

- setup/sense/arm is out of transaction and therefore cannot be proven from
  its journal;
- `idle()` tests state only, not the defined `[1:0]` command bits (`174-195`);
- BADF is rejected per read, but there is no session-wide terminal poison
  latch; subsequent exception/journal paths depend on ordinary control flow;
- it restores FUSEADDR after success and has no post-cold lifecycle verifier;
- it accepts 2080 in addition to 20c2 without a separate state profile.

Verdict: excellent source for full-image and durable-intent ideas; conditional
only as a pre-armed writer. Confidence 85% fail-closed structure, 50% complete
end-to-end workflow.

### Danylo Storozhev 2026-11-21 `ga100_ff.py`

This is the most complete retained public-shaped implementation. It provides
an unbound exact-20c2 check and per-BDF lock (`340-386`), two full MAIN and RIR
passes with exact restoration (`436-484`), conditional EFP sense (`486-496`),
EN/SBFE/WSEC arming (`498-506`), exact blank-row programming (`508-530`),
volatile disarm (`532-540`), durable plan/identity/ledger binding and post-
program full-array/RIR verification (`688-745`), followed by a distinct manual
cold verifier (`900-945`).

Important limits:

- `recover()` branches on EFP but never reads re-sense-disable before command 3
  (`486-496`);
- its generic BADF stop check is restricted to boot/controller sentinel reads;
  it does not recognize BAD0 everywhere (`362-375`);
- it restores DEBUG/FUSEADDR during successful captures and disarms after a
  successful program session. Those are reasonable only while the controller
  remains demonstrably healthy; they must never run after poison/uncertainty;
- it excludes disputed row 487 (`FF_LAST=486`)—conservative, but format-
  compatibility code must state the difference;
- it does not use the exact RAY held-image policy for state-variable suffix
  rows;
- its topology planner has separate issues outside this sequence audit;
- no electrical raw trace accompanies the bundle.

Verdict: best public reference for the guarded software lifecycle. Confidence
90% on transaction architecture, 70% on exact CMP execution qualification.

The retained 2026-11-17 predecessor has the same guarded architecture and the
same principal controller methods (`research-sources/dstoro-2026-11-17-ga100-ff/ga100_ff.py:322-540`),
but the 2026-11-21 copy contains later workflow corrections and is the version
used for the conclusions above. Its retention does not create a third
electrical sequence. Confidence: 100% on lineage distinction based on the two
file hashes; no claim that either bundle was electrically qualified merely by
its date.

### `EthanZhangCN/cmp170hx-final-crack`

This repository must not be conflated with Danylo's guarded `ga100_ff.py`.
At commit `feb61e250b357cae5acd424a6685b2f27c1e806a`, its
`utils/ga100_ff.py` is a separate 400-line lean implementation and
`utils/ff_burn_flow.py` is an unattended orchestration wrapper.

Useful pieces:

- correct two-bit command predicate and WDATA offset
  (`ga100_ff.py:117-132,242-292`);
- blank-target enforcement and immediate exact readback (`274-292`);
- plan-file SHA and BDF checks in the wrapper (`ff_burn_flow.py:445-453`);
- partial-success row accounting is persisted before the wrapper raises
  (`357-382`).

Critical contradictions/defects:

- capture is one pass over rows 222–487 plus selected effective defect
  registers, not two stable complete 512-row and RIR images
  (`ga100_ff.py:186-193`);
- any missing defect key is silently interpreted as zero, which means “enable
  everything” in its planner (`209-220`);
- it assumes row 487 is FF without proving the live IFF boundary, allocates
  from `max(used)+1`, and does not validate a contiguous last-record-wins
  prefix (`196-239`);
- `arm()` issues unconditional sense **before** setting EN1, then checks only
  EFP/DSOV before EN/SBFE/WSEC writes; it omits DFP, bypass, IFF/SWIFF,
  CTRL/OPT PLM, re-sense-disable, complete-image and poison gates (`243-271`);
- timeout handling performs another `FUSECTRL` read to format the exception
  and has no session-wide terminal poison latch (`117-125`);
- caller `--bdf` may replace the plan BDF, there is no exact device/die/PROM
  identity, no exclusive lock and no per-command durable intent in the lean
  backend (`320-346`);
- the wrapper advertises unattended execution and explicitly makes review
  non-blocking (`ff_burn_flow.py:347-354`); its single-row and remaining-row
  continuation trusts mutable local state rather than sealing a new cold
  complete-image plan (`385-442`);
- on partial failure it recommends `ff_restore.py` (`357-382`), but that tool
  merely creates additional irreversible last-record-wins appends. It is not
  rollback and cannot substitute for cold capture, diagnosis and a newly
  sealed residual/compensating plan.

Verdict: do not execute the lean backend or unattended wrapper. They are useful
for identifying the minimal public sequence and several workflow ideas, but
they regress materially from both the Danylo guarded lifecycle and current
RAY. Confidence 100% on the static behavior above, 20% as a safe end-to-end
transaction, and 0% electrical qualification established by the repository.

### Current `portz3r0` console

The current backend adds an fsynced intent, unbound check, GPIO preflight,
conditional sense, volatile setup, row delta, immediate verify, and cleanup
(`service.py:611-864`). These are useful primitives, but the composition is not
the latest blank-FF lab sequence.

Critical defects:

- checks DSOV/CRC/etc. before FUSECTRL poison (`626-648`);
- performs GPIO/EN cleanup in `finally` even after a potentially poisoned
  command (`827-864`);
- requires GPIO19 (`0xd65c`) / trigger (`0xd604`) without evidence that this
  belongs to the VFI blank-FF path (`153-156`, `699-715`);
- sense occurs before the standalone path proves EN1 (`729-761`, `790-825`);
- its conditional sense path does not gate on re-sense-disable `0x821058`;
- target-only old-value binding, no exact complete-image transaction bind;
- `ack_uncertain` can bypass an unresolved journal (`779-783`);
- campaign code can continue/re-glitch after failed rows (see the separate
  `portz3r0-latest-burn-backend-audit-2026-11-23.md`);
- “whole-image” verify reads only touched rows (`718-726`).

Verdict: do not copy or execute as-is. Confidence 95% that the listed code
behaves this way; 20% that its hybrid electrical sequence is appropriate here.

### Inventory closure: retained tools that are not additional burners

The implementation inventory was closed by searching retained source for the
WDATA port and command 2, then reading each candidate rather than counting a
repository name as a unique sequence.

- EthanZhang's bundled `CMPGlitch/tools/ff_burn.py` hashes to the same
  `4cee4d...` as the archived CMPGlitch copy; it is not another implementation.
- CMPGlitch `ff_restore.py` (SHA-256 `ad81282c...`) is an offline compensating-
  append planner and explicitly delegates execution to that same `ff_burn.py`.
- `ga100-fuse-re/tools/fuse_rir_dump.py` (SHA-256 `e6181c5d...`) explicitly
  performs no WDATA or command-2 write; it is a reader, not a burner.
- Zagitta `kernel/gpu_unlock/fuses.c` (SHA-256 `67afad31...`) issues only
  command 1 for its boot snapshot and states that WDATA is never written.
- Discord `gen3_sku_probe-e5e33a9e67a7c01c.py` (SHA-256 `089637bf...`)
  states and enforces that it never writes WDATA or command 2
  (`:27-28,66,152-155,230-310`). Its duplicate in the adjacent channel is
  not another programming core.
- Discord `ff_calc-4f60ab2609276f29.py` (SHA-256 `dcd499b5...`) explicitly
  performs no burn (`:9-10,109-111`); `:408-428` only prints a manual register
  recipe. Printed instructions are evidence to review, not an executor whose
  interlocks can be tested.
- The two Discord `ga100_fuse_dump` attachments in channels
  `1528263023121399948` and `1527286633643380797` are byte-identical
  (`3b1b00cc...`) and explicitly prohibit WDATA, command 2 and sense
  (`:11-16`). They are one read-only implementation, not two burners.
- Discord `message-bc4e4fb001758d88.txt` (SHA-256 `63cc8aea...`) and
  `iff_apply_README-4bba5be61a8caddf.md` (SHA-256 `1df47804...`) use
  `IFF_SW_FUSING 0x820088` and explicitly describe zero OTP
  (`message:10,49-60`; README `:45-51`). They belong to the volatile SW-IFF
  model, not the command-2 burner inventory.
- current pico glitch-only repositories, `a100-oc`, the RIR verification
  helpers and ffcalc derive/simulate modules contain no separate OTP executor.
- the sanitized RAY tree was neither opened for modification nor used as an
  independent source implementation in this normal-tree audit.

Therefore the distinct retained programming cores compared here are: current
ffcalc; kprinssu/CMPGlitch; 68x; Danylo guarded; EthanZhang lean/wrapper;
portz3r0 hybrid; 170hx RIR; current normal RAY; and the recovered generic
physical-image reference.

## Strategy A: public-direct compatibility state machine

Purpose: reproduce the successful public controller core for controlled
comparison without inheriting its unsafe CLI choices. This strategy is still
highest risk and must never be a default.

### A0 — sealed offline approval

1. Select one exact BDF/card/profile; reject `--all` for execution.
2. Bind vendor/device/subsystem/revision, board identity, cold MAIN[512],
   RIR[8], tool hash, planner hash, manifest hash, and ordered complete records.
3. Require last-record-wins replay, IFF boundary, blank contiguous targets,
   defect preservation, prefix ordering, reserve, and independent re-plan.
4. Require two independent human approvals bound to the exact manifest for any
   production claim. An experimental owner approval is labelled as such.

Why: public direct tools bind too little live state. This shell changes safety,
not the core controller command sequence.

### A1 — acquire and prove the held window

1. Exclusive exact-BDF lock; driver unbound; PCI function and BAR aperture
   match manifest; no unresolved journal.
2. Read `FUSECTRL` first. Require state 4, command `[1:0]=0`; for exact-current
   20c2 compatibility optionally require exact `0xe0040000`.
3. Require DSOV0, CRC55, DEBUG0/RWL0, DFP0, bypass0, open CTRL/OPT masks,
   canonical EN/IFF/SWIFF/loader state, readable FPF sentinel, and capture
   re-sense-disable `0x821058` for the selected setup branch.
4. Take two equal MAIN and RIR passes. Require rows 0–487 equal the approved
   held/cold policy and targets zero. Preserve suffix evidence separately.

Why: this prevents the public target-only and wrong-card failure modes.

### A2 — direct setup

1. Durably journal setup intent.
2. With the manifest's initial EN state still unchanged, issue one
   `CMD_SENSE=3` **unconditionally**. This is the sense-before-EN ordering used
   by the kprinssu split flow, the EthanZhang lean flow and the Danylo public
   lineage; current ffcalc also senses unconditionally but omits EN entirely.
   Public-direct compatibility therefore requires re-sense-disable=0 first.
3. Poll boundedly and terminally on poison/timeout. Require state idle plus
   bit30 sense-done, then re-read all gates. Require
   DSOV0, CRC55, EFP1, DFP0 and the exact profile's post-sense re-sense value
   (one for the current specimen).
4. Set/read EN1. This explicit step is a compatibility superset, not a claim
   that ffcalc itself performs the write.
5. Clear/read SBFE0, clear/read WSEC0, require WDATA PLM open.
6. Take two equal armed-plane MAIN passes before any program command.

Why: unconditional sense and sense-before-EN are the behavioral differences
from Strategy B. They are kept for compatibility, not because a second sense
or that ordering is proven superior.

### A3 — one row at a time

For each sealed row:

1. gate snapshot; target `CMD_READ==0`; exact address latch;
2. fsync a one-attempt record;
3. write exact address and complete 32-bit FF record;
4. recheck address and gates;
5. issue exactly one command 2; poll to idle, with no retry;
6. read the row back exactly; re-read all prior targets and next blank target;
7. stop the entire plan on the first anomaly.

After the first row, require a second live approval. Do not implement the
public `--force` or same-manifest “already burned, skip” behavior.

### A4 — park and cold verify

Take two equal final MAIN passes while healthy. Do **not** switch DEBUG/RWL to
re-read RIR after the first program command: the two stable pre-OTP RIR passes
are the bound baseline, and post-command routing writes would violate the
park/no-extra-control-write rule. Do not post-sense, hot-reset, restore EN,
bind a driver, or claim success. Mark the transaction pending cold
verification; remove complete slot/AUX power; then a separate read-only
verifier requires two equal MAIN/RIR images, exact expected append prefix,
unchanged RIR, a no-op re-plan, and later feature tests.

Compatibility boundary: the controller core matches public direct behavior;
the safety shell deliberately does not reproduce unsafe force/resume behavior.

### Strategy A exact MMIO command trace

This is the executable alphabet; all other MMIO writes are forbidden. Host
journal writes and identity checks are omitted from this table.

| Phase | Exact write(s) | Required readback/completion | Sealed timeout |
|---|---|---|---:|
| MAIN row read | `FUSEADDR 0x820004 = row`; `FUSECTRL 0x820000 = 1` | address equals row; controller state4/CMD0; data from `FUSERDATA 0x820008` | 0.2 s |
| RIR read, only before OTP while healthy | `DEBUGCTRL 0x820060 = 2`; same row-read commands for rows 0–7; then `DEBUGCTRL=0` | DEBUG readback 2, stable RIR passes, DEBUG readback 0 | 0.2 s per row; 30 s total capture |
| public-compatible sense | pre-read `RESENSE_DISABLE 0x821058=0`; `FUSECTRL 0x820000 = 3` | after the public 200 ms quiescence, exact approved idle/sense-done state; DSOV0/CRC55/EFP1/DFP0; profile post-sense `0x821058=1` | 2 s |
| enable override | `EN_SW_OVERRIDE 0x820040 = 1` | exact readback 1 and unchanged required gates | immediate bounded readback |
| lower non-FPF burn gate | `SBFE_SHADOW 0x821108 = 0` | exact readback 0 | immediate bounded readback |
| open WDATA path | `WDATA_WR_SECURE 0x82048c = 0` | exact readback 0; `FUSEWDATA_PLM 0x8200f4 = 0xffffffff` | immediate bounded readback |
| append one FF record | `FUSEADDR 0x820004 = sealed_row`; `FUSEWDATA 0x82000c = sealed_word`; `FUSECTRL 0x820000 = 2` | address still equals row before command; state4/CMD0; exact CMD_READ readback | 10 s; never retry |

Unlike the kprinssu/CMPGlitch burner, this strategy does not write
`FUSECTRL=0` or alter `DEBUGCTRL.RWL` in the program path: the precondition is
already main-array routing and idle/CMD0. Unlike the recovered generic physical
programmer, it does not write GPIO19 or timing registers and does not post-sense.
These omissions are deliberate programming-model boundaries, not proof that
the hardware has no internal source-voltage machinery.

## Strategy B: evidence-led guarded state machine

Purpose: minimize irreversible commands and bind every transition to the exact
held plane. This is the recommended RAY strategy.

### B0/B1 — same sealed approval, ownership, passive images

Use A0 and A1, but require RAY v2-style strict JSON, exact source reconstruction,
hash-chained journal, immutable driver-override ownership sentinel, one live
function only, and two matching complete held MAIN/RIR reads. Any poison-shaped
controller value, invalid state, bus fault, timeout, or device disappearance
sets a session-wide terminal token; after that there is no MMIO cleanup.

### B2 — branch on observed EFP

1. Journal setup intent, set/read EN1, and re-prove every gate.
2. If initial EFP is **0**, require re-sense-disable=0, issue exactly one sense;
   require exact idle/sense done, then re-prove all gates, EFP1, and the sealed
   post-sense re-sense value (one for the current specimen).
3. If initial EFP is **1**, skip sense and record why. An unnecessary command
   adds failure exposure and is not needed to recover EFP. Record but do not
   require re-sense-disable=0 on this branch.
4. Clear/read SBFE, then clear/read WSEC; require WDATA PLM open.
5. Take two matching complete armed-plane images and bind the state-variable
   suffix before command 2.

The settled integration implements this branch structure at
`otp_vfi_append.py:2438-2535`; as noted in the post-audit disposition, it
records but does not yet require the profile's expected post-sense
re-sense-disable value. Confidence: 90% as a conservative policy; real
held-state testing of both branch variants remains necessary before claiming
universal qualification.

### B3 — stronger per-row transaction

Use A3 plus:

- ownership re-attestation immediately before command 2;
- hash-chained durable events before address/data and immediately before the
  command boundary;
- exact expected prefix digest after every row;
- two complete MAIN passes after every row for the experimental maximum-check
  profile, or at minimum after the test row and final row for a reduced-command
  profile whose tradeoff is separately qualified;
- no successful old-plan resume. A landed prefix is resolved only by power
  cycling, capturing, and sealing a new residual plan.

This matches the settled RAY implementation at
`otp_vfi_append.py:2588-2665`, including the command-uncertain terminal state.

### B4 — no in-window resense or cleanup

Same as A4. This is a deliberate divergence from the generic internal
physical-image lifecycle. A complete cold power cycle performs the authoritative
hardware re-sense and avoids activating a partial plan under a live glitched
window.

### B5 — independent cold transaction closure

Require measured slot/AUX power removal or an independently attested whole-host
power cycle, exact identity, normal controller state, two equal complete MAIN
and RIR captures, exact final image, no-op plan, and profile-specific feature
tests. Row persistence, plan no-op, and functional stability are three separate
states.

### Strategy B exact MMIO command trace

The allowed addresses and values are the same as Strategy A except for setup
ordering and timeout policy:

1. every controller command (`CMD_READ=1`, optional `CMD_SENSE=3`,
   `CMD_PROGRAM=2`) uses a fixed 10.0 s completion timeout and 1 ms poll
   interval (`170HX-RAY/otp_vfi_append.py:53-54,2103-2119,2216-2238`);
2. write/read `0x820040=1` first;
3. write `0x820000=3` only when sealed initial `0x820078` EFP and `0x821058`
   re-sense-disable are both 0; require the sealed post-sense `0x821058` value;
4. write/read `0x821108=0`, then write/read `0x82048c=0` and require
   `0x8200f4=0xffffffff`;
5. for each row write/read `0x820004=row`, write
   `0x82000c=sealed_word`, re-attest ownership, then write exactly one
   `0x820000=2`; readback uses `0x820000=1` and `0x820008`;
6. no `0x820060`, `0x820040`, GPIO, timing, `PRIV2INTFC`, reset, sense or
   security-gate restoration write occurs after the first program command.

The settled implementation allowlist for those writes is at
`otp_vfi_append.py:2183-2214`; its poison/timeout latch and poller are at
`2146-2181,2216-2238`; setup is at `2438-2535`; and the one-shot program
boundary is at `2588-2665`.

## Why post-program `CMD_SENSE` is not currently the safer choice

The recovered diagnostic framework senses, toggles `PRIV2INTFC`, and resets
after physical programming. That is good evidence that new fuse values require
a latch/reset boundary. It is not evidence that RAY should create that boundary
inside the VFI transaction.

Potential consequences of an in-window post-sense are:

- DSOV rises or privilege masks close before evidence is complete;
- a partial FF prefix becomes active;
- control/shadow values change, making the old manifest's plane assumptions
  invalid;
- a fundamental/hot reset changes PCI identity or drops BAR0;
- the process attempts cleanup after a controller fault.

Therefore RAY should model the internal resense sequence and dump the exact
planned actions, but the VFI append executors should end at
`PENDING_COLD_VERIFY`. A separate `diagnostic-physical-resense-reference`
strategy may be serialized at the highest level with `executable=false` until
measured. Confidence: 95% that cold-only is the safer present policy; 70% that
some form of sense/reset is necessary for application; 0% that the internal
hot-reset sequence is electrically qualified on these cards.

## Preparation, polling, restoration and failure contract

### Preconditions shared by both VFI strategies

- exact selected unbound function and exclusive process/driver ownership;
- exact card/capture/manifest/tool identity;
- `FUSECTRL` first and valid; DSOV0; CRC55; EFP canonical; DFP0; bypass0;
- re-sense-disable captured; zero is mandatory before any planned command 3,
  and its post-sense value must match the sealed profile;
- DEBUG/RWL/IFF/SWIFF/loader canonical;
- controller and option PLMs open; readable FPF sentinel;
- complete stable MAIN and RIR evidence; exact blank targets;
- enough append and compensating-disable reserve;
- cold recovery procedure and power-control authority available before command
  2 is enabled.

### Polling

- Poll only `FUSECTRL` after a controller command.
- Accept states 0–15 as architecturally named transitional states; accept
  completion only at state4/CMD0 and, after sense, sense-done bit30.
- Use a fixed sealed timeout (RAY currently 10 s for every command; public read
  paths use 0.2–2 s and program paths 2–10 s). A timeout after command 2 is an
  uncertain OTP outcome, never a retry condition.
- BADF, BAD0, all-ones controller, invalid state, SIGBUS/I/O loss, or device
  disappearance is terminal. The failing access is the last GPU MMIO access.

### Restoration

- Before any potentially irreversible/poisoning command, restoring FUSEADDR or
  DEBUG after a successful read-only transaction is acceptable and must be
  verified.
- After a successful command-2 session, routine volatile restoration is not
  required: park and power-cycle.
- After poison, timeout, bus fault, or command uncertainty, perform **no GPU
  MMIO restoration**, even from `finally` or a signal handler.
- Host-only journal fsync/close is allowed.

### Verification layers

1. immediate row readback: physical row content only;
2. same-session prefix/full-MAIN equality: absence of collateral changes in
   the observed MAIN macro only; RIR remains the pre-OTP bound baseline until
   cold verification;
3. cold complete MAIN/RIR equality plus no-op re-plan: persistent logical
   application only;
4. feature-specific test: actual HBM/SM/PCIe/NVLink/etc. availability;
5. stress/cold-cycle series: stability.

No earlier layer can be renamed as a later one.

## Contradictions and corrected conclusions

| Prior/public conclusion | Evidence conflict | Correct conclusion | Confidence |
|---|---|---|---:|
| `FUSECTRL.CMD` is three bits | GA100 header defines `[1:0]` | Use two-bit command semantics; exact full-word idle may be a stricter specimen policy | 100% |
| ffcalc docs: command is the low five bits | Same generated `[1:0]` definition | Values 0–3 are correct, but the published field-width explanation is wrong | 100% |
| ffcalc docs: `0xe00c0000` has state 3 | `(word >> 16) & 0x1f == 12`; header names state12 `WRITE_PROGRAM` | Preserve the raw observation, correct the decode to state12 | 100% arithmetic/definition |
| Reading `FUSEWDATA` back proves the zero safety latch | Header defines WDATA as write-only | A staged zero may limit damage, but readback from that port is not an architectural verification gate | 98% |
| Generic GPIO19 setup is mandatory for VFI blank-row append | Nov. multi-card public path issues no GPIO write | Keep GPIO19 in a separate physical-image model; do not add it to VFI append without qualification | 93% |
| The recovered vendor accessor cycles GPIO19 around every row | Both snapshots raise it once before the first nonzero delta and lower it once after the entire loop (`dev:72-103`; `integ:88-119`) | The generic batch cadence is one high interval, not per-row cycling; neither cadence is qualified for the held VFI path | 100% source fact / 0% VFI electrical qualification |
| The internal longer sequence should be copied verbatim because it is “official” | It clears EN/IFF, uses GPIO19/deltas, post-senses and resets in a different diagnostic environment | Mine its semantics and checks, but do not merge its lifecycle into VFI append | 95% |
| Post-program sense is always safer | It can activate partial state and close the held window | Park and cold-sense by full power cycle for the present append backend | 95% policy |
| `EFP=1` must exist before sense | Goldilocks commonly gives EFP0 and sense restores it | Treat EFP0 as a supported setup branch; require EFP1 after sense | 95% |
| EFP alone determines whether command 3 is available | GA100 exposes `OPT_SECURE_FUSE_RESENSE_DISABLE 0x821058`; public/dump evidence shows the glitched zero shadow returns to physical one after sense | Gate command 3 on both EFP branch and re-sense-disable=0; never attempt a second sense | 100% field / 90% transition |
| PEX reset proves the unlock | Application/reset behavior and full power removal differ | Only full cold power-off plus capture/no-op replan and feature tests closes the transaction | 99% |
| Exact target-row readback proves no collateral damage | Other MAIN rows and RIR are unobserved | Require complete same-session MAIN evidence and unchanged RIR in the independent cold verifier | 99% |
| An already matching row makes same-plan resume safe | It does not resolve why the prior command/session stopped | Cold capture and seal a new prefix/residual plan | 98% |
| Internal `LowerFuseSecurity()` proves a complete host privilege-lowering step | The retained nonvirtual method logs unimplemented and returns OK; the later high-level locked-SKU route selects an opaque SEC rework binary instead | The direct host accessor contains no unlock; trust live PLM/readback gates and keep the signed-binary executor separate | 100% source fact |
| Internal error handling guarantees GPIO cleanup | `CHECK_RC` can return before the later GPIO-low block | Treat it as functional reference, not fail-safe cleanup proof | 95% |
| The vendor path recomputes `FUSETIME_PGM2` before every burn | `SetFuseBlowTime()` is a separate explicit API; `private recovered source::BlowFuseRows()` never calls it | Snapshot timings; do not alter them in either VFI strategy without an independently qualified electrical profile | 100% call-graph / 0% nondefault timing qualification |
| GA100/Ampere fuse-clock period is the generic 40 ns base value | `private recovered source (location withheld)` overrides the base with 20 ns; the virtual call reaches that override | Source-model duration for default `0xfb` is 5.02 us, not 10.04 us; neither number is electrical qualification | 100% call-graph/arithmetic; 80% physical-clock generalization |
| 170hx-rir-tool: re-writing after a verify failure is harmless | Timeout/read mismatch leaves the landed bits uncertain | Cold-capture and re-plan; never retry command 2 merely because OTP is 0-to-1 | 99% policy |

## Required RAY implementation consequences

1. Expose both strategies only at the maximum irreversible level with explicit
   `--write-strategy public-direct-compat` or
   `--write-strategy evidence-led-guarded`; no implicit default.
2. Both consume the same exact sealed plan. Strategy selection changes setup
   and verification policy, never field values or row allocation.
3. Emit a dry transaction trace for both strategies, including every allowed
   MMIO access, predicate, timeout, restoration rule, expected prefix hash,
   cold step, and residual risk.
4. Keep the legacy generic physical/GPIO19/resense model as a distinct,
   non-executable strategy document. Never silently select it from a VFI plan.
5. Correct all documentation/tests that call `CMD` bits `[2:0]`; retain exact
   `0xe0040000` only with an explicit exact-current-20c2 provenance label.
6. After sense, assert both idle and `FUSE_SENSE_DONE` bit30. Record bits29–31
   before and after every command in the receipt.
7. Add `0x821058` to the OTP backend's exact gate snapshot and setup-variant
   policy; require zero before command 3, bind the post-sense value, and never
   write the register.
8. Snapshot timing registers but prohibit writes.
9. Add poison injection after every read/write boundary and assert that no
   cleanup MMIO follows the first terminal observation.
10. Add differential fake traces for the EFP0 and EFP1 branches and for the
   unconditional public-direct sense path.
11. Never execute a profile that still has planner/topology uncertainty,
    inconsistent defect closure, unknown IFF boundary, occupied target, stale
    source hash, or unreviewed post-cold activation consequences.

## Final certainty matrix

| Claim | Confidence | Basis |
|---|---:|---|
| Main GA100 command/read/write offsets and command values | 100% | Generated GA100 header plus all implementations |
| Command field width is `[1:0]` | 100% | Direct generated header definition |
| State4 is idle and state12 is write-program | 100% definition / 98% observed | Generated header and public transient reports |
| Blank FF append with complete record/command2 works in Goldilocks | 98% interface / 90% repeatability | Current lab reports and public implementation |
| EN1 + EFP recovery sense + SBFE/WSEC clear is the working setup | 95% | Lab series, current public tools, register semantics |
| Re-sense-disable must be zero before the held recovery sense | 100% definition / 90% observed policy | GA100 header, kprinssu checks, retained before/after captures |
| Conditional skip-sense at initial EFP1 is safer than unconditional sense | 90% policy / 70% live branch coverage | Minimizes commands; current guarded implementation; incomplete raw branch corpus |
| GPIO19 is not required for the observed VFI append path | 93% | Successful visible BAR0-only path; not proof of controller internals |
| Generic Ampere physical programming uses GPIO19 | 100% source fact | Recovered accessor source/header |
| Locked `FuseSku()` routes through a SEC rework binary | 100% host call graph / 0% binary internals | Later-copyright `private recovered source (location withheld)`; binary body is not visible in that source |
| Post-write cold power cycle is authoritative application boundary | 99% | Lab method/results and reset-sensitive internal latch flow |
| In-window internal-style post-sense/hot-reset is safe here | 0% qualified | No electrical/held-window evidence |
| Current RAY guarded backend is electrically qualified merely by host tests | 0% | Host/fake tests cannot qualify OTP analog behavior |

## Status

- **GO:** register/command model; two separate strategy specifications;
  offline trace generation; fake/poison/journal tests; exact-current preflight;
  cold verifier design.
- **Experimental specification only — not an execution or electrical GO:** a
  named, held, exact-current 20c2 specimen transaction could be considered
  only after its final topology plan and manifest pass independent review and
  after board-specific electrical qualification exists outside this audit.
- **NO-GO from this audit:** any OTP execution, arbitrary pulse-width/timing
  write, automatic retry, warm-reset-as-proof, or claim that source review and
  fake tests electrically qualify a programming transaction.
- **Not established by this audit:** analog programming margin, arbitrary
  timing changes, GPIO19 applicability, post-sense/hot-reset safety, occupied
  row programming, IFF/RIR/FPF/key-fuse writes, converted-20b5 execution, or
  feature stability.

The key safety conclusion is not “more writes are safer.” It is: import every
precondition and verification that is valid for the same programming model,
and keep incompatible electrical/reset models separate.
