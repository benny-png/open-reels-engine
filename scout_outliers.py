#!/usr/bin/env python3
"""Free, zero-API-key YouTube outlier scout powered by yt-dlp.

Fetches recent videos from niche/competitor channels, computes each channel's
median view count, ranks videos by outlier multiplier (views / median), and
outputs both:
  - memory/outliers.json  (compatible with yt-viral/swipe.py)
  - memory/outliers.tsv   (easy spreadsheet / quick-scan format)
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DEFAULT_CHANNELS = [
    "https://www.youtube.com/@Fireship/videos",
    "https://www.youtube.com/@TwoMinutePapers/videos",
    "https://www.youtube.com/@AIExplained-Official/videos",
    "https://www.youtube.com/@NetworkChuck/videos",
]


def fetch_channel_videos(url: str, limit: int, ytdlp_bin: str) -> list[dict[str, Any]]:
    cmd = [
        ytdlp_bin,
        "--flat-playlist",
        "--dump-json",
        "--no-warnings",
        "--playlist-end",
        str(limit),
        url,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode != 0 and not r.stdout.strip():
        print(f"[WARN] Failed {url}: {r.stderr.strip()[:200]}", file=sys.stderr)
        return []

    videos: list[dict[str, Any]] = []
    for line in r.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        views = item.get("view_count")
        title = item.get("title")
        vid_id = item.get("id")
        if not title or views is None or not vid_id:
            continue
        channel = item.get("channel") or item.get("uploader") or url.rstrip("/").split("/")[-2]
        vurl = item.get("url") or f"https://www.youtube.com/watch?v={vid_id}"
        if not vurl.startswith("http"):
            vurl = f"https://www.youtube.com/watch?v={vid_id}"
        videos.append(
            {
                "channel": channel,
                "title": title,
                "views": int(views),
                "url": vurl,
                "duration": int(item.get("duration") or 0),
            }
        )
    return videos


def main() -> None:
    ap = argparse.ArgumentParser(description="Find viral YouTube outlier topics via yt-dlp")
    ap.add_argument("--channels", nargs="+", default=None, help="YouTube channel /videos URLs")
    ap.add_argument("--file", type=Path, default=None, help="Text file with one channel URL per line")
    ap.add_argument("--limit", type=int, default=20, help="Recent videos to inspect per channel")
    ap.add_argument("--min-ratio", type=float, default=1.5, help="Minimum outlier multiple over channel median")
    ap.add_argument("--out-json", type=Path, default=ROOT / "memory" / "outliers.json")
    ap.add_argument("--out-tsv", type=Path, default=ROOT / "memory" / "outliers.tsv")
    ap.add_argument("--ytdlp", default=str(ROOT / ".venv" / "bin" / "yt-dlp"))
    args = ap.parse_args()

    channels: list[str] = []
    if args.file and args.file.exists():
        channels.extend(ln.strip() for ln in args.file.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#"))
    if args.channels:
        channels.extend(args.channels)
    if not channels:
        channels = DEFAULT_CHANNELS

    ytdlp_bin = args.ytdlp if Path(args.ytdlp).exists() else "yt-dlp"
    collected: list[dict[str, Any]] = []
    outliers: list[dict[str, Any]] = []

    for ch_url in channels:
        vids = fetch_channel_videos(ch_url, args.limit, ytdlp_bin)
        if not vids:
            continue
        ch_name = vids[0]["channel"]
        median = statistics.median(v["views"] for v in vids) if len(vids) >= 4 else 0
        print(f"[CHANNEL] {ch_name}: {len(vids)} videos, median={int(median):,} views")
        for v in vids:
            ratio = round(v["views"] / median, 2) if median > 0 else 0.0
            row = {**v, "median_views": int(median), "outlier_ratio": ratio}
            collected.append(row)
            if median > 0 and ratio >= args.min_ratio:
                outliers.append(row)

    outliers.sort(key=lambda x: x["outlier_ratio"], reverse=True)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    # Write swipe.py-compatible collected array to outliers.json (includes outlier_ratio & median_views)
    args.out_json.write_text(json.dumps(collected, indent=2), encoding="utf-8")

    tsv_lines = ["ratio\tviews\tmedian\tchannel\ttitle\turl"]
    for row in outliers:
        safe_title = row["title"].replace("\t", " ").replace("\n", " ")
        tsv_lines.append(
            f"{row['outlier_ratio']:.2f}x\t{row['views']}\t{row['median_views']}\t{row['channel']}\t{safe_title}\t{row['url']}"
        )
    args.out_tsv.write_text("\n".join(tsv_lines) + "\n", encoding="utf-8")

    print(f"\n=== TOP OUTLIERS (>= {args.min_ratio:.1f}x channel median) ===")
    for row in outliers[:12]:
        print(f"  {row['outlier_ratio']:5.2f}x | {row['views']:>10,} views | {row['channel']} | {row['title']}")
    print(f"\nSaved {len(collected)} total videos -> {args.out_json}")
    print(f"Saved {len(outliers)} outliers -> {args.out_tsv}")


if __name__ == "__main__":
    main()
