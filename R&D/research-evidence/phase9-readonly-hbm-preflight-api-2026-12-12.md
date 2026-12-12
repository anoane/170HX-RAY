<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 9 opt-in, read-only HBM owner preflight API (2026-12-12)

The loopback console remains offline by default. `serve
--enable-hbm-preflight` adds authenticated, CSRF-protected
`POST /api/v1/hbm/preflight` with exactly `bdf` and `requested_bytes`. The
server validates the same bounded request as the HBM diagnostic, then reuses
its exact-PCI-identity and `nvidia-smi` power-limit/compute-owner queries. It
does not create a CUDA context, allocate GPU memory, test HBM, write MMIO,
change a power cap or grant execution authority. The endpoint reports
`PREFLIGHT_CLEAR` or `BLOCKED`, the observed owner snapshot, and explicit
`gpu_workload_started=false`, `physical_hbm_map_proven=false` and
`ecc_correction_proven=false`. It also reports
`cuda_free_memory_checked=false`, `reserve_satisfied=null` and
`workload_eligibility_assessed=false`: this endpoint does not retain a CUDA
context or check that the requested allocation and reserve fit. A clear
result is one instant; it is not an exclusive GPU lock. The server serializes preflight queries and returns HTTP
429 for a concurrent one. The web page enables its preflight button only
after the authenticated capabilities response announces the opt-in mode.

The offline API contract remains the default, and the headless `capabilities`
command labels the preflight disabled. The opt-in capability response names
its read-only `sysfs`/`nvidia-smi` transport. Invalid requests are
rejected before those queries. The PCI identity is read again after the
owner query and a changed result refuses a clear report. A query failure reports that read-only
hardware access was attempted. The endpoint accepts no path, program,
register, waveform, command, or output-file parameter from an HTTP client.

`tests/test_operational_ux.py` exercises the default-disabled gate, bearer and
CSRF refusal, exact request shape and BDF validation before reads, clear and
busy results, query-failure and PCI-drift accounting, and concurrent-query refusal with
mocked identity and owner readers. The complete operational UX test module
passes 45 tests. Those tests are software/API evidence only.

## Live loopback HTTP smoke

At `2026-12-12T04:25:58Z`, the exact current console source (SHA-256
`0992db85b5ca8219d0345e765cf513e5c01a121cf2afe20f7e40e35d4035ed59`)
and HBM preflight module (SHA-256
`a8859733d6bec8d126d0485add811a8c1efb48556b586c6a24f5ae4ca7196a0e`)
were copied to a Linux host. A temporary loopback server and state root
completed an authenticated session and CSRF-protected POST for one
`0x10de:0x20c2` card. HTTP returned 200 with `status: BLOCKED` because one
other compute PID was visible. The response explicitly said
`gpu_workload_started=false`, `cuda_free_memory_checked=false`,
`hardware_access_performed=true` and `execution_authorized=false`. No CUDA
context or memory workload was created. The raw response is retained outside
the public tree as `research-evidence/phase9-live-hbm-preflight-http-20261212.json`,
SHA-256 `5a7055f4ae69f07cf49fa61d50d948bb4a50223a7bd6ee75dc775a2f996b0a3a`.
The host name, GPU UUID and PID are omitted here.

A second exact-source authenticated HTTP call at
`2026-12-12T04:29:29Z` returned `PREFLIGHT_CLEAR` for a different `20c2`
card with zero visible compute PIDs and no CUDA workload. Its raw private
response is `research-evidence/phase9-live-hbm-preflight-http-clear-20261212.json`,
SHA-256 `3dc1accac7d8b34e552c435515e965bb55bd9047abc53a1ded88c9e1eacaa8a4`.
Together the two calls verify both live HTTP result branches with authentication
and exact PCI reads. A clear result is still a one-instant owner observation,
not capacity readiness or an exclusive GPU lock. The remaining Phase 9
hardware workflows were not exercised.
