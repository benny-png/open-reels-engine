#!/usr/bin/env python3
"""Free, zero-API-key multi-source trend scout for short-form video pipelines.

Combines:
  1. Niche YouTube channels via `yt-dlp --flat-playlist` (movies/sci-fi/streamers/AI).
  2. Google Trends daily RSS (`US`, `GB`) via Python stdlib XML.
  3. Optional TikTok Creative Center JSON export (`--tiktok-trends-json <path>`).

Outputs:
  - memory/trends.json  (structured feed for queue refill & scripting)
  - memory/trends.tsv   (quick-scan summary table)
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent

DEFAULT_CHANNELS = [
    ("scifi_marvel", "https://www.youtube.com/@NewRockstars/videos"),
    ("scifi_marvel", "https://www.youtube.com/@ScreenCrush/videos"),
    ("scifi_marvel", "https://www.youtube.com/@HeavySpoilers/videos"),
    ("scifi_marvel", "https://www.youtube.com/@marvel/videos"),
    ("scifi_dc", "https://www.youtube.com/@dcofficial/videos"),
    ("animation_scifi", "https://www.youtube.com/@adultswim/videos"),
    ("streamer_viral", "https://www.youtube.com/@IShowSpeed/videos"),
    ("ai_tech", "https://www.youtube.com/@Fireship/videos"),
    ("ai_tech", "https://www.youtube.com/@NetworkChuck/videos"),
    ("ai_tech", "https://www.youtube.com/@TwoMinutePapers/videos"),
    ("ai_tech", "https://www.youtube.com/@AIExplained-Official/videos"),
]

DEFAULT_SHORTS_CHANNELS = [
    ("scifi_marvel", "https://www.youtube.com/@marvel/shorts"),
    ("scifi_dc", "https://www.youtube.com/@dcofficial/shorts"),
    ("animation_scifi", "https://www.youtube.com/@adultswim/shorts"),
    ("streamer_viral", "https://www.youtube.com/@IShowSpeed/shorts"),
]


def resolve_ytdlp(explicit: str | None) -> str:
    if explicit and Path(explicit).exists():
        return explicit
    venv_bin = ROOT / ".venv" / "bin" / "yt-dlp"
    if venv_bin.exists():
        return str(venv_bin)
    found = shutil.which("yt-dlp")
    return found or "yt-dlp"


def fetch_channel_items(
    niche: str,
    url: str,
    limit: int,
    ytdlp_bin: str,
) -> list[dict[str, Any]]:
    cmd = [
        ytdlp_bin,
        "--flat-playlist",
        "--dump-json",
        "--no-warnings",
        "--playlist-end",
        str(limit),
        url,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    except Exception as exc:
        print(f"[WARN] Timeout/error on {url}: {exc}", file=sys.stderr)
        return []
    if r.returncode != 0 and not r.stdout.strip():
        print(f"[WARN] Failed {url}: {r.stderr.strip()[:160]}", file=sys.stderr)
        return []

    is_shorts = "/shorts" in url
    rows: list[dict[str, Any]] = []
    for line in r.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        vid_id = d.get("id")
        title = (d.get("title") or "").strip()
        if not vid_id or not title:
            continue
        views = d.get("view_count")
        views_int = int(views) if views is not None else 0
        ch = d.get("channel") or d.get("uploader") or url.split("@")[-1].split("/")[0]
        vurl = d.get("url") or (
            f"https://www.youtube.com/shorts/{vid_id}"
            if is_shorts
            else f"https://www.youtube.com/watch?v={vid_id}"
        )
        if not vurl.startswith("http"):
            vurl = f"https://www.youtube.com/watch?v={vid_id}"
        rows.append(
            {
                "source": "youtube_shorts" if is_shorts else "youtube_videos",
                "niche": niche,
                "channel": ch,
                "id": vid_id,
                "title": title,
                "views": views_int,
                "duration": int(d.get("duration") or 0),
                "url": vurl,
            }
        )
    return rows


def fetch_google_trends(geos: list[str], limit: int = 12) -> list[dict[str, Any]]:
    ns = "{https://trends.google.com/trending/rss}"
    out: list[dict[str, Any]] = []
    for geo in geos:
        url = f"https://trends.google.com/trending/rss?geo={geo}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; OpenReelsScout/1.0)"})
            xml_bytes = urllib.request.urlopen(req, timeout=15).read()
            root = ET.fromstring(xml_bytes)
        except Exception as exc:
            print(f"[WARN] Google Trends {geo} failed: {exc}", file=sys.stderr)
            continue
        for it in root.findall(".//item")[:limit]:
            title = (it.findtext("title") or "").strip()
            traffic = (it.findtext(f"{ns}approx_traffic") or "").strip()
            link = (it.findtext("link") or "").strip()
            news_title = ""
            news_el = it.find(f"{ns}news_item")
            if news_el is not None:
                news_title = (news_el.findtext(f"{ns}news_item_title") or "").strip()
            if title:
                out.append(
                    {
                        "source": f"google_trends_{geo.lower()}",
                        "niche": "breaking_trend",
                        "geo": geo,
                        "title": title,
                        "traffic": traffic,
                        "headline": news_title,
                        "url": link,
                    }
                )
    return out


def load_tiktok_export(path: Path | None) -> list[dict[str, Any]]:
    """Import an optional TikTok Creative Center JSON export without scraping blocks."""
    if not path or not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[WARN] Could not parse TikTok trends JSON {path}: {exc}", file=sys.stderr)
        return []
    items = raw if isinstance(raw, list) else raw.get("items") or raw.get("data") or []
    out: list[dict[str, Any]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        title = str(it.get("title") or it.get("hashtag") or it.get("name") or "").strip()
        if not title:
            continue
        out.append(
            {
                "source": "tiktok_creative_center_import",
                "niche": str(it.get("niche") or it.get("industry") or "tiktok_trend"),
                "title": title,
                "views": int(it.get("views") or it.get("publish_cnt") or 0),
                "url": str(it.get("url") or ""),
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Multi-source $0 trend scout (YT + Google Trends + TikTok JSON import)")
    ap.add_argument("--limit", type=int, default=10, help="Recent videos per YouTube channel")
    ap.add_argument("--shorts", action="store_true", help="Also scan YouTube /shorts feeds")
    ap.add_argument("--geos", nargs="+", default=["US", "GB"], help="Google Trends country codes")
    ap.add_argument("--min-ratio", type=float, default=1.2, help="Min outlier multiple over channel median")
    ap.add_argument("--tiktok-trends-json", type=Path, default=None, help="Optional TikTok Creative Center JSON export")
    ap.add_argument("--ytdlp", default=None)
    ap.add_argument("--out-json", type=Path, default=ROOT / "memory" / "trends.json")
    ap.add_argument("--out-tsv", type=Path, default=ROOT / "memory" / "trends.tsv")
    args = ap.parse_args()

    ytdlp_bin = resolve_ytdlp(args.ytdlp)
    youtube_all: list[dict[str, Any]] = []
    outliers: list[dict[str, Any]] = []

    channels = list(DEFAULT_CHANNELS)
    if args.shorts:
        channels.extend(DEFAULT_SHORTS_CHANNELS)

    for niche, url in channels:
        items = fetch_channel_items(niche, url, args.limit, ytdlp_bin)
        if not items:
            continue
        view_vals = [x["views"] for x in items if x["views"] > 0]
        median = statistics.median(view_vals) if len(view_vals) >= 4 else 0
        ch_name = items[0]["channel"]
        print(f"[YT:{niche}] {ch_name}: {len(items)} items, median={int(median):,} views")
        for x in items:
            ratio = round(x["views"] / median, 2) if median > 0 and x["views"] > 0 else 0.0
            row = {**x, "median_views": int(median), "outlier_ratio": ratio}
            youtube_all.append(row)
            if ratio >= args.min_ratio or (median == 0 and x["source"] == "youtube_shorts"):
                outliers.append(row)

    outliers.sort(key=lambda r: (r["outlier_ratio"], r["views"]), reverse=True)
    google_items = fetch_google_trends(args.geos)
    tiktok_items = load_tiktok_export(args.tiktok_trends_json)
    print(f"[GOOGLE_TRENDS] {len(google_items)} items across {','.join(args.geos)}")
    if tiktok_items:
        print(f"[TIKTOK_IMPORT] {len(tiktok_items)} items")

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "youtube_total": len(youtube_all),
            "youtube_outliers": len(outliers),
            "google_trends": len(google_items),
            "tiktok_imports": len(tiktok_items),
        },
        "youtube_outliers": outliers[:40],
        "youtube_recent": youtube_all,
        "google_trends": google_items,
        "tiktok_trends": tiktok_items,
    }

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    tsv = ["source\tniche\tscore\tchannel_or_geo\ttitle\turl"]
    for r in outliers[:30]:
        score = f"{r['outlier_ratio']:.2f}x ({r['views']:,})" if r["outlier_ratio"] > 0 else "short"
        safe_title = r["title"].replace("\t", " ").replace("\n", " ")
        tsv.append(f"{r['source']}\t{r['niche']}\t{score}\t{r['channel']}\t{safe_title}\t{r['url']}")
    for g in google_items[:20]:
        safe_title = g["title"].replace("\t", " ").replace("\n", " ")
        tsv.append(f"{g['source']}\t{g['niche']}\t{g['traffic']}\t{g['geo']}\t{safe_title}\t{g['url']}")
    for t in tiktok_items[:20]:
        safe_title = t["title"].replace("\t", " ").replace("\n", " ")
        tsv.append(f"{t['source']}\t{t['niche']}\t{t['views']}\ttiktok\t{safe_title}\t{t['url']}")
    args.out_tsv.write_text("\n".join(tsv) + "\n", encoding="utf-8")

    print(f"Saved -> {args.out_json} & {args.out_tsv}")


if __name__ == "__main__":
    main()
