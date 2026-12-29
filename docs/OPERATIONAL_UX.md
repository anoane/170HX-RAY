<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Operational UX and read-only API

> **Offline by default.** The server runs no GPU query unless started with
> `--enable-hbm-preflight`. That opt-in mode can query PCI identity, power limit
> and compute owners through `sysfs` and `nvidia-smi`. It starts no CUDA
> workload, changes no power state and grants no execution authority. No mode
> binds drivers, controls rails, flashes firmware, writes MMIO or programs
> fuses. A clear owner snapshot is not workload readiness or approval.

The operational UX is a Python-standard-library service over a private local
artifact store. It supplies a loopback web console, a headless JSON API, an
append-only-through-the-API campaign history, typed preflight and recovery
guidance, an inventory of pre-existing VBIOS backup files, closed support
bundles, and immutable offline admission records for already-generated
candidate plans and full-report directories. It never generates or promotes a
plan, runs a report, or connects either artifact to an executor.

## Capability boundary

| Capability | State | Exact scope |
|---|---|---|
| Headless API and local web console | `implemented` | Authenticated loopback access to this offline store |
| Guided preflight and recovery | `implemented-offline` | Typed prerequisites, manual/unavailable gates, and stop-first guidance |
| Campaign history | `implemented` | Immutable no-overwrite event creation through this API; the filesystem owner can still remove files |
| Support bundles | `implemented` | Stored-only ZIP, manifest closure and hashes; no automatic upload |
| VBIOS backup browser | `implemented-read-only` | Hash and inventory `.rom` files already placed in the store |
| Driver management | `manual-only` | Records prerequisites; cannot load, unload, bind, or unbind |
| Cold power-cycle coordination | `manual-only` | Records the manual boundary; cannot control any rail |
| Pico firmware flashing | `not-supported` | No USB, serial, UF2, or adapter transport |
| VBIOS backup execution, restore, or flash | `not-supported` | No SPI access and no `nvflash` invocation |
| Candidate-plan admission | `implemented-offline-admission` | Strict schema/safety/self-digest checks and an immutable hash summary; no semantic approval or promotion |
| Full-report admission | `implemented-offline-admission` | Manifest closure, report-index/safety/status/skip checks and immutable hash inventory; no workload execution or physical-truth claim |
| HBM owner preflight | `disabled-by-default`; opt-in `implemented-read-only-observation` | Authenticated exact-BDF PCI, power and compute-owner queries; no CUDA context, free-memory check, workload or write |
| OTP or other irreversible execution | `not-supported` | No generic MMIO writer and no sealed executor connection |

`implemented` always means “implemented within the narrow offline scope shown
above.” It is not a claim of full roadmap completion.

For a fault, lost transport or missing terminal journal after a write
attempt, preserve the powered state when electrically safe and retain the
durable journal. Stop controller access and obtain independent review before
a controlled cold recovery. The offline recovery API gives this guidance but
does not determine the physical row state or control power. A successful
complete terminal still needs separately planned cold verification.

## State root and security model

Initialize one explicit state root:

```console
$ python3 tools/170hx_xray_console.py init --state-root /srv/xray/offline-state
```

The command creates private `0700` directories and a `0600` bearer token. It
does not print the token. Re-running `init` preserves the store identity and
token.

```text
offline-state/
├── api-token             # bearer secret; never bundled
├── store.json            # immutable authority=false marker
├── artifacts/            # operator evidence and immutable admission records
├── history/              # canonical, no-overwrite JSON events
├── support/              # validated, no-overwrite ZIP bundles
└── vbios/                # pre-existing .rom files; read-only inventory
```

All service-managed names are single safe leaf names beneath descriptor-opened
store directories. Traversal and user-controlled symlink components are
rejected; reads use no-follow opens and verify that a file did not change while
being read. Immutable root-owned platform aliases such as macOS `/var` are the
only ancestor-alias exception; the state root and all children must themselves
be non-symlinks. Store and subdirectory permissions are revalidated when the
store opens. Persistent writes use a private temporary file, `fsync`, and a
no-overwrite hard-link publication followed by directory `fsync`.

The token protects local confidentiality, but the store is not a signed audit
ledger. A process running as the same OS account can edit or delete files. Use
host access controls and preserve independently signed evidence where that
matters.

## CLI

The CLI emits JSON to standard output. Redirect it if a separate export is
needed; the tool deliberately has no arbitrary `--output` write path.

```console
# Static capability declaration; no state root is required.
$ python3 tools/170hx_xray_console.py capabilities

# Store status. The response explicitly says hardware-inert and reports that
# planner/report integration is offline admission only.
$ python3 tools/170hx_xray_console.py status \
    --state-root /srv/xray/offline-state

# Admit a pre-generated non-executable candidate plan. The source is read,
# checked and hash-bound; it is not generated, promoted, or executed.
$ python3 tools/170hx_xray_console.py artifact-admit \
    --state-root /srv/xray/offline-state \
    --admission-id plan-review-001 \
    --kind candidate-plan \
    --source ./candidate-plan.json

# Admit one already-generated, content-closed full-report directory.
$ python3 tools/170hx_xray_console.py artifact-admit \
    --state-root /srv/xray/offline-state \
    --admission-id report-review-001 \
    --kind full-report \
    --source ./170HX-XRAY_REPORT_OUTPUT
$ python3 tools/170hx_xray_console.py artifact-list \
    --state-root /srv/xray/offline-state

# Inventory ROMs already supplied by an operator. No ROM is captured.
$ python3 tools/170hx_xray_console.py vbios-list \
    --state-root /srv/xray/offline-state

# Review a hardware-inert typed workflow from stdin.
$ printf '%s\n' '{"campaign_id":"review-001","card_identity_sha256":null,"artifact_sha256":null}' | \
    python3 tools/170hx_xray_console.py workflow \
      --kind vbios-flash --context -

# Obtain stop-first recovery guidance.
$ python3 tools/170hx_xray_console.py recovery \
    --scenario ambiguous-pulse --campaign-id review-001

# Append a canonical event from a non-symlink JSON file.
$ python3 tools/170hx_xray_console.py history-add \
    --state-root /srv/xray/offline-state --event ./event-001.json
$ python3 tools/170hx_xray_console.py history-list \
    --state-root /srv/xray/offline-state

# Create, list, and independently re-inspect a support bundle.
$ python3 tools/170hx_xray_console.py support-create \
    --state-root /srv/xray/offline-state --bundle-id support-001
$ python3 tools/170hx_xray_console.py support-list \
    --state-root /srv/xray/offline-state
$ python3 tools/170hx_xray_console.py support-inspect \
    --state-root /srv/xray/offline-state --bundle support-001.zip
```

A history event has this exact schema; extra or missing keys, duplicate JSON
keys, floating-point values, nonfinite values, deep structures, invalid IDs,
and authority flags other than `false` are rejected:

```json
{
  "schema": "170hx-xray-campaign-history-event-v1",
  "event_id": "event-001",
  "campaign_id": "review-001",
  "created_utc": "2026-12-02T12:00:00+00:00",
  "category": "operator-observation",
  "status": "observed",
  "artifact_sha256": null,
  "summary": "Offline evidence reviewed",
  "details": {"reviewer": "local-operator"},
  "execution_authorized": false,
  "hardware_access_performed": false
}
```

## Local web console and API

Start the server on the IPv4 loopback interface:

```console
$ python3 tools/170hx_xray_console.py serve \
    --state-root /srv/xray/offline-state \
    --host 127.0.0.1 --port 8765
```

For the optional query-only owner check, add `--enable-hbm-preflight` to that
`serve` command. The authenticated page then enables **Check owners** for a
full PCI BDF and requested byte count. The endpoint reports
`cuda_free_memory_checked: false`, `reserve_satisfied: null`, and
`workload_eligibility_assessed: false`. `PREFLIGHT_CLEAR` means no other
compute PID was seen in one snapshot; it is not an exclusive lock.

Open `http://127.0.0.1:8765/`, then paste the content of
`offline-state/api-token` into the password field. The page itself contains no
store data and is available before authentication. Every API route requires
exactly one `Authorization: Bearer …` header. POST routes additionally
require the HMAC-derived token returned by `GET /api/v1/session` in exactly one
`X-XRAY-CSRF` header.

The server accepts only a literal IPv4 loopback bind. `Host` must identify this
local service. If a browser supplies `Origin`, it must be the same HTTP
loopback origin and port; non-browser clients may omit it. Transfer encoding,
duplicate content lengths, ambiguous/negative lengths, non-JSON content, and
bodies over 1 MiB are rejected. Idle connections have a ten-second timeout;
worker threads are daemonized and capped at 16, and address reuse is disabled
deliberately.

| Method | Route | Result |
|---|---|---|
| `GET` | `/api/v1/session` | CSRF token and `execution_authorized: false` |
| `GET` | `/api/v1/capabilities` | Exact capability states and vocabulary |
| `GET` | `/api/v1/status` | Counts plus explicit offline-admission integration status |
| `GET` | `/api/v1/history` | Hashed campaign event index |
| `POST` | `/api/v1/history` | No-overwrite event append |
| `GET` | `/api/v1/artifact-admissions` | Read-only plan/report admission index; admission is CLI-only |
| `GET` | `/api/v1/vbios/backups` | Read-only ROM names, sizes, mtimes, and SHA-256 |
| `POST` | `/api/v1/workflows/preflight` | Typed prerequisites and unavailable/manual gate |
| `POST` | `/api/v1/hbm/preflight` | Opt-in exact-BDF read-only PCI, power and compute-owner snapshot; disabled by default |
| `POST` | `/api/v1/recovery` | Stop-first manual recovery guidance |
| `GET` | `/api/v1/support-bundles` | Bundle names, sizes, and SHA-256 |
| `POST` | `/api/v1/support-bundles` | Generate and validate before atomic publication |
| `GET` | `/api/v1/support-bundles/<safe-name>.zip` | Re-inspect manifest closure and every payload hash |

Example API session:

```console
$ TOKEN=$(< /srv/xray/offline-state/api-token)
$ SESSION=$(curl --fail --silent \
    -H "Authorization: Bearer $TOKEN" \
    http://127.0.0.1:8765/api/v1/session)
# Extract csrf_token with a local JSON parser, then send both headers on POST.
```

Do not place the token in command history on a shared host. The example is for
an isolated workstation; reading it inside a short-lived process is preferable.

## VBIOS inventory and support-bundle closure

The browser never creates a backup. An operator may place a regular `.rom` file
directly in `vbios/`; symlinks and non-regular files are ignored. Inventory
reads are bounded and report SHA-256, size, and modification time.

A generated support bundle includes regular files from `history/` and
`artifacts/`, plus a JSON VBIOS index. It excludes `api-token` and all ROM bytes.
The ZIP uses stored entries only. Before publication, inspection rejects entry
traversal, symlinks/special-file modes, compression, encryption, comments,
extra metadata, duplicates, undeclared entries, invalid manifests, hash/size
mismatches, and size/count overflow. Publication never replaces an existing
bundle.

Artifacts are operator-controlled and may themselves contain secrets. The
service can enforce structural closure; it cannot infer whether arbitrary
artifact contents are suitable for disclosure. Inspect the bundle before
sharing it.

## Offline plan and report admission

Admission is deliberately narrower than plan/report execution. The only
mutating interface is the local CLI; the authenticated HTTP API exposes a
read-only index and has no path-based admission endpoint.

For `candidate-plan`, the source has a separate 64-MiB bound (large enough for
the multi-card native planner output) and must be strict JSON with schema
`170hx-xray-candidate-plan-v1`. The admission pass independently checks the
non-executable safety boundary, rejects positive execution/authority flags,
requires unique selected profiles and unique valid card BDFs, and recomputes
`report_content_sha256_excluding_self`. The stored record contains hashes and a
strictly **envelope-only** summary, not the possibly path-bearing plan body.
`envelope_verified=true` means only that those admission fields and the native
self-digest closed. It does not mean every route, card profile, row image or
planner semantic was validated.

For `full-report`, the source must be a real non-symlink directory. Two complete
descriptor-relative passes bind file and directory inode, size, mode, mtime,
ctime and bytes, rejecting mixed-epoch mutation as well as symlinks, special
files and excessive depth/count/size. XRAY's portable generated names,
including BDF colons, plus signs and `.run.lock`, are accepted; traversal,
backslashes, control characters and overlong components are not. `SHA256SUMS`
must be canonical, sorted, content-closed and
match every regular file. `report-index.json` must use the full-report schema,
declare zero OTP/VBIOS/reset actions and no generic user shell, have valid BDFs
and mode/status, and carry component counts that exactly recompute—including
explicit skips and unsupported work. Component IDs and selected BDFs must be
unique, and the overall status must agree with the ledger (`failed` if any
component failed, `complete-with-explicit-skips` for any skip/not-requested/
unsupported entry, otherwise `complete`). Exactly one root report Markdown is
required. Admission currently covers the self-declared `170hx_full_report`
producer at version `0.8.1` and requires its 17 invariant component IDs,
including the ECC-injection and NVENC-coordinate unsupported entries and the
OTP/VBIOS/reset skipped entry. A one-component, internally consistent ledger
cannot claim full-report completeness. The producer marker and digest are
self-declared and do not authenticate the producer. This coverage floor is
version-specific; other producer versions must be inspected separately and
are not admitted as complete. A v0.8.1 envelope without `report_mode` is
recorded as `legacy-unspecified` without inferring benchmark coverage.

For this reviewed producer version, `complete` is not a qualified status:
the producer always emits the three explicit unsupported/skipped components.
The offline store accepts genuine `complete-with-explicit-skips` and `failed`
envelopes, while refusing a fabricated `complete` claim. Rejected source
directories remain available for manual, explicitly partial/unverified
inspection outside the admission index. The index never asserts that each
listed component really ran or that the report is physically true.

The immutable admission record retains the complete relative path/hash/size
inventory, report/index/Markdown hashes and explicit status counts. It always
sets semantic correctness and physical truth to false. It does not retain the
full report bytes; preserve the separately sealed source if later byte access
is required. A structurally admitted artifact can still be wrong, stale,
unauthorized, unsafe, or physically untrue.

The final pre-glitch regression admitted the retained 9,026,400-byte candidate
as an envelope only: four cards, 24 profiles, source SHA-256
`45ff130f48747f240b4cbfa7d05b31a2de0435d31ca89ae55b1b849f15c12c8e`,
with semantic and physical truth both false. It separately admitted the
retained 2,575-entry report as `legacy-unspecified` and
`complete-with-explicit-skips`; its manifest SHA-256 is
`e5bdb1dd9c8675c79e60cdc7a20de31d67cf58fa1d02baf298379c59a24b247e`.
Those hashes identify the tested private artifacts but do not redistribute or
promote them.

## Deliberate parity gaps

This integration does **not** provide:

- plan generation, plan promotion, report generation, route promotion, or
  automatic epoch advancement (only structural/hash admission exists);
- a multi-user identity system, TLS, remote bind, upload service, database, or
  cryptographically signed history ledger;
- workload stop, driver bind/unbind, module management, or device ownership;
- CUDA free-memory or reserve validation through the read-only HBM owner
  endpoint; a later owner or graphics user may appear after its snapshot;
- rail control, cold-cycle sensing, boot-ID attestation, or automatic recapture;
- Pico/Pico 2/ESP32/PMBus discovery, firmware flashing, campaign execution, or
  waveform telemetry;
- VBIOS acquisition, validation against board identity, flash, restore, or
  external-SPI recovery execution;
- a kernel sealed-manifest executor, glitch eligibility decision, OTP/FF/FPF/
  IFF/SW-IFF/RIR execution, or any generic register writer;
- proof that a manual action occurred, that a card is safe, or that any roadmap
  feature is physically validated.

Those operations stay `manual-only` or `not-supported`, never `complete`.

## Verification

The focused suite exercises positive behavior and adversarial failures:

```console
$ python3 -m unittest tests.test_operational_ux -v
$ ruff check --no-cache xray_operational_ux.py \
    tools/170hx_xray_console.py tests/test_operational_ux.py
$ bandit -q -r xray_operational_ux.py \
    tools/170hx_xray_console.py tests/test_operational_ux.py
```

Coverage includes no-overwrite history and support bundles, store/token
permissions, symlink/traversal rejection, stalled atomic writes, strict JSON,
ZIP closure and hidden metadata, bearer/CSRF enforcement, Host/Origin policy,
duplicate length and transfer-encoding rejection, loopback-only binding,
shutdown policy, candidate-plan self-digest/authority checks, full-report
manifest closure/status/skip/safety checks, immutable admission listing, typed
unavailable/manual gates, the opt-in HBM preflight's bearer/CSRF, request and
identity checks, and the absence of a command runner or hardware execution
command. The current operational UX module passes 45 tests.

Two [12 December live loopback HTTP calls](../R&D/research-evidence/phase9-readonly-hbm-preflight-api-2026-12-12.md)
returned `BLOCKED` for one occupied `20c2` card and `PREFLIGHT_CLEAR` for
another with no visible compute PID. Both used authentication and CSRF; both
reported no CUDA workload or free-memory check. They verify the two query
branches at their observed instants, not memory capacity or data integrity.

Before artifact admission was added on 2026-12-02, a real loopback instance was
also queried with Postman CLI
1.75.0 using `--no-report-events`. The authenticated status request returned
HTTP 200 and passed two contract assertions covering the inert authority flags,
then-foundation-only scope and then-absent planner/report integration (exit 0).
That dated HTTP result is not relabeled as validation of the later admission
routes; the local adversarial API tests cover the new read-only index. The
unauthenticated request returned the intended HTTP 401 with both authority
flags false. This proves the local HTTP boundary exercised in that run; it does
not prove any external service or hardware behavior.
