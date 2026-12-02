# 170HX-RAY 3.3.0 expanded Level-2 live survey

Acquisition date: 2026-11-23 (Europe/Rome)  
Host: `ai-ws`, kernel `6.12.116+deb13-amd64`  
Boot ID: `7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`

## Scope and safety result

The NVIDIA driver remained bound and `anemone` retained its existing GPU
allocations. No device was unbound, reset, power-cycled or rebooted. The helper
was loaded only with `allow_bound_controller=0 allow_bound_read32=1` and removed
after each attempt.

The successful `all-safe` capture made **13,080** kernel-allowlisted `readl()`
calls (three passes over four cards, including sentinels). It reports:

- `direct_user_mmio_writes=0`;
- `controller_read_commands_issued=0`;
- `otp_program_commands=0`;
- four selected CMP 170HX functions, each with the 1,066-address safe-read
  allowlist available;
- no new `NVRM: Xid` line observed and all five NVIDIA GPUs still visible with
  the pre-existing allocations after the module was removed.

The deployed source was SHA-256
`c3db2eecb3942f33516bd80d23486c066451f0677357be716afd75e64099291e`.
The Linux-built module was SHA-256
`799da7f4e08e1a56d2970d9857e099c5868eadfc2764cc71982ce8f955160f7b`.
Both the deployed self-test and exact Python/kernel registry audit returned
`PASS`; the latter contains 1,066 unique offsets on each side.

The first invocation deliberately ran without root. Opening the mode-0600
helper failed with `EACCES`, so RAY downgraded to passive and performed zero BAR
reads. That fail-closed artifact is retained separately.

## Retained artifacts

| File | SHA-256 | Meaning |
|---|---|---|
| `bound-all-safe-root.json` | `9e0eedcbf1f413f8e47798f9f609e3a9cf70eed0dc7d2618081f6973366f94e7` | Successful four-card, three-pass Level-2 capture. |
| `passive-permission-fallback.json` | `7ab38ab9ff302b4a269b59b01291cd1c1242e2f1a2ffd2bc357c2a66f0ddfe53` | Non-root helper-open refusal and passive fallback. |
| `deployed-self-test.json` | `57927cf5438ccc9905428dcdb9890b3fe668ec907f12d2d4999a79c696f3e97a` | Deployed offline test result. |
| `deployed-registry-audit.json` | `c4f2f2313942d432b52f103613e2fb473814cf2ee2e55bc7b584d75c96119964` | Exact 1,066-offset kernel/Python equality proof. |

## Stability classification learned from the live run

No required-stability register changed and no sentinel changed inside a pass.
The initial artifact nevertheless says `coherent=false` because the deployed
classifier treated five repeatable availability responses as errors:

- four private-SFK shadows returned `0xffffffff` on every card;
- the empirical `PMC_BOOT_42` coordinate returned `0xbadf1100` on every card.

Those values are now classified as unavailable rather than as valid fuse data.
The raw artifact is intentionally not rewritten. Card 01 also changed one
volatile `FBPA07_I1500_STATUS` observation; card 82 changed four unicast and one
broadcast volatile I1500 shadow-WDR observations. Cards 41 and c1 had no
between-pass value change. This establishes why `all-safe` means *read has no
known stateful side effect*, not *value must be stable*.

The 25 `I1500_DATA` ports (24 unicast plus one broadcast) are not in this
capture. They remain catalogued as read-to-advance stateful ports and are
excluded from every ordinary profile and from the kernel allowlist.

## Four-card direct observations

All four cards agree on the locked controller context:

- `DSOV=1`, `EN_SW_OVERRIDE=0`, `IFF_SW_FUSING=0`;
- `CRC_STATUS=0x55`, `FUSECTRL=0xe0040000`;
- `IFF_RECORD=0x01fb01e8`, therefore active start 488 and last 507;
- EFP=1, DFP=0, bypass=0, secured-burn-feature=1;
- controller, WDATA and option privilege masks read `0xffffffff`.

Memory masks also agree: FBP option/defect `0x852/0x840`; FBPA, FBIO and
ROP/L2 option/defect `0xc0330c/0xc03000`. GPC option/defect differs per die:
`01=0x23/0x01`, `41=0x49/0`, `82=0x15/0`, `c1=0x85/0`. These are observation
planes, not permission to copy or clear another card's mask.

Feature-plane observations common to all four are:

| Plane | Option / defect / effective observation | Controlling interpretation |
|---|---|---|
| NVLink | global disable `7`, CP `0`, defect `0`, status `7`; per-link option/status `0/0` | Global and per-link planes are distinct. A clear defect/per-link word does not override the global disable or prove board routing. |
| MIG/SYS_PIPE | SW_SMC disable `0`; SYS_PIPE option/status `0xfe`; defect is `0x80` on card 01 and `0` on the other three | SYS_PIPE is not a media switch. DevInit/GSP/profile/memory/reset dependencies remain unresolved. |
| NVDEC | option/status `0x1f`; CP/defect `0`; HS_DIS_NVDEC1..4 are all `1` | At least the ordinary five-engine mask and four separate high-security gates must be accounted for. |
| NVJPG | option/status `1`; CP/defect `0` | No physical FF coordinate or complete firmware/power enable sequence is established. |
| OFA | option/status `1`; CP/defect `0` | Same limitation as NVJPG. |
| NVENC | option `0`, CP `0`, defect `0`, but effective status `3` | Direct proof that the three obvious input planes do not explain effective disable; another policy/source or an incomplete interpretation exists. |
| PCIe | IDs `20c2/20c2`; disable-gen3 `1`; Magic-D `0x16680000`; boot Gen23/Gen3 disable `1/1`; lane option/CP/status `0/0/0` | Width and speed are separate. Whole-word Magic-D targets remain named, dated profiles rather than a universal constant. |
| ECC | direct ECC_EN option `0`, feature override `0x00999999`, feature readout `0xec8ff233` | Direct option zero is not equivalent to runtime ECC disabled; conventional control, feature override and driver state must be analyzed together. |

These live values extend observation coverage. They do not supersede the
certified 2026-11-17 locked-controller MAIN/RIR captures, because this Level-2
run issued no controller command and acquired no physical row image.

## Final 3.3.0 source revalidation

After the format hardening, availability-policy fix and module-version bump, the
exact release source was rebuilt and the same bound-driver Level-2 survey was
repeated. No card was unbound/reset, `anemone` remained PID 1017902 with the same
five device allocations, and the helper was removed after capture.

Exact identities:

- Python source SHA-256
  `9631ecb7b2944f2acc0e0dc4d292dfbc1619bdd54547e4185955cc1c5faedf56`;
- kernel source SHA-256
  `003513e974c961aebfe27639a280bc1aba2aae74f2fd161c2591878b0833f4c0`;
- Linux-built module SHA-256
  `a6f721a30389a6fd8899ef1758a4e23ff3bb59114c64f120997106b842998982`;
- final capture SHA-256
  `2d2b063f112faaff6c35527132df6bc0b61e72b18e340b73843a52075a826d65`.

The final capture again made 13,080 allowlisted reads and reports zero direct MMIO
writes, zero controller commands and zero OTP commands. All four cards now classify
`coherent=true`, with zero read errors, required-stability changes or within-pass
sentinel changes. Card 01 has five explicitly volatile I1500 shadow-WDR changes;
the other three have none. This confirms that the previous false-negative coherence
was a classifier issue and preserves the raw earlier artifact rather than rewriting
it.

| Final artifact | SHA-256 | Result |
|---|---|---|
| `final-bound-all-safe-root.json` | `2d2b063f112faaff6c35527132df6bc0b61e72b18e340b73843a52075a826d65` | Four cards, three passes, 1,066 addresses/pass, all coherent. |
| `final-deployed-self-test.json` | `39d8079838da9ca2285100e686d51d6c129f7fba065ba4151c5ace304a829389` | Final deployed 25-check self-test `PASS`. |
| `final-deployed-registry-audit.json` | `7f581dfeb2f129cdbe6880826a867ca4809b7305ef86ffaf02f872c01b0689f1` | Exact final Python/kernel 1,066-address equality `PASS`. |

This is the controlling Level-2 artifact for RAY 3.3.0. The earlier artifact remains
the deployment/classifier chronology. Neither artifact contains MAIN/RIR rows or
authorizes a write.
