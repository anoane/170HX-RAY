# XRAY 4.0.0 CUDA diagnostics compile validation

Date: 2026-11-23 (Europe/Rome)  
Target: `ai-ws`, Linux `6.12.116+deb13-amd64`

## Result

**PASS** for a compile-only validation of the exact current
`diagnostics/ga100_diag.cu` source. The produced executable was never run, no
CUDA context was created, and no GPU, BAR, driver binding, fuse controller,
storage target, or reboot was touched.

The local research and sanitized sources were byte-identical, and the copied
remote source retained SHA-256
`91bb7fd9b415f92e07dfacccb9f5da60e98f88ef6115cfd7d12e0243637b6fd6`.

## Toolchain and command

The compiler was NVIDIA CUDA 13.5, `nvcc` `V13.5.37`, build
`cuda_13.5.r13.5/compiler.39125733_0`. The exact build shape used by the XRAY
orchestrator was replayed:

```text
/usr/local/cuda/bin/nvcc -O3 -std=c++14 \
  -gencode arch=compute_80,code=sm_80 \
  -Xcompiler -pthread ga100_diag.cu -lnvidia-ml -o ga100_diag
```

Compilation succeeded. The resulting temporary ELF SHA-256 was
`9ca84f4af935b19bd7378425db75f7db40455effe621ad0a8d03fd9c913bb305`.
The only diagnostic was CUDA 13.5's deprecation warning for
`nvmlDeviceGetTemperature`; it was not a compile failure.

## Hardened boundary covered

The compiled source rejects non-positive or non-finite CUDA-event and
host-staged timing denominators before calculating or printing latency/GB/s.
Bandwidth verification uses an immutable source, re-poisons the destination
after warmup, times only repeated source-to-destination copies, and scans the
complete destination outside the timed region. Bidirectional P2P uses the
correct destination-to-source capability direction, explicit cross-device
source initialization synchronization, independent forward/reverse patterns,
and independently poisoned destinations for both direct and pinned-host staged
paths. The Python orchestrator independently rejects duplicate JSON keys and
`NaN`/`Infinity`, validates component schemas and aggregate status, bounds
sizes/iterations, and refuses to emit non-finite report values.

This build proves source/toolchain compatibility only. It does not establish
runtime bandwidth, P2P, GDS, media-engine availability, unlocked topology,
thermal stability, or post-conversion behavior.

## Cleanup

The remote temporary directory
`/tmp/170hx-xray-compile.qMq5OW` and its source/binary copies were removed, and
absence was verified after the build.

A separate runtime replay of these exact source bytes completed against all
four cards; see
[`170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/README.md`](170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/README.md).
