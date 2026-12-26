<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Pinned CiMP pure strategy code

`adaptive_sampler.py` and `trough_hunter.py` are the MIT-licensed pure numerical
planners from [CiMP commit 5ae5a44484dd4b721f9660a2c71a3113aabe2a2a](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/5ae5a44484dd4b721f9660a2c71a3113aabe2a2a/tools/hunter).
The original copyright and permission notice is retained in `LICENSE`.
`SOURCE.json` records upstream and bundled SHA-256 values.

The adaptations are package-relative imports, removal of host package path
search and the optional `vfi_common` import, replacement with the exact source
fallback bounds, and license/type-checker headers. No runner, serial bridge,
power-control code, MMIO access, firmware, or burn implementation is bundled
here. The first-party `xray_cimp_trough.py` wrapper validates inputs, bounds
replay to 512 observations, requires explicit profile digests, and stops on a
terminal observation. Caller-supplied internal saved state is rejected.

The new CLI commands are:

```sh
python3 -B tools/170hx_glitch_campaign.py cimp-catalog
python3 -B tools/170hx_glitch_campaign.py cimp-trough-replay replay.json --output replay-result.json
```

`replay.json` uses schema `170hx-xray-cimp-strategy-replay-v1`, mode `trough`,
`turbo`, `fast3d`, `slow`, or `overlap`, explicit `min_v_mv`, `max_v_mv`, `seed`, booleans `allow_overlap`
and `has_trace`, three nonzero profile SHA-256 values in `bindings`
(`board_profile_sha256`, `vrm_profile_sha256`, `firmware_sha256`), and an
`observations` list. Every observation has exactly `outcome`, `crc`, `gfw`,
`is_first`, `sent0`, `latched`, and `trace_summary`. The trace is null or an
object containing integer `n`, `base_mv`, and `trough_mv`.

Numerical proposals reproduce the source policy for that retained observation
sequence. They are offline candidates. Profile digests are retained identity
bindings, and do not establish that the board or electrical waveform was
qualified. No output is a command to a Pico or an authorization to burn fuses.
