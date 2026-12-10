<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Host-only CIB1 detached-approval binding intersection

Observed 2026-12-10 19:10 UTC. The model in
[`kernel/170hx_xray_cib1_trust.c`](../../kernel/170hx_xray_cib1_trust.c)
is guarded by `XRAY_CIB1_TRUST_HOST_TEST` and cannot link into a hardware
module. It has no ioctl, card access, policy provisioning or authorization
output. Its C source SHA-256 is
`640e8d6f0cdbfa3ead8467bd9c29980a7c76938f42599d5c9175c03075d518d1`.

The model accepts a deliberately narrow unescaped-ASCII canonical detached
approval subset. It binds the exact binary hash/size, source-intent digest,
policy, campaign, epoch, transaction kind, two roles and distinct key/principal
identities. A supplied Ed25519 callback checks the binary-domain signing
preimage. The model checks interval, epoch and revocation facts against a
caller-supplied snapshot; both approval orders are accepted. It clears its
result on failure and always reports `execution_authorized=0`.

[Nine focused C/Python tests](../../tests/test_cib1_trust_binding.py) passed:
signed FF, FPF, IFF-prefix, IFF-retarget and IFF-empty fixtures; reversed
roles; forged signatures; duplicate signer; ten independently re-signed but
misbound statements; sampled byte corruption; missing key, expired/revoked
facts, epoch rollback and noncanonical envelope refusals. An independent
audit found that the first C model omitted the signed intent's not-before
time; it accepted a fully signed future-validity intent that Python refused.
The host model now requires `intent_not_before_utc <= now` and a regression
checks both sides reject that exact signed case. A separate differential
uses the same signed approvals with a newly pinned trust root/keyset to show
both models reject a revocation before or exactly at verification time and
accept one that becomes effective later. A host sanitizer
harness passed 1,025 malformed-length probes under ASan/UBSan. The C build
passed `-Wall -Wextra -Werror -pedantic`, Cppcheck, Clang static analysis and
the pinned Linux v6.12 formatting policy. Inline fixed-size digest and public
key arrays prevent a short caller buffer from being read as 32 bytes.

The caller supplies the expected binary and every root/key/time/epoch fact.
The model does not parse a trusted root/keyset, independently derive expected
facts from the CIB1 document, verify persistent rollback or trusted time,
bind same-die captures, or join the live OTP module. A valid signature here
does not establish semantic correctness, eligibility or physical safety.
