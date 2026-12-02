# XRAY 4.2.0 per-dtype storage telemetry on four CMP 170HX cards

Capture date: 2026-11-24 (Europe/Rome)  
Host: `ai-ws`, Debian 13, Linux `6.12.116+deb13-amd64`  
Driver: `615.71.09`; CUDA compiler: `13.5.37`

## Result

The CUDA bandwidth contract is now `170hx-xray-cuda-bandwidth-v3`. Every one
of the fourteen typed storage-copy results owns a separate NVML sampling window
instead of inheriting one run-wide average. The document retains a root
aggregate formed only from those fourteen windows.

The measured types are FP16, BF16, FP32, FP64, packed INT4/UINT4, and native
INT8/UINT8, INT16/UINT16, INT32/UINT32 and INT64/UINT64. Every card/type pair
passed the poisoned-destination full-buffer scan: 56/56 verified results.
Packed INT4/UINT4 means two logical nibbles per physical byte. These are typed
load/store storage rates, not integer ALU or Tensor Core TOPS.

The run used a 512-MiB buffer and 50 measured copies per type. Representative
signed/floating results in decimal GB/s, counting one read plus one write, are:

| BDF | FP16 | BF16 | FP32 | FP64 | INT4 | INT8 | INT16 | INT32 | INT64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 853.611186 | 838.150003 | 1242.800945 | 1494.294085 | 486.181135 | 486.203676 | 848.966903 | 1243.714823 | 1500.065746 |
| `0000:41:00.0` | 857.730892 | 842.026804 | 1245.753888 | 1494.507035 | 489.385045 | 489.293713 | 854.111822 | 1245.901998 | 1500.022898 |
| `0000:82:00.0` | 849.186916 | 834.335346 | 1241.270871 | 1494.251408 | 483.179128 | 483.406331 | 845.598536 | 1241.506072 | 1500.151610 |
| `0000:C1:00.0` | 838.444906 | 824.455883 | 1234.054410 | 1493.145015 | 475.976387 | 475.985048 | 836.358387 | 1234.286776 | 1498.865004 |

The JSON retains the unsigned rates and, for every dtype, the exact sample
count and valid/failure counts plus average/maximum power, SM clock, memory
clock, temperature, GPU utilization and memory utilization. Observed coverage:

| BDF | total samples | samples/type | average-power floor | observed power maximum | temperature span | SM-clock span |
|---|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 99 | 4–11 | 61.325 W | 64.533 W | 36–38 °C | 1485 MHz |
| `0000:41:00.0` | 99 | 4–11 | 71.425 W | 77.607 W | 39–41 °C | 1500 MHz |
| `0000:82:00.0` | 101 | 4–12 | 61.410 W | 164.103 W | 35–38 °C | 1470 MHz |
| `0000:C1:00.0` | 103 | 4–12 | 56.878 W | 154.439 W | 34–37 °C | 1440 MHz |

Those telemetry values are NVML observations bracketing each CUDA event
window. NVML update cadence and averaging mean they are not oscilloscope-grade
instantaneous electrical measurements. The four cards were intentionally run
concurrently, so this record represents that simultaneous workload, not an
isolated single-card power comparison.

A final all-four replay through diagnostics orchestrator 1.5.0 is retained as
`orchestrator-bandwidth-all-four.json` (SHA-256
`476307aa78c4f08fa19f3e1403a76562b6c2bc0183c666b7e40f8a74ffd94b2e`).
It used the same 512-MiB/50-iteration request and the binary identified below.
All four components passed the independent bandwidth-v3 validator with empty
validation-error arrays, all 56 results verified, exact BDF-to-CUDA mapping,
100/100/102/104 per-dtype-window samples, and verified temporary-work cleanup.
This replay is a validator/contract check; the four standalone simultaneous
runs remain the measurements tabulated above.

Each result names its scope `per-dtype-bracketing-window` and identifies the
temperature source as `nvml-temperature-gpu`. The root sampling span is marked
as a synthetic sum of disjoint dtype sample spans; it is not wall-clock campaign
duration and is never interpreted as one continuous sampling interval.

## Identity and cleanup

- source SHA-256:
  `9e319d95fe4e3674f34d05af2a3a0272c7d4ba6819f3d0b3b90f221f66fcae5b`;
- remote binary SHA-256:
  `d176033dabce2124bd37ee4eb9b47e223db2235198c0134a554cbd310f1912f5`;
- diagnostics validator SHA-256:
  `51c1ef43d2aa93aa3cdb3d86bb14f661cefad2ffe102ee1b093fa8b75cf47a0e`;
- every benchmark stderr is empty;
- the unrelated RTX PRO 6000 at `0000:81:00.0` was inventoried but not run;
- all four CMP cards returned to zero CUDA memory use and zero utilization
  after the sampling tail settled; and
- the retained kernel-log query contains no NVIDIA Xid in the capture window.

The final orchestrator replay has its own successful privileged window in
`bandwidth-orchestrator-kernel-window.txt` (`-- No entries --`) and the
zero-line `bandwidth-orchestrator-xid-window.txt` filter. Its separately
retained post-run state again shows zero GPU/memory utilization and zero CUDA
memory use on every CMP card; the unrelated RTX allocation is identified by
its different BDF/device ID rather than attributed to a CMP.

`inventory.json` binds CUDA indices to BDFs. `state-before.txt`,
`state-after.txt`, and `state-settled.txt` preserve workload cleanup. The
individual `bandwidth-*.json` files are the controlling measurements;
`environment.txt` records the exact build and run command.

## Boundary

This evidence validates current typed storage traffic and per-dtype telemetry
on these four stock-identity `20c2` cards. It does not measure INT4/INT8
arithmetic, prove a physical sensor mapping, exercise a `20b5`/`2080` state,
authorize OTP programming, or establish post-unlock stability.
