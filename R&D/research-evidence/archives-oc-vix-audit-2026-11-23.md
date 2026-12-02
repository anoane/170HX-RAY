# VIX-loader, A100-OC, X-message, and burn-map audit — 2026-11-23

## Scope and evidence policy

This report audits four newly supplied artifacts without touching a GPU:

- `nvidia-linux-vbios-vix-loader-main.zip`, SHA-256
  `b06c28092452b242b893e92f76098947f8c82449753ab7930f77d8d461eb2c70`;
- `a100-oc.zip`, SHA-256
  `54a10ac50d687643437c78d81ce35fcd7632a86ffa836ba96b239b9fb317e843`;
- [`FF-BURN-MAP-2026-11-17.md`](../FF-BURN-MAP-2026-11-17.md), SHA-256
  `014d469e87d71c8f21d72be69c4dd761e01af509b5a9254611b1de0e80c3c8c8`;
- [`x_msgs.txt`](../x_msgs.txt), SHA-256
  `0e390056f778e16023ce33cf81df9e53f16f041f9cc4ef5575db60371bef3cc4`.

Dates below are evidence dates, not an automatic truth ranking. Newer evidence gets a
higher prior only when it is a direct measurement or fixes a known earlier error. A
newer prose claim without raw data does not outrank an older reproducible capture.

| artifact | best date/provenance statement | evidentiary consequence |
|---|---|---|
| VIX loader | ZIP comment is Git commit `8a6b9e3b21a96f86684dd0131d5bec73cd9adfd4`; the official repository's `main` still resolves to that exact commit on 2026-11-23. Commit date is 2026-11-07 14:50:26 -03:00, release 0.1.6. | Identified, current upstream source. This is the strongest provenance of the four artifacts. |
| A100-OC | No ZIP comment, repository URL, author, signature, or commit identifier. Member timestamps span 2026-11-19 through 2026-11-20. | Current-looking but anonymous/unversioned. Treat its hardware claims as single-board reports unless separately corroborated. Rebuild the C source; do not trust the supplied executable merely because it is adjacent to source. |
| burn map | Document says status 2026-11-17 and local mtime agrees. It explicitly warns that end-to-end evidence is one card plus a non-controlled second-die comparison ([lines 21–26](../FF-BURN-MAP-2026-11-17.md#L21)). | Valuable field notes, not a universal fuse specification or safe recipe. Newer raw captures supersede its boundary and read-plane generalizations. |
| X messages | Text has no authors, message IDs, embedded timestamps, URLs, or attachments. Local mtime is 2026-11-21. Its glitch paragraph closely matches a relayed 2026-11-20 Discord post, but this file alone cannot prove authorship or date. | Use only as a hypothesis/index into timestamped Discord evidence. Never cite its per-card tuples or results as primary evidence. |

## Executive conclusions

1. The VIX loader is a **volatile, in-memory VBIOS transport**. It neither flashes
   the card nor changes OTP, DSOV, device identity, or fuse policy. Its value to this
   project starts after the GPU presents an accepted effective PCI identity.
2. The official loader recognizes A100 PCI ID `20b5`, but not CMP 170HX ID `20c2`.
   Its kernel patch also requires the payload's complete PCI ID to equal the live
   physical GPU ID. Thus a stock-identity 170HX cannot use this unmodified upstream
   loader to stage a `20b5` image. A merged/custom cmpunlocker loader is a different
   implementation and must be audited separately.
3. The A100 editor successfully generated a loader-accepted `20b5` payload from the
   supplied genuine A100 ROM in an offline reproduction. That proves this exact file
   transformation, not the claimed clocks/power on arbitrary hardware.
4. `ga100_oc` is a private RM-control client, not an MMIO/fuse writer. Its changes are
   runtime clock offsets. It is currently hard-wired to GPU index 0, has no GA100 or
   driver-ABI gate, may resubmit stale controls for multiple domains, and reports some
   failed writes while still exiting successfully. It must not be integrated unchanged
   as a multi-card or safety-critical RAY backend.
5. The November 17 burn map gets the ordinary FF record layout, last-wins behavior,
   and many functional coordinates substantially right. It overstates the FF/IFF
   boundary, immutable nature of controller row reads, safety of proof/no-op burns,
   absence of an ECC FF route, and several functional conclusions. The newer raw
   Danylo capture is the stronger source where they disagree.
6. `x_msgs.txt` usefully describes a three-dimensional glitch search and a runtime
   RECONFIG layer, but its exact CRC genealogy, winning tuples, universal `-4 SM`
   statement, and two-card results are unattributed. The timestamped Discord audit
   supports the search *shape*, not those literals as portable facts.

## 1. NVIDIA Linux VBIOS VIX loader

### What the source directly proves

- It stages a VBIOS in host memory for GSP and explicitly does not write the flash
  ([README lines 5–8](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/README.md#L5)).
- The kernel patch allocates a per-GPU system-memory descriptor, copies the selected
  payload into it, and passes its address and length in GSP boot arguments
  ([patch lines 99–110](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/patches/615-vbios-override-per-gpu.patch#L99),
  [173–205](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/patches/615-vbios-override-per-gpu.patch#L173)).
- The parser requires exactly one checksum-clean legacy image whose full PCI ID
  (vendor and device) equals the GPU's current ID
  ([patch lines 18–63](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/patches/615-vbios-override-per-gpu.patch#L18),
  [166–170](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/patches/615-vbios-override-per-gpu.patch#L166)).
  A rejected override falls back to stock VBIOS
  ([patch lines 207–215](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/patches/615-vbios-override-per-gpu.patch#L207)).
- The loader's device inventory includes A100 PCIe 80 GB `20b5`
  ([families.py lines 96–105](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/src/nvidia_vbios/families.py#L96)),
  but contains no `20c2`. The inventory itself warns that recognition is an
  architecture gate, not editor/table evidence
  ([families.py lines 1–8](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/src/nvidia_vbios/families.py#L1)).
- GA100 is expressly outside the loader's 512-KiB GSP receiver-capacity audit
  ([README lines 77–86](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/README.md#L77),
  [payload.py lines 77–89](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/src/nvidia_vbios/payload.py#L77)).
  Therefore one must not copy the GA10x size ceiling onto GA100. This does not mean
  GA100 is rejected: `20b5` passes the architecture gate and simply skips that
  capacity check.

### Correct role in the conversion plan

| proposition | confidence | reasoning |
|---|---:|---|
| The loader does not burn fuses or make DSOV persistent. | 100% | Its data path is host file → kernel-owned memory → GSP boot argument. There is no fuse-controller or flash programming path. |
| A staged VBIOS is volatile at the card level. | 100% | The flash is never written. The host makes the behavior recur by rebuilding a boot entry/initramfs, not by changing card NVM. |
| Upstream can carry a matching `20b5` A100 payload after effective identity is `20b5`. | 95% mechanism, 70% GA100 deployment | Exact parser and device-list evidence are strong; the supplied upstream README does not claim a GA100 hardware validation and explicitly excludes it from the capacity audit. |
| Upstream can put a `20b5` payload on a stock `20c2` CMP card. | 0% | `20c2` is outside the architecture list, and the kernel parser rejects a payload whose full ID differs from the live GPU. |
| Loading an A100 VBIOS itself unlocks fuses/SMs/ECC. | 0% as a general claim | The loader only changes the boot image. Any feature still blocked by physical fuse shadows, RECONFIG, GSP policy, or defective units remains a separate layer. |

The correct sequence is therefore not “use VIX to become A100.” It is: establish a
safe effective identity and feature state by independently validated means, prepare a
matching single-chain image, stage it through a tested GA100-capable loader, then verify
the intended values and functionality after boot. Keep the normal boot entry because a
rejected or incompatible override returns to stock behavior, and a semantically valid
but bad image can still damage hardware through excessive clocks/power
([README lines 41–42](../research-sources/nvidia-linux-vbios-vix-loader/nvidia-linux-vbios-vix-loader-main/README.md#L41)).

## 2. `a100-oc.zip`

### 2.1 Offline GA100 VBIOS editor

The editor accepts only chains whose device field is `20b5` or `20c2`
([ga100_editor.py lines 178–193](../research-sources/a100-oc/a100-oc/ga100_editor.py#L178)),
edits selected performance/clock tables, repairs image checksums, extracts the first
bank, and writes a new file; it does not flash anything
([lines 451–556](../research-sources/a100-oc/a100-oc/ga100_editor.py#L451)).
The default changes are core ceiling `1410→1695 MHz` and GPC offset range
`0..0→-1000..1000 MHz`; power changes are disabled by default
([GA100_EDITOR.md lines 54–72](../research-sources/a100-oc/a100-oc/GA100_EDITOR.md#L54)).

#### Offline reproduction

Input:

- `A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03...rom`
- size `1,048,576` bytes;
- SHA-256 `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`.

Using the shipped defaults on Python 3.15.2 produced:

- a `271,360`-byte single-chain payload;
- 13 bytes different from the source chain, five semantic field edits, one repaired
  checksum;
- SHA-256 `d2816be6f95f84649491f97d5de534219c4b59549773b8d7d591b6fe984d7137`,
  exactly matching the document's sample hash prefix and change list
  ([GA100_EDITOR.md lines 133–147](../research-sources/a100-oc/a100-oc/GA100_EDITOR.md#L133));
- acceptance by upstream `check_loadable_payload(..., 10de:20b5)` as family
  `ampere`; the same payload is correctly rejected for `10de:20c2`.

That is strong evidence of internal consistency for this exact ROM and default
transformation. It does **not** reproduce the claimed 330-W or 1695-MHz hardware result,
for which the archive supplies prose but no raw telemetry
([GA100_EDITOR.md lines 191–192](../research-sources/a100-oc/a100-oc/GA100_EDITOR.md#L191)).

#### Bugs and fail-open behavior

1. **Its “loader's own rule” claim is not literally true.** The document says the
   output is validated by the exact loader rule
   ([GA100_EDITOR.md lines 26–29](../research-sources/a100-oc/a100-oc/GA100_EDITOR.md#L26)),
   but `chains()` checks only the 16-bit device field, not vendor ID or the complete
   loader parser invariants. In an offline adversarial test, changing the generated
   payload's vendor from `10de` to `1234` and repairing the legacy checksum left
   `ga100_editor.chains()` accepting one chain; upstream `find_legacy()` rejected it as
   `1234:20b5`. **Certainty: 100%.** Correct fix: invoke the loader's canonical parser
   or implement the same bounded full-ID checks and test differential equivalence.
2. **Clock-domain count is not checked.** `edit_perf()` can address domain 9 but only
   checks entry size, not that `cec >= 10`
   ([ga100_editor.py lines 255–282](../research-sources/a100-oc/a100-oc/ga100_editor.py#L255)).
   On the supplied A100 ROM `cec=10`, so this exact input is safe; on a variant with
   fewer entries, enabled HOST editing can cross the row boundary. **Certainty: 95%
   as a code defect; 0% that the supplied known image triggers it.** Correct fix: fail
   closed for each requested domain whose index is outside `cec` and bounds-check all
   computed ranges.
3. **Invalid power ordering knowingly writes.** If all three power values violate
   `min <= default <= max`, the editor logs “writing anyway”
   ([lines 314–340](../research-sources/a100-oc/a100-oc/ga100_editor.py#L314)).
   Correct behavior for a planner or shareable tool is refusal unless an explicit
   unsafe override is separately confirmed. **Certainty: 100%.**
4. **The `20b5` power layout gate is too broad.** Fixed offsets are authorized solely
   by device ID, with no board/VBIOS version, table signature, expected-old-value, or
   bounds gate ([lines 314–340](../research-sources/a100-oc/a100-oc/ga100_editor.py#L314)).
   They are corroborated for the supplied image, not every `20b5` ROM. **Certainty:
   95% for missing guards; unknown incidence across A100 ROM variants.**
5. **Parser hardening is incomplete.** `walk_chain()` does not reject zero-sized or
   out-of-file images before recording them, and several table offsets are dereferenced
   without explicit range checks
   ([lines 153–220](../research-sources/a100-oc/a100-oc/ga100_editor.py#L153)).
   Python will often raise rather than corrupt memory, but an exception is not a
   controlled fail-closed validation result. **Certainty: 90%.**

Recommended RAY treatment: the editor is a useful *offline experimental transformer*,
not fuse-map evidence and not a generic VBIOS validator. RAY should record input/output
hashes, exact effective PCI ID, VBIOS version/board ID, each old/new field, and a
canonical-loader validation result. It should never silently fold VBIOS editing into
an OTP plan.

### 2.2 Live `ga100_oc`

The C tool opens `/dev/nvidiactl` and `/dev/nvidia0`, allocates RM device 0/subdevice 0,
and uses private RM control commands—not BAR0 MMIO or the fuse controller
([ga100_oc.c lines 195–247](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L195)).
Its read paths are `CLK_DOMAINS_GET_CONTROL`, `CLK_MEASURE_FREQ`, GET_INFO, and NVML;
its write path is `CLK_DOMAINS_SET_CONTROL`
([lines 262–349](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L262)).

| proposition | confidence | correct interpretation |
|---|---:|---|
| Snapshot/monitor burns fuses or writes flash. | 0% | They allocate RM objects and issue GET/measurement controls. Operationally these are ioctls and driver activity, but no OTP/flash path exists in the source. |
| `--gpc/--xbar/--sys/--video` is persistent card configuration. | 5% | It sets live RM clock offsets. The VBIOS can persistently *advertise/open a range through the host override*, but the selected runtime offset must be reapplied after the relevant reset/reload. The archive contains no persistence matrix. |
| `--reset` restores a stock card. | 0% | It sets four runtime offsets to zero only; it does not restore VBIOS, power tables, identity, OTP, or other driver state. |
| It supports all four cards. | 0% | Device, character node, and NVML handle are all hard-coded to index 0 ([lines 132–154](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L132), [195–243](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L195)). |
| It proves the private ABI is stable across drivers. | 0% | Commands and byte layouts are hard-coded and no driver/version negotiation exists. |

Specific defects to fix before reuse:

1. **No device/ABI gate.** The program never verifies vendor/device, GA100 architecture,
   BDF/UUID, driver version, or returned structure version before private controls.
   It can run against whatever occupies GPU index 0. **Certainty: 100%.**
2. **SET is not narrowed to the selected domain.** `set_offset()` obtains a buffer with
   an up-to-eight-domain mask, changes one domain, then submits the whole returned
   buffer ([ga100_oc.c lines 286–309](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L286)).
   That can resubmit stale snapshots for other domains and race another controller.
   Correct fix: use the exact documented single-domain mask/structure if confirmed by
   driver source, serialize, and compare all before/after controls. **Certainty: 90%
   code-level risk; hardware effect not reproduced here.**
3. **Automation cannot trust exit status.** Rejected SETs and reset failures print an
   error but execution continues and normally returns 0
   ([lines 610–640](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L610)).
   GET_INFO failure also collapses to a zero table without a failure exit
   ([lines 327–349](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L327)).
   **Certainty: 100%.**
4. **Generic `-1000..1000` validation ignores per-domain advertised range.** The CLI
   reads range data only for `--info`; setters do not enforce it
   ([lines 570–590](../research-sources/a100-oc/a100-oc/oc/ga100_oc.c#L570)).
   Correct fix: read/attest the actual range, reject outside it, write one domain,
   re-read, and fail if the effective value differs. **Certainty: 100%.**
5. **Supplied executable provenance is incomplete.** It is an unstripped x86-64 glibc
   binary (SHA-256 `99d1bac938aced3ffbbd31756444c8591de156cba13fee5aba5f06635f3b6d8b`)
   with GCC 15.2.0 strings, but no detached signature, build manifest, or reproducibility
   proof. **Correct practice:** compile the audited source on the target and bind the
   executable hash to the source/toolchain record.

## 3. November 17 FF burn map: retained facts and corrections

### High-value results that survive the newer cross-check

| claim | confidence now | evidence/reasoning |
|---|---:|---|
| Ordinary FF record is `data[31:16]`, block `[15:6]`, bit 5 clear, chain `[4:0]`. | 99% for observed ordinary records | The map states it at [lines 48–55](../FF-BURN-MAP-2026-11-17.md#L48); the later Danylo pre/post image independently shows exactly 16 persistent ordinary records decoding this way and producing the expected shadows ([Danylo audit lines 86–96](dstoro-dump-audit-2026-11-23.md#L86)). Exceptional/invalidation records remain a separate grammar problem. |
| Replay is last-wins by chain/block and block writes must preserve neighboring bits. | 95% for ordinary records | Map [lines 57–66](../FF-BURN-MAP-2026-11-17.md#L57); raw persistent multi-block results corroborate it. This is not proof of every exceptional opcode. |
| `S=222` is a strong empirical GA100 FF origin. | 95% empirical; 0% official descriptor proof | Four RAY cards plus the Danylo card show a dense valid history beginning there; see [Danylo audit lines 202–215](dstoro-dump-audit-2026-11-23.md#L202). |
| The listed compute/memory/NVLink/PCIe blocks are real mappings on the tested product line. | 90–99% per block | Danylo's rows in chain 1 blocks 5,6,7,8,11,12,14,15,16,19,20,23 and chain 2 blocks 39,46,47,49 persist and latch the named shadows ([Danylo audit lines 93–136](dstoro-dump-audit-2026-11-23.md#L93)). Functional link/HBM/SM validation is a separate claim. |
| Targeting known defective masks is safer than blindly targeting zero. | 95% as a safety floor, 60% as a functionality predictor | It avoids deliberately enabling known-bad units, but a “not marked defective” unit is not thereby proven healthy, populated, routed, trained, or stable. |

### Contradictions, overclaims, and corrected model

1. **“Rows 222–487 are the FF pool” is not an established descriptor fact.** The map
   calls 222–487 the pool and treats `IFF_RECORD.START-1` as FF end
   ([lines 39–45](../FF-BURN-MAP-2026-11-17.md#L39),
   [68–74](../FF-BURN-MAP-2026-11-17.md#L68)). The stronger current model is:
   physical/controller address space `0..511`; empirical FF scan origin `S=222`;
   per-card frontier `F`; live active IFF window from attested `IFF_RECORD` (five
   observed locked cards: `B=488`, last `507`); rows `508..511` are an observed
   all-one tail; `E=511` is a strong empirical physical maximum, not a recovered
   allocator descriptor. Row 487 remains reserved in a conservative writer until
   authoritative allocation/collision evidence exists. See
   [Danylo audit lines 202–215](dstoro-dump-audit-2026-11-23.md#L202).
2. **Factory history/frontier is per card.** “71 rows 222–292, first blank 293 on
   both” ([map lines 68–71](../FF-BURN-MAP-2026-11-17.md#L68)) is a valid statement
   about those two examples, not a GA100 constant. Danylo has occupied rows 222–293
   and `F=294`; the four RAY cards have frontiers 296, 297, 298, and 297. Correct
   behavior is scan/classify every row and preserve unknown records; never infer `F`
   from product name or stop at a short zero run.
3. **Controller rows 488–507 are state/plane-qualified, not immutable physical words.**
   The map describes cold option words as unable to lie and implies controller readback
   is physical ([lines 279–281](../FF-BURN-MAP-2026-11-17.md#L279)). Newer raw data
   shows all 20 words changing bidirectionally between DSOV=0/EN_SW=1 and
   DSOV=1/EN_SW=0 while `IFF_RECORD` stays 488–507
   ([Danylo audit lines 151–181](dstoro-dump-audit-2026-11-23.md#L151)). Correct
   comparison is like-for-like with DSOV, EFP, EN_SW, software fusing, DEBUG/RWL,
   `IFF_RECORD`, controller entry/exit state, and pass hashes attached.
4. **Row 487 safety is unproved.** The map's burner permits it; the newer Danylo tool
   deliberately ends at 486. Being zero on observed cards is not authorization to
   allocate it. **Confidence that row 487 is universally safe: 0%.**
5. **A no-op “write proof” is not semantically free.** The map recommends consuming an
   irreversible row in an otherwise unplanned/unknown block
   ([lines 205–207](../FF-BURN-MAP-2026-11-17.md#L205),
   [225–228](../FF-BURN-MAP-2026-11-17.md#L225)). Replaying the same ordinary block
   value should be a logical no-op under the observed grammar, but it consumes capacity,
   changes OTP history, and assumes no exceptional parser/ordering effect. It cannot
   prove the next row will program. Correct default is no sacrificial burn; use complete
   preflight, durable intent, one intended row, immediate same-plane readback, cold
   like-plane verification, and stop on any discrepancy.
6. **Append “restore” is not physical recovery.** A later ordinary record may restore
   a decoded option value under last-wins semantics, but cannot erase the old OTP rows,
   restore capacity, repair a malformed/terminating record, or guarantee recovery from
   a boot brick. The map's append-only undo language
   ([lines 65–66](../FF-BURN-MAP-2026-11-17.md#L65)) must be called *logical option
   restoration only*.
7. **ECC absence is over-proved.** Failing to find a known FF half that matches an ECC
   differential does not prove “ECC_EN has no FF backing”
   ([lines 159–165](../FF-BURN-MAP-2026-11-17.md#L159),
   [244–253](../FF-BURN-MAP-2026-11-17.md#L244)). Correct statement: no FF coordinate
   has been validated by this evidence; an InfoROM/VBIOS/boot-write route was reported,
   and newer Discord reports one native-ECC result without enough raw material to name
   the exact required fields ([Discord audit lines 74–86](discord-priority-audit-2026-11-23.md#L74)).
8. **PCIe “correct bits” remain path-dependent/unresolved.** The map reports Gen4 with
   `MAGIC_D=0x14680000` and rejects clearing four extra bits as universal
   ([lines 209–217](../FF-BURN-MAP-2026-11-17.md#L209)). The newer Danylo plan reaches
   shadow `0x00200000` but its archive lacks negotiated-link validation, and the chosen
   candidate bits also clear the unmodelled alias
   `XVE_10B_TAG_REQUESTER_DISABLE`
   ([Danylo audit lines 138–146](dstoro-dump-audit-2026-11-23.md#L138)). The correct
   planner must enumerate every alias, distinguish CMP- versus A100-DevInit/VBIOS
   paths, and require actual LnkCap/LnkSta plus bandwidth. Neither whole-word target is
   a universal rule yet.
9. **Functional implication was sometimes confused with coordinate proof.** The map
   says a wrong PES/ROP bit would be inert rather than deterministically fatal
   ([lines 262–271](../FF-BURN-MAP-2026-11-17.md#L262)). A wrong boot-critical bit can
   also cause deterministic failure, so this counterfactual does not prove identity.
   Coordinate confidence comes from per-card before/after raw rows, decoded shadow
   deltas, independent repetitions, and functionality together—not failure alone.
10. **Raw shadow success is not full feature validation.** Danylo proves persistent
    records and latched targets, but does not prove 80-GiB allocation, stable SM
    execution, NVLink traffic, or negotiated Gen4
    ([Danylo audit lines 296–301](dstoro-dump-audit-2026-11-23.md#L296)). The burn-map
    claims of 80 GiB/126 SM/Gen4 are separate single-card reports and should stay
    labelled as such until their raw functional logs are available.

## 4. `x_msgs.txt`

### Claims retained with qualifications

| claim | confidence | assessment |
|---|---:|---|
| There is a volatile TPC RECONFIG layer on top of FF floorsweep state. | 95% | Strongly corroborated by current gpcprobe's independent register model: with CTRL zero, effective status is `(DISABLE | RECONFIG) & ~RECONFIG_OVERRIDE`; `0x820a40 + 4*g` drops RECONFIG bits ([gpc_probe.py lines 333–369](../research-sources/matstatman-gpcprobe/gpc_probe.py#L333)). This supports the mechanism in `x_msgs.txt` [line 6](../x_msgs.txt#L6). |
| Writing low-byte `0xff` to each RECONFIG override can remove all RECONFIG contributions from effective TPC status. | 90% register semantics; lower operationally | It follows the observed formula, but write timing, driver/GSP ownership, restore behavior, and per-card defect safety still require the patched driver's source and before/after status/CUDA logs. It must never be described as changing OTP. |
| Glitch tuning is per card and at least three-dimensional (`v_dip`, delay, pulse width). | 95% | Timestamped Discord evidence independently says the same and reports successful delays around 330–360 us on hard cards ([Discord audit lines 52–60](discord-priority-audit-2026-11-23.md#L52)). |
| CRC values can guide a local search. | 70% heuristic | `0x75/0x57` adjacency and `0x00` over-glitch are plausible field observations, not decoded CRC semantics. Treat them as learned labels conditional on board/firmware/session, never architectural meanings. |
| A valid attempt needs DSOV=0, CRC=0x55, open PLM(s), intact sentinel row, blank target, and coherent same-frame evidence. | 90% safety policy | Conjunctive same-frame gating is sound. The precise PLM set must be complete; “CPLM all ones” alone is not universal authorization. |

### Claims not established by this file

- The exact winning tuples at [lines 17–20](../x_msgs.txt#L17) have **50% or less
  transfer confidence** and must never seed another card as presumed safe. They can
  seed a bounded search only after card/board identity, temperature, measured NVVDD,
  and hardware recovery behavior are captured.
- “The hard ceiling is silicon” is directionally correct, but absence from one known
  defective mask does not prove a unit is good; population/routing/repair and other
  policy layers matter.
- A universal “CUDA reports four fewer SMs” rule at [line 7](../x_msgs.txt#L7) is
  **not established**. Four SMs matches two RECONFIG TPCs on several reported cards;
  the number is per-card mask arithmetic, not an architecture constant.
- The 126- and 108-SM two-card report at [line 9](../x_msgs.txt#L9) has no identities,
  captures, hashes, test logs, or timestamps in this file. **Confidence as a claim in
  this artifact: 35%.** It may be true but must be traced to the original message/log.
- “All five checks” at [line 22](../x_msgs.txt#L22) is a useful minimum, not a complete
  burn authorization. RAY should also bind exact PCI identity, reset domain, measured
  voltage/temperature, EFP/SBFE/DFP, all PLMs, RWL/DEBUG route, SW-fusing state,
  `IFF_RECORD`, controller state, two-pass hashes, target plan hash, and restore journal.

## 5. Consequences for 170HX-RAY

1. Keep VBIOS transport, offline image editing, runtime RM clock controls, fuse-row
   capture, and OTP planning as separate evidence/action classes.
2. Add a canonical payload-validator adapter that checks full vendor/device ID,
   exactly one legacy image, bounded image lengths, checksums, and architecture-specific
   receiver constraints. Never call the current editor's `chains()` loader-equivalent.
3. For multi-card RM telemetry, require explicit BDF/UUID/index agreement across
   `/dev/nvidiaN`, RM device allocation, and NVML. Default to no SET operations.
4. If runtime offsets are ever supported, read the driver/ABI version, attest per-domain
   ranges, narrow SET to one domain, journal before/after state, re-read exact effect,
   fail nonzero on mismatch, and expose reset-domain persistence as “unknown until
   tested.”
5. Model `S`, `F`, `B`, IFF last, and `E` separately. Use `S=222` and `E=511` only as
   labelled empirical hypotheses; derive `F` and the active IFF window per capture;
   reserve row 487; compare state-dependent planes like-for-like.
6. Reject a permanent plan until all aliases of every touched chain/block are diffed,
   all unknown neighboring bits are preserved, every interrupted prefix is replayed,
   and functional tests are specified independently of shadow/readback tests.
7. For RECONFIG, report four masks separately: defective, FF disable, RECONFIG, and
   effective status/override. Compute SM counts from the actual per-card masks and never
   bake in “minus four.”
8. Store glitch telemetry as immutable per-attempt rows and learn CRC neighborhoods per
   card/session. The LLM may propose the next bounded experiment; it must not waive
   same-frame safety gates or infer portability from another card's tuple.

## Bottom line

The VIX archive is a current and identifiable upstream transport, the A100 archive is a
useful but unversioned experimental editor/control bundle, the burn map is strong
single-card field work with several now-correctable generalizations, and the X-message
file is a hypothesis digest rather than primary evidence. None of these artifacts makes
DSOV=0 cold-persistent. Together they improve the post-identity VBIOS/OC pipeline and
the glitch search model, but the authoritative planning inputs remain per-card certified
row captures, like-plane controller state, defect floors, exhaustive alias diffs, and
independent functional validation.
