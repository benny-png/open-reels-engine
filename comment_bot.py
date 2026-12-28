#!/usr/bin/env python3
"""24/7 keyword comment auto-responder for Instagram and YouTube.

Reads OAuth tokens injected by run_comments.sh (pulled live from Postiz Postgres).
Never logs tokens or secrets. Tracks replied comment IDs in /work/memory/replied_comments.json.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

try:
    from notify_email import send_email
except Exception:
    def send_email(subject: str, body: str, level: str = "info", to_addr: str | None = None) -> bool:
        return False

ERROR_ALERT_COOLDOWN_S = 6 * 3600

STATE_PATH = Path(os.environ.get("COMMENT_STATE_PATH", "/work/memory/replied_comments.json"))
IG_GRAPH_BASE = "https://graph.facebook.com/v25.0"
YT_API_BASE = "https://www.googleapis.com/youtube/v3"

DEFAULT_KEYWORDS = "PIPELINE,SETUP,LINK,CODE,STACK,AGENT,REPO"
DEFAULT_REPLY = (
    "Here's the free $0 open-source Reels engine (HyperFrames + GSAP + Postiz): "
    "https://github.com/benny-png/open-reels-engine — fork it and ask if you get stuck!"
)


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            return {
                "ig": list(data.get("ig", [])),
                "yt": list(data.get("yt", [])),
                "last_error_alert_ts": float(data.get("last_error_alert_ts", 0.0)),
            }
        except Exception as exc:
            print(f"[{now_utc()}] [WARN] Failed reading {STATE_PATH}: {exc}")
    return {"ig": [], "yt": [], "last_error_alert_ts": 0.0}


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    trimmed = {
        "ig": state["ig"][-5000:],
        "yt": state["yt"][-5000:],
        "last_error_alert_ts": float(state.get("last_error_alert_ts", 0.0)),
    }
    STATE_PATH.write_text(json.dumps(trimmed, indent=2) + "\n", encoding="utf-8")


def matches_keyword(text: str, keywords: list[str]) -> bool:
    upper = (text or "").upper()
    return any(kw in upper for kw in keywords)


def process_instagram(
    token: str,
    ig_user_id: str,
    keywords: list[str],
    reply_text: str,
    state: dict[str, Any],
    dry_run: bool,
    events: list[str],
    auth_errors: list[str],
    own_username: str = os.environ.get("IG_OWN_USERNAME", ""),
) -> int:
    replied_set = set(state["ig"])
    actions = 0

    try:
        r = requests.get(
            f"{IG_GRAPH_BASE}/{ig_user_id}/media",
            params={"fields": "id,permalink", "limit": 10, "access_token": token},
            timeout=20,
        )
        if not r.ok:
            msg = f"[IG] media list HTTP {r.status_code}: {r.text[:250]}"
            print(f"[{now_utc()}] ERROR {msg}")
            if r.status_code in (400, 401, 403):
                auth_errors.append(msg)
            return 0
        media_items: list[dict[str, Any]] = r.json().get("data", [])
    except Exception as exc:
        print(f"[{now_utc()}] [IG] ERROR media list request failed: {exc}")
        return 0

    scanned_comments = 0
    for item in media_items:
        media_id = item.get("id", "")
        if not media_id:
            continue
        try:
            cr = requests.get(
                f"{IG_GRAPH_BASE}/{media_id}/comments",
                params={
                    "fields": "id,text,username,replies{id,username}",
                    "limit": 50,
                    "access_token": token,
                },
                timeout=20,
            )
            if not cr.ok:
                print(
                    f"[{now_utc()}] [IG] ERROR comments HTTP {cr.status_code} "
                    f"on {media_id}: {cr.text[:250]}"
                )
                continue
            comments: list[dict[str, Any]] = cr.json().get("data", [])
        except Exception as exc:
            print(f"[{now_utc()}] [IG] ERROR comments fetch failed on {media_id}: {exc}")
            continue

        for c in comments:
            scanned_comments += 1
            cid = str(c.get("id", ""))
            user = str(c.get("username", ""))
            text = str(c.get("text", ""))
            if not cid or cid in replied_set:
                continue
            if own_username and user.lower() == own_username.lower():
                continue
            existing_replies = (c.get("replies") or {}).get("data", [])
            if own_username and any(str(rep.get("username", "")).lower() == own_username.lower() for rep in existing_replies):
                replied_set.add(cid)
                state["ig"].append(cid)
                continue
            if not matches_keyword(text, keywords):
                continue

            if dry_run:
                print(f"[{now_utc()}] [IG] DRY-RUN would reply to @{user} on {media_id} ({cid})")
                actions += 1
                continue

            rr = requests.post(
                f"{IG_GRAPH_BASE}/{cid}/replies",
                data={"message": reply_text, "access_token": token},
                timeout=20,
            )
            if rr.ok:
                replied_set.add(cid)
                state["ig"].append(cid)
                actions += 1
                ev = f"Instagram @{user} (media {media_id}): {text[:120]}"
                events.append(ev)
                print(f"[{now_utc()}] [IG] replied to @{user} on {media_id}")
            else:
                print(
                    f"[{now_utc()}] [IG] ERROR reply HTTP {rr.status_code} "
                    f"on {cid}: {rr.text[:250]}"
                )

    print(
        f"[{now_utc()}] [IG] OK media={len(media_items)} "
        f"comments_scanned={scanned_comments} replies={actions}"
    )
    return actions


def process_youtube(
    token: str,
    channel_id: str,
    keywords: list[str],
    reply_text: str,
    state: dict[str, Any],
    dry_run: bool,
    events: list[str],
    auth_errors: list[str],
) -> int:
    replied_set = set(state["yt"])
    actions = 0
    headers = {"Authorization": f"Bearer {token}"}

    try:
        r = requests.get(
            f"{YT_API_BASE}/commentThreads",
            headers=headers,
            params={
                "part": "snippet,replies",
                "allThreadsRelatedToChannelId": channel_id,
                "maxResults": 25,
                "order": "time",
            },
            timeout=20,
        )
        if not r.ok:
            msg = f"[YT] commentThreads HTTP {r.status_code}: {r.text[:250]}"
            print(f"[{now_utc()}] ERROR {msg}")
            if r.status_code in (401, 403):
                auth_errors.append(msg)
            return 0
        threads: list[dict[str, Any]] = r.json().get("items", [])
    except Exception as exc:
        print(f"[{now_utc()}] [YT] ERROR commentThreads request failed: {exc}")
        return 0

    for th in threads:
        tid = str(th.get("id", ""))
        top = (th.get("snippet") or {}).get("topLevelComment") or {}
        snip = top.get("snippet") or {}
        author_ch = (snip.get("authorChannelId") or {}).get("value", "")
        author_name = str(snip.get("authorDisplayName", "user"))
        text = str(snip.get("textOriginal") or snip.get("textDisplay") or "")
        if not tid or tid in replied_set:
            continue
        if author_ch == channel_id:
            continue
        existing_replies = (th.get("replies") or {}).get("comments", [])
        if any(
            ((rep.get("snippet") or {}).get("authorChannelId") or {}).get("value", "") == channel_id
            for rep in existing_replies
        ):
            replied_set.add(tid)
            state["yt"].append(tid)
            continue
        if not matches_keyword(text, keywords):
            continue

        if dry_run:
            print(f"[{now_utc()}] [YT] DRY-RUN would reply to {author_name} on {tid}")
            actions += 1
            continue

        rr = requests.post(
            f"{YT_API_BASE}/comments",
            headers=headers,
            params={"part": "snippet"},
            json={"snippet": {"parentId": tid, "textOriginal": reply_text}},
            timeout=20,
        )
        if rr.ok:
            replied_set.add(tid)
            state["yt"].append(tid)
            actions += 1
            events.append(f"YouTube {author_name} (thread {tid}): {text[:120]}")
            print(f"[{now_utc()}] [YT] replied to {author_name} on {tid}")
        else:
            print(f"[{now_utc()}] [YT] ERROR reply HTTP {rr.status_code} on {tid}: {rr.text[:250]}")

    print(f"[{now_utc()}] [YT] OK threads_scanned={len(threads)} replies={actions}")
    return actions


def main() -> None:
    ap = argparse.ArgumentParser(description="IG + YT keyword comment auto-responder")
    ap.add_argument("--dry-run", action="store_true", help="Scan only; do not post replies")
    args = ap.parse_args()

    raw_kw = os.environ.get("COMMENT_KEYWORDS", DEFAULT_KEYWORDS)
    keywords = [k.strip().upper() for k in raw_kw.split(",") if k.strip()]
    reply_text = os.environ.get("PIPELINE_REPLY_TEXT", DEFAULT_REPLY).strip()

    ig_token = os.environ.get("IG_TOKEN", "").strip()
    ig_user_id = os.environ.get("IG_USER_ID", "").strip()
    yt_token = os.environ.get("YT_TOKEN", "").strip()
    yt_channel_id = os.environ.get("YT_CHANNEL_ID", "").strip()

    state = load_state()
    events: list[str] = []
    auth_errors: list[str] = []

    if ig_token and ig_user_id:
        process_instagram(
            ig_token, ig_user_id, keywords, reply_text, state, args.dry_run, events, auth_errors
        )
    else:
        print(f"[{now_utc()}] [IG] SKIP missing IG_TOKEN/IG_USER_ID")

    if yt_token and yt_channel_id:
        process_youtube(
            yt_token, yt_channel_id, keywords, reply_text, state, args.dry_run, events, auth_errors
        )
    else:
        print(f"[{now_utc()}] [YT] SKIP missing YT_TOKEN/YT_CHANNEL_ID")

    if not args.dry_run:
        if events:
            body = "Auto-replied to new keyword comments:\n\n" + "\n".join(f"- {e}" for e in events)
            body += f"\n\nReply sent:\n{reply_text}"
            try:
                send_email(
                    subject=f"[Reels Bot] Replied to {len(events)} comment(s)",
                    body=body,
                    level="success",
                )
            except Exception as exc:
                print(f"[{now_utc()}] [EMAIL] ERROR sending reply summary: {exc}")

        if auth_errors:
            last_ts = float(state.get("last_error_alert_ts", 0.0))
            if time.time() - last_ts >= ERROR_ALERT_COOLDOWN_S:
                body = (
                    "Comment bot hit an auth/token error (throttled to max 1 email every 6h):\n\n"
                    + "\n".join(f"- {e}" for e in auth_errors)
                    + "\n\nFix: reconnect the channel in your Postiz dashboard or wire OAuth token refresh."
                )
                try:
                    if send_email(
                        subject="[Reels Bot] ACTION NEEDED: OAuth token error",
                        body=body,
                        level="warn",
                    ):
                        state["last_error_alert_ts"] = time.time()
                except Exception as exc:
                    print(f"[{now_utc()}] [EMAIL] ERROR sending auth alert: {exc}")

        save_state(state)


if __name__ == "__main__":
    main()
