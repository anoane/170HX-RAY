# 170HX-RAY helper 3.5.0 build evidence — 2026-11-23

This directory records a build-only validation of the exact current helper
source against the running `ai-ws` kernel. The modules were **not loaded** and
no GPU or driver state was changed.

Environment:

- kernel: `6.12.116+deb13-amd64`;
- headers: `/lib/modules/6.12.116+deb13-amd64/build`;
- source SHA-256:
  `3ccf760f231228af22cdc0c566ab2941a440c8fd22462b1c803cfcd140276338`;
- UAPI SHA-256:
  `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74`;
- normal and sanitized kernel/UAPI sources: byte-identical.

Successful matrices:

1. GCC, `W=1`, `KCFLAGS=-Werror`;
2. GCC plus sparse, `W=1 C=2 CHECK=sparse KCFLAGS=-Werror`;
3. Clang/LLVM, `LLVM=1 W=1 KCFLAGS=-Werror`.

Both retained modules report `version=3.5.0`, the no-programming-surface
description, and the expected kernel vermagic. The source adds `READ_ONCE()`
around the informational runtime-PM status sample identified by the concurrency
audit; it does not change ABI 5.

Runtime sanitizer boundary:

- `CONFIG_KASAN` and `CONFIG_KCSAN`: not set;
- `CONFIG_PROVE_LOCKING`: not set;
- lockdep support exists, but runtime lock proving is not enabled;
- `CONFIG_KFENCE=y`, but `CONFIG_KFENCE_SAMPLE_INTERVAL=0` on this boot.

Therefore compiler/sparse validation of source 3.5.0 is GO. KASAN, KCSAN,
lockdep, and runtime loading/stress of this exact new build remain NOT RUN; a
different instrumented kernel boot is required. Historical runtime stress of
the preceding ABI-5 helper remains separate evidence and must not be relabeled
as an exact-source 3.5.0 sanitizer run.
