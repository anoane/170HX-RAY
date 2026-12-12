<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 exact-kernel signature and trust probe — 2026-12-12

## Result

The running Debian `6.12.116+deb13-amd64` kernel exposes the generic
`crypto_sig` API, but an exact-name, hardware-inert allocation of its
`ed25519` provider returned **`-ENOENT` (`-2`)**. A kernel consumer of the
current Ed25519-signed `XRAYCIB1` approval format therefore has no verified
signature provider on this build. Admission must fail closed. No fallback to
ECDSA, a userspace verdict, or a caller-supplied key is equivalent to verifying
the existing exact signed bytes.

The probe did not access a GPU, PCI BAR, fuse controller, MMIO register, or
irreversible interface. Its temporary module was unloaded immediately after
the test. This is a capability result for this **running kernel**, not a claim
about all Linux versions or future modules.

## Reproducible observations

| Check on the running host | Observation | Meaning |
|---|---|---|
| `uname -r` | `6.12.116+deb13-amd64` | Exact build tested. |
| `/boot/config-$(uname -r)` | `CONFIG_CRYPTO_SIG=y`, `CONFIG_CRYPTO_SIG2=y`, `CONFIG_CRYPTO_ECDSA=y`; no `CONFIG_CRYPTO_ED25519` entry | Generic signature API and ECDSA exist. This does not establish Ed25519. |
| `Module.symvers` | GPL exports for `crypto_alloc_sig`, `crypto_sig_verify`, `crypto_sig_set_pubkey` | An out-of-tree GPL module can link to the generic API. |
| `/proc/crypto` | ECDSA NIST P-192/P-256/P-384/P-521 providers; no `ed25519`/`eddsa` entry | No registered Ed25519 provider observed before the probe. |
| Exact-name in-kernel probe | `crypto_alloc_sig("ed25519", 0, 0)` logged `errno=-2` | Runtime lookup, including normal algorithm autoload, did not find a provider. |
| Post-probe `lsmod` and log | `xray_ed25519_probe: unloaded` | Temporary test code was removed. |

The probe was compiled with the installed headers using
`make -C /lib/modules/$(uname -r)/build M=/tmp/xray-ed25519-probe-20261212 modules`.
It included `<crypto/sig.h>`, called only `crypto_alloc_sig`, logged its return
code, and freed the transform if allocation succeeded. `insmod` succeeded,
the lookup returned `-ENOENT`, and `rmmod` succeeded. The header is supplied
by the matching Debian `linux-headers-6.12.116+deb13-common` package; the
architecture-specific build directory points at that common header tree.
`CONFIG_CRYPTO_CURVE25519=m` is present, but X25519/Curve25519 key agreement is
not an Ed25519 signature provider.

The temporary test module's entire runtime path was:

```c
#include <linux/err.h>
#include <linux/init.h>
#include <linux/module.h>
#include <crypto/sig.h>

static int __init probe_init(void)
{
    struct crypto_sig *tfm = crypto_alloc_sig("ed25519", 0, 0);

    if (IS_ERR(tfm)) {
        pr_info("xray_ed25519_probe: alloc name=ed25519 errno=%ld\n",
                PTR_ERR(tfm));
        return 0;
    }
    pr_info("xray_ed25519_probe: alloc name=ed25519 succeeded\n");
    crypto_free_sig(tfm);
    return 0;
}

static void __exit probe_exit(void) {}
module_init(probe_init);
module_exit(probe_exit);
MODULE_LICENSE("GPL");
```

The temporary build used a one-line Kbuild file,
`obj-m += xray_ed25519_probe.o`. This code is diagnostic only and is not part
of XRAY's approval or execution path.

## Root, rollback, and clock observations

The host has `CONFIG_KEYS=y`, system and secondary trusted keyrings, the
platform keyring, and an efivarfs mount. It also has
`# CONFIG_MODULE_SIG_FORCE is not set` and reports kernel lockdown as
`[none] integrity confidentiality`. No `/dev/tpm0` device was present during
this probe. These observations do **not** establish a pinned XRAY root, a
trusted expiry clock, a persistent nonce/epoch floor, or a durable journal.
The mere presence of efivarfs or a keyring cannot provide the missing
provenance and rollback guarantees. No key contents or private material were
read or written.

The existing [`170hx_xray_otp.c`](../../kernel/170hx_xray_otp.c) loads sealed
capsule/signature bytes but treats approvals as opaque; its preflight,
execution, recovery, and attestation paths remain `-EOPNOTSUPP`. The
[`CIB1 approval model`](../../kernel/170hx_xray_cib1_trust.c) is explicitly
host-only and accepts its signature callback and expected trust facts from a
test harness. The [`trust-document model`](../../kernel/170hx_xray_trust_docs.c)
is likewise host-only. A successful offline model result cannot be promoted
to a kernel authorization verdict.

## Next implementation boundary

1. Select and independently qualify an **exact-byte Ed25519** kernel
   implementation/provider for this build, or define a separately signed new
   binary profile with a different algorithm and domain. Never reinterpret
   existing Ed25519 approvals as signatures under another algorithm.
2. Verify RFC 8032 known-answer and malformed-key/signature vectors in the
   kernel against the offline verifier. Preserve the exact signed preimage;
   do not hash it into an Ed25519ph or ECDSA digest by accident.
3. Provision a root through a separately reviewed boot/admin chain, and bind
   a protected, persistent epoch/nonce floor, qualified time source, and
   journal sink. The current module-loading and lockdown settings alone do
   not give the running host that chain.
4. Only then link an independently validated CIB1 parser and detached approval
   verifier into a **non-executing admission path**. Keep the current
   `-EOPNOTSUPP` execution gates until ownership, electrical qualification,
   durable attempt reservation, and physical recovery tests are established.

This narrows the earlier
[`6.12 API audit`](phase2-linux-kernel-trust-api-audit-2026-12-10.md): its
upstream-source inference about Ed25519 is now confirmed by an exact-build
runtime lookup on the tested host. It does not resolve any trust-storage or
physical execution gate.
