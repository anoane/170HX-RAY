# XRAY 4.2.0 GA100 temperature-census v4 live validation

Capture date: 2026-11-24 (Europe/Rome)  
Host: `ai-ws`, Debian 13, Linux `6.12.116+deb13-amd64`  
Targets: four driver-bound CMP 170HX devices (`10de:20c2`)

## Result

The `170hx-xray-ga100-temperature-census-v4` / collector 1.3.0 contract passed
both pure and semantic acquisition on all four cards. This run specifically
validates the v4 additions:

- explicit firmware HBM site ordinals 0 through 5;
- separate XRAY sequential and public `hbmmap` display labels;
- all seven exact FBPA context/data offsets per aperture;
- `OPT_TS_DIS_MASK` and `STATUS_OPT_GPC` source offsets and decoded expected
  GPC/BJT population; and
- backend-independent semantic population evidence.

The authoritative site identity is the firmware ordinal plus FBPA membership,
not either presentation letter. The emitted ordinal-to-label tuples are
`0:A/A`, `1:B/E`, `2:C/B`, `3:D/C`, `4:E/F`, `5:F/D` for
`ordinal:XRAY/public`.

## Transactions

Pure mode completed on all four cards with zero writes. Semantic mode completed
on all four with exactly 345 reads and 26 writes per card: one global trigger,
24 selector programs and one mandatory restore. Every card reported:

- helper, pure and snapshot completion;
- trigger self-clear;
- selector restoration and no selector race;
- unchanged autopoll words and HBM sentinels;
- 15 valid GPC/BJT endpoints; and
- exact agreement between those endpoints and the mask-derived population.

The pure record intentionally leaves `observed_matches_population_masks` null:
it reads the masks but does not walk all endpoints. The semantic record makes
the observed comparison and reports true. HBM DATA remains a context-qualified
latch observation; this run did not initiate a fresh IEEE1500 transaction and
does not prove latch age.

The final exact-current replay through diagnostics orchestrator 1.5.0 is
retained as `temperature-pure-all-four.json` and
`temperature-semantic-all-four.json`. Both wrapper documents completed with
empty component-failure and temperature-validation-error arrays, exact target
BDF verification, and verified temporary-work cleanup. Their SHA-256 values
are respectively
`20efb9dcb40fd2814e882940c8b9ad7734f108b934e9b4e40fbeea291d6049f5`
and
`a9cc058b97891ce5c465dbd39ef5ecc8c40128bd567fd6ab76c4a7e324792ada`.
The validator itself is SHA-256
`51c1ef43d2aa93aa3cdb3d86bb14f661cefad2ffe102ee1b093fa8b75cf47a0e`.

## Identity and cleanup

- temperature collector SHA-256:
  `3fddaf52267033ad8e636c997337c10f5c8a1e3899538db93619de4bfaa02741`;
- userspace thermal binding SHA-256:
  `b37c779d2793a1d8393c9f4344eb8c54509807a6cd4e00e08622f623d6296c7b`;
- direct NVML collector SHA-256:
  `8ff9f99cf4d290c8fdf0466ce748f072bbf4681536d165dfc1c925a67fe7152d`;
- helper module SHA-256:
  `eb1ce6045b22069acde74aac6e01854f1352b10c12b4f7d0387f51ec6224710e`;
- pure JSON SHA-256:
  `c5ce5f7197a17f6c404e7164bd57c58e388b7eabba56283e42d83eaa98049e22`;
- semantic JSON SHA-256:
  `466df45c9b3af84f1ce34ca7b83fd7f4909c95e5a53646901f690fa5a07dfec2`.

All cards were idle with zero CUDA memory use before and after. No Xid appears
in the capture-window query. The helper was unloaded, `/dev/170hx_xray_therm`
was gone, and no reset, driver unbind, VBIOS action, fuse-controller command or
OTP operation occurred.

`orchestrator-kernel-window.txt` records the four exact BAR mappings and
ABI-1/bound-snapshot load for the final replay;
`orchestrator-xid-window.txt` is the successful privileged zero-line Xid
filter for that window. The module was unloaded immediately after both passes.

## Boundary

This is exact-current evidence for these four `20c2` cards and the v4 output
contract. It does not prove every GA100 sensor population, an external board
sensor, HBM latch freshness, `20b5`/`2080` behavior, or any permanent unlock.
