#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Loopback operational API; optional read-only HBM owner preflight."""

import argparse
import hashlib
import hmac
import html
import importlib.util
import ipaddress
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_operational_ux_console", ROOT / "xray_operational_ux.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load the offline operational module")
UX = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(UX)


HTML = b"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>170HX-XRAY offline console</title>
<style>
body{font:15px system-ui,sans-serif;background:#0b1020;color:#e8ecf5;max-width:1050px;margin:auto;padding:2rem}
h1{color:#76d7ff}.warn{border:2px solid #ffbf69;background:#2b1d08;padding:1rem}.card{background:#151d32;padding:1rem;margin:1rem 0;border-radius:8px}input,button,select{padding:.55rem;margin:.25rem;background:#202b48;color:#fff;border:1px solid #577}button{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#060a12;padding:1rem}.bad{color:#ff8e8e}.ok{color:#83f3b4}
</style></head><body>
<h1>170HX-XRAY offline operational console</h1>
<p id="frontend-build">%%XRAY_FRONTEND_BUILD%%</p>
<div class="warn"><strong>Hardware-inert by default:</strong> this console cannot bind drivers, power-cycle a card, flash Pico/VBIOS, write MMIO, or program OTP. An explicitly enabled HBM preflight only queries PCI identity, power limit and compute owners; it never creates a CUDA context. A completed UI workflow is never execution authorization.</div>
<div class="card"><h2>Session</h2><label>API token <input id="token" type="password" size="55"></label><button onclick="connect()">Connect</button><span id="state"></span></div>
<div class="card"><h2>Status</h2><button onclick="get('/api/v1/status')">Refresh</button><button onclick="get('/api/v1/capabilities')">Capabilities</button><button onclick="get('/api/v1/history')">History</button><button onclick="get('/api/v1/artifact-admissions')">Artifact admissions</button><button onclick="get('/api/v1/vbios/backups')">VBIOS backups</button><button onclick="get('/api/v1/support-bundles')">Support bundles</button></div>
<div class="card"><h2>Read-only HBM owner preflight</h2><input id="hbm-bdf" placeholder="0000:01:00.0" required aria-label="Full PCI BDF"><input id="hbm-bytes" type="number" value="1073741824" min="4096" step="4096" aria-label="Requested bytes"><button id="hbm-check" onclick="hbmPreflight()" disabled>Check owners</button><span>Available only when the server starts with --enable-hbm-preflight. A clear result is one instant, not an exclusive GPU lock.</span></div>
<div class="card"><h2>System log summary</h2><button id="log-check" onclick="systemLog()" disabled>Read GPU/Xid/AER summary</button><span>Available only with --enable-system-log. Messages are omitted by default and the result is a bounded sample, not proof that no errors occurred.</span></div>
<div class="card"><h2>Guided workflow</h2><select id="kind"><option>driver-management</option><option>cold-power-cycle</option><option>pico-firmware-flash</option><option>vbios-backup</option><option>vbios-restore</option><option>vbios-flash</option><option>irreversible-otp</option></select><input id="campaign" value="review-001"><button onclick="workflow()">Review</button></div>
<div class="card"><h2>Recovery guidance</h2><select id="scenario"><option>controller-uncertain</option><option>link-loss</option><option>failed-vbios</option><option>ambiguous-pulse</option><option>post-cold-mismatch</option></select><button onclick="recovery()">Review stop-first guidance</button></div>
<div class="card"><h2>Campaign history</h2><input id="summary" value="Offline review recorded" size="45"><button onclick="historyAdd()">Append immutable observation</button></div>
<div class="card"><h2>Support bundles</h2><input id="bundle" value="support-001"><button onclick="supportCreate()">Create</button><button onclick="supportInspect()">Inspect</button></div>
<pre id="output">Enter the private local API token to begin.</pre>
<script>
let bearer='',csrf=''; const out=document.getElementById('output');
async function request(path,options={}){options.headers=Object.assign({'Authorization':'Bearer '+bearer},options.headers||{});let r=await fetch(path,options);let t=await r.text();let v;try{v=JSON.parse(t)}catch(e){v={error:t}}out.textContent=JSON.stringify(v,null,2);if(!r.ok)throw new Error(v.error||r.status);return v}
async function connect(){bearer=document.getElementById('token').value;try{let v=await request('/api/v1/session');csrf=v.csrf_token;document.getElementById('state').textContent=' connected';document.getElementById('state').className='ok';let caps=await request('/api/v1/capabilities');document.getElementById('hbm-check').disabled=caps.operations['hbm-preflight']!=='implemented-read-only-observation';document.getElementById('log-check').disabled=caps.operations['system-log-summary']!=='implemented-read-only-observation';await get('/api/v1/status')}catch(e){document.getElementById('state').textContent=' refused';document.getElementById('state').className='bad'}}
async function get(path){try{return await request(path)}catch(e){}}
async function post(path,value){try{return await request(path,{method:'POST',headers:{'Content-Type':'application/json','X-XRAY-CSRF':csrf},body:JSON.stringify(value)})}catch(e){}}
async function workflow(){let campaign=document.getElementById('campaign').value;await post('/api/v1/workflows/preflight',{kind:document.getElementById('kind').value,context:{campaign_id:campaign,card_identity_sha256:null,artifact_sha256:null}})}
async function recovery(){await post('/api/v1/recovery',{scenario:document.getElementById('scenario').value,campaign_id:document.getElementById('campaign').value})}
async function historyAdd(){let now=new Date();await post('/api/v1/history',{schema:'170hx-xray-campaign-history-event-v1',event_id:'event-'+now.getTime(),campaign_id:document.getElementById('campaign').value,created_utc:now.toISOString(),category:'operator-observation',status:'observed',artifact_sha256:null,summary:document.getElementById('summary').value,details:{source:'local-web-console'},execution_authorized:false,hardware_access_performed:false})}
async function supportCreate(){await post('/api/v1/support-bundles',{bundle_id:document.getElementById('bundle').value})}
async function supportInspect(){await get('/api/v1/support-bundles/'+encodeURIComponent(document.getElementById('bundle').value+'.zip'))}
async function hbmPreflight(){await post('/api/v1/hbm/preflight',{bdf:document.getElementById('hbm-bdf').value,requested_bytes:Number(document.getElementById('hbm-bytes').value)})}
async function systemLog(){await post('/api/v1/system-log',{boot:0,source:'gpu',level:7,find:'',max_events:100,include_messages:false})}
</script></body></html>"""


def frontend_source_info():
    """Describe the current on-disk XRAY frontend; never grant execution trust."""
    result = {
        "schema": "170hx-xray-frontend-source-v1",
        "source_file": "170HX-XRAY.py",
        "tool_version": None,
        "sha256": None,
        "identity_scope": "on-disk source bytes at request time",
        "execution_authorized": False,
        "hardware_access_performed": False,
    }
    try:
        source = (ROOT / "170HX-XRAY.py").read_bytes()
    except OSError:
        return result
    result["sha256"] = hashlib.sha256(source).hexdigest()
    matches = re.findall(
        rb'^TOOL_VERSION = "([0-9A-Za-z][0-9A-Za-z.+_-]*)"$',
        source, re.MULTILINE,
    )
    if len(matches) == 1:
        result["tool_version"] = matches[0].decode("ascii")
    return result


def _html_with_frontend_info():
    info = frontend_source_info()
    version = info["tool_version"] or "unavailable"
    digest = info["sha256"] or "unavailable"
    label = (f"Frontend version {version} · on-disk source SHA-256 {digest}"
             " · source identity only; not hardware execution authority")
    return HTML.replace(
        b"%%XRAY_FRONTEND_BUILD%%", html.escape(label).encode("utf-8")
    )


def emit(value):
    data = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    sys.stdout.write(data)


def read_json(path):
    if path == "-":
        data = sys.stdin.buffer.read(UX.MAX_JSON_BYTES + 1)
    else:
        source = UX._reject_symlink_components(path)
        UX._safe_leaf(source.name, "JSON input")
        directory_fd = UX._open_directory(source.parent)
        try:
            data, _ = UX._read_regular_at(directory_fd, source.name, UX.MAX_JSON_BYTES)
        finally:
            UX.os.close(directory_fd)
    return UX.strict_json_loads(data)


def _load_hbm_preflight():
    spec = importlib.util.spec_from_file_location(
        "xray_hbm_preflight_console", ROOT / "diagnostics" / "hbm_integrity.py"
    )
    if spec is None or spec.loader is None:
        raise UX.OperationalUXError("HBM preflight module is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_system_diagnostics():
    spec = importlib.util.spec_from_file_location(
        "xray_system_diagnostics_console", ROOT / "xray_system_diagnostics.py"
    )
    if spec is None or spec.loader is None:
        raise UX.OperationalUXError("system diagnostics module is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if TYPE_CHECKING:
    class ReadOnlyPreflightError(Exception):
        """The read-only query was attempted but could not establish a result."""
else:
    class ReadOnlyPreflightError(UX.OperationalUXError):
        """The read-only query was attempted but could not establish a result."""


if TYPE_CHECKING:
    class HostLogReadError(Exception):
        """The opt-in host-log read was attempted but did not complete."""
else:
    class HostLogReadError(UX.OperationalUXError):
        """The opt-in host-log read was attempted but did not complete."""


def _observe_hbm_preflight(body, hbm):
    UX._exact(body, ("bdf", "requested_bytes"), "HBM preflight request")
    try:
        selected = hbm.validate_request(
            body["bdf"],
            body["requested_bytes"],
            64 * hbm.MIB,
            1024 * hbm.MIB,
            hbm.PATTERNS,
            1.0,
        )
    except hbm.HBMError as exc:
        raise UX.OperationalUXError(str(exc)) from exc
    try:
        identity = hbm.read_ga100_pci_identity(selected)
        owners = hbm.nvidia_smi_compute_owners(selected)
        if hbm.read_ga100_pci_identity(selected) != identity:
            raise ReadOnlyPreflightError("GA100 PCI identity changed during preflight")
    except ReadOnlyPreflightError:
        raise
    except hbm.HBMError as exc:
        raise ReadOnlyPreflightError(str(exc)) from exc
    busy = bool(owners["other_compute_process_count"])
    return {
        "schema": "170hx-xray-hbm-owner-preflight-api-v1",
        "status": "BLOCKED" if busy else "PREFLIGHT_CLEAR",
        "reason": (
            "other compute process active on selected GPU"
            if busy
            else "no other compute PID seen in one preflight query"
        ),
        "bdf": selected,
        "requested_bytes": body["requested_bytes"],
        "pci_identity": identity,
        "owner_guard": owners,
        "owner_observation_scope": (
            "one PCI identity, power-limit and compute-owner snapshot; "
            "graphics and later owners not excluded"
        ),
        "cuda_free_memory_checked": False,
        "reserve_satisfied": None,
        "workload_eligibility_assessed": False,
        "gpu_workload_started": False,
        "physical_hbm_map_proven": False,
        "ecc_correction_proven": False,
        "execution_authorized": False,
        "hardware_access_performed": True,
        "read_only_observation": True,
    }


def handler_factory(store, token, hbm_preflight=None, system_log=None):
    csrf = UX.csrf_for_token(token)
    hbm_preflight_lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = "170HX-XRAY-Offline/1"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def version_string(self):
            return self.server_version

        def log_message(self, fmt, *args):
            # Never log Authorization headers or request bodies.
            sys.stderr.write(f"{self.address_string()} - {fmt % args}\n")

        def _headers(self, status, content_type, length):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'",
            )
            self.end_headers()

        def _json(self, status, value):
            body = json.dumps(
                value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
            ).encode("ascii")
            self._headers(status, "application/json; charset=ascii", len(body))
            self.wfile.write(body)

        def _error(self, status, message, *, hardware_access_performed=False):
            self.close_connection = True
            self._json(
                status,
                {
                    "error": message,
                    "execution_authorized": False,
                    "hardware_access_performed": hardware_access_performed,
                    "gpu_workload_started": False,
                },
            )

        def _authorized(self):
            supplied_values = self.headers.get_all("Authorization", [])
            supplied = supplied_values[0] if len(supplied_values) == 1 else ""
            expected = "Bearer " + token
            if not hmac.compare_digest(supplied, expected):
                self._error(401, "authentication required")
                return False
            return True

        def _csrf(self):
            supplied_values = self.headers.get_all("X-XRAY-CSRF", [])
            supplied = supplied_values[0] if len(supplied_values) == 1 else ""
            if not hmac.compare_digest(supplied, csrf):
                self._error(403, "CSRF token mismatch")
                return False
            return True

        def _body(self):
            if self.headers.get_all("Transfer-Encoding", []):
                raise UX.OperationalUXError("transfer encoding is unsupported")
            length_values = self.headers.get_all("Content-Length", [])
            if len(length_values) != 1:
                raise UX.OperationalUXError("exactly one Content-Length is required")
            raw_length = length_values[0]
            if not raw_length or len(raw_length) > 20 or not raw_length.isascii():
                raise UX.OperationalUXError("a numeric Content-Length is required")
            if not raw_length.isdigit():
                raise UX.OperationalUXError("a numeric Content-Length is required")
            length = int(raw_length)
            if length > UX.MAX_JSON_BYTES:
                raise UX.OperationalUXError("request body exceeds the size limit")
            if self.headers.get_content_type() != "application/json":
                raise UX.OperationalUXError("Content-Type must be application/json")
            data = self.rfile.read(length)
            if len(data) != length:
                raise UX.OperationalUXError("request body is truncated")
            return UX.strict_json_loads(data)

        def _request_headers_are_safe(self):
            hosts = self.headers.get_all("Host", [])
            if len(hosts) != 1:
                raise UX.OperationalUXError("Host must name this loopback service")
            host_authority = self._local_authority(hosts[0], False)
            if host_authority is None:
                raise UX.OperationalUXError("Host must name this loopback service")
            origins = self.headers.get_all("Origin", [])
            if len(origins) > 1:
                raise UX.OperationalUXError("multiple Origin headers are forbidden")
            if origins:
                origin_authority = self._local_authority(origins[0], True)
                if origin_authority != host_authority:
                    raise UX.OperationalUXError(
                        "Origin must match this loopback service"
                    )

        def _local_authority(self, value, is_origin):
            if not isinstance(value, str) or not value or len(value) > 255:
                return None
            try:
                parsed = urlsplit(value if is_origin else "http://" + value)
                port = parsed.port
            except ValueError:
                return None
            if is_origin and parsed.scheme != "http":
                return None
            if parsed.username is not None or parsed.password is not None:
                return None
            if parsed.path not in ("",) or parsed.query or parsed.fragment:
                return None
            if parsed.hostname not in ("127.0.0.1", "localhost"):
                return None
            if port != getattr(self.server, "server_port", None):
                return None
            return parsed.hostname, port

        def _guard_request(self):
            try:
                self._request_headers_are_safe()
            except ValueError as exc:
                self._error(400, str(exc))
                return False
            return True

        def do_GET(self):
            if not self._guard_request():
                return
            path = urlsplit(self.path).path
            if path == "/":
                page = _html_with_frontend_info()
                self._headers(200, "text/html; charset=utf-8", len(page))
                self.wfile.write(page)
                return
            if not self._authorized():
                return
            try:
                if path == "/api/v1/session":
                    value = {
                        "schema": "170hx-xray-api-session-v1",
                        "csrf_token": csrf,
                        "execution_authorized": False,
                        "hardware_access_performed": False,
                    }
                elif path == "/api/v1/capabilities":
                    value = UX.capabilities()
                    value["operations"]["system-log-summary"] = (
                        "implemented-read-only-observation"
                        if system_log is not None else "disabled-by-default"
                    )
                    if hbm_preflight is not None:
                        value["operations"]["hbm-preflight"] = (
                            "implemented-read-only-observation"
                        )
                        value["hardware_transport"] = "sysfs-and-nvidia-smi-query-only"
                        value["completion_claim"] = (
                            "operational-ux-offline-artifact-integration"
                            "+readonly-hbm-owner-preflight"
                        )
                    if system_log is not None:
                        value["hardware_transport"] = (
                            "sysfs-and-nvidia-smi-query-plus-local-host-log-read"
                            if hbm_preflight is not None else "local-host-log-read"
                        )
                        value["completion_claim"] += "+readonly-system-log-summary"
                elif path == "/api/v1/status":
                    value = dict(store.status())
                    value["frontend_source"] = frontend_source_info()
                elif path == "/api/v1/history":
                    value = {
                        "schema": "170hx-xray-history-index-v1",
                        "events": store.history(),
                        "execution_authorized": False,
                        "hardware_access_performed": False,
                    }
                elif path == "/api/v1/artifact-admissions":
                    value = {
                        "schema": "170hx-xray-artifact-admission-index-v1",
                        "admissions": store.artifact_admissions(),
                        "execution_authorized": False,
                        "hardware_access_performed": False,
                    }
                elif path == "/api/v1/vbios/backups":
                    value = {
                        "schema": "170hx-xray-vbios-backup-index-v1",
                        "backups": store.vbios_backups(),
                        "read_only": True,
                        "execution_authorized": False,
                        "hardware_access_performed": False,
                    }
                elif path == "/api/v1/support-bundles":
                    value = {
                        "schema": "170hx-xray-support-index-v1",
                        "bundles": store.support_bundles(),
                        "execution_authorized": False,
                        "hardware_access_performed": False,
                    }
                elif path.startswith("/api/v1/support-bundles/"):
                    name = path.removeprefix("/api/v1/support-bundles/")
                    value = store.inspect_support_bundle(name)
                else:
                    self._error(404, "endpoint not found")
                    return
                self._json(200, value)
            except (OSError, ValueError) as exc:
                self._error(422, str(exc))

        def do_POST(self):
            if not self._guard_request() or not self._authorized() or not self._csrf():
                return
            path = urlsplit(self.path).path
            try:
                body = self._body()
                if path == "/api/v1/history":
                    value = store.add_history(body)
                elif path == "/api/v1/workflows/preflight":
                    UX._exact(body, ("kind", "context"), "workflow request")
                    value = UX.guided_workflow(body["kind"], body["context"])
                elif path == "/api/v1/recovery":
                    UX._exact(body, ("scenario", "campaign_id"), "recovery request")
                    value = UX.recovery_guidance(body["scenario"], body["campaign_id"])
                elif path == "/api/v1/support-bundles":
                    UX._exact(body, ("bundle_id",), "support request")
                    value = store.create_support_bundle(body["bundle_id"])
                elif path == "/api/v1/hbm/preflight":
                    if hbm_preflight is None:
                        self._error(404, "HBM preflight is disabled")
                        return
                    if not hbm_preflight_lock.acquire(blocking=False):
                        self._error(429, "HBM preflight already running")
                        return
                    try:
                        value = hbm_preflight(body)
                    finally:
                        hbm_preflight_lock.release()
                elif path == "/api/v1/system-log":
                    if system_log is None:
                        self._error(404, "system log is disabled")
                        return
                    UX._exact(body, ("boot", "source", "level", "find",
                                     "max_events", "include_messages"),
                              "system log request")
                    if (type(body["boot"]) is not int or not -11 <= body["boot"] <= 0
                            or body["source"] not in ("gpu", "kernel", "xray", "console", "all")
                            or type(body["level"]) is not int
                            or body["level"] not in (3, 4, 7)
                            or type(body["find"]) is not str
                            or len(body["find"]) > 200
                            or not body["find"].isprintable()
                            or type(body["max_events"]) is not int
                            or not 1 <= body["max_events"] <= 200
                            or type(body["include_messages"]) is not bool):
                        raise UX.OperationalUXError("system log request is outside bounded choices")
                    value = system_log(**body)
                else:
                    self._error(404, "endpoint not found")
                    return
                self._json(200, value)
            except ReadOnlyPreflightError as exc:
                self._error(422, str(exc), hardware_access_performed=True)
            except HostLogReadError as exc:
                self._error(422, str(exc), hardware_access_performed=True)
            except (OSError, ValueError) as exc:
                self._error(422, str(exc))

    return Handler


class SafeThreadingHTTPServer(ThreadingHTTPServer):
    """Small loopback server with bounded idle sockets and explicit shutdown policy."""

    allow_reuse_address = False
    daemon_threads = True
    block_on_close = True
    request_queue_size = 16

    def __init__(self, *args, **kwargs):
        self._worker_slots = threading.BoundedSemaphore(16)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self._worker_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._worker_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._worker_slots.release()

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(10)
        return connection, address


def make_server(
    store, token, host="127.0.0.1", port=8765, *,
    enable_hbm_preflight=False, enable_system_log=False
):
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise UX.OperationalUXError(
            "API host must be a literal loopback address"
        ) from exc
    if not address.is_loopback or address.version != 4:
        raise UX.OperationalUXError("API binds only to an IPv4 loopback address")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise UX.OperationalUXError("API port is out of range")
    hbm_preflight = None
    if enable_hbm_preflight:
        hbm = _load_hbm_preflight()

        def bound_hbm_preflight(body):
            return _observe_hbm_preflight(body, hbm)

        hbm_preflight = bound_hbm_preflight

    system_log = None
    if enable_system_log:
        diagnostics = _load_system_diagnostics()

        def bound_system_log(**request):
            try:
                return diagnostics.collect_log_snapshot(**request)
            except Exception as exc:
                raise HostLogReadError("system log collection failed") from exc

        system_log = bound_system_log

    try:
        return SafeThreadingHTTPServer(
            (host, port), handler_factory(store, token, hbm_preflight, system_log)
        )
    except OSError as exc:
        raise UX.OperationalUXError(f"could not bind loopback API: {exc}") from exc


def parser():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create one private offline state root")
    init.add_argument("--state-root", required=True)
    commands.add_parser("capabilities")
    for name in (
        "status",
        "history-list",
        "artifact-list",
        "vbios-list",
        "support-list",
    ):
        command = commands.add_parser(name)
        command.add_argument("--state-root", required=True)
    add = commands.add_parser("history-add")
    add.add_argument("--state-root", required=True)
    add.add_argument("--event", required=True)
    admit = commands.add_parser(
        "artifact-admit", help="admit one pre-generated offline artifact"
    )
    admit.add_argument("--state-root", required=True)
    admit.add_argument("--admission-id", required=True)
    admit.add_argument("--kind", choices=UX.ADMISSION_KINDS, required=True)
    admit.add_argument("--source", required=True)
    workflow = commands.add_parser("workflow")
    workflow.add_argument("--kind", choices=UX.WORKFLOW_KINDS, required=True)
    workflow.add_argument("--context", required=True)
    recovery = commands.add_parser("recovery")
    recovery.add_argument("--scenario", choices=UX.RECOVERY_SCENARIOS, required=True)
    recovery.add_argument("--campaign-id", required=True)
    create = commands.add_parser("support-create")
    create.add_argument("--state-root", required=True)
    create.add_argument("--bundle-id", required=True)
    inspect = commands.add_parser("support-inspect")
    inspect.add_argument("--state-root", required=True)
    inspect.add_argument("--bundle", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--state-root", required=True)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument(
        "--enable-hbm-preflight",
        action="store_true",
        help="opt in to authenticated, query-only PCI/power/compute-owner checks",
    )
    serve.add_argument(
        "--enable-system-log", action="store_true",
        help="opt in to authenticated bounded host journal summaries",
    )
    return ap


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        if args.command == "init":
            root = UX.initialize_state_root(args.state_root)
            emit(
                {
                    "schema": UX.STORE_SCHEMA,
                    "state_root": str(root),
                    "token_file": str(root / "api-token"),
                    "execution_authorized": False,
                    "hardware_access_performed": False,
                }
            )
            return 0
        if args.command == "capabilities":
            emit(UX.capabilities())
            return 0
        if args.command == "workflow":
            emit(UX.guided_workflow(args.kind, read_json(args.context)))
            return 0
        if args.command == "recovery":
            emit(UX.recovery_guidance(args.scenario, args.campaign_id))
            return 0
        with UX.OperationalStore(args.state_root) as store:
            if args.command == "status":
                value = store.status()
            elif args.command == "history-list":
                value = {
                    "schema": "170hx-xray-history-index-v1",
                    "events": store.history(),
                    "execution_authorized": False,
                    "hardware_access_performed": False,
                }
            elif args.command == "artifact-list":
                value = {
                    "schema": "170hx-xray-artifact-admission-index-v1",
                    "admissions": store.artifact_admissions(),
                    "execution_authorized": False,
                    "hardware_access_performed": False,
                }
            elif args.command == "vbios-list":
                value = {
                    "schema": "170hx-xray-vbios-backup-index-v1",
                    "backups": store.vbios_backups(),
                    "read_only": True,
                    "execution_authorized": False,
                    "hardware_access_performed": False,
                }
            elif args.command == "support-list":
                value = {
                    "schema": "170hx-xray-support-index-v1",
                    "bundles": store.support_bundles(),
                    "execution_authorized": False,
                    "hardware_access_performed": False,
                }
            elif args.command == "history-add":
                value = store.add_history(read_json(args.event))
            elif args.command == "artifact-admit":
                value = store.admit_artifact(args.admission_id, args.kind, args.source)
            elif args.command == "support-create":
                value = store.create_support_bundle(args.bundle_id)
            elif args.command == "support-inspect":
                value = store.inspect_support_bundle(args.bundle)
            elif args.command == "serve":
                token = store.read_token()
                with make_server(
                    store,
                    token,
                    args.host,
                    args.port,
                    enable_hbm_preflight=args.enable_hbm_preflight,
                    enable_system_log=args.enable_system_log,
                ) as server:
                    print(
                        "{} console: http://{}:{}/".format(
                            "read-only HBM preflight"
                            if args.enable_hbm_preflight
                            else "offline",
                            *server.server_address,
                        ),
                        file=sys.stderr,
                    )
                    try:
                        server.serve_forever()
                    except KeyboardInterrupt:
                        print("offline console: stopped", file=sys.stderr)
                        return 130
                return 0
            else:
                raise UX.OperationalUXError("unsupported command")
            emit(value)
        return 0
    except (OSError, UX.OperationalUXError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
