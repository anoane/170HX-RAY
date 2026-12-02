# GA100 textual-disassembly register miner evidence freeze

This directory is a self-contained, read-only reproduction bundle for the
2026-11-23 GA100 register-address mining pass.  Nothing in the bundle executes
GPU firmware or touches a GPU.

## Reproduce

From this directory:

```sh
python3 reproducer/tools/ga100_disassembly_register_miner.py \
  inputs/cmp1585-fwsec.fuc5.dis \
  inputs/cmp1585-ls-ude.fuc5.dis \
  inputs/g_c85b6_ga100_riscv.objdump \
  --output reproduced-results.json

(cd reproducer && \
  python3 -m unittest tools.tests.test_ga100_disassembly_register_miner -v)
```

The native miner records resolved input paths, so a byte-for-byte comparison of
`results.json` and `reproduced-results.json` is expected only when the checkout
has the same absolute path.  Input hashes, finding content, classification
counts, offsets and totals are location independent.

## Frozen contents

- `inputs/cmp1585-fwsec.fuc5.dis`: target CMP 1585 decrypted FWSEC Falcon
  disassembly;
- `inputs/cmp1585-ls-ude.fuc5.dis`: target CMP 1585 descriptor-bounded LS-UDE
  Falcon disassembly;
- `inputs/g_c85b6_ga100_riscv.objdump`: symbol-rich development/integration PMU
  RISC-V disassembly, **not** asserted to be the production PMU image;
- `results.json`: native `ga100-disassembly-register-miner-v1` output;
- `reproducer/`: exact miner and focused tests used for this freeze;
- `test-output.txt` and `bundled-test-output.txt`: 20/20 passing test runs from
  the repository and the copied reproducer respectively; and
- `SHA256SUMS`: integrity ledger for every other retained file in this bundle.

## Interpretation boundary

The result proves textual instruction forms and bounded local dataflow.  A
reported address does not by itself prove field semantics, production-stage
execution, runtime reachability, reset behavior or electrical safety.  Direct
Falcon literals near an unknown call remain candidates; range sentinels and
membership comparisons remain non-dereferences; the lone `0x20830e` quarter
literal remains unproved; and three RISC-V reconstructions whose address
register is clobbered before a recognized consumer are not promoted into reads.

The detailed interpretation is in
[`../ga100-disassembly-register-miner-evidence-2026-11-23.md`](../ga100-disassembly-register-miner-evidence-2026-11-23.md).
