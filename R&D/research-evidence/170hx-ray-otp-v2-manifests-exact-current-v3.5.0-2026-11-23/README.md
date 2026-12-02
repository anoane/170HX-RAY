# Exact-current v2 manifest matrix — RAY 3.5.0

This directory contains 24 independently compiled and re-verified
`170hx-ray-otp-sealed-manifest-v2` files: four exact `20c2` BDFs times six
profiles. Compilation used the same native 2026-11-23 Level-3 artifact for
MAIN, RIR, identity, and controller context.

Accepted profiles:

- `specimen-80gb-hbm`
- `specimen-more-sm`
- `specimen-nvlink-global`
- `specimen-pcie-gen4-isolated`
- `specimen-a100-20b5-identity`
- `specimen-sys-pipe-to-defect-experimental` (lower-confidence hypothesis)

The compiler refused the four composite/public profiles containing unproved
whole-word changes. The matrix contains no obsolete `0x058009c2` word. Every
file passed `170hx_vfi_append_manifest.py verify` after generation.

This is structural and semantic validation only. No file in this directory has
been live-preflighted under DSOV=0, reviewed for a real board session, or used
for an OTP command. Do not reuse a manifest after any source, backend, compiler,
candidate, or hardware-state change.
