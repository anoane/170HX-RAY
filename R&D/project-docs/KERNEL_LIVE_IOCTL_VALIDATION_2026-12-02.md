<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Hardware-inert live ioctl validation — 2026-12-02

This record closes one narrowly defined software gate: the optional sealed
contract module was actually loaded in an isolated QEMU guest, and a real
userspace process exercised its misc-device ioctls with two immutable sealed
memfds. It does **not** validate a GPU, PCI ownership, a BAR mapping, a glitch,
an electrical interlock, a persistent journal, or any irreversible operation.

## Environment

- QEMU machine: AArch64 `virt`, with no GPU or PCI device passed through.
- Guest kernel: Debian `6.12.118+deb13-arm64`.
- Module build: `W=1 KCFLAGS=-Werror` against the matching kernel headers.
- Test program: statically linked `kernel/170hx_xray_otp_live_ioctl_test.c`.
- Initramfs harness: `kernel/170hx_xray_otp_live_init.sh`.
- Linux formatting policy: upstream v6.12 `.clang-format`, SHA-256
  `32679a26a81ca0346045382f17c1e3af78922cc7f09ae0a65914a5958f55da44`.

The loaded module was an unsigned out-of-tree test module, so the guest's
expected taint message is not a qualification warning that was silently
discarded. The guest was disposable and had no GPU.

The exact rerun after the final probe hardening used these SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| Contract module as built for this guest | `3957943293cf87526f7e9c742393b105bb23b5720c7305caf417f8d0b92e8ab3` |
| Static live probe | `7d1cae9b738bf52e767cb213833acb634125631409d9a8c9e9998ad2257ddce3` |
| Synthetic capsule | `d4187da1b01dd4e1196f915af32b0eb9a0090b00b4d30beda587c2a29040c0bb` |
| Opaque synthetic signature bundle | `9d289d91483dd17c534a2e640a45054142ff22a0dd70514f65fdf2893b94b6e8` |
| Initramfs | `7653528d8d38ec828660a1e7a758e749a59e4478dba417d789a8796eb860835d` |
| Debian guest kernel image | `d6d5c19445b61a820fa1718ded62d4139d0b25cb8716f6ecbbaa548023fd2053` |

The capsule and signature object were synthetic parser fixtures. The module
intentionally treats the signature bytes as opaque, so their admission is not
a cryptographic-validity or authorization result.

## Assertions exercised through the live device

The probe checked all of the following against
`/dev/170hx_xray_otp_contract`:

1. `GET_CAPS` advertised exactly the contract-only, sealed-memfd and typed-plane
   capabilities, with no execution, kernel-Ed25519 or persistent-journal bit.
2. Every plane remained below `execution-eligible` and
   `physically-validated`.
3. `QUERY` rejected a mismatched ABI with `EPROTO` and nonzero reserved data
   with `EINVAL`, before returning the initial `EMPTY` state with no verdict,
   poison or consumed attempt for a valid request.
4. A wrong caller-supplied capsule digest failed with `EBADMSG` and did not
   change state.
5. A valid capsule and a distinct opaque signature object, each copied from a
   fully sealed memfd, passed the strict size/hash/capsule parser and moved the
   session only to `CAPSULE_LOADED`.
6. `QUERY` returned the bound capsule digest and no authority verdict.
7. A second load failed with `EALREADY`.
8. Nonzero reserved data for `PREFLIGHT`, `EXEC_GROUP` and attestation export
   failed with `EINVAL`; their valid forms, recovery-capsule load and every
   other unavailable progress operation failed with `EOPNOTSUPP`. A final
   `QUERY` proved state and authority remained unchanged.
9. Module unload succeeded after the test.

The guest emitted the JSON and pass sentinel below; the host wrapper emitted
the final validation line:

```text
{"schema":"170hx-xray-otp-live-ioctl-test-v1","capsule_loaded":true,"verdict_bits":0,"preflight_supported":false,"recovery_supported":false,"attestation_supported":false,"execution_supported":false,"hardware_access_performed":false}
XRAY_OTP_LIVE_IOCTL_PASS
XRAY_QEMU_VALIDATION kernel=6.12.118+deb13-arm64 status=PASS
```

## Reproduction interface

The host side of the probe can be built with:

```sh
make -C kernel otp-live-ioctl-probe
```

With the optional module already loaded on a compatible disposable guest and
with a valid capsule/signature pair, the Makefile wrapper is:

```sh
make -C kernel otp-live-ioctl-test \
  OTP_LIVE_DEVICE=/dev/170hx_xray_otp_contract \
  OTP_LIVE_CAPSULE=/path/to/capsule.xrayotp \
  OTP_LIVE_CAPSULE_SHA256="$(sha256sum /path/to/capsule.xrayotp | cut -d' ' -f1)" \
  OTP_LIVE_SIGNATURES=/path/to/signatures.opaque \
  OTP_LIVE_SIGNATURES_SHA256="$(sha256sum /path/to/signatures.opaque | cut -d' ' -f1)"
```

The initramfs harness expects the module at
`/lib/modules/xray/170hx_xray_otp_contract.ko`, the probe at
`/bin/170hx_xray_otp_live_ioctl_test`, and input artifacts under
`/artifacts/`. It deliberately loads no XRAY GPU observation module.

## What remains open

This closes only the module-loaded misc-device/memfd/parser integration gate.
The following remain unimplemented or unvalidated:

- detached-signature and trust-policy verification in kernel;
- a real PCI owner, hotplug/AER/reset/runtime-PM ownership and BAR lifecycle;
- a durable rollback-resistant journal and poison recovery;
- any preflight, recovery, attestation or execution transition;
- KASAN/KCSAN/lockdep/syzkaller stress of a future executable design;
- measured electrical programming, transaction-boundary power-loss tests,
  plane-specific cold recovery and independent physical reproduction.

The successful live ioctl test therefore supplies no glitch, SW-IFF or OTP
execution authority.
