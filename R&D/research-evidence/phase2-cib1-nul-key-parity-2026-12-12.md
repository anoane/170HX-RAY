<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 CIB1 NUL-key admission parity — 2026-12-12

## Finding and correction

The XRAYCIB1 Python codec previously accepted a NUL byte inside an ASCII map
key. Its C structural scanner already refused that wire form at
[`kernel/170hx_xray_cib1.c:202`](../../kernel/170hx_xray_cib1.c). The mismatch
was reproducible with a complete FF cold intent whose
`target.card.availability` map contained the key `"a\u0000b"`: Python
`encode_binary_intent()` and `decode_binary_intent()` accepted the artifact,
while the unlinked C parser returned refusal. All source-JSON, fixed-core and
outer-envelope SHA-256 values were correct; this was a grammar disagreement,
not an integrity failure.

[`xray_cold_intent_binary_v1.py:104`](../../xray_cold_intent_binary_v1.py)
now refuses NUL-containing map keys during encoding, and
[`xray_cold_intent_binary_v1.py:173`](../../xray_cold_intent_binary_v1.py)
independently refuses them while reading. No C parser or hardware-facing code
changed for this correction. The C parser SHA-256 at this audit was
`49ffbc061ed8b5777df3481c21ed615e97380c893c7353e8e54fc9b129ce2ddd`.

## Bounded regression

[`tests/test_phase2_parity_nul_map_keys.py`](../../tests/test_phase2_parity_nul_map_keys.py)
constructs one valid artifact for each of the five typed MAIN kinds: FF append,
FPF columns, IFF prefix, IFF retarget and IFF empty initialization. For each,
it changes a same-length nested map key to contain NUL and independently
rebuilds the source digest, fixed-core digest and outer-envelope digest.
It asserts that the Python encoder, Python decoder and C structural parser all
refuse the altered artifact. The test invokes only the unlinked C host parser;
it performs no GPU access, MMIO or OTP action.

Command and result:

```text
python3 -m unittest -v tests.test_phase2_parity_nul_map_keys
Ran 1 test in 0.577s — OK (five typed subcases)
```

This closes one specific false Python accept. It does **not** establish full
Python-v3/C semantic equivalence, trusted plan admission, physical correctness
or authority to execute. The standalone v3 JSON language may accept keys that
the bounded CIB1 binary wire language refuses; callers must use the CIB1
encoder/decoder when making a CIB1 compatibility claim.
