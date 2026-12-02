# 170HX-RAY 3.7.0 Linux build validation

Date: `2026-11-23T18:45:15Z`

This was an isolated, compile-only validation on `ai-ws`. The source was copied to the unique temporary directory `/tmp/170hx-ray-3.7.0-build.MWpV3f/kernel`. No module was loaded, no GPU register or device was accessed, no driver was unbound, and the host was not rebooted. A final `lsmod` query returned no loaded `170hx_ray` module.

## Build host

- Kernel: `6.12.116+deb13-amd64`
- Headers: `/lib/modules/6.12.116+deb13-amd64/build` present
- Architecture: `x86_64`

## Commands and result

The copied tree was built with:

```text
make -j2 all
make abi-test
```

The kernel build completed all `CC`, `MODPOST`, `LD`, and `BTF` stages and emitted `170hx_ray.ko`. The host-side ABI test reported:

```text
170hx_ray ABI 5 LP64 layout and ioctl encodings: PASS
```

The module is an ELF64 little-endian x86-64 relocatable object with debug information. Its embedded metadata is:

```text
version=3.7.0
vermagic=6.12.116+deb13-amd64 SMP preempt mod_unload modversions
license=GPL
description=Bounded GA100 FF/RIR observation helper; no programming surface
```

`modinfo` was not installed on the build host, so the same metadata was read directly from the built ELF strings. This does not affect the successful compile or ABI result.

## Identity checks

The copied remote inputs matched the local package byte for byte:

| File | SHA-256 |
|---|---|
| `kernel/170hx_ray.c` | `929eeb41f62747bfd6f7da834d1a8904e2938bbd7afdfe7aee72e3ae99bb2876` |
| `kernel/170hx_ray_uapi.h` | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| `kernel/170hx_ray_otp_spec.h` | `b77ade9530a8f84c80a182bbb4f74adcf8b61abbd2171c106d27aeff57531d97` |
| Built `170hx_ray.ko` | `656e84160a2ca755f3f614e46fa644c34d14f274083f253811dc63c318e99b86` |

## What this establishes

This validates that the exact RAY 3.7.0 source builds against the current `ai-ws` Debian kernel headers and that ABI 5 has the expected LP64 layouts and ioctl encodings. It does not establish load-time behavior, live device binding, concurrency safety, a glitched-state capture, or any OTP programming behavior.
