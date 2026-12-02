# 170HX-RAY registry, access, and post-conversion hardening

Date: 2026-11-23 (Europe/Rome)

> Follow-up: the static/access work below was subsequently exercised by the
> exact-current four-card `20c2` Level-3 campaign. See
> [`170hx-ray-ai-ws-level3-3.4.0-2026-11-23/README.md`](170hx-ray-ai-ws-level3-3.4.0-2026-11-23/README.md).
> Live `20b5` and `2080` remain unavailable; the follow-up does not validate
> either identity or any programming path.

## Scope

This workstream addresses the register/define/MMIO, ABI/ioctl, access-level, and
post-conversion identity gaps found in the 3.3.0 audit. It is an offline/static
hardening pass. No module was loaded, no GPU was accessed, and no controller or
OTP command was issued.

## Implemented

- The explicit GA100 read/attestation identity set is now `10de:20b5`,
  `10de:20c2`, and `10de:2080`.
- Default live discovery remains deliberately restricted to `20c2`.
- Both kernel editions can enumerate `20b5` for allowlisted Level-2 READ32.
- MAIN/RIR on `20b5` fails closed with `EOPNOTSUPP` unless the helper is
  explicitly loaded with `allow_a100_controller=1`. This keeps the unvalidated
  post-conversion Level-3 path off by default.
- ABI 5 now advertises that opt-in state with the backward-compatible
  `RAY_CAP_A100_CONTROLLER` capability bit; userspace downgrades before a
  controller command when the bit is absent.
- Planner/native-capture/helper identity checks now accept the same three-ID
  read/attestation set.
- `registry-audit` schema v2 includes:
  - all 1,091 per-register provenance records;
  - the Python/kernel read-offset comparison;
  - the default and accepted PCI-identity scopes;
  - confidence/source/field completeness counters;
  - every generic or missing confidence entry;
  - an optional direct-header address/name/field comparison;
  - an explicit statement that PASS is mechanical, not semantic or planning
    completeness.
- `schema` exposes the same identity and provenance boundaries.
- A separate standard-library regression suite now locks:
  - the access ladder and aliases;
  - all no-backend access-mode fallbacks;
  - ABI sizes and ioctl numbers;
  - Python/kernel allowlist equality;
  - device-ID parity between Python and kernel;
  - absence of generic/programming ioctls and write primitives;
  - the exact controller-write target set;
  - I1500 DATA exclusion;
  - registry address/alignment bounds;
  - provenance incompleteness reporting;
  - header field conflict detection without allowlist promotion.

## Registry and direct-header result

The final mechanical audit reports:

| Item | Result |
|---|---:|
| Catalogued unique addresses | 1,091 |
| Pure-read safe addresses | 1,066 |
| Stateful/read-to-advance exclusions | 25 |
| Safe entries with curated fields | 83 |
| Safe raw-word-only entries | 983 |
| Safe curated fields in total | 112 |
| Fields corroborated by the selected direct header | 80 |
| Fields outside that direct header | 32 |
| Field-coordinate conflicts | 0 |
| Entries missing interpretation confidence | 461 |
| Generic source anchors needing refinement | 60 |
| Hash-bound generated-manifest entries | 624 |
| File:line anchored entries | 158 |
| Descriptive/formula anchors | 249 |

The selected direct header contains 819 4R registers. It address-matches 736 of
the 1,066 safe offsets: 734 exact register-name/address matches plus two
address-only naming differences. The remaining 330 safe offsets come from other
headers, apertures, formula-derived inventories, or empirical observations and
are not claimed to be validated by this one header.

A PASS means only:

1. the Python and kernel safe sets are identical;
2. the 25 stateful ports remain excluded; and
3. no field conflict was found in exact-name comparisons against the supplied
   direct header.

It does not mean that all register behavior, interpretation, side effects,
physical fuse coordinates, or planning semantics are known.

## Tests

The exact shared working tree completed:

- normal edition, Python 3.14: 21/21 unittest cases PASS;
- normal edition, Python 3.15: 21/21 unittest cases PASS;
- sanitized edition, Python 3.14: 21/21 unittest cases PASS;
- sanitized edition, Python 3.15: 21/21 unittest cases PASS;
- built-in self-test PASS for both editions on both runtimes;
- Python 3.9 grammar parsing PASS for the two tools and the new registry tests;
- registry-audit v2 PASS for normal and sanitized editions;
- Linux kernel-module compilation PASS on `ai-ws`,
  kernel `6.12.116+deb13-amd64`.

The kernel module was compiled in an isolated `/tmp` directory and was not
loaded.

## Still unverified

- No live `20b5` specimen was available. Level-2 and the explicit Level-3 gate
  are statically tested and compiled, not hardware-validated.
- Exact-current `20c2` Level-3 MAIN/RIR is now complete on all four installed
  cards under an exclusive maintenance window; timeout/race/fault injection
  remains untested.
- `2080` remains accepted but has no current live specimen test.
- The gpcprobe and sysfs backends have not received the same current four-card
  live matrix as the integrated helper.
- Timeout, signal, restoration, poison-journal, hot-remove, driver-race, and
  concurrent-open fault injection remain future work.
- The 330 safe offsets and 32 curated fields outside the selected direct header
  need cross-source resolution.
- The 60 generic anchors and 461 missing interpretation-confidence values are
  now explicit audit outputs; they are not silently treated as verified.
- No register is granted planning authority by this workstream.

