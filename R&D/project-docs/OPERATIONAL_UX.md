<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Offline operational UX and API

> **Phase 9 foundation only — hardware-inert.** This service does not run shell
> commands, open GPU or controller devices, bind drivers, change power state,
> flash a Pico, read or write SPI/VBIOS, write MMIO, or program fuses. Every
> response carries `execution_authorized: false`. A successful preflight means
> only that the offline request was represented; it never means that a hardware
> action is safe, supported, complete, approved, or authorized.

The operational UX is a Python-standard-library service over a private local
artifact store. It supplies a loopback web console, a headless JSON API, an
append-only-through-the-API campaign history, typed preflight and recovery
guidance, an inventory of pre-existing VBIOS backup files, and closed support
bundles. It is intentionally separated from XRAY's planner, report generator,
kernel helper, and every hardware transport.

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
| Planner/report integration | `not-supported` | No plan promotion, report ingestion, or automatic campaign advancement |
| OTP or other irreversible execution | `not-supported` | No generic MMIO writer and no sealed executor connection |

`implemented` always means “implemented within the narrow offline scope shown
above.” It is not a claim of full roadmap completion.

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
├── artifacts/            # operator-selected offline evidence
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

# Store status. The response explicitly says foundation-only and reports that
# planner/report integration is not supported.
$ python3 tools/170hx_xray_console.py status \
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

Open `http://127.0.0.1:8765/`, then paste the content of
`offline-state/api-token` into the password field. The page itself contains no
store data and is available before authentication. Every API route requires
exactly one `Authorization: Bearer …` header. Mutating routes additionally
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
| `GET` | `/api/v1/status` | Counts plus explicit foundation-only integration status |
| `GET` | `/api/v1/history` | Hashed campaign event index |
| `POST` | `/api/v1/history` | No-overwrite event append |
| `GET` | `/api/v1/vbios/backups` | Read-only ROM names, sizes, mtimes, and SHA-256 |
| `POST` | `/api/v1/workflows/preflight` | Typed prerequisites and unavailable/manual gate |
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

## Deliberate parity gaps

This foundation does **not** provide:

- planner or full-report ingestion, route promotion, or automatic epoch
  advancement;
- a multi-user identity system, TLS, remote bind, upload service, database, or
  cryptographically signed history ledger;
- workload stop, driver bind/unbind, module management, or device ownership;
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
$ ruff check xray_operational_ux.py \
    tools/170hx_xray_console.py tests/test_operational_ux.py
$ bandit -q -r xray_operational_ux.py \
    tools/170hx_xray_console.py tests/test_operational_ux.py
```

Coverage includes no-overwrite history and support bundles, store/token
permissions, symlink/traversal rejection, stalled atomic writes, strict JSON,
ZIP closure and hidden metadata, bearer/CSRF enforcement, Host/Origin policy,
duplicate length and transfer-encoding rejection, loopback-only binding,
shutdown policy, typed unavailable/manual gates, and the absence of a command
runner or hardware execution command.

On 2026-12-02, a real loopback instance was also queried with Postman CLI
1.75.0 using `--no-report-events`. The authenticated status request returned
HTTP 200 and passed two contract assertions covering the inert authority flags,
foundation-only scope, and absent planner/report integration (exit 0). The
unauthenticated request returned the intended HTTP 401 with both authority
flags false. This proves the local HTTP boundary exercised in that run; it does
not prove any external service or hardware behavior.
