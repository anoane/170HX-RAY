<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: C/Python XRAYCIB1 outer scalar-edge parity

This is a finite **host-only** differential on the selected outer-v3 fields
of all five typed MAIN transaction kinds: FF append, FPF columns, IFF prefix,
IFF retarget and IFF empty initialization. No device, controller, adapter,
volatile write or OTP path was called. The C program is the unlinked
`XRAY_CIB1_HOST_TEST` parser, not a trusted kernel consumer.

## Construction and result

`tests/test_cib1_outer_scalar_edges.py` starts from one Python-valid complete
512-word MAIN/eight-word RIR binary cold intent per kind. For each edit it
rebuilds the typed document, source-intent SHA-256 in the fixed core, fixed-core
SHA-256 and outer payload SHA-256. It then independently compares the C host
parser verdict to `decode_binary_intent()`. No invalid case can be dismissed
as a stale enclosing hash.

The numeric corpus mutates every integer leaf outside `planes` and
`transaction` to selected edges: `0`, `1`, `2`, `255`, `256`, `299`, `300`,
`301`, `512`, `1024`, `2^31−1`, `2^31`, `2^32−1`, `2^32`, and `2^63−1`.
It covers limits and representable high-bit values without changing the
physical image or transaction grammar. The text corpus substitutes control
characters, DEL, U+0080, BMP and supplementary Unicode, U+2028, combining
characters, quotes, backslashes, tabs and newlines in six independent
outer-string locations. This exercises the C stream hash's reconstruction
of Python's `ensure_ascii=True` canonical JSON, including surrogate pairs.

| Class | Cases | C/Python both accept | C/Python both reject | Disagreements |
|---|---:|---:|---:|---:|
| Numeric boundaries, five kinds | 1,605 | 800 | 805 | 0 |
| UTF-8/control strings, five kinds | 390 | 390 | 0 | 0 |
| **Total** | **1,995** | **1,190** | **805** | **0** |

The focused test passed on Python 3.15.3 and 3.9.6 with strict C11 warnings
enabled. Ruff critical and format, Pylint errors-only and Bandit high-severity
checks passed on the new test file. Its code SHA-256 is
`e1800ec8eb453de5cc4e56fbffd2285236e3d4d93dc6a535547e77307f396f72`;
the C parser SHA-256 was
`49ffbc061ed8b5777df3481c21ed615e97380c893c7353e8e54fc9b129ce2ddd`.

Run the bounded differential with:

```sh
python3 -B -m unittest -q tests.test_cib1_outer_scalar_edges
```

## Interpretation

Zero disagreements in these 1,995 chosen cases closes this **measured
outer-scalar corpus only**. It does not prove complete v3 semantic parity,
physical image provenance, a real held `2080` state, key trust, rollback
resistance, electrical qualification or authorization. The current kernel
module still refuses progress with `EOPNOTSUPP`, and irreversible execution
remains **NO-GO**.
