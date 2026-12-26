<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# a100-hbm-auto policy, telemetry and claim audit, 27 December 2026

Source: [luannanxian/a100-hbm-auto](https://github.com/luannanxian/a100-hbm-auto), pinned HEAD `efffb69bfaeb7e9638652840a686ae8c8c881cf3`. The initial commit `389cfb983830fd65da3920c93f67beb02ad354dc` is dated December 13; HEAD is dated December 14 09:19:56 +08. This is newly examined source, not a new December 27 discovery. HEAD adds only the window/cache policy and README material; the C governor itself is unchanged after the initial commit.

Local checkout: `research-sources/luannanxian-a100-hbm-auto-2026-12-27`. Source lines below refer to that exact HEAD. This audit inspected every Python/shell/systemd file and the README. No script `main`, kernel module, NVAPI library, systemd operation, GPU read, voltage/clock operation or service installation was run. Three bounded offline helper experiments used fake paths and a fake thermal function.

## Useful ideas with exact scope

1. `scripts/policy_daemon.py:70–92` separates model-loading from serving-ready state, requesting busy while loading and permitting automatic idle after a local `/v1/models` endpoint returns HTTP 200. This is a policy request, not per-card proof of actual clocks, controller health or a fully idle memory subsystem.
2. `scripts/window.py:5–34` makes the 100-ms quiet window an explicit serving-session setting rather than a blanket module default. It attempts to preserve a user's changed setting at stop. The daemon separately honors a marker to retain the ready-window setting across its own restart.
3. `scripts/hotspot_cache.py:94–130` caches only a sensor-selection mask for up to 300 seconds and still requests current temperature. This distinction is sound: a cached discovery result must never become a cached temperature presented as live.
4. `scripts/hotspot_cache.py:139–158,223–246` uses exact UUID targeting for `nvidia-smi`, validates the returned UUID, obtains the live BDF, runs a separate short-lived NVAPI process, and isolates cards with bounded subprocess timeouts. `:197–267` publishes error/staleness metadata and synthesizes high temperatures on collection/expiry failures, intended to keep fans conservative.
5. Explicit source reports distinguish the 756-MHz PLL-only idle profile from the 540-MHz `stop_fb=1` profile with an author-observed `FB_STOP_OUTPUT=0x3ffffc04` hang. This is a valuable failure report; it is not electrical qualification of the alternate profile on other cards.

Source-presence/algorithm confidence for these statements is 100%: direct inspection and the helper experiments agree. Population safety and reported savings were not independently verified.

## Reproducible script defects and weaker guarantees

### A read error can suppress a requested busy/restore write

`scripts/policy_daemon.py:30–40` returns `False` on **any** `read_auto()` error. `set_auto(False)` therefore concludes that the requested state already holds and performs no write. An unreadable or failed sysfs read becomes an asserted busy mode rather than unknown state. The same issue affects startup and normal-stop restoration.

Offline reproduction: replace `AUTO_PATH` with an object whose `read_text()` raises `OSError` and whose `write_text()` records calls; call only `set_auto(False)`. Result: **zero writes**, no error. An adopted controller must distinguish ON, OFF and UNKNOWN, fail explicitly on unreadable state, and verify any requested transition. An XRAY observer should report UNKNOWN and perform no setter.

### The cleanup block is not a finally block

`policy_daemon.py:82–106` reaches cleanup only when its loop exits normally. Exceptions from sysfs writes, missing `systemctl`, or other uncaught operations can bypass cleanup entirely. The `systemctl` calls at `:44–59` have no timeout, so even SIGTERM's flag does not bound exit while one blocks. Normal cleanup wraps the write and unload in one try: if the write raises, it also skips unload. `rmmod`'s return code is ignored (`:104`), and there is no final observed-clock/restore check.

`systemd/a100-hbm.service:10–11` restarts after failure with a 10-second delay; this does not prove that the failed instance restored the controller. README lines 12 and 75–76 must be read as intended behavior rather than successful restoration on all exit paths.

### Existing module parameters are not validated by the policy daemon

`policy_daemon.py:73–80` skips `modprobe` when the `hbm_auto` parameter exists, then unconditionally changes the delay and reports `stop_fb=0 / 756 MHz`. It does not read `stop_fb`, `hbm_governor` or `busy_mhz` first. `load_1728.sh:5–7` similarly returns immediately if the module is already loaded. A module loaded with `stop_fb=1` or a different busy setting is not made safe merely by this message.

The stricter three-parameter checks in `window.py:17–19` do not repair the daemon's startup path. Parameters are module-global, not a card-specific state receipt. Changing `SERVICE_NAME` per README line 61 also leaves a separate hard-coded `dsv41-tp4-engram.service` check at daemon line 84.

### Failed ready-window writes leave an ownership marker

`window.py:20` creates the marker **before** `:29` changes `hbm_idle_ms`. Failed or interrupted writes leave the marker. Daemon line 71 subsequently uses marker existence alone to select 100 ms; it does not validate marker contents or establish that a previous transition succeeded. Daemon startup also overwrites a manually chosen delay regardless of the window helper's stated user-setting preservation.

Offline reproduction: use a temporary fake sysfs tree with delay 2000, stop_fb=N, governor=Y, busy_mhz=1728; intercept only the delay write to raise `OSError`. `configure('ready', fake_root)` leaves marker content `2000` while the delay remains 2000. No real sysfs was used. Adopted ownership state needs a locked, explicit transaction/result and verified readback; an observer should report marker presence separately from actual parameter values.

### HTTP readiness is a weak proxy

`policy_daemon.py:62–67` checks only HTTP status 200. It does not validate returned model IDs, the target service process, response shape or GPU assignment. An unrelated/stale endpoint can satisfy the condition. The source's 20-ms hardware wake claim is independent of this daemon's roughly five-second polling plus HTTP/systemctl time; neither is a measured universal worst-case latency.

## Hotspot cache semantics, identity and side effects

`CHANNEL_BY_UUID` at `hotspot_cache.py:24–30` contains four fixed author-card UUIDs mapped to historical CoolerControl channel names. These labels are not current full PCI BDFs. `read_card():147` accepts only segment-zero slot-00 function-0 addresses. `read_hotspot():76–89` matches an NVAPI handle by numeric bus alone, refusing duplicate matches; this does not support all PCI domains/slots and cannot independently bind NVAPI to a UUID after a hotplug/reset race.

The selector file name at `:88` is keyed by numeric bus. Its two stored tokens at `:98–105` are monotonic time and mask. There is no UUID, full BDF, driver/module/firmware version, boot ID, reset generation or schema version. `/run` being cleared by a normal reboot reduces persistence, but it does not invalidate a same-boot card/driver replacement. Exact topology/runtime bindings are necessary before reusing a discovered selection on another generation.

The fast path calls NVAPI thermals at `:104`; the slow path calls it for initial discovery, up to 32 individual bits, and the final mask (`:110–123`). Every card sample also runs `nvidia-smi`, NVAPI initialize/enumerate/bus matching/unload. **The cache does not make polling operationally zero-write or non-waking.** It reduces query count. Whether the opaque NVAPI/driver implementation writes sensor selectors internally cannot be confirmed from this repository. It must not be assigned XRAY's fully passive level on this evidence alone.

Offline mock: a valid fresh selector with mask 1023 returned a fresh 42-C reading with **one** thermal callback. Full all-valid discovery returned the same fresh temperature with **34** callbacks. No NVAPI or GPU was loaded. The count proves a source-level reduction, not a measured power benefit.

The algorithm assumes sensor-index 9 is hotspot and supported selection bits are contiguous. Discovery stops at the first failing bit (`:115–119`); it does not map holes or independently establish sensor meaning per driver/card. The cached mask is at least 0x3ff and contiguous, but the discovery result lacks that explicit inclusion gate. Temperatures use integer `//256` (`:105,:124`), so output files scaled to millidegrees retain only whole-C precision. Unsupported `nvidia-smi` fields, including any N/A metric, fail the entire card sample at `:151–155`.

On errors the raw files contain synthetic 100-C temperatures and zeros for other metrics, while `status.json` records errors (`:197–220`). Readers of a raw `power` file alone can mistake fallback zero for measured zero watts. XRAY should retain status, age, origin and synthetic-value flags together and never merge these values into benchmark means as genuine observations.

## Packaging does not activate the advertised complete policy

README `:49–58` installs only the module, load script, daemon and main service. It never installs `window.py`, `hotspot_cache.py`, the window drop-in, a hotspot service, or an expiry timer. `systemd/85-hbm-window.conf:3–4` points at the author's absolute `/opt/dsv41-tp4-mxfp4-20261207/idle-policy-20261214/window.py` path, not the documented `/opt/a100-hbm-auto` install tree; the destination service/drop-in path is not documented. Both window hooks use the `-` prefix, suppressing failure as a unit-start failure.

`hotspot_cache.py` implements `--expire`, but no independent expiry systemd timer is bundled. SIGKILL/power loss cannot execute the Python finally block, so expiry protection requires an externally configured consumer/runner. The source comment's independent expiry timer is not an installed artifact of the documented procedure.

## Reported power/stability evidence

README `:22–43` supplies a four-card narrative, single-point floors, finite sample durations, averages, residency and a 29-request correctness assertion. The 100-ms/cache test states 150-W PL, DSpark, TP4, 256K and `CUDA_DISABLE_PERF_BOOST=1`. The 135.80→112.72-W arithmetic is correct (23.08 W, about 17%). The cache-only step 113.38→112.56 W is 0.82 W across four cards; no variance or paired-repeat evidence establishes its significance.

The repository includes no raw telemetry logs, per-card cap readings/min/max/average, sample timestamps, transition counters, sensor traces, exact workload request set/expected outputs, full current topology/driver/VBIOS/ECC state, memory integrity sweep, ECC injection or independent reproduction. Different comparison windows are 120/300/180/120 seconds. “0 ECC errors” without raw enabled-mode/counter/injection evidence is not proof of working ECC or HBM correctness across resident VRAM. “Stock busy 1728” in the table is a configured busy baseline; the feature list itself calls 1512 stock and 1728 boosted.

Confidence: 100% that the README reports these figures; 0% new independent reproduction supplied by this audit. Treat the reported outcome as an author observation, not a tested XRAY operating envelope.

## Bounded XRAY integrations recommended

- Add pure sysfs observation of module-global `busy_mhz`, `hbm_governor`, `hbm_auto`, `hbm_idle_ms`, `stop_fb`, plus module path/hash/version, service state and marker presence/contents. Mark unknown/missing/error explicitly. Parameter values do not prove any individual card is governed or fault-free.
- Source current report host inventory in `tools/170hx_full_report.py:1745–1820` already collects loaded modules and full NVIDIA queries, but not this governor's parameter/profile state or its marker/service diagnostics. The existing main register catalogue at `170HX-XRAY.py:1047–1105` already covers several HBM PMU/FB_STOP/PLL observations. New register meanings need the separate kernel audit; do not broaden read allowlists solely from a setter implementation.
- Add an offline policy reviewer that flags nonzero stop_fb, module settings versus policy claims, configured/actual clock mismatch, stale/partial/synthetic telemetry and unbound selector identity. No installation, clock changes, profile edits, NVAPI discovery or arbitrary sysfs writer is needed for this port.
- If selector discovery caching is later added, bind it to full card/runtime generation and retain all current temperature reads and side-effect classification. Never cache temperatures as live or treat a file mtime as independent sensor freshness.
- Keep full benchmark sampled power envelopes and configured limits already required by XRAY. Any governor A/B experiment should retain exact profile/source/driver/card bindings, all failed transitions, known-correct request outputs, memory/ECC checks and per-card min/max/average cap/power/clock/temperature data. No such experiment was performed here.

License declared by source README: GPL-2.0-only. Kernel sources have matching SPDX headers; the scripts lack individual headers. This audit did not copy upstream implementation into XRAY or alter licensing. Safe design ideas and source-described observation schemas can be independently implemented with explicit attribution.
