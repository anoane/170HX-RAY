# Goal: staged CMP 170HX → A100 identity/VBIOS/SM workflow

## Controlling 2026-11-28 route addendum

The sequence remains segmented and no new upstream revision makes it atomic:
specimen-bound memory/compute topology first; DEVIDA/DEVIDB identity only after
cold topology proof; a capacity- and identity-matched signed A100 VBIOS through
a separately tested recovery path; then reversible EFI/driver policy for
RECONFIG or speed-select behavior. The monolithic A100 alias is rejected so a
caller cannot collapse these milestones into one manifest.

Darkmaniac `f422f80` adds useful reports about a per-specimen TPC RECONFIG
record and speed-select FF proposal, but both are zero-operation review-only
profiles. The affected GPC pair is not portable, and there is no complete
allocator. Cmpunlocker `8b6c556` adds HBM/firmware observations; its experimental
Gen4 branch `91a7b060` adds a two-ended Gen3 → E1/equalization → Gen4 runtime
ladder. That ladder can validate endpoint/root-port policy after conversion but
does not identify or authorize a permanent PCIe fuse.

The current inventory is 24 profiles, 12 of them review-only, while compiler
and runtime still admit seven segmented FF classes. Sealed-v3 exact-image
arming, helper-serialized evidence and the remaining userspace ownership race
apply to every identity stage. There is still no live converted `20b5` capture,
prefix-safe identity burn, VBIOS migration proof or post-conversion stability
result. See
[`../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md`, Section 55](../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md#55-2026-11-28-final-440-hardening-and-release-closure).

## Superseded 2026-11-26 source addendum

The milestone order below remains current, but the planner surface is larger
than the immutable 4.0.0 artifact it cites. The present source exposes identity,
topology and PCIe as separate physical candidates; SS0, SS1/IMLA4, conventional
DP and ECC as explicit zero-operation review profiles; and media/MIG as a
defect-gated experimental candidate. Neither NVENC nor per-link NVLink has a
supported permanent target. Global NVLink is not part of the executable A100
route. See the code-synchronized `170HX-XRAY/UNLOCK_PLAN.md` and
[`xray-followup-planner-nvlink-nvenc-report-2026-11-26.md`](./xray-followup-planner-nvlink-nvenc-report-2026-11-26.md).

Snapshot: 2026-11-23 (Europe/Rome)  
Status: plausible sequence assembled from current evidence; not an executable recipe

The exact-current XRAY 4.0.0 candidate/compiler represent SM, identity and PCIe
stages separately. The identity profile deliberately forbids test-row-only and
the optional first-row pause and seals a minimum two-row DEVIDA/DEVIDB commit
group. That policy reduces an avoidable software pause but cannot make a crash
between rows, cold enumeration, A100 VBIOS migration or recovery safe. A live
post-conversion `20b5` capture still does not exist.

The controlling candidate is
[`170hx-xray-specimen-plans-exact-current-level3-native-v4.0.0-2026-11-23.json`](./170hx-xray-specimen-plans-exact-current-level3-native-v4.0.0-2026-11-23.json),
SHA-256 `21716beb9b9b9cb85e55a8f3078ee9c66dc5a843b995e0c26abe6ce92388ed9a`.
Its proposed topology arithmetic is exact for the captured masks, but does not
replace a cold `20b5` capture, signed capacity-matched VBIOS validation, recovery
or post-conversion workloads.

## Why this must be four separate milestones

The desired sequence is:

1. make only known-good SM topology permanent at early boot;
2. migrate device identity to A100-compatible `20b5` with fuse programming;
3. load/flash a matching signed A100 VBIOS with a recovery path;
4. reapply the remaining SS0/SS1/floorsweep policy in software.

Current evidence directly contradicts the shortcut “A100 device ID + A100 VBIOS
automatically enables every SM.” A converted card retained CMP SS0/SS1 values until
separate software work. Confidence: **95% for that tested card**; Discord messages
`1571281784585322527`, `1571496987642171493`, and `1571917971914367181` in
[`discord-priority-audit-2026-11-23.md`](./discord-priority-audit-2026-11-23.md).

## Evidence hierarchy

| proposition | confidence | evidence boundary |
|---|---:|---|
| DEVIDA logical coordinate C2 bit 593 width 16 | 98% | differential/raw extraction agreement |
| DEVIDB C2 bit 609 width 16 | 96% | same, fewer isolated samples |
| `20b5` plus A100 80-GB VBIOS can enumerate as A100 | 85% one-card | report/screenshots; platform recovery required Above-4G re-enable |
| VBIOS must match effective device ID | 85% | current loader behavior plus community observation |
| A100 VBIOS alone unlocks CMP SS0/SS1 | 0–5% | contradicted on a converted card |
| all owner cards safely support the same A100 target | 0% | no per-card conversion artifacts |
| current public tools provide a complete bound migration | 0% | no end-to-end raw artifact chain |

## Milestone 0: freeze a recovery-capable baseline

Before any identity-related change retain, for the exact card:

- two certified locked-controller MAIN passes and fresh RIR passes;
- all conventional ID/strap/boot aliases, DEVIDA/B effective values and every alias
  in their containing FF blocks;
- PROM/VBIOS byte image, SHA-256, board/subsystem identity and external-ROM topology;
- known-good software-unlock package, initramfs/driver versions and boot logs;
- motherboard firmware settings, especially Above-4G/Resizable BAR and link policy;
- a physically tested external-ROM or board-level recovery method;
- a second GPU/console and a path to remove the target without depending on it.

An OS-visible VBIOS dump is not a complete recovery plan. Do not combine a first
identity burn with first-time ROM flashing, memory unlock and experimental OC.

## Milestone 1: permanent known-good compute/memory topology

Goal: make early boot/GSP/SEC2 see a coherent topology while preserving every known
defect. Inputs are the card's physical defect layer, FF history, RIR and runtime
RECONFIG layer—not another card's SM count.

Likely fields:

- GPC disable, per-GPC TPC disable, PES disable;
- FBP/FBPA/FBIO/ROP-L2 if the same milestone includes 80 GiB;
- no device-ID or VBIOS change yet;
- no assumption that “not defective” means healthy.

Required gates:

1. exact per-card targets equal or exceed known-defective masks;
2. neighbor bits and every block alias preserved;
3. every programming prefix replayed and classified;
4. controlled cold boot on the existing CMP identity/VBIOS;
5. memory, all-SM scheduling and stress tests pass repeatedly;
6. two-pass post-cold MAIN and fresh RIR match the intended qualified planes.

Reason for ordering: identity/VBIOS migration adds a second boot-policy variable. A
known-good topology on the original identity makes later failures attributable.

## Milestone 2: device-ID migration

Treat DEVIDA and DEVIDB as a paired migration only after all consumers and neighboring
block bits are decoded. The plan must show:

- current effective ID and both underlying last-wins records;
- target ID justified by the exact signed ROM and platform path;
- all containing-block aliases and expected changes;
- whether subsystem/strap/InfoROM consumers also require coordinated treatment;
- prefix behavior if only one ID record is latched after interruption;
- recovery behavior when ROM and effective ID temporarily disagree.

Do not infer a writable target from a screenshot. The current VIX loader accepts
GA100 A100 IDs including `20b5` but not CMP `20c2`, and requires the live/payload
PCI identity to match. That is strong loader behavior, not fuse-program authority.
See [`archives-oc-vix-audit-2026-11-23.md`](./archives-oc-vix-audit-2026-11-23.md).

Milestone success is a cold capture of the intended ID with the original recovery ROM
path still available. It is not yet proof that the A100 VBIOS boots.

## Milestone 3: matching A100 VBIOS

Use an exact, signed A100 PCIe image whose device ID, board expectations and memory
topology are compatible. Validate the payload with the canonical receiver/parser,
not only the bundled editor's weaker `chains()` function.

The retained `nvidia-linux-vbios-vix-loader` archive is an in-memory VBIOS transport:
it writes a validated payload into live GPU/driver state. It does not flash ROM, burn
fuses or make DSOV persistent. Its current upstream commit is
`8a6b9e3…`; full findings are in the archive audit.

The retained A100 editor default transform was reproduced offline:

- input SHA-256 `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`;
- output SHA-256 `d2816be6f95f84649491f97d5de534219c4b59549773b8d7d591b6fe984d7137`;
- accepted by the canonical VIX parser for `10de:20b5`, rejected for `10de:20c2`.

This proves one offline transformation, not safe flashing or 1695-MHz/330-W hardware.
The editor has missing bounds/count gates and can knowingly write invalid power
ordering. Start with an unmodified signed known-good A100 image; keep OC editing a
later, reversible/isolated project.

Validation after VBIOS migration:

- cold enumeration and exact vendor/device/subsystem identity;
- VBIOS hash/version and no recovery mode;
- GSP/SEC2 boot completion and PBUS IFR error-free status;
- BAR sizing, Above-4G/Resizable BAR and PCIe link stability;
- full HBM training/test, SM topology and clocks/power at conservative settings;
- external-ROM recovery tested before any further permanent step.

## Milestone 4: software SS0/SS1 and remaining SM policy

The A100 ROM can still leave CMP floorsweep mirrors/policy active. Apply the current
software-unlock layer only after measuring:

1. physical defect/option masks;
2. volatile floorsweep/RECONFIG masks;
3. effective TPC status;
4. GSP/driver-exposed SM count;
5. actual execution coverage.

The corrected per-GPC physical TPC sources are distinct from `0x820760` policy and
`0x820c38` effective status. A software override must never enable a physically known-
defective unit. Zagitta 3.0.0-beta is useful current implementation evidence, but it
is not an OTP planner and its claims need card-bound functional results.

There is also a hard post-identity recipe-selection hazard. At current Zagitta
commit `50c30a31f92f37d590bc0047c841cb42c22654c4`, effective PCI ID chooses the
recipe. `recipes.c:580-601` gives `20c2/2082` the full `ga100` path, including ECC
selectors, privileged SM RECONFIG, P2P/relink, BAR1 and handoff work; `:602-616`
gives `20b5` the reduced `ga100_hbm` path; `:678-690` performs the mapping. A fuse
ID migration can therefore silently remove the very CMP-specific volatile SS/
RECONFIG/ECC/PCIe policy needed after conversion. Add a mandatory
`post_identity_software_policy_diff` gate: after rebind, inventory the selected
20b5 recipe and prove that native A100 ROM/driver behavior or an explicitly reviewed
replacement supplies each dependency. Do not interpret “20b5 enumerates” as proof
that the pre-conversion software unlock remains active.

The final SM validation must launch work that reports/attests coverage against the
device's expected SM count. `dev-boz` is useful, but two current paths can return
success without proving every SM; see
[`new-tools-repo-audit-2026-11-23.md`](./new-tools-repo-audit-2026-11-23.md).

## Roll-forward and stop matrix

| State | Permitted next action | Stop condition |
|---|---|---|
| CMP ID + CMP ROM + validated topology | prepare reviewed ID plan | any topology instability or incomplete fresh RIR |
| partial/uncertain ID programming | no retry | preserve power/session and investigate journal/readback |
| A100 ID + CMP ROM | use only predeclared recovery transition | no enumeration or ROM/ID mismatch outside plan |
| A100 ID + A100 ROM, GSP booting | conservative functional validation | GSP/SEC2/PBUS error, HBM/PCI instability |
| stable A100 stack, CMP SS masks remain | reversible software policy only | any attempt to exceed physical defect ceiling |
| all tests pass | repeated cold validation and archive | do not add OC/NVLink/ECC to the same causal window |

There is no physical rollback for an ID fuse. Appending a later record may change the
logical result only if the parser remains reachable and capacity remains; it is not a
recovery guarantee.

## Deliverables needed before this becomes executable

- per-card signed/hash-bound milestone plans;
- independent decoder/planner agreement;
- official or experimentally closed descriptor/allocation model;
- every-prefix boot/recovery analysis;
- canonical VBIOS validation and tested external recovery;
- cold before/after 512+RIR evidence;
- actual HBM, SM, GSP/SEC2, PCIe and long-duration validation logs;
- two-person review separate from the executor author.

## 2026-11-28 controlling update

XRAY 4.4.0 now models A100 conversion only as segmented sessions: topology and
memory first, the paired `DEVIDA`/`DEVIDB` identity commit second, a separately
matched signed A100 VBIOS third, and reversible software policy last. A
monolithic current-session 20b5 conversion artifact is explicitly refused.
The candidate/compiler/backend versions are 0.6.0/0.6.0/1.1.0 and the current
artifact is sealed manifest v3; older v1/v2 discussion above is historical.

The four retained specimens project an 80-GiB defect-preserving target from
64 GiB. Their closed defect ceilings are 112/124/124/126 SM, while the current
no-RECONFIG post-target projections are 108/120/120/122. These values are
planning ceilings, not healthy-unit proof. RECONFIG and speed-select evidence
is represented only by zero-operation review profiles, so the software-policy
milestone remains required after an identity/VBIOS transition.

The final source-only replay compiled and independently verified the paired
identity profile for four cards, but every manifest remains
`execution_authorized=false`. There is still no converted owner-card `20b5`
capture, signed-image migration, cold recovery or post-conversion stability
result.

