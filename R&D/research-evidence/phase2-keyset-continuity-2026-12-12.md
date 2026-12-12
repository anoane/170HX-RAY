<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: caller-retained keyset continuity, 12 December 2026

## Finding and bounded fix

The Python `trust-status` and native v1/v2 approval checks previously accepted
only a minimum previously seen **epoch**. Given a separately supplied new root
pin, a different keyset at the same epoch could still produce trust-status
`PASS` and v1 authorization `PASS`. The epoch floor detects a lower epoch, but
cannot detect replacement within one epoch. A digest backlink alone can also
join keysets from different trust domains. This is a caller-facts gap in an
offline verifier, not proof of a live authorization bypass.

The optional continuity check in [xray_crypto.py](../../xray_crypto.py) now
requires these three independently retained facts together:

| Fact | Purpose |
|---|---|
| Prior keyset epoch | Exact replay or one-epoch advance; skipped epochs require each intermediate snapshot |
| SHA-256 of the exact prior canonical keyset bytes | Refuse a different keyset at the same epoch; require the new keyset's immediate `previous_keyset_sha256` backlink |
| Prior trust domain | Refuse cross-domain chaining even when a digest backlink is present |

Partial facts fail closed. Native v1 `trust-status` and `verify` expose
`--retained-keyset-epoch`, `--retained-keyset-sha256` and
`--retained-trust-domain`; the v1 and v2 Python verifier APIs take the
corresponding optional arguments. The preexisting `--minimum-seen-epoch`
remains an independent floor and does not replace the exact retained facts.
Python trust root/keyset epochs are now bounded to unsigned 64-bit values,
matching the host parser's integer domain. The diagnostic trust-status output
adds `retained_keyset_continuity_checked` and keeps
`root_transition_verified=false`.

## Reproduction and tests

The regression builds ephemeral test keys, a valid author/reviewer pair and a
canonical epoch-3 keyset, changes only the keyset expiry while preserving the
epoch, and supplies a matching replacement root and root pin. Before the new
retained-fact check, the epoch-floor-only status and v1 authorization both
return `PASS`. With the retained epoch/digest/domain, status and authorization
return `FAIL` while both signatures remain valid. Separate cases cover exact
replay, a correct one-step backlink, a wrong backlink, a skipped epoch, missing
facts, a trust-domain change, out-of-range epoch and the CLI exit status.

The new [test file](../../tests/test_phase2_trust_continuity.py) has eight
focused cases. The final targeted command was:

```sh
python3 -m unittest -q tests.test_phase2_trust_continuity \
  tests.test_native_plan_v2 tests.test_native_plan_auth \
  tests.test_cib1_trust_rotation_host
```

It ran **45 tests, all passing**. Ruff `E,F` passed on the new test file and
Ruff `F` passed on the three touched Python modules. `compileall` passed. Full
Ruff with the repository's broad rule set still reports preexisting style
findings in these modules; this change did not rewrite unrelated code.

## Remaining boundary

The prior epoch, exact digest, domain, new root pin and clock still come from
the caller. XRAY does not prove that the caller retained them durably or
independently, and this check does not authenticate a root handoff or a new
root's authority. The host-only C rotation model likewise reports only
keyset continuity. No live kernel trust consumer, trusted time, durable
rollback store or OTP eligibility result was added. Both v1 and v2 offline
verifiers keep `execution_authorized=false`; the test key generation is local
to the synthetic test process and places no signing key on a GPU host.
