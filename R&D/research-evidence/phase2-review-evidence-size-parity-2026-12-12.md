<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: detached approval evidence-size boundary, 2026-12-12

## Finding and correction

The Python binary approval validator applies `crypto._integer(size_bytes, 1, 1 << 40)`. Its maximum is **inclusive**, so a signed review-evidence metadata size of exactly 1 TiB is valid. The C host-only approval checker previously used `size >= (1ULL << 40)`, refusing that value. This was an admission-parity false refusal, not an unsafe acceptance or an authorization bypass.

The C condition in `kernel/170hx_xray_cib1_trust.c` now uses `size > (1ULL << 40)`. The adversarial differential in `tests/test_cib1_trust_binding.py` signs canonical statements at sizes `0`, `1`, `2^40−1`, `2^40`, and `2^40+1`, then checks Python and C decisions separately. Both accept exactly `1` through `2^40` and refuse both outer values. Each accepted C verdict still reports `execution_authorized = 0`.

This size is a declared property of review evidence. Neither model opens or hashes a 1 TiB file in this test. Cryptographically valid approval metadata remains insufficient for hardware execution.

## Verification

`python3 -m unittest -v tests.test_cib1_trust_binding tests.test_cib1_host_admission tests.test_cib1_trust_docs` passed **36 tests** on this host. The trust-binding test builds the C host library with `-std=c11 -O2 -Wall -Wextra -Werror -pedantic` and checks real Ed25519 signatures through its test callback.

Scope remains bounded: this differential covers the signed review-evidence size boundary and the existing host-only trust tests. It does not establish full Python/C grammar parity, protected trust storage, a trusted clock, physical device identity, or irreversible execution eligibility.
