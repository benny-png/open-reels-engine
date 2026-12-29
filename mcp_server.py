#!/usr/bin/env python3
"""Self-hosted OAuth 2.1 + Streamable HTTP Remote MCP Server for open-reels-engine.

Implements:
  - RFC 9728 Protected Resource Metadata (/.well-known/oauth-protected-resource)
  - RFC 8414 Authorization Server Metadata (/.well-known/oauth-authorization-server,
    /.well-known/openid-configuration)
  - RFC 7591 Dynamic Client Registration (POST /oauth/register)
  - OAuth 2.1 Authorization Code + PKCE (S256) + Refresh Token (/oauth/authorize, /oauth/token)
  - Streamable HTTP MCP (/mcp: initialize, notifications/initialized, ping, tools/list, tools/call)

Pure Python 3.12 stdlib + `requests` (zero extra dependencies).
Zero docker.sock exposure — host-level tasks are queued via memory/mcp_jobs_queue.json
and executed by run_mcp_jobs.sh on cron.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import threading
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import requests

ROOT = Path(os.environ.get("MCP_WORK_DIR", Path(__file__).resolve().parent))
PUBLIC_BASE = os.environ.get("MCP_PUBLIC_BASE", "https://reels-mcp.example.com").rstrip("/")
RESOURCE_URL = f"{PUBLIC_BASE}/mcp"
PROTECTED_META_URL = f"{PUBLIC_BASE}/.well-known/oauth-protected-resource"
ADMIN_PASS = os.environ.get("MCP_ADMIN_PASS", "")
STATIC_CLIENT_ID = os.environ.get("MCP_STATIC_CLIENT_ID", "")
STATIC_CLIENT_SECRET = os.environ.get("MCP_STATIC_CLIENT_SECRET", "")

POSTIZ_BASE = os.environ.get("POSTIZ_BASE_URL", "http://postiz:5000").rstrip("/")
POSTIZ_KEY = os.environ.get("POSTIZ_API_KEY", "")

QUEUE_FILE = ROOT / "queue" / "scripts_pack_20.json"
FACTORY_STATE_FILE = ROOT / "memory" / "factory_state.json"
OAUTH_STATE_FILE = ROOT / "memory" / "mcp_oauth_state.json"
JOBS_QUEUE_FILE = ROOT / "memory" / "mcp_jobs_queue.json"
JOB_RESULTS_DIR = ROOT / "memory" / "job_results"
TRENDS_TSV = ROOT / "memory" / "trends.tsv"
OUTLIERS_TSV = ROOT / "memory" / "outliers.tsv"
LOGS_DIR = ROOT / "logs"

ALLOWED_LOGS = {
    "factory.log",
    "daily.log",
    "comments.log",
    "weekly.log",
    "agy_refill.log",
    "mcp_jobs.log",
}

STATE_LOCK = threading.Lock()
JOB_LOCK = threading.Lock()
ACCESS_TTL_S = 7 * 24 * 3600
REFRESH_TTL_S = 180 * 24 * 3600
CODE_TTL_S = 300


def now_ts() -> float:
    return time.time()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def atomic_write_json(path: Path, data: Any, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    if mode is not None:
        os.chmod(tmp, mode)
    tmp.replace(path)
    if mode is not None:
        os.chmod(path, mode)


def load_oauth_state() -> dict[str, Any]:
    if OAUTH_STATE_FILE.exists():
        try:
            st = json.loads(OAUTH_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            st = {}
    else:
        st = {}
    st.setdefault("clients", {})
    st.setdefault("codes", {})
    st.setdefault("access_tokens", {})
    st.setdefault("refresh_tokens", {})
    if STATIC_CLIENT_ID:
        st["clients"].setdefault(
            STATIC_CLIENT_ID,
            {
                "client_id": STATIC_CLIENT_ID,
                "client_secret": STATIC_CLIENT_SECRET,
                "client_name": "Static MCP Client",
                "redirect_uris": [],
                "token_endpoint_auth_method": "client_secret_post" if STATIC_CLIENT_SECRET else "none",
                "static": True,
            },
        )
    # Prune expired codes/tokens opportunistically
    t = now_ts()
    st["codes"] = {k: v for k, v in st["codes"].items() if v.get("exp", 0) > t}
    st["access_tokens"] = {k: v for k, v in st["access_tokens"].items() if v.get("exp", 0) > t}
    st["refresh_tokens"] = {k: v for k, v in st["refresh_tokens"].items() if v.get("exp", 0) > t}
    return st


def save_oauth_state(st: dict[str, Any]) -> None:
    atomic_write_json(OAUTH_STATE_FILE, st, mode=0o600)


def pkce_s256(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def parse_basic_auth(auth_header: str) -> tuple[str, str]:
    if not auth_header.startswith("Basic "):
        return "", ""
    try:
        raw = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
        if ":" in raw:
            cid, csec = raw.split(":", 1)
            return urllib.parse.unquote_plus(cid), urllib.parse.unquote_plus(csec)
    except Exception:
        pass
    return "", ""


def is_valid_token(auth_header: str) -> bool:
    if not auth_header.lower().startswith("bearer "):
        return False
    tok = auth_header[7:].strip()
    if not tok:
        return False
    with STATE_LOCK:
        st = load_oauth_state()
        rec = st["access_tokens"].get(tok)
        return bool(rec and rec.get("exp", 0) > now_ts())


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "factory_status",
        "description": "Get live Reels factory status: queue counts, factory stats, recent log timestamp, and upcoming Postiz scheduled/published posts.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "list_queue",
        "description": "List scripts from queue/scripts_pack_20.json, optionally filtered by status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["all", "pending", "scheduled", "rendering", "failed"],
                    "default": "all",
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 25},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_trends",
        "description": "Read the latest live trending topics (YouTube outliers + Google Trends RSS) collected by scout_trends.py and scout_outliers.py.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_lines": {"type": "integer", "minimum": 5, "maximum": 80, "default": 25},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "add_script",
        "description": "Append a new pending Reels script to queue/scripts_pack_20.json (vox_editorial, chat_drama, versus_debate, obsidian_stage, paper_roundup, story_explainer, animal_3d_build, or ps2_cutscene_3d). The 24/7 factory will render and schedule it automatically.",
        "inputSchema": {
            "type": "object",
            "required": ["id", "format", "title", "topic", "cta_keyword", "beats", "caption_lines"],
            "properties": {
                "id": {"type": "string", "description": "Unique slug ID, e.g. trend_mobile_01_topic"},
                "format": {"type": "string", "enum": ["vox_editorial", "chat_drama", "versus_debate", "obsidian_stage", "paper_roundup", "story_explainer", "animal_3d_build", "ps2_cutscene_3d"]},
                "niche": {"type": "string", "default": "trending"},
                "title": {"type": "string", "maxLength": 90},
                "topic": {"type": "string"},
                "cta_keyword": {"type": "string"},
                "tts_engine": {"type": "string", "enum": ["auto", "kokoro", "gemini_tts", "edge"]},
                "caption_lines": {"type": "array", "items": {"type": "string"}},
                "beats": {"type": "array", "items": {"type": "object"}},
                "vox_data": {"type": "object"},
                "chat_data": {"type": "object"},
                "vs_data": {"type": "object"},
                "obs_data": {"type": "object"},
                "roundup_data": {"type": "object"},
                "story_data": {"type": "object"},
            },
        },
    },
    {
        "name": "get_logs",
        "description": "Return the last N lines of a pipeline log file on the Ecofy VPS.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "log_name": {
                    "type": "string",
                    "enum": sorted(ALLOWED_LOGS),
                    "default": "factory.log",
                },
                "lines": {"type": "integer", "minimum": 5, "maximum": 120, "default": 40},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "trigger_job",
        "description": "Queue a host-side action on the Ecofy VPS (executed within ~60s by cron): render_now (builds next pending Reel), scout_now (refreshes trends), or agy_prompt (runs Antigravity CLI prompt if signed in).",
        "inputSchema": {
            "type": "object",
            "required": ["action"],
            "properties": {
                "action": {"type": "string", "enum": ["render_now", "scout_now", "agy_prompt"]},
                "prompt": {"type": "string", "description": "Required when action='agy_prompt'."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_job_result",
        "description": "Check the status (queued/running/done/error) and output of a job previously created by trigger_job.",
        "inputSchema": {
            "type": "object",
            "required": ["job_id"],
            "properties": {
                "job_id": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
]


def tool_factory_status(_args: dict[str, Any]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    total = 0
    if QUEUE_FILE.exists():
        items = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
        total = len(items)
        for it in items:
            s = str(it.get("status", "pending"))
            counts[s] = counts.get(s, 0) + 1

    fstate: dict[str, Any] = {}
    if FACTORY_STATE_FILE.exists():
        try:
            fstate = json.loads(FACTORY_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    last_log_line = ""
    flog = LOGS_DIR / "factory.log"
    if flog.exists():
        lines = flog.read_text(encoding="utf-8", errors="replace").splitlines()
        last_log_line = lines[-1][:220] if lines else ""

    postiz_summary: dict[str, Any] = {"ok": False}
    if POSTIZ_KEY:
        try:
            now = datetime.now(timezone.utc)
            r = requests.get(
                f"{POSTIZ_BASE}/api/public/v1/posts",
                headers={"Authorization": POSTIZ_KEY},
                params={
                    "startDate": (now - timedelta(days=1)).isoformat(),
                    "endDate": (now + timedelta(days=7)).isoformat(),
                },
                timeout=12,
            )
            r.raise_for_status()
            raw = r.json()
            posts = raw.get("posts", raw) if isinstance(raw, dict) else raw
            state_counts: dict[str, int] = {}
            upcoming = []
            for p in sorted(posts or [], key=lambda x: str(x.get("publishDate", ""))):
                st = str(p.get("state", ""))
                state_counts[st] = state_counts.get(st, 0) + 1
                if st == "QUEUE" and len(upcoming) < 9:
                    integ = p.get("integration") or {}
                    upcoming.append(
                        {
                            "publishDate": str(p.get("publishDate", ""))[:16],
                            "provider": integ.get("providerIdentifier"),
                            "id": p.get("id"),
                        }
                    )
            postiz_summary = {"ok": True, "counts": state_counts, "next_queued": upcoming}
        except Exception as exc:
            postiz_summary = {"ok": False, "error": str(exc)[:180]}

    return {
        "checked_at": now_iso(),
        "queue": {"total": total, "by_status": counts},
        "factory_state": fstate,
        "last_factory_log_line": last_log_line,
        "postiz": postiz_summary,
    }


def tool_list_queue(args: dict[str, Any]) -> dict[str, Any]:
    filt = args.get("status", "all")
    limit = max(1, min(50, int(args.get("limit", 25))))
    if not QUEUE_FILE.exists():
        return {"items": []}
    items = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    out = []
    for it in items:
        st = it.get("status", "pending")
        if filt != "all" and st != filt:
            continue
        out.append(
            {
                "id": it.get("id"),
                "status": st,
                "format": it.get("format"),
                "niche": it.get("niche"),
                "title": it.get("title"),
                "scheduled_for": it.get("scheduled_for"),
                "cta_keyword": it.get("cta_keyword"),
            }
        )
        if len(out) >= limit:
            break
    return {"filter": filt, "count": len(out), "items": out}


def tool_get_trends(args: dict[str, Any]) -> dict[str, Any]:
    max_lines = max(5, min(80, int(args.get("max_lines", 25))))
    res: dict[str, Any] = {}
    if TRENDS_TSV.exists():
        lines = TRENDS_TSV.read_text(encoding="utf-8", errors="replace").splitlines()
        res["trends_tsv"] = "\n".join(lines[:max_lines])
    if OUTLIERS_TSV.exists():
        lines = OUTLIERS_TSV.read_text(encoding="utf-8", errors="replace").splitlines()
        res["outliers_tsv"] = "\n".join(lines[:max_lines])
    if not res:
        res["note"] = "No trend files yet — call trigger_job(action='scout_now')."
    return res


def tool_add_script(args: dict[str, Any]) -> dict[str, Any]:
    sid = str(args.get("id", "")).strip()
    fmt = str(args.get("format", "")).strip()
    title = str(args.get("title", "")).strip()
    if not sid or not all(c.isalnum() or c in "_-" for c in sid):
        raise ValueError("id must be non-empty alphanumeric/underscore/hyphen.")
    if fmt not in ("vox_editorial", "chat_drama", "versus_debate", "obsidian_stage", "paper_roundup", "story_explainer", "animal_3d_build", "ps2_cutscene_3d"):
        raise ValueError("format must be vox_editorial, chat_drama, versus_debate, obsidian_stage, paper_roundup, story_explainer, animal_3d_build, or ps2_cutscene_3d.")
    if not title or len(title) > 90:
        raise ValueError("title must be 1..90 chars.")
    beats = args.get("beats") or []
    if len(beats) < 4:
        raise ValueError("beats must contain at least 4 beat objects with id/voiceover/emphasis.")

    if fmt == "chat_drama" and not args.get("chat_data"):
        raise ValueError("chat_drama requires chat_data.")
    if fmt == "versus_debate" and not args.get("vs_data"):
        raise ValueError("versus_debate requires vs_data.")

    with JOB_LOCK:
        items = json.loads(QUEUE_FILE.read_text(encoding="utf-8")) if QUEUE_FILE.exists() else []
        if any(x.get("id") == sid for x in items):
            raise ValueError(f"Script id already exists: {sid}")
        entry: dict[str, Any] = {
            "id": sid,
            "status": "pending",
            "format": fmt,
            "niche": str(args.get("niche") or "trending"),
            "title": title,
            "topic": str(args.get("topic") or "TRENDING · 2026"),
            "cta_keyword": str(args.get("cta_keyword") or "MORE").upper(),
            "voice": (
                "am_puck" if fmt == "ps2_cutscene_3d"
                else "am_michael" if fmt in ("animal_3d_build", "story_explainer")
                else "en-US-BrianMultilingualNeural"
            ),
            "rate": "+8%",
            "tts_engine": str(args.get("tts_engine") or "auto"),
            "caption_lines": list(args.get("caption_lines") or [title]),
            "beats": beats,
            "added_via": "gemini_mcp",
            "added_at": now_iso(),
        }
        for extra in ("vox_data", "chat_data", "vs_data", "obs_data", "roundup_data", "story_data"):
            if args.get(extra):
                entry[extra] = args[extra]
        items.append(entry)
        atomic_write_json(QUEUE_FILE, items)
    pending = sum(1 for x in items if x.get("status", "pending") == "pending")
    return {"ok": True, "id": sid, "total_scripts": len(items), "pending_scripts": pending}


def tool_get_logs(args: dict[str, Any]) -> dict[str, Any]:
    name = str(args.get("log_name") or "factory.log")
    if name not in ALLOWED_LOGS:
        raise ValueError(f"Invalid log_name. Allowed: {sorted(ALLOWED_LOGS)}")
    n = max(5, min(120, int(args.get("lines", 40))))
    lp = LOGS_DIR / name
    if not lp.exists():
        return {"log_name": name, "lines": [], "note": "Log file does not exist yet."}
    rows = lp.read_text(encoding="utf-8", errors="replace").splitlines()
    return {"log_name": name, "tail_count": min(n, len(rows)), "content": "\n".join(rows[-n:])}


def tool_trigger_job(args: dict[str, Any]) -> dict[str, Any]:
    action = str(args.get("action") or "").strip()
    if action not in ("render_now", "scout_now", "agy_prompt"):
        raise ValueError("action must be render_now, scout_now, or agy_prompt.")
    prompt = str(args.get("prompt") or "").strip()
    if action == "agy_prompt" and not prompt:
        raise ValueError("prompt is required when action='agy_prompt'.")
    if len(prompt) > 4000:
        raise ValueError("prompt exceeds 4000 char limit.")

    job_id = f"job_{int(now_ts())}_{secrets.token_hex(4)}"
    job = {
        "job_id": job_id,
        "action": action,
        "prompt": prompt,
        "status": "queued",
        "created_at": now_iso(),
    }
    with JOB_LOCK:
        queue = json.loads(JOBS_QUEUE_FILE.read_text(encoding="utf-8")) if JOBS_QUEUE_FILE.exists() else []
        queue.append(job)
        atomic_write_json(JOBS_QUEUE_FILE, queue[-100:])
        atomic_write_json(JOB_RESULTS_DIR / f"{job_id}.json", job)
    return {
        "ok": True,
        "job_id": job_id,
        "status": "queued",
        "action": action,
        "note": "Dispatched to host cron (runs every minute). Call get_job_result to check progress.",
    }


def tool_get_job_result(args: dict[str, Any]) -> dict[str, Any]:
    job_id = str(args.get("job_id") or "").strip()
    if not job_id or not all(c.isalnum() or c == "_" for c in job_id):
        raise ValueError("Invalid job_id.")
    rp = JOB_RESULTS_DIR / f"{job_id}.json"
    if not rp.exists():
        return {"found": False, "job_id": job_id}
    return json.loads(rp.read_text(encoding="utf-8"))


TOOL_HANDLERS = {
    "factory_status": tool_factory_status,
    "list_queue": tool_list_queue,
    "get_trends": tool_get_trends,
    "add_script": tool_add_script,
    "get_logs": tool_get_logs,
    "trigger_job": tool_trigger_job,
    "get_job_result": tool_get_job_result,
}


# ---------------------------------------------------------------------------
# HTTP Handler
# ---------------------------------------------------------------------------


def consent_html(
    client_id: str,
    client_name: str,
    redirect_uri: str,
    state: str,
    code_challenge: str,
    code_challenge_method: str,
    scope: str,
    error: str = "",
) -> bytes:
    err_block = (
        f'<div style="background:#7f1d1d;color:#fecaca;padding:10px 14px;border-radius:10px;margin-bottom:14px;font-size:13px;">{html.escape(error)}</div>'
        if error
        else ""
    )
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Authorize Reels Factory MCP</title>
<style>
body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#070a12;color:#f1f5f9;font-family:-apple-system,Segoe UI,Roboto,sans-serif;padding:20px;}}
.card{{width:100%;max-width:420px;background:#111827;border:1px solid #1f2937;border-radius:16px;padding:28px;box-shadow:0 24px 60px rgba(0,0,0,.55);}}
.badge{{display:inline-block;padding:4px 10px;border-radius:999px;background:#064e3b;color:#6ee7b7;font-size:11px;font-weight:700;letter-spacing:.08em;}}
h1{{margin:14px 0 8px;font-size:22px;}}
p{{margin:0 0 18px;font-size:14px;line-height:1.5;color:#94a3b8;}}
label{{display:block;font-size:12px;font-weight:600;color:#cbd5e1;margin-bottom:6px;letter-spacing:.04em;}}
input[type=password]{{width:100%;box-sizing:border-box;padding:12px 14px;border-radius:10px;border:1px solid #334155;background:#0b1220;color:#fff;font-size:15px;margin-bottom:18px;}}
button{{width:100%;padding:13px;border-radius:10px;border:0;background:#10b981;color:#052e16;font-weight:800;font-size:15px;cursor:pointer;}}
button:hover{{background:#34d399;}}
.meta{{margin-top:16px;font-size:11px;color:#64748b;word-break:break-all;}}
</style>
</head>
<body>
<div class="card">
  <span class="badge">OAUTH 2.1 · PKCE</span>
  <h1>Authorize Reels Factory</h1>
  <p><strong>{html.escape(client_name)}</strong> is requesting access to your Reels Factory MCP server (status, trends, queue, logs, and job dispatch).</p>
  {err_block}
  <form method="POST" action="/oauth/authorize">
    <input type="hidden" name="client_id" value="{html.escape(client_id)}">
    <input type="hidden" name="redirect_uri" value="{html.escape(redirect_uri)}">
    <input type="hidden" name="state" value="{html.escape(state)}">
    <input type="hidden" name="code_challenge" value="{html.escape(code_challenge)}">
    <input type="hidden" name="code_challenge_method" value="{html.escape(code_challenge_method)}">
    <input type="hidden" name="scope" value="{html.escape(scope)}">
    <label for="password">MCP ADMIN PASSWORD</label>
    <input id="password" name="password" type="password" placeholder="Enter MCP_ADMIN_PASS" required autofocus>
    <button type="submit">Approve &amp; Connect</button>
  </form>
  <div class="meta">Redirect: {html.escape(redirect_uri)}</div>
</div>
</body>
</html>"""
    return doc.encode("utf-8")


class MCPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Suppress noisy access logs that could include OAuth codes in query strings
        path_only = self.path.split("?", 1)[0]
        print(f"[{now_iso()}] {self.command} {path_only}", flush=True)

    def _cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            "Authorization, Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version",
        )
        self.send_header("Access-Control-Expose-Headers", "Mcp-Session-Id, WWW-Authenticate")

    def _send_json(self, code: int, obj: Any, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._cors_headers()
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, code: int, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_unauthorized(self) -> None:
        self._send_json(
            401,
            {"error": "unauthorized", "error_description": "Bearer token required"},
            extra_headers={
                "WWW-Authenticate": f'Bearer realm="reels-mcp", resource_metadata="{PROTECTED_META_URL}"',
            },
        )

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return b""
        return self.rfile.read(min(length, 2_000_000))

    def _protected_resource_meta(self) -> dict[str, Any]:
        return {
            "resource": RESOURCE_URL,
            "authorization_servers": [PUBLIC_BASE],
            "bearer_methods_supported": ["header"],
            "scopes_supported": ["mcp:tools"],
            "resource_documentation": "https://github.com/benny-png/open-reels-engine",
        }

    def _auth_server_meta(self) -> dict[str, Any]:
        return {
            "issuer": PUBLIC_BASE,
            "authorization_endpoint": f"{PUBLIC_BASE}/oauth/authorize",
            "token_endpoint": f"{PUBLIC_BASE}/oauth/token",
            "registration_endpoint": f"{PUBLIC_BASE}/oauth/register",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "scopes_supported": ["mcp:tools"],
            "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
        }

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/health":
            self._send_json(200, {"ok": True, "service": "reels-mcp", "resource": RESOURCE_URL})
            return

        if path in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
            self._send_json(200, self._protected_resource_meta())
            return

        if path in ("/.well-known/oauth-authorization-server", "/.well-known/openid-configuration"):
            self._send_json(200, self._auth_server_meta())
            return

        if path == "/oauth/authorize":
            qs = urllib.parse.parse_qs(parsed.query)
            client_id = qs.get("client_id", [""])[0]
            redirect_uri = qs.get("redirect_uri", [""])[0]
            state = qs.get("state", [""])[0]
            cc = qs.get("code_challenge", [""])[0]
            ccm = qs.get("code_challenge_method", ["S256"])[0]
            scope = qs.get("scope", ["mcp:tools"])[0]
            if not client_id or not redirect_uri:
                self._send_json(400, {"error": "invalid_request", "error_description": "Missing client_id or redirect_uri"})
                return
            with STATE_LOCK:
                st = load_oauth_state()
                cli = st["clients"].get(client_id)
                cname = cli.get("client_name", client_id) if cli else client_id
            self._send_html(200, consent_html(client_id, cname, redirect_uri, state, cc, ccm, scope))
            return

        if path == "/mcp":
            if not is_valid_token(self.headers.get("Authorization", "")):
                self._send_unauthorized()
                return
            # Streamable HTTP clients may open GET for optional SSE notifications
            self.send_response(405)
            self.send_header("Allow", "POST, DELETE, OPTIONS")
            self._cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        self._send_json(404, {"error": "not_found"})

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/mcp":
            if not is_valid_token(self.headers.get("Authorization", "")):
                self._send_unauthorized()
                return
            self.send_response(204)
            self._cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/oauth/register":
            self._handle_register()
            return
        if path == "/oauth/authorize":
            self._handle_authorize_post()
            return
        if path == "/oauth/token":
            self._handle_token()
            return
        if path == "/mcp":
            if not is_valid_token(self.headers.get("Authorization", "")):
                self._send_unauthorized()
                return
            self._handle_mcp_post()
            return

        self._send_json(404, {"error": "not_found"})

    def _handle_register(self) -> None:
        try:
            body = json.loads(self._read_body().decode("utf-8") or "{}")
        except Exception:
            self._send_json(400, {"error": "invalid_client_metadata"})
            return
        redirect_uris = body.get("redirect_uris") or []
        if not isinstance(redirect_uris, list) or not redirect_uris:
            self._send_json(400, {"error": "invalid_redirect_uri", "error_description": "redirect_uris required"})
            return
        auth_method = str(body.get("token_endpoint_auth_method") or "none")
        client_id = f"mcp_{secrets.token_urlsafe(12)}"
        client_secret = "" if auth_method == "none" else secrets.token_urlsafe(24)
        client_name = str(body.get("client_name") or "MCP Client")[:80]
        rec = {
            "client_id": client_id,
            "client_secret": client_secret,
            "client_name": client_name,
            "redirect_uris": redirect_uris,
            "token_endpoint_auth_method": auth_method,
            "grant_types": body.get("grant_types") or ["authorization_code", "refresh_token"],
            "response_types": body.get("response_types") or ["code"],
            "client_id_issued_at": int(now_ts()),
        }
        with STATE_LOCK:
            st = load_oauth_state()
            st["clients"][client_id] = rec
            save_oauth_state(st)
        resp = {k: v for k, v in rec.items() if v != "" or k != "client_secret"}
        self._send_json(201, resp)

    def _handle_authorize_post(self) -> None:
        raw = self._read_body().decode("utf-8", errors="replace")
        form = urllib.parse.parse_qs(raw)
        client_id = form.get("client_id", [""])[0]
        redirect_uri = form.get("redirect_uri", [""])[0]
        state = form.get("state", [""])[0]
        cc = form.get("code_challenge", [""])[0]
        ccm = form.get("code_challenge_method", ["S256"])[0]
        scope = form.get("scope", ["mcp:tools"])[0]
        password = form.get("password", [""])[0]

        if not ADMIN_PASS or not hmac.compare_digest(password, ADMIN_PASS):
            with STATE_LOCK:
                st = load_oauth_state()
                cli = st["clients"].get(client_id)
                cname = cli.get("client_name", client_id) if cli else client_id
            self._send_html(401, consent_html(client_id, cname, redirect_uri, state, cc, ccm, scope, error="Invalid password."))
            return

        if ccm and ccm != "S256":
            self._send_json(400, {"error": "invalid_request", "error_description": "Only S256 PKCE supported"})
            return

        code = secrets.token_urlsafe(32)
        with STATE_LOCK:
            st = load_oauth_state()
            st["codes"][code] = {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "code_challenge": cc,
                "code_challenge_method": ccm,
                "scope": scope,
                "exp": now_ts() + CODE_TTL_S,
            }
            save_oauth_state(st)

        sep = "&" if "?" in redirect_uri else "?"
        params = {"code": code}
        if state:
            params["state"] = state
        loc = f"{redirect_uri}{sep}{urllib.parse.urlencode(params)}"
        self.send_response(302)
        self.send_header("Location", loc)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _issue_tokens(self, st: dict[str, Any], client_id: str, scope: str) -> dict[str, Any]:
        access = f"at_{secrets.token_urlsafe(32)}"
        refresh = f"rt_{secrets.token_urlsafe(32)}"
        t = now_ts()
        st["access_tokens"][access] = {"client_id": client_id, "scope": scope, "exp": t + ACCESS_TTL_S}
        st["refresh_tokens"][refresh] = {"client_id": client_id, "scope": scope, "exp": t + REFRESH_TTL_S}
        return {
            "access_token": access,
            "refresh_token": refresh,
            "token_type": "Bearer",
            "expires_in": ACCESS_TTL_S,
            "scope": scope,
        }

    def _handle_token(self) -> None:
        ctype = self.headers.get("Content-Type", "")
        raw = self._read_body().decode("utf-8", errors="replace")
        if "application/json" in ctype:
            try:
                data = json.loads(raw or "{}")
            except Exception:
                self._send_json(400, {"error": "invalid_request"})
                return
            get_p = lambda k: str(data.get(k) or "")
        else:
            form = urllib.parse.parse_qs(raw)
            get_p = lambda k: form.get(k, [""])[0]

        grant = get_p("grant_type")
        b_cid, b_sec = parse_basic_auth(self.headers.get("Authorization", ""))
        client_id = get_p("client_id") or b_cid
        client_secret = get_p("client_secret") or b_sec

        with STATE_LOCK:
            st = load_oauth_state()
            if grant == "authorization_code":
                code = get_p("code")
                rec = st["codes"].pop(code, None)
                if not rec or rec.get("exp", 0) < now_ts():
                    save_oauth_state(st)
                    self._send_json(400, {"error": "invalid_grant", "error_description": "Invalid or expired code"})
                    return
                if client_id and rec["client_id"] and client_id != rec["client_id"]:
                    save_oauth_state(st)
                    self._send_json(400, {"error": "invalid_grant", "error_description": "client_id mismatch"})
                    return
                ru = get_p("redirect_uri")
                if ru and ru != rec["redirect_uri"]:
                    save_oauth_state(st)
                    self._send_json(400, {"error": "invalid_grant", "error_description": "redirect_uri mismatch"})
                    return
                cli = st["clients"].get(rec["client_id"]) or {}
                expected_secret = cli.get("client_secret") or ""
                if expected_secret and not hmac.compare_digest(client_secret, expected_secret):
                    save_oauth_state(st)
                    self._send_json(401, {"error": "invalid_client"})
                    return
                if rec.get("code_challenge"):
                    verifier = get_p("code_verifier")
                    if not verifier or not hmac.compare_digest(pkce_s256(verifier), rec["code_challenge"]):
                        save_oauth_state(st)
                        self._send_json(400, {"error": "invalid_grant", "error_description": "PKCE verification failed"})
                        return
                tokens = self._issue_tokens(st, rec["client_id"], rec.get("scope", "mcp:tools"))
                save_oauth_state(st)
                self._send_json(200, tokens)
                return

            if grant == "refresh_token":
                rt = get_p("refresh_token")
                rec = st["refresh_tokens"].pop(rt, None)
                if not rec or rec.get("exp", 0) < now_ts():
                    save_oauth_state(st)
                    self._send_json(400, {"error": "invalid_grant", "error_description": "Invalid or expired refresh_token"})
                    return
                cli = st["clients"].get(rec["client_id"]) or {}
                expected_secret = cli.get("client_secret") or ""
                if expected_secret and not hmac.compare_digest(client_secret, expected_secret):
                    save_oauth_state(st)
                    self._send_json(401, {"error": "invalid_client"})
                    return
                tokens = self._issue_tokens(st, rec["client_id"], rec.get("scope", "mcp:tools"))
                save_oauth_state(st)
                self._send_json(200, tokens)
                return

        self._send_json(400, {"error": "unsupported_grant_type"})

    def _handle_mcp_post(self) -> None:
        try:
            payload = json.loads(self._read_body().decode("utf-8"))
        except Exception:
            self._send_json(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            return

        sess_id = self.headers.get("Mcp-Session-Id") or f"sess_{secrets.token_hex(8)}"
        hdrs = {"Mcp-Session-Id": sess_id}

        if isinstance(payload, list):
            resps = [r for r in (self._dispatch_rpc(m) for m in payload) if r is not None]
            if not resps:
                self.send_response(202)
                self._cors_headers()
                self.send_header("Mcp-Session-Id", sess_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._send_json(200, resps, extra_headers=hdrs)
            return

        resp = self._dispatch_rpc(payload)
        if resp is None:
            self.send_response(202)
            self._cors_headers()
            self.send_header("Mcp-Session-Id", sess_id)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._send_json(200, resp, extra_headers=hdrs)

    def _dispatch_rpc(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(msg, dict):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        method = msg.get("method", "")
        msg_id = msg.get("id")
        params = msg.get("params") or {}

        # Notifications have no id
        if msg_id is None:
            return None

        if method == "initialize":
            client_proto = str(params.get("protocolVersion") or "2025-11-25")
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": client_proto,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "reels-factory-mcp", "version": "1.0.0"},
                },
            }
        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
        if method == "tools/call":
            name = str(params.get("name") or "")
            args = params.get("arguments") or {}
            handler = TOOL_HANDLERS.get(name)
            if not handler:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32602, "message": f"Unknown tool: {name}"},
                }
            try:
                out = handler(args)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(out, indent=2)}],
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }


def main() -> None:
    ap = argparse.ArgumentParser(description="OAuth 2.1 Streamable HTTP MCP server for open-reels-engine")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8777)
    args = ap.parse_args()
    if not ADMIN_PASS:
        raise SystemExit("MCP_ADMIN_PASS must be set in environment.")
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    JOB_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((args.host, args.port), MCPHandler)
    print(f"reels-mcp listening on {args.host}:{args.port} (public={PUBLIC_BASE})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
