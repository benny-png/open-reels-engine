#!/usr/bin/env python3
"""Free, zero-API-key multi-source trend scout (v2) for 100K Reels pipelines.

Upgraded from the 2026-12-29 15-creator / 705-post empirical study:
  - Tags every trend with one of our 6 winning creator archetypes:
    `xeno_loop`, `vec3_styles`, `contentlab_motion`, `story_3d_build`, `paper_roundup`, `obsidian_stage`.
  - Adds East-African folklore/tech seed queries (18.5x cultural localization multiplier!)
    plus localized Google Trends geos (`TZ`, `KE` alongside `US`, `GB`).
  - Zero API keys, zero paid SaaS. Outputs memory/trends.json + memory/trends.tsv.
"""

from __future__ import annotations

import argparse
import json
import re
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

# East-African folklore/tech seed queries (proven 18.5x lift on @rahulaiwallah Dfrkv2Ch90q!)
EAST_AFRICA_SEEDS: list[dict[str, Any]] = [
    {
        "query": "Zanzibar stone town dhow Swahili folklore animation",
        "archetype": "vec3_styles",
        "theme": "cream_editorial",
        "concept": "Swahili ocean dhow crossing in 10 procedural East-African art styles (Tinga Tinga -> Makonde -> Kanga -> Blueprint)",
    },
    {
        "query": "Kilimanjaro savanna runner wildlife speed evolution",
        "archetype": "story_3d_build",
        "theme": "diagnostic_palette_swap",
        "concept": "2nd-person 'You build an animal...' savanna engineering arc with thermal + X-ray palette swaps",
    },
    {
        "query": "Dar es Salaam daladala boda mobile money M-Pesa fintech",
        "archetype": "contentlab_motion",
        "theme": "dark_hud_3tab",
        "concept": "Local East-African builder stack teardown using $0 open-source repos + interactive 3-tab HUD",
    },
    {
        "query": "East African startup founder perfectionism vs action metaphor",
        "archetype": "xeno_loop",
        "theme": "void_mirror_loop",
        "concept": "Mute-first 0-WPM binary split stickman loop comparing waiting for perfection vs shipping v1",
    },
    {
        "query": "Tanzania Swahili AI tools free students UDSM",
        "archetype": "paper_roundup",
        "theme": "cream_paper_cancel",
        "concept": "4 Paid AI subscriptions stamped CANCEL -> replaced with $0 open-source GitHub repos",
    },
    {
        "query": "Nairobi Silicon Savannah AI coding agent build",
        "archetype": "obsidian_stage",
        "theme": "ribbed_spotlight",
        "concept": "Dark spotlight stage breakdown of autonomous open-source coding skills",
    },
]

ARCHETYPE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("xeno_loop", re.compile(r"(?i)\b(vs|versus|mindset|ego|love|discipline|boss|employee|lesson|habit|perfection|victim|silent|metaphor|truth)\b")),
    ("vec3_styles", re.compile(r"(?i)\b(styles?|shader|animation|folklore|art|pixel|felt|clay|voxel|anime|origami|watercolor|kanga|tinga)\b")),
    ("story_3d_build", re.compile(r"(?i)\b(animal|evolution|physics|built|bridge|tank|plane|train|whale|cheetah|elephant|history|science|how .* works)\b")),
    ("paper_roundup", re.compile(r"(?i)\b(\d+\s+(?:free|best|new|github|tools?|repos?|apps?|ways)|roundup|ranking|list|replace|alternative|cancel)\b")),
    ("obsidian_stage", re.compile(r"(?i)\b(model|weights|benchmark|launch|opus|gemini|qwen|deepseek|openai|architecture|breakdown|leak)\b")),
    ("contentlab_motion", re.compile(r"(?i)\b(claude|agent|skill|mcp|workflow|repo|github|automation|ffmpeg|sfx|audio|prompt|coding|ai)\b")),
]


def classify_archetype(title: str, niche: str = "") -> str:
    txt = f"{title} {niche}"
    for arch, rx in ARCHETYPE_RULES:
        if rx.search(txt):
            return arch
    if niche in ("scifi_marvel", "scifi_dc", "animation_scifi"):
        return "story_3d_build"
    if niche == "ai_tech":
        return "contentlab_motion"
    return "obsidian_stage"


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
                "archetype": classify_archetype(title, niche),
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
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; OpenReelsScout/2.0)"})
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
                        "niche": "east_africa_trend" if geo.upper() in ("TZ", "KE", "UG") else "breaking_trend",
                        "archetype": classify_archetype(f"{title} {news_title}"),
                        "geo": geo,
                        "title": title,
                        "traffic": traffic,
                        "headline": news_title,
                        "url": link,
                    }
                )
    return out


def load_tiktok_export(path: Path | None) -> list[dict[str, Any]]:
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
        niche = str(it.get("niche") or it.get("industry") or "tiktok_trend")
        out.append(
            {
                "source": "tiktok_creative_center_import",
                "niche": niche,
                "archetype": classify_archetype(title, niche),
                "title": title,
                "views": int(it.get("views") or it.get("publish_cnt") or 0),
                "url": str(it.get("url") or ""),
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Multi-source $0 trend scout v2 (archetypes + East-Africa localization)")
    ap.add_argument("--limit", type=int, default=10, help="Recent videos per YouTube channel")
    ap.add_argument("--shorts", action="store_true", help="Also scan YouTube /shorts feeds")
    ap.add_argument("--geos", nargs="+", default=["US", "GB", "KE", "TZ"], help="Google Trends country codes")
    ap.add_argument("--min-ratio", type=float, default=1.2, help="Min outlier multiple over channel median")
    ap.add_argument("--tiktok-trends-json", type=Path, default=None, help="Optional TikTok Creative Center JSON export")
    ap.add_argument("--seeds-only", action="store_true", help="Emit East-African seed & archetype matrix offline")
    ap.add_argument("--ytdlp", default=None)
    ap.add_argument("--out-json", type=Path, default=ROOT / "memory" / "trends.json")
    ap.add_argument("--out-tsv", type=Path, default=ROOT / "memory" / "trends.tsv")
    args = ap.parse_args()

    youtube_all: list[dict[str, Any]] = []
    outliers: list[dict[str, Any]] = []
    google_items: list[dict[str, Any]] = []
    tiktok_items: list[dict[str, Any]] = []

    if not args.seeds_only:
        ytdlp_bin = resolve_ytdlp(args.ytdlp)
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

    arch_counts: dict[str, int] = {}
    for row in outliers + google_items + tiktok_items + EAST_AFRICA_SEEDS:
        a = str(row.get("archetype") or "unknown")
        arch_counts[a] = arch_counts.get(a, 0) + 1

    payload = {
        "schema_version": "2.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "archetypes": [
            "xeno_loop",
            "vec3_styles",
            "contentlab_motion",
            "story_3d_build",
            "paper_roundup",
            "obsidian_stage",
        ],
        "counts": {
            "youtube_total": len(youtube_all),
            "youtube_outliers": len(outliers),
            "google_trends": len(google_items),
            "tiktok_imports": len(tiktok_items),
            "east_africa_seeds": len(EAST_AFRICA_SEEDS),
            "by_archetype": arch_counts,
        },
        "east_africa_seeds": EAST_AFRICA_SEEDS,
        "youtube_outliers": outliers[:40],
        "youtube_recent": youtube_all,
        "google_trends": google_items,
        "tiktok_trends": tiktok_items,
    }

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    tsv = ["source\tniche\tarchetype\tscore\tchannel_or_geo\ttitle\turl"]
    for s in EAST_AFRICA_SEEDS:
        tsv.append(f"ea_seed\tlocalization\t{s['archetype']}\t18.5x_prior\tEA\t{s['query']}\t")
    for r in outliers[:30]:
        score = f"{r['outlier_ratio']:.2f}x ({r['views']:,})" if r["outlier_ratio"] > 0 else "short"
        safe_title = r["title"].replace("\t", " ").replace("\n", " ")
        tsv.append(f"{r['source']}\t{r['niche']}\t{r['archetype']}\t{score}\t{r['channel']}\t{safe_title}\t{r['url']}")
    for g in google_items[:20]:
        safe_title = g["title"].replace("\t", " ").replace("\n", " ")
        tsv.append(f"{g['source']}\t{g['niche']}\t{g['archetype']}\t{g['traffic']}\t{g['geo']}\t{safe_title}\t{g['url']}")
    args.out_tsv.write_text("\n".join(tsv) + "\n", encoding="utf-8")
    print(f"[SCOUT v2] Saved -> {args.out_json} & {args.out_tsv} (archetypes={arch_counts})")


if __name__ == "__main__":
    main()
