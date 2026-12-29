#!/usr/bin/env python3
"""24/7 autonomous Reels factory daemon.

Picks the next pending script from queue/scripts_pack_20.json, renders it at
1080x1920 @ 30fps via render_trending.py, verifies video/audio with ffprobe,
picks the next free Postiz slot (09:00Z / 16:00Z by default, zero collisions),
schedules across all configured channels, updates queue status atomically, and
sends an email summary via notify_email.py.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from postiz_client import PostizClient
from render_trending import render_entry

try:
    from notify_email import send_email
except Exception:
    def send_email(subject: str, body: str, level: str = "info", to_addr: str | None = None) -> bool:
        return False

ROOT = Path(__file__).resolve().parent
DEFAULT_QUEUE = ROOT / "queue" / "scripts_pack_20.json"
DEFAULT_STATE = ROOT / "memory" / "factory_state.json"
DEFAULT_WEIGHTS = ROOT / "memory" / "winner_weights.json"
DEFAULT_SLOTS_UTC = ("07:00", "11:00", "15:00", "19:00")
EXPLOIT_PROB = 0.70
MAX_ATTEMPTS = 3


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def verify_mp4(mp4_path: Path) -> dict[str, Any]:
    if not mp4_path.exists() or mp4_path.stat().st_size < 100_000:
        raise RuntimeError(f"Output MP4 missing or too small: {mp4_path}")
    rv = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,r_frame_rate",
            "-show_entries",
            "format=duration,size",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    vdata = json.loads(rv.stdout)
    streams = vdata.get("streams") or []
    if not streams:
        raise RuntimeError("No video stream found in output MP4")
    vs = streams[0]
    w, h = int(vs.get("width", 0)), int(vs.get("height", 0))
    if w != 1080 or h != 1920:
        raise RuntimeError(f"Unexpected resolution {w}x{h} (expected 1080x1920)")
    dur = float((vdata.get("format") or {}).get("duration", 0.0))
    if dur < 10.0:
        raise RuntimeError(f"Output duration too short: {dur:.2f}s")

    ra = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,sample_rate,channels",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    astreams = json.loads(ra.stdout).get("streams") or []
    if not astreams:
        raise RuntimeError("No audio stream found in output MP4")

    return {
        "width": w,
        "height": h,
        "fps": vs.get("r_frame_rate"),
        "vcodec": vs.get("codec_name"),
        "acodec": astreams[0].get("codec_name"),
        "duration": round(dur, 2),
        "bytes": int((vdata.get("format") or {}).get("size", 0)),
    }


def collect_booked_slots(client: PostizClient, horizon_days: int = 30) -> set[str]:
    start = (now_utc() - timedelta(hours=2)).isoformat()
    end = (now_utc() + timedelta(days=horizon_days)).isoformat()
    data = client.list_posts(start, end)
    posts = data.get("posts", data) if isinstance(data, dict) else data
    booked: set[str] = set()
    for p in posts or []:
        if p.get("state") in ("ERROR", "DRAFT"):
            continue
        pd = str(p.get("publishDate") or "")
        if len(pd) >= 16:
            booked.add(pd[:16])  # YYYY-MM-DDTHH:MM
    return booked


def pick_next_slot(booked: set[str], slots_utc: tuple[str, ...]) -> str:
    min_dt = now_utc() + timedelta(minutes=30)
    base_date = min_dt.date()
    for day_offset in range(60):
        d = base_date + timedelta(days=day_offset)
        for hhmm in slots_utc:
            hh, mm = map(int, hhmm.split(":"))
            cand = datetime(d.year, d.month, d.day, hh, mm, tzinfo=timezone.utc)
            if cand < min_dt:
                continue
            key = cand.strftime("%Y-%m-%dT%H:%M")
            if key not in booked:
                return cand.strftime("%Y-%m-%dT%H:%M:00Z")
    raise RuntimeError("No free posting slot found in the next 60 days.")


def configured_channels() -> list[tuple[str, str]]:
    channels: list[tuple[str, str]] = []
    yt = os.environ.get("POSTIZ_YT_INTEGRATION_ID", "").strip()
    ig = os.environ.get("POSTIZ_IG_INTEGRATION_ID", "").strip()
    tt = os.environ.get("POSTIZ_TIKTOK_INTEGRATION_ID", "").strip()
    if yt:
        channels.append(("youtube", yt))
    if ig:
        channels.append(("instagram", ig))
    if tt:
        channels.append(("tiktok", tt))
    return channels


def schedule_across_channels(
    client: PostizClient,
    channels: list[tuple[str, str]],
    mp4_path: Path,
    caption_path: Path,
    title: str,
    slot_iso: str,
) -> list[dict[str, Any]]:
    caption = caption_path.read_text(encoding="utf-8").strip()
    safe_title = title.strip()[:90]
    tt_method = os.environ.get("TIKTOK_POSTING_METHOD", "UPLOAD").strip() or "UPLOAD"
    results: list[dict[str, Any]] = []
    for provider, integ_id in channels:
        if provider == "youtube":
            res = client.schedule_post(
                integration_id=integ_id,
                video_path=mp4_path,
                caption=caption,
                provider="youtube",
                title=safe_title,
                visibility="public",
                publish_at_iso=slot_iso,
                post_type="schedule",
            )
        elif provider == "instagram":
            res = client.schedule_post(
                integration_id=integ_id,
                video_path=mp4_path,
                caption=caption,
                provider="instagram",
                publish_at_iso=slot_iso,
                post_type="schedule",
            )
        elif provider == "tiktok":
            res = client.schedule_post(
                integration_id=integ_id,
                video_path=mp4_path,
                caption=caption,
                provider="tiktok",
                title=safe_title,
                visibility="private",
                publish_at_iso=slot_iso,
                post_type="schedule",
                tiktok_method=tt_method,
            )
        else:
            continue
        post_id = res[0].get("postId") if isinstance(res, list) and res else None
        results.append({"provider": provider, "integration": integ_id, "postId": post_id})
    return results


def load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"runs": 0, "scheduled_total": 0, "failed_total": 0, "last_run": None, "last_format": None}


def select_next_candidate(
    candidates: list[dict[str, Any]],
    weights_path: Path = DEFAULT_WEIGHTS,
    last_format: str | None = None,
    rng: random.Random | None = None,
) -> tuple[dict[str, Any], str]:
    """70% exploit / 30% explore bandit selection avoiding back-to-back identical format."""
    if len(candidates) <= 1:
        return candidates[0], "single"
    rng = rng or random.Random()
    fmt_w: dict[str, float] = {}
    niche_w: dict[str, float] = {}
    if weights_path.exists():
        try:
            wd = json.loads(weights_path.read_text(encoding="utf-8"))
            fmt_w = wd.get("format_weights") or {}
            niche_w = wd.get("niche_weights") or {}
        except Exception:
            pass

    pool = candidates
    if last_format:
        diff = [c for c in candidates if c.get("format") != last_format]
        if diff:
            pool = diff

    if rng.random() < EXPLOIT_PROB and (fmt_w or niche_w):
        def _score(c: dict[str, Any]) -> float:
            fw = float(fmt_w.get(str(c.get("format") or ""), 0.10))
            nw = float(niche_w.get(str(c.get("niche") or ""), 0.10))
            return fw * 0.65 + nw * 0.35

        best = max(pool, key=_score)
        return best, f"exploit({_score(best):.3f})"
    # Explore: favor under-represented formats first for faster learning
    fmt_counts: dict[str, int] = {}
    for c in pool:
        f = str(c.get("format") or "")
        fmt_counts[f] = fmt_counts.get(f, 0) + 1
    weights = [1.0 / max(1, fmt_counts.get(str(c.get("format") or ""), 1)) for c in pool]
    pick = rng.choices(pool, weights=weights, k=1)[0]
    return pick, "explore"


def main() -> None:
    ap = argparse.ArgumentParser(description="24/7 queue-driven Reels factory daemon")
    ap.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    ap.add_argument("--state", type=Path, default=DEFAULT_STATE)
    ap.add_argument("--max-jobs", type=int, default=1)
    ap.add_argument("--slots-utc", default=os.environ.get("FACTORY_SLOTS_UTC", ",".join(DEFAULT_SLOTS_UTC)))
    ap.add_argument("--allow-download", action="store_true")
    ap.add_argument("--render-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--id", default=None, help="Force a specific script ID")
    args = ap.parse_args()

    slots_utc = tuple(s.strip() for s in args.slots_utc.split(",") if s.strip())
    items: list[dict[str, Any]] = json.loads(args.queue.read_text(encoding="utf-8"))
    state = load_state(args.state)

    candidates = []
    for it in items:
        if args.id:
            if it["id"] == args.id:
                candidates.append(it)
            continue
        st = it.get("status", "pending")
        attempts = int(it.get("attempts", 0))
        if st == "pending" or (st == "failed" and attempts < MAX_ATTEMPTS):
            candidates.append(it)

    if not candidates:
        pending_cnt = sum(1 for x in items if x.get("status", "pending") == "pending")
        print(f"[FACTORY] No eligible scripts to build (pending={pending_cnt}, total={len(items)}).")
        return

    channels = configured_channels()
    client: PostizClient | None = None
    if not (args.render_only or args.dry_run):
        if not os.environ.get("POSTIZ_API_KEY") or not channels:
            raise SystemExit("Missing POSTIZ_API_KEY or POSTIZ_*_INTEGRATION_ID env vars (use --render-only to skip posting).")
        client = PostizClient()

    processed = 0
    remaining = list(candidates)
    for _ in range(min(args.max_jobs, len(remaining))):
        if args.id:
            item, mode_tag = remaining[0], "forced"
        else:
            item, mode_tag = select_next_candidate(
                remaining,
                weights_path=DEFAULT_WEIGHTS,
                last_format=state.get("last_format"),
            )
        remaining = [c for c in remaining if c["id"] != item["id"]]
        sid = item["id"]
        out_dir = ROOT / "out" / sid
        print(f"[FACTORY] === Processing {sid} ({item['format']}, {item.get('niche','general')}) via {mode_tag} ===")
        if args.dry_run:
            print(f"[FACTORY] DRY-RUN would render {sid} -> {out_dir}")
            continue

        item["attempts"] = int(item.get("attempts", 0)) + 1
        item["status"] = "rendering"
        item["last_attempt_at"] = now_utc().isoformat()
        atomic_write_json(args.queue, items)

        try:
            mp4 = render_entry(item, out_dir, allow_download=args.allow_download)
            probe = verify_mp4(mp4)
            print(f"[FACTORY] Verified {sid}: {probe}")
            item["rendered_at"] = now_utc().isoformat()
            item["media"] = probe

            if client is not None:
                booked = collect_booked_slots(client)
                slot_iso = pick_next_slot(booked, slots_utc)
                results = schedule_across_channels(
                    client, channels, mp4, out_dir / "caption.txt", item["title"], slot_iso
                )
                item["status"] = "scheduled"
                item["scheduled_for"] = slot_iso
                item["post_ids"] = results
                state["scheduled_total"] = int(state.get("scheduled_total", 0)) + 1
                print(f"[FACTORY] SCHEDULED {sid} for {slot_iso}: {results}")

                pending_left = sum(1 for x in items if x.get("status", "pending") == "pending")
                lines = [
                    f"Factory built & scheduled: {item['title']}",
                    f"Script ID: {sid} ({item['format']})",
                    f"Slot (UTC): {slot_iso}",
                    f"Media: {probe['width']}x{probe['height']} @ {probe['fps']} fps, {probe['duration']}s ({probe['bytes'] // 1024} KB)",
                    f"Pending scripts left in queue: {pending_left}",
                    "",
                    "Postiz IDs:",
                ]
                for r in results:
                    lines.append(f"  - {r['provider']}: {r['postId']}")
                try:
                    send_email(
                        subject=f"[Reels Factory] Built & Queued: {item['title'][:58]}",
                        body="\n".join(lines),
                        level="success",
                    )
                except Exception as exc:
                    print(f"[FACTORY] WARN email failed: {exc}")
            else:
                item["status"] = "rendered"

            item.pop("last_error", None)
            state["last_format"] = item.get("format")
            processed += 1
        except Exception as exc:
            err_msg = f"{exc}\n{traceback.format_exc()[-600:]}"
            item["status"] = "failed"
            item["last_error"] = err_msg[:800]
            state["failed_total"] = int(state.get("failed_total", 0)) + 1
            print(f"[FACTORY] ERROR on {sid}: {exc}", file=sys.stderr)
            try:
                send_email(
                    subject=f"[Reels Factory] ERROR building {sid}",
                    body=f"Attempt {item['attempts']}/{MAX_ATTEMPTS} failed:\n\n{err_msg}",
                    level="error",
                )
            except Exception:
                pass
        finally:
            state["runs"] = int(state.get("runs", 0)) + 1
            state["last_run"] = now_utc().isoformat()
            atomic_write_json(args.queue, items)
            atomic_write_json(args.state, state)

    print(f"[FACTORY] Finished run: processed={processed}")


if __name__ == "__main__":
    main()
