<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Optional HBM and FP64 stress diagnostic

This independent XRAY diagnostic was motivated by the memory retention,
double-read, and FP64 group comparison tests introduced in
[portz3r0/pico-ga100vfi-console v2.1.0](https://github.com/portz3r0/pico-ga100vfi-console/tree/18d36920e896ccbff45aea7e720834c9bfede17f)
(`host/ga100vfi/stress.py`, MIT licensed). The CUDA worker and supervisor in
this project are new AGPL source. The upstream implementation and its authors
are credited for the test concepts; XRAY does not import or call upstream code.

The diagnostic is optional and separate from the fuse/glitch paths. It never
sets a power limit, clocks, firmware, InfoROM, MMIO or fuses. It uses CUDA and
`nvidia-smi` queries on one NVIDIA-driver-bound card. It holds XRAY's shared
`/run/lock/170hx-xray-live.lock` through compilation and the GPU workload;
independent tools that do not honor this lock remain outside its exclusion.

## Invocation

Set the intended power limit separately and verify it before starting. Use the
exact UUID and PCI BDF of one card. Close all other GPU programs and use a
headless session. One mode runs for the selected duration; `both` runs each
mode for that duration.

```bash
python3 diagnostics/xray_stress_optional.py \
  --mode both --bdf 0000:c1:00.0 \
  --uuid GPU-788e5a0c-7005-e34c-ecde-ca1469f29241 \
  --minutes 5 --power-limit-watts 150 \
  --acknowledge-exclusive \
  --output /secure/reports/card-c1-stress.json
```

The command compiles `diagnostics/xray_stress_optional.cu` locally with `nvcc`
for sm_80. A separately built executable requires both `--worker PATH` and
`--worker-sha256 DIGEST`. `--max-gib N` caps the memory allocation for a quick
test. Reports are newly created with mode `0600`; an existing report is never
overwritten. Ctrl-C terminates the child and writes a `cancelled` JSON report
with exit code 130.

## Qualification gates

The supervisor checks exact UUID/BDF agreement before and after compilation,
the CUDA worker checks the PCI BDF independently, and all sensor samples retain
the identity. It refuses an active display, GPU utilization above 1%, or any
other compute process, and checks for newly appearing compute processes while
the worker runs. These are **operator-attested exclusive use and instant PID
snapshots**; they cannot exclude a graphics user or a race between samples.
The observed power limit must match the requested value to
within 0.5 W before, throughout, and immediately after the test. The tool records power draw and
limit minimum, maximum, average, and every raw sample. It aborts on a missing
power or GPU/HBM temperature sensor, a failed query, limit drift, or core/HBM
temperature at the configured stop threshold (defaults: 85/95 °C).

The test captures corrected and uncorrected volatile ECC counters before and
after. Any increase fails. Both counters must be numeric to produce `pass`;
cards with unavailable ECC counters receive `completed_unqualified` even if
the memory and FP64 comparisons found no errors. At least two valid in-window
sensor samples and one completed pass of every selected mode are required.
Worker output is bounded to 64 KiB per JSON line, 20,000 events, 8 MiB stdout,
and 64 KiB stderr; excess output aborts the test. The supervisor also bounds
`nvcc` and `nvidia-smi` command output to 1 MiB. A supplied prebuilt worker is
identified by SHA-256 but its digest alone is not trusted review provenance;
such a run can finish only as `completed_unqualified`.

## What is measured

- **Memory:** allocate as much currently free HBM as possible while reserving
  384 MiB. Fill with address, block, and pass dependent patterns. Read each
  working block twice without rewriting between reads. Keep one block with its
  original pattern and check it on subsequent passes. Alternate inverted bits.
  The report gives allocated bytes and separate first-read, second-read, and
  retention mismatch counts.
- **FP64:** run repeated double-precision fused multiply-add operations across
  multiple CUDA blocks. Compare equal-lane results from the blocks, and report
  the number of differing outputs, groups, lanes, and completed passes.

This is a fault-finding diagnostic, not proof that all physical HBM cells or
individual SM IDs are healthy. Allocation covers currently available virtual
memory, and the FP64 comparison can miss a shared error reproduced by every
block. It does not exercise tensor, integer, or every floating-point operation,
does not inject ECC errors, and does not prove cold-boot retention or long-term
stability. It cannot certify hidden defective SMs. A passing result says only
that these specific allocated bytes and FP64 comparisons completed without an
observed mismatch at the recorded power and thermal envelope.

## Validation status

Offline parser, ownership, identity, thermal, power, ECC and worker-result
gates are covered by 13 tests in `tests/test_stress_optional.py`. As of 2026-12-31, the
CUDA source compiled successfully with CUDA 13.5 `nvcc` on `ai-ws`. It has
**not** been run on a GPU. The optional diagnostic remains experimental until
exact-card runs are retained with raw reports and independent review.
