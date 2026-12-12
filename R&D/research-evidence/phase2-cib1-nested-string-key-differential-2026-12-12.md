<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 CIB1 nested string/key differential — 2026-12-12

## Scope and reproducibility

After the [NUL-key correction](phase2-cib1-nul-key-parity-2026-12-12.md),
[`tests/test_phase2_parity_nested_strings.py`](../../tests/test_phase2_parity_nested_strings.py)
ran a deterministic, hardware-inert Python/C admission differential with
seed `0x170C1B`. It held the typed MAIN/RIR images fixed and reconstructed the
canonical source-JSON digest, fixed-core digest and outer-envelope digest for
every mutation. The test compiled only the unlinked C parser. The audited
`kernel/170hx_xray_cib1.c` SHA-256 was
`49ffbc061ed8b5777df3481c21ed615e97380c893c7353e8e54fc9b129ce2ddd`.

Each of the five typed kinds — FF append, FPF columns, IFF prefix, IFF
retarget and IFF empty initialization — received the same 167 cases:

- 84 combinations of 14 ASCII edge keys and six string values, including
  quote, backslash, controls, DEL, Unicode and a 4,096-byte value;
- 75 seeded maps with 1, 2, 3, 7, 32, 63 or 64 keys and mixed UTF-8 values;
- four map-structure boundaries: empty map, nested value at wire depth 20,
  prefix-related keys and a 64-key map;
- four paired expected-identity maps: two semantic matches, and two deliberate
  key/value mismatches.

Total: **835 fully rehashed artifacts**. Python and C both accepted 825 and
both refused 10; there were **zero verdict disagreements**. The wider
uncommitted discovery sweep also saw 2,370 matching accepts, but the committed
835-case test is the reproducible evidence for this note.

```text
python3 -m unittest -v tests.test_phase2_parity_nested_strings
Ran 1 test in 11.207s — OK (835 five-kind subcases)
```

This is finite negative evidence for the selected nested string/key language.
It does not prove complete Python-v3/C parity, authorization, feature
correctness, physical eligibility or safe execution. It does not cover every
possible UTF-8 sequence, parser depth, map shape or trust input.
