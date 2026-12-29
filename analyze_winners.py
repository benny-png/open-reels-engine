#!/usr/bin/env python3
"""Performance analyzer, 16-day Format Fatigue detector & bandit updater (v2).

Upgraded from the 2026-12-29 15-creator / 705-post empirical study:
  - Tracks shares/1K views, comments/1K views, saves/1K views, comment-to-like ratio (`c/l`),
    and outlier multiple (`views / channel_median`) — never raw vanity views alone!
  - 16-Day Format Fatigue Detector (`@bruno.ai.made.easy` DgYNv4OJpjf):
    Flags any format whose recent repeat drops `< 0.33x` of its peak outlier multiple
    inside a 16-day window -> recommends rotating hook or visual format!
  - Trial Reels Day-1 vs Day-3 Pass/Fail Gate (`@xeno.explained` + `@many.talks.biz`).
  - 6 `reel-rig` IG publish parameter recommendations per reel (`audioName`, `collaborators`,
    `thumbOffset`, `firstComment`, `locationId`, `trialParams`).
  - Visual-activity (`frame_diff_pct`) QA note alongside `cuts_per_min` so smooth HTML/GSAP/3D
    motion reels (`cpm=0.0`) are NEVER misclassified as static!
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import subprocess
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    from postiz_client import PostizClient
except Exception:
    PostizClient = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent
DEFAULT_QUEUE = ROOT / "queue" / "scripts_pack_20.json"
WEIGHTS_PATH = ROOT / "memory" / "winner_weights.json"
HISTORY_PATH = ROOT / "memory" / "analytics_history.jsonl"

DEFAULT_FORMATS = (
    "xeno_loop",
    "vec3_styles",
    "contentlab_motion",
    "story_3d_build",
    "story_explainer",
    "obsidian_stage",
    "paper_roundup",
    "vox_editorial",
    "clip_remix",
    "chat_drama",
    "versus_debate",
)

DEFAULT_YT_SHORTS_URL = os.environ.get(
    "YT_SHORTS_CHANNEL_URL",
    "https://www.youtube.com/@thisisbstar7/shorts",
)

FATIGUE_WINDOW_DAYS = 16
FATIGUE_DECAY_RATIO = 0.33  # < 1/3 of original outlier multiple -> rotate hook or format!
TRIAL_MIN_SAVES_PER_1K = 44.0   # @many.talks.biz LOOP baseline (CARTOON hit 63/1K!)
TRIAL_MIN_SHARES_PER_1K = 10.0


def norm_title(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def fetch_yt_shorts_metrics(shorts_url: str, max_items: int = 80) -> list[dict[str, Any]]:
    if not shorts_url:
        return []
    cmd = [
        "yt-dlp",
        "--flat-playlist",
        "--dump-json",
        "--playlist-end",
        str(max_items),
        "--no-warnings",
        shorts_url,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
        if r.returncode != 0:
            return []
        rows: list[dict[str, Any]] = []
        for line in r.stdout.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            rows.append(
                {
                    "id": d.get("id"),
                    "title": d.get("title") or "",
                    "views": int(d.get("view_count") or 0),
                    "likes": int(d.get("like_count") or 0),
                    "comments": int(d.get("comment_count") or 0),
                    "shares": int(d.get("share_count") or 0),
                    "saves": int(d.get("save_count") or 0),
                    "published_at": d.get("upload_date") or d.get("timestamp") or None,
                }
            )
        return rows
    except Exception:
        return []


def fetch_postiz_posts(days: int = 45) -> list[dict[str, Any]]:
    if PostizClient is None or not os.environ.get("POSTIZ_API_KEY"):
        return []
    try:
        client = PostizClient()
        end_dt = datetime.now(timezone.utc)
        start_dt = end_dt - timedelta(days=days)
        data = client.list_posts(start_dt.isoformat(), end_dt.isoformat())
        posts = data.get("posts", data) if isinstance(data, dict) else data
        return posts or []
    except Exception:
        return []


def _extract_metrics(analytics: dict[str, Any]) -> dict[str, int]:
    if not isinstance(analytics, dict):
        return {"views": 0, "likes": 0, "comments": 0, "shares": 0, "saves": 0}
    return {
        "views": int(
            analytics.get("views")
            or analytics.get("viewCount")
            or analytics.get("impressions")
            or analytics.get("plays")
            or 0
        ),
        "likes": int(analytics.get("likes") or analytics.get("likeCount") or 0),
        "comments": int(analytics.get("comments") or analytics.get("commentCount") or 0),
        "shares": int(analytics.get("shares") or analytics.get("shareCount") or 0),
        "saves": int(analytics.get("saves") or analytics.get("saved") or analytics.get("saveCount") or 0),
    }


def _parse_date(val: Any) -> datetime | None:
    if not val:
        return None
    if isinstance(val, (int, float)):
        try:
            return datetime.fromtimestamp(float(val), tz=timezone.utc)
        except Exception:
            return None
    s = str(val).strip()
    if re.fullmatch(r"\d{8}", s):
        return datetime.strptime(s, "%Y%m%d").replace(tzinfo=timezone.utc)
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def enrich_record_metrics(rec: dict[str, Any], channel_median: float) -> dict[str, Any]:
    v = max(0, int(rec.get("views") or 0))
    likes = int(rec.get("likes") or 0)
    comments = int(rec.get("comments") or 0)
    shares = int(rec.get("shares") or 0)
    saves = int(rec.get("saves") or 0)
    rec["outlier_multiple"] = round(v / channel_median, 2) if channel_median > 0 else 0.0
    rec["shares_per_1k"] = round(shares * 1000.0 / v, 2) if v > 0 else 0.0
    rec["comments_per_1k"] = round(comments * 1000.0 / v, 2) if v > 0 else 0.0
    rec["saves_per_1k"] = round(saves * 1000.0 / v, 2) if v > 0 else 0.0
    rec["comment_to_like"] = round(comments / likes, 4) if likes > 0 else None
    rec["trial_gate"] = evaluate_trial_reel_gate(rec)
    return rec


def evaluate_trial_reel_gate(rec: dict[str, Any]) -> dict[str, Any]:
    """Evaluate Day-1 vs Day-3 Trial Reel promotion rule (@xeno.explained / @many.talks.biz)."""
    v = int(rec.get("views") or 0)
    saves_1k = float(rec.get("saves_per_1k") or 0.0)
    shares_1k = float(rec.get("shares_per_1k") or 0.0)
    om = float(rec.get("outlier_multiple") or 0.0)
    if v < 300:
        return {"decision": "WAIT", "reason": "insufficient_impressions_under_300"}
    if om >= 2.0 or saves_1k >= TRIAL_MIN_SAVES_PER_1K or shares_1k >= TRIAL_MIN_SHARES_PER_1K:
        return {"decision": "PROMOTE_TO_FEED", "reason": f"outlier={om}x saves/1K={saves_1k} shares/1K={shares_1k}"}
    if om < 0.7 and float(rec.get("comment_to_like") or 0.0) < 0.15:
        return {"decision": "KILL_OR_REWRITE_HOOK", "reason": "weak_trial_hold_and_low_shares"}
    return {"decision": "HOLD_DAY3_CHECK", "reason": "compare_day1_vs_day3_velocity"}


def detect_format_fatigue(records: list[dict[str, Any]], window_days: int = FATIGUE_WINDOW_DAYS) -> dict[str, Any]:
    """16-Day Format Fatigue detector (modeled on @bruno.ai.made.easy DgYNv4OJpjf).

    If a format's most recent post drops below 0.33x of its peak outlier multiple within
    the last `window_days`, emit `ROTATE_FORMAT_OR_HOOK`.
    """
    by_fmt: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_fmt[str(r.get("format") or "unknown")].append(r)

    report: dict[str, Any] = {}
    for fmt, rows in sorted(by_fmt.items()):
        dated = [(_parse_date(r.get("published_at")), r) for r in rows]
        dated = [(dt, r) for dt, r in dated if dt is not None]
        if len(dated) >= 2:
            dated.sort(key=lambda x: x[0])
            cutoff = dated[-1][0] - timedelta(days=window_days)
            recent = [r for dt, r in dated if dt >= cutoff]
        else:
            recent = rows
        if len(recent) < 2:
            report[fmt] = {"status": "INSUFFICIENT_DATA", "samples_in_window": len(recent), "action": "keep_testing"}
            continue
        peak_om = max(float(r.get("outlier_multiple") or 0.0) for r in recent)
        latest_om = float(recent[-1].get("outlier_multiple") or 0.0)
        decay_ratio = round(latest_om / peak_om, 3) if peak_om > 0 else 1.0
        if peak_om >= 3.0 and decay_ratio < FATIGUE_DECAY_RATIO:
            status = "FATIGUED"
            action = "ROTATE_HOOK_OR_FORMAT"
        elif peak_om >= 3.0 and decay_ratio < 0.55:
            status = "COOLING"
            action = "TEST_NEW_OPENING_VARIANT"
        else:
            status = "HEALTHY"
            action = "CONTINUE_WITH_AB_HOOKS"
        report[fmt] = {
            "status": status,
            "samples_in_window": len(recent),
            "peak_outlier_x": peak_om,
            "latest_outlier_x": latest_om,
            "decay_ratio": decay_ratio,
            "threshold": FATIGUE_DECAY_RATIO,
            "action": action,
        }
    return report


def recommend_reel_rig(entry: dict[str, Any], use_trial: bool = True) -> dict[str, Any]:
    """Recommend the 6 `pozy.ai/free/reel-rig` IG publish settings for any script entry."""
    hook_txt = ""
    if entry.get("on_screen_hook"):
        hook_txt = str(entry["on_screen_hook"])
    elif entry.get("beats"):
        hook_txt = str(entry["beats"][0].get("callout") or entry["beats"][0].get("voiceover") or "")
    audio_name = re.sub(r"\s+", " ", (hook_txt or entry.get("title") or "Original Hook")).strip()[:52]
    kw = str(entry.get("cta_keyword") or "").strip().upper()
    fmt = str(entry.get("format") or "")
    thumb_ms = 250 if fmt in ("xeno_loop", "vec3_styles") else 800
    is_ea = any(t in json.dumps(entry).lower() for t in ("zanzibar", "kilimanjaro", "tanzania", "dar es salaam", "serengeti", "swahili"))
    return {
        "audioName": audio_name or "Original Hook Audio",
        "collaborators": ["@cg_nyota_"] if is_ea else [],
        "thumbOffset_ms": thumb_ms,
        "firstComment": (f"Comment {kw} and I will send the exact breakdown." if kw else "Save this frame before your next edit."),
        "locationId": "Dar es Salaam, Tanzania" if is_ea else None,
        "trialParams": {"enabled": use_trial, "gate_check_days": [1, 3], "min_saves_per_1k": TRIAL_MIN_SAVES_PER_1K},
    }


def measure_visual_activity(video_path: Path, sample_fps: float = 4.0) -> dict[str, Any]:
    """Measure frame-diff visual activity alongside hard cuts_per_min.

    Fixes the cuts_per_min=0.0 artifact on smooth HTML/GSAP/3D motion reels!
    """
    if not video_path.exists():
        return {"error": "file_not_found"}
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(video_path),
        "-vf", f"fps={sample_fps},scale=180:320,format=gray",
        "-f", "rawvideo", "pipe:1",
    ]
    r = subprocess.run(cmd, capture_output=True, check=False)
    if r.returncode != 0 or not r.stdout:
        return {"error": "ffmpeg_decode_failed"}
    frame_sz = 180 * 320
    n_frames = len(r.stdout) // frame_sz
    if n_frames < 2:
        return {"frames": n_frames, "mean_frame_diff_pct": 0.0}
    diffs = []
    prev = r.stdout[0:frame_sz]
    for i in range(1, n_frames):
        cur = r.stdout[i * frame_sz : (i + 1) * frame_sz]
        # Pure-stdlib fast subsample every 4th pixel
        d = sum(abs(a - b) for a, b in zip(prev[::4], cur[::4])) / (frame_sz / 4 * 255.0) * 100.0
        diffs.append(d)
        prev = cur
    mean_d = sum(diffs) / len(diffs)
    active_ratio = sum(1 for d in diffs if d >= 0.8) / len(diffs) * 100.0
    return {
        "frames_sampled": n_frames,
        "sample_fps": sample_fps,
        "mean_frame_diff_pct": round(mean_d, 2),
        "active_motion_pct": round(active_ratio, 1),
        "note": "Use active_motion_pct alongside cuts_per_min for continuous GSAP/3D reels.",
    }


def _smoothed_weights(bucket_scores: dict[str, list[float]], all_keys: list[str]) -> dict[str, float]:
    keys = sorted(set(all_keys) | set(bucket_scores.keys()))
    if not keys:
        return {}
    total_obs = sum(len(v) for v in bucket_scores.values())
    total_signal = sum(sum(v) for v in bucket_scores.values())
    if total_obs == 0 or total_signal <= 0:
        u = round(1.0 / len(keys), 4)
        return {k: u for k in keys}

    all_vals = [x for vals in bucket_scores.values() for x in vals]
    global_mean = statistics.mean(all_vals) if all_vals else 1.0
    prior_n = 2.0
    raw: dict[str, float] = {}
    for k in keys:
        vals = bucket_scores.get(k) or []
        n = len(vals)
        smoothed = (sum(vals) + prior_n * global_mean) / (n + prior_n)
        ucb_bonus = math.sqrt(math.log(total_obs + 2.0) / (n + 1.0)) * (global_mean * 0.25)
        raw[k] = max(0.05, smoothed + ucb_bonus)

    logs = {k: math.log1p(v) for k, v in raw.items()}
    mx = max(logs.values())
    exps = {k: math.exp((val - mx) * 1.15) for k, val in logs.items()}
    denom = sum(exps.values()) or 1.0
    return {k: round(v / denom, 4) for k, v in exps.items()}


def run_analysis(
    queue_path: Path = DEFAULT_QUEUE,
    days: int = 45,
    shorts_url: str = DEFAULT_YT_SHORTS_URL,
    dry_run: bool = False,
) -> dict[str, Any]:
    items: list[dict[str, Any]] = (
        json.loads(queue_path.read_text(encoding="utf-8")) if queue_path.exists() else []
    )
    by_post_id: dict[str, dict[str, Any]] = {}
    by_title: dict[str, dict[str, Any]] = {}
    all_formats: list[str] = list(DEFAULT_FORMATS)
    all_niches: list[str] = []

    for it in items:
        fmt = str(it.get("format") or "")
        niche = str(it.get("niche") or "general")
        if fmt and fmt not in all_formats:
            all_formats.append(fmt)
        if niche and niche not in all_niches:
            all_niches.append(niche)
        nt = norm_title(str(it.get("title") or ""))
        if nt:
            by_title[nt] = it
        for pid in (it.get("post_ids") or []):
            if isinstance(pid, dict) and pid.get("postId"):
                by_post_id[str(pid["postId"])] = it

    posts = [] if dry_run else fetch_postiz_posts(days=days)
    yt_rows = [] if dry_run else fetch_yt_shorts_metrics(shorts_url)

    matched_records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for row in yt_rows:
        nt = norm_title(row["title"])
        it = by_title.get(nt)
        if not it:
            for kt, cand in by_title.items():
                if kt and nt and (kt[:28] == nt[:28] or kt in nt or nt in kt):
                    it = cand
                    break
        if not it:
            continue
        seen_ids.add(it["id"])
        matched_records.append({
            "source": "youtube",
            "id": it["id"],
            "format": str(it.get("format") or "unknown"),
            "niche": str(it.get("niche") or "general"),
            "views": row["views"],
            "likes": row["likes"],
            "comments": row["comments"],
            "shares": row.get("shares", 0),
            "saves": row.get("saves", 0),
            "published_at": row.get("published_at"),
        })

    for p in posts:
        pid = str(p.get("id") or "")
        it = by_post_id.get(pid)
        if not it or it["id"] in seen_ids:
            continue
        m = _extract_metrics(p.get("analytics") or {})
        if m["views"] <= 0 and m["likes"] <= 0:
            continue
        matched_records.append({
            "source": "postiz",
            "id": it["id"],
            "format": str(it.get("format") or "unknown"),
            "niche": str(it.get("niche") or "general"),
            **m,
            "published_at": p.get("publishDate") or p.get("createdAt"),
        })

    all_views = [r["views"] for r in matched_records if r["views"] > 0]
    channel_median = float(statistics.median(all_views)) if all_views else 0.0

    fmt_scores: dict[str, list[float]] = defaultdict(list)
    niche_scores: dict[str, list[float]] = defaultdict(list)
    fmt_views: dict[str, list[int]] = defaultdict(list)
    niche_views: dict[str, list[int]] = defaultdict(list)
    for rec in matched_records:
        enrich_record_metrics(rec, channel_median)
        # Weight shares & saves highest per empirical hierarchy (Saves/1K > Shares/1K > c/l > raw views)
        eng = (
            float(rec["views"])
            + rec["likes"] * 12.0
            + rec["comments"] * 28.0
            + rec["shares"] * 45.0
            + rec["saves"] * 40.0
        )
        fmt_scores[rec["format"]].append(eng)
        niche_scores[rec["niche"]].append(eng)
        fmt_views[rec["format"]].append(rec["views"])
        niche_views[rec["niche"]].append(rec["views"])

    fatigue_report = detect_format_fatigue(matched_records)
    format_weights = _smoothed_weights(fmt_scores, all_formats)
    niche_weights = _smoothed_weights(niche_scores, all_niches or ["general"])

    format_stats = {
        k: {
            "samples": len(fmt_views[k]),
            "median_views": int(statistics.median(fmt_views[k])) if fmt_views[k] else 0,
            "mean_views": int(statistics.mean(fmt_views[k])) if fmt_views[k] else 0,
            "weight": format_weights.get(k, 0.0),
            "fatigue": fatigue_report.get(k, {"status": "INSUFFICIENT_DATA", "action": "keep_testing"}),
        }
        for k in sorted(all_formats)
    }
    niche_stats = {
        k: {
            "samples": len(niche_views[k]),
            "median_views": int(statistics.median(niche_views[k])) if niche_views[k] else 0,
            "mean_views": int(statistics.mean(niche_views[k])) if niche_views[k] else 0,
            "weight": niche_weights.get(k, 0.0),
        }
        for k in sorted(all_niches or ["general"])
    }

    reel_rig_recs = {str(it.get("id")): recommend_reel_rig(it) for it in items[:20] if it.get("id")}

    now = datetime.now(timezone.utc).isoformat()
    payload: dict[str, Any] = {
        "schema_version": "2.0",
        "updated_at": now,
        "mode": "dry_run" if dry_run else ("live_bandit" if matched_records else "cold_start_uniform"),
        "channel_median_views": int(channel_median),
        "yt_shorts_fetched": len(yt_rows),
        "postiz_posts_fetched": len(posts),
        "matched_samples": len(matched_records),
        "exploit_ratio": 0.70,
        "explore_ratio": 0.30,
        "fatigue_window_days": FATIGUE_WINDOW_DAYS,
        "fatigue_decay_threshold": FATIGUE_DECAY_RATIO,
        "visual_activity_note": "Measure visual_activity (active_motion_pct via --visual-activity <mp4>) alongside cuts_per_min so continuous GSAP/3D motion reels are never misclassified as static.",
        "format_weights": format_weights,
        "niche_weights": niche_weights,
        "format_stats": format_stats,
        "format_fatigue": fatigue_report,
        "niche_stats": niche_stats,
        "reel_rig_recommendations": reel_rig_recs,
        "top_posts": sorted(matched_records, key=lambda x: (-x["outlier_multiple"], -x["views"]))[:10],
    }

    WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = WEIGHTS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(WEIGHTS_PATH)

    snap = {
        "ts": now,
        "mode": payload["mode"],
        "channel_median_views": payload["channel_median_views"],
        "matched_samples": payload["matched_samples"],
        "fatigued_formats": [k for k, v in fatigue_report.items() if v.get("status") == "FATIGUED"],
        "top_format": max(format_weights, key=format_weights.get) if format_weights else None,
        "top_niche": max(niche_weights, key=niche_weights.get) if niche_weights else None,
    }
    with HISTORY_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(snap) + "\n")
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description="Analyze Shorts/Reels winners, fatigue & Trial-Reel gates (v2)")
    ap.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--shorts-url", default=DEFAULT_YT_SHORTS_URL)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--visual-activity", type=Path, default=None, help="Measure frame-diff motion on an MP4")
    args = ap.parse_args()

    if args.visual_activity:
        print(json.dumps(measure_visual_activity(args.visual_activity), indent=2))
        return

    res = run_analysis(queue_path=args.queue, days=args.days, shorts_url=args.shorts_url, dry_run=args.dry_run)
    print(
        f"[WINNERS v2] mode={res['mode']} matched={res['matched_samples']} "
        f"med={res['channel_median_views']:,} yt={res['yt_shorts_fetched']} postiz={res['postiz_posts_fetched']} -> {WEIGHTS_PATH}"
    )
    print("Top format weights:", sorted(res["format_weights"].items(), key=lambda kv: -kv[1])[:5])


if __name__ == "__main__":
    main()
