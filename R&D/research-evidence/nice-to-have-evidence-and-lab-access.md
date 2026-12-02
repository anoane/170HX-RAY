# Nice-to-have evidence and lab access

These items would reduce the largest remaining uncertainties. None is required for
read-only RAY use, and none should be substituted with a guessed cross-architecture
constant.

## Highest-value missing artifacts

1. An authoritative GA100 fuse descriptor (`ga100_f.json` or equivalent), including
   conventional primary/redundant layout, FF/IFF allocation/bounds, chain/block/field
   aliases, RIR ownership and qualified program timing.
2. Exact decrypted firmware for the target CMP 170HX 8-GB ROM build: complete FWSEC,
   HULK/DevInit, SEC2, GSP boot stages and relevant ucode containers with ciphertext,
   plaintext, extraction offsets, hashes and reproducible decrypt/disassembly steps.
   The retained June 2021 8-GB FWSEC must be used; March 2021 10-GB offsets are not a
   substitute.
3. Complete signed stock and candidate A100 ROM sets with board/subsystem metadata,
   external-programmer recovery images and known-good boot logs.
4. Raw, identity-bound before/after/cold captures for every claimed successful
   80-GiB, SM, Gen4, NVLink, ECC, MIG and media conversion—not screenshots alone.
5. The raw logs behind the 2026-11-21 eight-card Danylo PCIe validation and the later
   MIG/media claims, including exact plan, ROM/driver/tool hashes, API output, AER/Xid
   logs and reset/power history.

## “The Lab” / NVIDIA-internal access that would be decisive

- GA100 fuse programming and characterization documentation, qualified pulse/timing
  tables, program-source schematic and production burn/recovery procedure;
- fuse-map generators/descriptors and their exact revision for GA100/CMP masks;
- DevInit/GSP/SEC2 symbols, map files and source-level trace access for the target
  ROM/driver branch;
- MINION/NVLink bring-up diagnostics, board clock/routing requirements and a known-
  good A100 peer fixture;
- MIG engine/profile/topology diagnostics and media engine/ucode security logs;
- HBM stack population/netlist/BGA information for each CMP board variant;
- official failure-analysis guidance for partial OTP programming and interrupted
  FF/IFF append.

## Bench equipment and specimens

- at least one sacrificial 8-GB CMP 170HX with socketed/external VBIOS recovery and
  independently switched slot/AUX rails;
- a second known-good 8-GB control, 10-GB CMP, A100 PCIe 40/80-GB controls and, for
  NVLink, a known-good peer/interconnect;
- mixed-signal oscilloscope/logic analyzer capturing PEX reset, PMBus/SVID, NVVDD,
  Pico GPIO, controller/GFW markers and cold rails on one clock;
- calibrated low-inductance voltage-injection fixture, temperature control and
  independent rail/current logging;
- PCIe analyzer or at least root-port AER/link telemetry plus pinned bidirectional DMA
  tooling; external POST/UART and remote power control.

## Software and validation improvements

- a reproducible Linux VM/kernel matrix with a fake RAY helper for exhaustive fault
  injection and all write-lifecycle interruption prefixes;
- recurring Python 3.9 runtime CI (the 3.6.1 research, sanitized, and companion
  suites now pass once under Docker, alongside native 3.14/3.15 runs);
- a second independent decoder implementing FF/IFF/RIR from the descriptor, compared
  bit-for-bit with RAY without sharing parser code;
- SM coverage kernels that prove exact observed SM-ID equality, HBM per-stack address/
  ECC stress, MIG isolation, raw NVDEC/NVJPG/OFA API tests and real NVLink traffic;
- a signed evidence bundle format binding physical card label, PCI identity, hashes,
  controller state, reset/power history and raw outputs.

## Public-source requests

- original binaries and symbol context for every published gadget/payload rather than
  address-only prose;
- exact commit/tag and raw captures for each Discord success report;
- board photos/schematics documenting capacitor-mode, missing NVLink components,
  HBM population and board revisions;
- correction notices from public-tool authors for fixed row 487, missing RIR, missing-
  key-to-zero, stale IFF-plane comparison and whole-word Magic-D assumptions.

Until these are available, the correct state is explicit uncertainty: preserve raw
artifacts, name the architecture/revision from which a pattern was inferred, attach a
certainty and do not turn a repeated pattern into a physical coordinate or burn.
