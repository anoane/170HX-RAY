# NEXT_STEPS — runbook for handoff_ROP

All commands run from the repository root (`D:\Work\gpu_a100` on the source
machine) with `python -X utf8 <script>`. No boots/SSH happen in the emulator
steps; box steps touch the remote box via `TOOLS/box/sshrun.py` only.

## 0. Environment check

```powershell
python -X utf8 -c "import research.r53_cmdlog as c; c.note('handoff_ROP session start')"
```

If the ledger import fails, you are not at the repository root — the tools
resolve `research/emu` and `research/gsp_tu10x.bin` relative to it.

## 1. Hardware run (box 172.16.10 / SSH 172.16.6.10, user cmp-test)

Run the four TOOLS/box scripts in order; read each before executing — they
contain the exact remote paths and assertions. Rule: **box ops via subagent
or interactively, never raw ssh.**

1. **Health check** — `python -X utf8 handoff_ROP/TOOLS/box/r31f_boxcheck.py`
   - Expect: smi `NVIDIA CMP 170HX, 610.57.04, 65536 MiB`; conf=0; slot sha
     d157e3b7...; dmem.bin 63488 B; .ko 708e4609.
   - **STOP if the box is not at this baseline.** Do not stage over an
     unknown state.
2. **Stage** — `r31x_box_stage.py` with the payload
   (`handoff_ROP/PAYLOADS/rop_payload_r110_E.bin`, sha256
   d49d8d35be5747b5c68750c90b7402b6708ff4ac44156650858b9f18a503c7e3) →
   `/lib/firmware/nvidia/ga100/gsp/dmem.bin`; the script backs up the
   previous dmem and verifies the remote sha by read-back.
3. **Boot Route-B** — `r222_box_boot.py`: conf=1 +
   `nv_gsp_rop_payload=1`, cold-plug style cycle, then `nvidia-smi`.
   Journal via the FETCH_PAT filter (R220BL|R220GB|R219SEND|R219RECV|ABORTD|
   MB0W|SHAR|R175|R214ARGS|R213DMEM|R213MSG|RPC-ASSERT|R206RING).
   - Healthy boot: R220BL form present (rop=1), RPC band SEND/RECV paired,
     all `res=0`, `INIT_DONE res=0x0`, smi up.
   - Known-benign: exactly one `ABORTD code=0x31` (first fast-0x31 PLM-pass;
     present in every historical boot incl. goldens).
   - **Any unknown marker or wedge-class instant (MB0W/SHAR/R175 >0) → stop
     the boot phase and go straight to restore.**
4. **Restore** — `r31x_box_restore.py`. **ALWAYS, even after a success.**
   Restore is a **COLD PLUG CYCLE** (lesson R232-A: warm reload leaves the
   slot dirty). Verify afterwards: conf=0, slot d157e3b7, dmem back to
   dormant, smi healthy.

## 2. Offline re-validation (emulator, no hardware)

```powershell
# full BooterLoad emulation: 4 runs, ~minutes
python -X utf8 handoff_ROP/TOOLS/emu/booterload_emu.py --runs=stock,corrupt,payload,probe
#   stock  : 0x0 PASS (159 688 steps), 4 hash events, PSS pass
#   corrupt: 0x2 abort on ONE flipped fw byte (R223 anchor)
#   payload: r110_B as sig memdesc -> 0x0, secure_teardown
#   probe  : standalone ROP entry pc=0x5E8 sp=0xFF3C

# differential signature-skip proof (the 'are you sure' experiment)
python -X utf8 handoff_ROP/TOOLS/emu/sigskip_differential.py
#   same 1-byte corruption: stock-sig abort 0x2 (PSS=False on fw region)
#   vs payload 0x0 with ZERO icv events  -> verdict SKIP-PROVEN
```

Artifacts land next to the scripts (`booterload_trace.log`,
`booterload_results.json`, `sigskip_differential.json`).

State comparisons (DMEM + BAR census) use `compare3.py` (three-way:
stock / r110_B / r110_E) and `compare_stock_payload.py`; DMEM banks
`dmem_stock.bin` / `dmem_payload_r110b.bin` are checked into the package.

## 3. Building a new payload variant

Base builder: `research/r111_step5_build.py` (READ-ONLY — do not modify;
it carries `R110B_POKES`, `CANARY_RES`, `build_variant()`, `gate_a()`,
`gate_b()` used by every variant). The R32x chain-family pattern:

1. Start from `handoff_ROP/TOOLS/emu/build_r110e.py` — it stages the
   teardown battery as 6 × (`mpopret $r15` + `csb_write`) pairs in **stock
   order**, restages the tail, and runs Gate A/B.
2. Layout laws (violating these = `__stack_chk_fail` → timeout):
   - tail slots at **+0x10/+0x14** (NOT +0x0C/+0x10 — the R32x-K bug);
   - each pair is 0x48 B: 16-register strip (r11=val @+0x10, r10=addr @+0x14,
     r2=0x55C, r1=4, r0=0, r15=CANARY_RES) + ret 0x8224 + next (0x30D0 ×5 →
     0xF6C);
   - expected final_sp delta vs r110_B = **0x1B0** (= 6 × 0x48);
   - `cauth_boundary` @0x7ee2 must match the baseline (Gate A).
3. Validate: `booterload_emu.py` run with your payload as sig memdesc →
   MAILBOX0=0x0, halt in `secure_teardown`; then `compare3.py` — battery
   census vs stock, `routed[0x8e18]`, final DMEM diff. Only after that is a
   box run allowed.

## 4. Misaligned-gadget rescan (mandatory after ANY booter change)

```powershell
python -X utf8 handoff_ROP/TOOLS/emu/binary_mpop_scan.py
```

Method: raw-byte scan of the booter binary — **every byte offset** attempts
an `fb <b1>` decode (`sel = b1 & 0xF` pop form 0–5, `rn = b1 >> 4`
destination register); report groups aligned (96, = disassembler, ceiling
$r8) vs misaligned (14, above ceiling) hits, with disassembly context.
Sanity anchors that must appear: `mpopret $r15` @0x30D0 (`fb f1`, tail of
`adc $r15,$r15,$r11` @0x30CF), the proven stack-eater expander @0x7934
(`fb 03 bc ec`). Rules:

- Misaligned gadgets are **position-dependent**: any byte shift in the image
  invalidates them — rescan and re-verify by EXECUTION in the emulator
  (decoding alone produced false positives in our runs).
- pc-pop convention for `mpopret $rN`: `regs[15-k] = D[sp+4k]`,
  `pc = D[sp+64]`, `sp += 68` — one staging block = one clean 16-GPR re-entry.

## 5. Hard rules (do not break)

1. The GSP image stays byte-identical (booter hash-checks it; one byte →
   abort 0x2). All patching happens in the signature blob.
2. conf=0 always means stock behavior; only Route-B boots flip it.
3. Box restore = cold plug, every session, no exceptions.
4. Evidence-first: every claim cites an artifact; log milestones via
   `research.r53_cmdlog.c.note(...)`.
5. `research/` and `handoff/` are read-only source-of-truth; new work goes to
   `tmp/` or new folders.
