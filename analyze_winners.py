#!/usr/bin/env python3
"""Performance analyzer & bandit weight updater for open-reels-engine.

Pulls published post analytics from Postiz plus live YouTube Shorts view/like
counts via yt-dlp (gracefully degrades when offline or rate-limited), joins
back to queue/scripts_pack_20.json by postId or normalized title, and writes:
  - memory/winner_weights.json  (consumed by factory_daemon.py 70/30 bandit)
  - memory/analytics_history.jsonl (append-only snapshot log)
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
    "https://www.youtube.com/@your_yt_handle/shorts",
)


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


def _extract_metric_views(analytics: dict[str, Any]) -> tuple[int, int]:
    if not isinstance(analytics, dict):
        return 0, 0
    views = int(
        analytics.get("views")
        or analytics.get("viewCount")
        or analytics.get("impressions")
        or analytics.get("plays")
        or 0
    )
    likes = int(analytics.get("likes") or analytics.get("likeCount") or 0)
    return views, likes


def _smoothed_weights(bucket_scores: dict[str, list[float]], all_keys: list[str]) -> dict[str, float]:
    """UCB/softmax hybrid weighting: uniform prior when cold, shifts toward winners with real samples."""
    keys = sorted(set(all_keys) | set(bucket_scores.keys()))
    if not keys:
        return {}
    total_obs = sum(len(v) for v in bucket_scores.values())
    total_signal = sum(sum(v) for v in bucket_scores.values())
    if total_obs == 0 or total_signal <= 0:
        u = round(1.0 / len(keys), 4)
        return {k: u for k in keys}

    # Global mean for Bayesian smoothing so 1 viral outlier doesn't kill exploration
    all_vals = [x for vals in bucket_scores.values() for x in vals]
    global_mean = statistics.mean(all_vals) if all_vals else 1.0
    prior_n = 2.0
    raw: dict[str, float] = {}
    for k in keys:
        vals = bucket_scores.get(k) or []
        n = len(vals)
        smoothed = (sum(vals) + prior_n * global_mean) / (n + prior_n)
        # Small UCB exploration bonus for under-tested buckets
        ucb_bonus = math.sqrt(math.log(total_obs + 2.0) / (n + 1.0)) * (global_mean * 0.25)
        raw[k] = max(0.05, smoothed + ucb_bonus)

    # Softmax in log-scale to handle power-law Shorts views (100 vs 100K)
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

    fmt_scores: dict[str, list[float]] = defaultdict(list)
    niche_scores: dict[str, list[float]] = defaultdict(list)
    fmt_views: dict[str, list[int]] = defaultdict(list)
    niche_views: dict[str, list[int]] = defaultdict(list)
    matched_records: list[dict[str, Any]] = []

    seen_titles: set[str] = set()
    for row in yt_rows:
        nt = norm_title(row["title"])
        it = by_title.get(nt)
        if not it:
            # Partial prefix match fallback (handles trimmed titles)
            for kt, cand in by_title.items():
                if kt and nt and (kt[:28] == nt[:28] or kt in nt or nt in kt):
                    it = cand
                    break
        if not it:
            continue
        views = row["views"]
        eng = float(views) + row["likes"] * 12.0 + row["comments"] * 25.0
        fmt = str(it.get("format") or "unknown")
        niche = str(it.get("niche") or "general")
        fmt_scores[fmt].append(eng)
        niche_scores[niche].append(eng)
        fmt_views[fmt].append(views)
        niche_views[niche].append(views)
        seen_titles.add(it["id"])
        matched_records.append(
            {"source": "youtube", "id": it["id"], "format": fmt, "niche": niche, "views": views, "likes": row["likes"], "comments": row["comments"]}
        )

    for p in posts:
        pid = str(p.get("id") or "")
        it = by_post_id.get(pid)
        if not it or it["id"] in seen_titles:
            continue
        views, likes = _extract_metric_views(p.get("analytics") or {})
        if views <= 0 and likes <= 0:
            continue
        eng = float(views) + likes * 12.0
        fmt = str(it.get("format") or "unknown")
        niche = str(it.get("niche") or "general")
        fmt_scores[fmt].append(eng)
        niche_scores[niche].append(eng)
        fmt_views[fmt].append(views)
        niche_views[niche].append(views)
        matched_records.append(
            {"source": "postiz", "id": it["id"], "format": fmt, "niche": niche, "views": views, "likes": likes}
        )

    format_weights = _smoothed_weights(fmt_scores, all_formats)
    niche_weights = _smoothed_weights(niche_scores, all_niches or ["general"])

    format_stats = {
        k: {
            "samples": len(fmt_views[k]),
            "median_views": int(statistics.median(fmt_views[k])) if fmt_views[k] else 0,
            "mean_views": int(statistics.mean(fmt_views[k])) if fmt_views[k] else 0,
            "weight": format_weights.get(k, 0.0),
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

    now = datetime.now(timezone.utc).isoformat()
    payload: dict[str, Any] = {
        "updated_at": now,
        "mode": "dry_run" if dry_run else ("live_bandit" if matched_records else "cold_start_uniform"),
        "yt_shorts_fetched": len(yt_rows),
        "postiz_posts_fetched": len(posts),
        "matched_samples": len(matched_records),
        "exploit_ratio": 0.70,
        "explore_ratio": 0.30,
        "format_weights": format_weights,
        "niche_weights": niche_weights,
        "format_stats": format_stats,
        "niche_stats": niche_stats,
        "top_posts": sorted(matched_records, key=lambda x: -x["views"])[:10],
    }

    WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = WEIGHTS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(WEIGHTS_PATH)

    snap = {
        "ts": now,
        "mode": payload["mode"],
        "yt_shorts_fetched": payload["yt_shorts_fetched"],
        "postiz_posts_fetched": payload["postiz_posts_fetched"],
        "matched_samples": payload["matched_samples"],
        "top_format": max(format_weights, key=format_weights.get) if format_weights else None,
        "top_niche": max(niche_weights, key=niche_weights.get) if niche_weights else None,
    }
    with HISTORY_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(snap) + "\n")
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description="Analyze Shorts/Reels performance & update bandit weights")
    ap.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--shorts-url", default=DEFAULT_YT_SHORTS_URL)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    res = run_analysis(queue_path=args.queue, days=args.days, shorts_url=args.shorts_url, dry_run=args.dry_run)
    print(
        f"[WINNERS] mode={res['mode']} matched={res['matched_samples']} "
        f"yt={res['yt_shorts_fetched']} postiz={res['postiz_posts_fetched']} -> {WEIGHTS_PATH}"
    )
    print("Top format weights:", sorted(res["format_weights"].items(), key=lambda kv: -kv[1])[:5])


if __name__ == "__main__":
    main()
