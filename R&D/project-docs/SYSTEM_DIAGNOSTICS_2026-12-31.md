<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Host system diagnostics and private support archive

This module independently adapts the host-system-log and support-case ideas
added in `portz3r0/pico-ga100vfi-console` commit
`18d36920e896ccbff45aea7e720834c9bfede17f`. Its public API is
`xray_system_diagnostics.py`. These operations use fixed host files and a
bounded, root-owned `journalctl` executable. They do not issue GPU commands,
open BARs, change clocks, or perform fuse operations.

## Commands

```bash
python3 xray_system_diagnostics.py boots
python3 xray_system_diagnostics.py logs --boot 0 --source gpu --level 4 --max-events 200
python3 xray_system_diagnostics.py logs --boot -1 --source kernel --level 7 --find 'Xid'
python3 xray_system_diagnostics.py backup-inventory --root /absolute/card-backups
python3 xray_system_diagnostics.py support-collect --output /absolute/private-support.zip --backup-root /absolute/card-backups --boot-count 3
```

`logs` accepts `source=all|gpu|kernel|xray|console`, `level=3|4|7`,
`boot=0..-11`, `max-events=1..2000`, and a printable `find` string of at most
200 characters. Levels correspond to journal priority ceilings: 3 means
errors and more severe messages; 4 adds warnings; 7 includes all priorities.
The `console` journal query uses `--unit=ga100-*` and checks the resulting
unit identifier; `xray` uses the XRAY log classifier. Their output must not
be interpreted as a complete per-service history.

The default output omits message text. `--include-messages` is explicit and
returns best-effort redacted text. Redaction is **not certified complete**;
inspect such output before sharing. The free-text search matches only the
redacted first 1000 characters of a message and origin. A search result of
zero does not establish absence.

`boots` returns up to 12 recent boot indexes when `journalctl --list-boots`
returns a complete, parseable JSON result. `logs` examines at most 2 MiB of
journal output or a 4 MiB syslog tail, has a ten-second command deadline, and
returns at most 2000 selected events. Its counts are **sample counts**, not
whole-boot counts. On a journal timeout, truncation, parse failure, or command
failure, the status names the problem. Without a journal, only current-boot
syslog-tail sampling is attempted. Syslog fallback has no reliable severity;
priority-limited requests report `severity-unavailable`.

`backup-inventory` hashes regular files under an absolute root and lists
relative paths locally. It skips symbolic links, limits traversal depth and
entries, and refuses a changed file during hashing. It never includes file
contents in output. The private support ZIP hashes backup paths before
including this inventory so arbitrary filenames and the chosen root path are
not copied into the archive.

`support-collect` must be requested explicitly. It creates a new, mode-0600
ZIP and refuses to replace an existing path. It includes a bounded host and
driver inventory, available boot list, message-free log snapshots for up to
three boots, optional backup checksums, and `manifest.json`. The manifest
lists each payload entry's size and SHA-256, plus a `missing_sources` ledger;
it excludes its own self-hash. The archive has no ROM/InfoROM bytes or raw log
messages. Host inventory contains board and software identifiers, so treat
the ZIP as private even when no messages are present. The host collector
never runs `nvidia-smi`: that command may load a driver on some hosts.

The fields `absence_proven=false`, `complete_boot_log=false`, and
`execution_authorized=false` are intentional. Xid, AER, and warning counts
summarize only the examined, classified sample. These records are diagnostic
context, not authorization for a glitch or an irreversible operation.
