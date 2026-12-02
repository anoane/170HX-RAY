# 170HX-XRAY 4.0.0 Linux helper build validation

Date: 2026-11-23 (Europe/Rome)  
Target: `ai-ws`, Linux `6.12.116+deb13-amd64`

## Result

**PASS** for an exact-source, hardware-inert out-of-tree build and host ABI
validation. The module was compiled but never loaded. No GPU device, BAR,
driver binding, runtime-power state, GPIO, fuse controller, or reboot was
accessed by this validation.

The build completed `CC`, `MODPOST`, module `LD`, and BTF generation against
the installed `6.12.116+deb13-amd64` headers. The separate OTP state-machine
host oracle also passed with its hardware backend absent.

## Exact source parity

Local and remote pre-build SHA-256 values matched for every transferred source:

| File | SHA-256 |
|---|---|
| `Makefile` | `45588e4240206983352216c8a1ed1df87020ffff1681164e268980fdef0af759` |
| `Makefile.otp-spec` | `6a95b4053b163b623875a15de5d07d824a0bd38a902c95addbdb3fd9e18ac610` |
| `170hx_xray.c` | `9d33d4915786676f331f51e30229f52386f53989c6af4fc7a0025e6738c1b314` |
| `170hx_xray_uapi.h` | `2ea8dea08118d2c03ff086965519051e527a0ddcd5ad5355bac354b917f840f1` |
| `170hx_xray_uapi_abi_test.c` | `f3f677bfbcd71c992320a9bea7056b972d8c87b1ea02b5a44ed4ccfa3ff33f0f` |
| `170hx_xray_otp_spec.h` | `333d9d8df66af3b519b21d2b28daf2cf403a165ff1828a47e6cead3f5308706c` |
| `170hx_xray_otp_spec_test.c` | `1326981dd0b2c2c0e7ac3cdb5eee3a145ef556bed7fabcbdbdaf5fb8130a2ce8` |

## ABI 6 oracle

The LP64 host oracle compiled with `-std=c11 -Wall -Wextra -Werror` and
reported:

```text
170hx_xray ABI 6 LP64 layout and ioctl encodings: PASS
```

Its compile-time assertions bind:

- ioctl magic `X` (`0x58`), deliberately distinct from the retired ABI-5
  helper;
- `XRAY_IOC_INFO = 0x85a05801`;
- `XRAY_IOC_READ32 = 0xc0305802`;
- `XRAY_IOC_DUMP = 0xd0e05803`;
- `XRAY_IOC_LAST = 0xd0e05804`;
- structure sizes `32/88/1440/48/64/4320` bytes for identity, card-info,
  info, reg32, controller snapshot, and dump; and
- critical offsets `info.cards=32`, `reg32.offset=40`, `dump.entry=96`, and
  `dump.words=224`.

## Module metadata

`/sbin/modinfo` and `file` reported:

| Property | Value |
|---|---|
| module version | `4.0.0` |
| vermagic | `6.12.116+deb13-amd64 SMP preempt mod_unload modversions` |
| description | `Bounded GA100 FF/RIR observation helper; no programming surface` |
| built `.ko` SHA-256 | `e983c2c5bd97f3b660de13d6fb92f452fbf96b069da580466b07696c0960b3e4` |
| object type | ELF 64-bit x86-64 relocatable, debug info present, not stripped |
| module loaded after build | `no` |

The separately compiled fault-injection-enabled OTP specification printed:

```text
170hx_xray_otp_spec_test: PASS (hardware backend absent)
```

## Cleanup and boundary

The unique remote build directory
`/tmp/170hx-xray-4.0.0-build.NquHQS` was deleted after metadata collection and
its absence was verified. This establishes source parity, Linux buildability,
ABI layout/encoding consistency, module identity, and the inert host oracle.
It does **not** establish a live helper load, GPU transaction, dynamic
KASAN/KCSAN/lockdep result, held-glitch behavior, OTP electrical safety, cold
persistence, converted-device behavior, or post-unlock stability.
