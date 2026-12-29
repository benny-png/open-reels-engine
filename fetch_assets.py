#!/usr/bin/env python3
"""
fetch_assets.py — Zero-cost, license-verified asset scout & downloader for speedy-ai-reels.

Supports:
  --search <query> --source all|mint|3dassets|polyhaven|nasa|wikimedia
  --download-glb <slug> --out <dir>
  --download-hdri <slug> --out <dir>
  --download-pbr <slug> --out <dir>
  --install-starter-pack
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

USER_AGENT = "OpenReelsEngine/1.0 (https://github.com/benny-png; CC0/PD Asset Scout)"
DEFAULT_MAX_FILE_BYTES = 15 * 1024 * 1024  # 15 MB per-file safety cap
STARTER_PACK_CAP_BYTES = 35 * 1024 * 1024  # 35 MB total cap for assets/ready_packs/
MINT_CATALOG_URL = "https://raw.githubusercontent.com/mintdotgg/free-3d-models/main/catalog.json"
MINT_CATALOG_CACHE = Path(tempfile.gettempdir()) / "openreels_mint_catalog.json"
MINT_CATALOG_TTL_SEC = 24 * 3600

STARTER_MODELS: list[dict[str, str]] = [
    {
        "filename": "Quaternius_Fox.glb",
        "url": "https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/public/glb/animals_pack/Fox.glb",
        "license": "CC0-1.0",
        "pack": "Quaternius Ultimate Animated Animal Pack",
    },
    {
        "filename": "Quaternius_Wolf.glb",
        "url": "https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/public/glb/animals_pack/Wolf.glb",
        "license": "CC0-1.0",
        "pack": "Quaternius Ultimate Animated Animal Pack",
    },
    {
        "filename": "Quaternius_Apatosaurus.glb",
        "url": "https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/public/glb/dinosaurs_pack/Apatosaurus.glb",
        "license": "CC0-1.0",
        "pack": "Quaternius Animated Dinosaur Pack",
    },
    {
        "filename": "Quaternius_George_Mech.glb",
        "url": "https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/public/glb/mech_pack/George.glb",
        "license": "CC0-1.0",
        "pack": "Quaternius Animated Mech Pack",
    },
    {
        "filename": "Quaternius_Anglerfish.glb",
        "url": "https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/public/glb/cute_fish_pack/Anglerfish.glb",
        "license": "CC0-1.0",
        "pack": "Quaternius Animated Cute Fish Pack",
    },
]

# 20 CC0-1.0 SFX cues complementing assets/sfx/ (whooshes, risers, impacts, paper, UI clicks, ambient loops)
STARTER_SFX: list[dict[str, str]] = [
    # Whooshes (4)
    {"category": "whooshes", "filename": "whoosh_appear_burst.mp3", "path": "sfx/whooshes/appear-burst.mp3"},
    {"category": "whooshes", "filename": "whoosh_appear_flip_quick.mp3", "path": "sfx/whooshes/appear-flip-quick.mp3"},
    {"category": "whooshes", "filename": "whoosh_move_zoom_in.mp3", "path": "sfx/whooshes/move-zoom-in.mp3"},
    {"category": "whooshes", "filename": "whoosh_reverse_medium_strong.mp3", "path": "sfx/whooshes/reverse-whoosh-medium-strong.mp3"},
    # Risers & Fallers (4)
    {"category": "risers", "filename": "riser_1s_strong.mp3", "path": "sfx/risers/riser-1s-strong.mp3"},
    {"category": "risers", "filename": "riser_2s_strong.mp3", "path": "sfx/risers/riser-2s-strong.mp3"},
    {"category": "risers", "filename": "riser_dramatic_film.mp3", "path": "sfx/risers/riser-dramatic-film.mp3"},
    {"category": "risers", "filename": "faller_1s_strong.mp3", "path": "sfx/risers/faller-1s-strong.mp3"},
    # Impacts & Booms (4)
    {"category": "impacts", "filename": "impact_bass_sub_drop_medium.mp3", "path": "sfx/impacts/bass-sub-drop-medium.mp3"},
    {"category": "impacts", "filename": "impact_boom_hit_strong.mp3", "path": "sfx/impacts/boom-hit-strong.mp3"},
    {"category": "impacts", "filename": "impact_boom_drop_strong.mp3", "path": "sfx/impacts/boom-drop-strong.mp3"},
    {"category": "impacts", "filename": "impact_bass_808_medium.mp3", "path": "sfx/impacts/bass-808-medium.mp3"},
    # Paper & Foley (3)
    {"category": "paper", "filename": "paper_book_pages_flip.mp3", "path": "sfx/paper/book-pages-flip.mp3"},
    {"category": "paper", "filename": "paper_foley_slide.mp3", "path": "sfx/paper/foley-paper-slide.mp3"},
    {"category": "paper", "filename": "paper_page_turn.mp3", "path": "sfx/paper/props-page-turn.mp3"},
    # UI Clicks (3)
    {"category": "ui_clicks", "filename": "ui_click_mouse_firm.mp3", "path": "sfx/clicks/click-mouse-firm.mp3"},
    {"category": "ui_clicks", "filename": "ui_click_snap_firm.mp3", "path": "sfx/clicks/click-snap-firm.mp3"},
    {"category": "ui_clicks", "filename": "ui_click_latch_firm.mp3", "path": "sfx/clicks/click-latch-firm.mp3"},
    # Ambient Loops (2)
    {"category": "ambient", "filename": "ambient_rain_loop.mp3", "path": "sfx/ambience/rain.mp3"},
    {"category": "ambient", "filename": "ambient_spaceship_engine_loop.mp3", "path": "sfx/ambience/spaceship-engine.mp3"},
]
SAT0OSHI_RAW_BASE = "https://raw.githubusercontent.com/sat0oshi/free-sound-effects/main"


def _request(url: str, timeout: int = 20) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})


def http_get_json(url: str, timeout: int = 20) -> Any:
    """Fetch JSON from an HTTP endpoint with the OpenReelsEngine User-Agent."""
    with urllib.request.urlopen(_request(url, timeout=timeout), timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_capped(url: str, dest: Path, max_bytes: int = DEFAULT_MAX_FILE_BYTES, timeout: int = 30) -> int:
    """Stream-download a URL to dest, aborting if Content-Length or streamed bytes exceed max_bytes."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(_request(url, timeout=timeout), timeout=timeout) as resp:
            cl_hdr = resp.headers.get("Content-Length")
            if cl_hdr and cl_hdr.isdigit() and int(cl_hdr) > max_bytes:
                raise ValueError(
                    f"Remote file too large ({int(cl_hdr) / (1024 * 1024):.2f} MB > "
                    f"{max_bytes / (1024 * 1024):.2f} MB cap): {url}"
                )
            total = 0
            with open(tmp_path, "wb") as fh:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(
                            f"Download aborted: exceeded {max_bytes / (1024 * 1024):.2f} MB cap ({url})"
                        )
                    fh.write(chunk)
        tmp_path.replace(dest)
        return total
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def inspect_glb_animations(glb_path: Path) -> list[str]:
    """Parse glTF 2.0 binary JSON chunk to extract embedded animation clip names."""
    data = glb_path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError(f"Not a valid GLB file: {glb_path}")
    chunk_len, chunk_type = struct.unpack("<II", data[12:20])
    if chunk_type != 0x4E4F534A:  # 'JSON'
        raise ValueError(f"Missing JSON chunk in GLB: {glb_path}")
    gltf = json.loads(data[20 : 20 + chunk_len].decode("utf-8"))
    return [a.get("name", f"anim_{idx}") for idx, a in enumerate(gltf.get("animations", []))]


def _load_mint_catalog() -> list[dict[str, Any]]:
    if MINT_CATALOG_CACHE.exists():
        age = time.time() - MINT_CATALOG_CACHE.stat().st_mtime
        if age < MINT_CATALOG_TTL_SEC:
            return json.loads(MINT_CATALOG_CACHE.read_text(encoding="utf-8"))
    download_capped(MINT_CATALOG_URL, MINT_CATALOG_CACHE, max_bytes=20 * 1024 * 1024)
    return json.loads(MINT_CATALOG_CACHE.read_text(encoding="utf-8"))


def search_mint(query: str, limit: int = 5) -> list[dict[str, Any]]:
    q = query.lower().strip()
    catalog = _load_mint_catalog()
    hits = []
    for item in catalog:
        hay = " ".join(
            str(item.get(k, "")) for k in ("slug", "name", "categoryName", "description")
        ).lower()
        if q in hay:
            hits.append(
                {
                    "source": "mint",
                    "slug": item.get("slug"),
                    "title": item.get("name"),
                    "license": "CC0-1.0",
                    "size_bytes": item.get("glbBytes"),
                    "triangles": item.get("triangles"),
                    "url": f"https://mint.gg/free-3d-models/download/{item.get('slug')}.glb?ref=github-free-3d-models",
                }
            )
            if len(hits) >= limit:
                break
    return hits


def search_3dassets(query: str, limit: int = 5) -> list[dict[str, Any]]:
    url = f"https://3dassets.dev/api/v1/assets?q={urllib.parse.quote(query)}"
    payload = http_get_json(url)
    items = payload.get("data", []) if isinstance(payload, dict) else []
    hits = []
    for item in items[:limit]:
        lic = item.get("license", "CC0")
        if isinstance(lic, dict):
            lic = lic.get("slug") or lic.get("name") or "CC0"
        hits.append(
            {
                "source": "3dassets",
                "slug": item.get("slug") or item.get("id"),
                "title": item.get("title") or item.get("name"),
                "license": lic,
                "url": item.get("url") or f"https://3dassets.dev/assets/{item.get('slug', '')}",
            }
        )
    return hits


def search_polyhaven(query: str, limit: int = 5) -> list[dict[str, Any]]:
    q = query.lower().strip()
    data = http_get_json("https://api.polyhaven.com/assets")
    hits = []
    for slug, meta in data.items():
        hay = " ".join(
            [
                slug,
                str(meta.get("name", "")),
                " ".join(meta.get("categories", [])),
                " ".join(meta.get("tags", [])),
            ]
        ).lower()
        if q in hay:
            atype = {0: "hdri", 1: "texture", 2: "model"}.get(meta.get("type"), "asset")
            hits.append(
                {
                    "source": "polyhaven",
                    "slug": slug,
                    "title": f"{meta.get('name', slug)} ({atype})",
                    "license": "CC0-1.0",
                    "url": f"https://polyhaven.com/a/{slug}",
                }
            )
            if len(hits) >= limit:
                break
    return hits


def search_nasa(query: str, limit: int = 5) -> list[dict[str, Any]]:
    url = f"https://images-api.nasa.gov/search?q={urllib.parse.quote(query)}&page_size={limit}"
    payload = http_get_json(url)
    items = payload.get("collection", {}).get("items", [])
    hits = []
    for item in items[:limit]:
        data = (item.get("data") or [{}])[0]
        links = item.get("links") or []
        thumb = links[0].get("href") if links else item.get("href")
        hits.append(
            {
                "source": "nasa",
                "slug": data.get("nasa_id"),
                "title": f"{data.get('title')} [{data.get('media_type')}]",
                "license": "Public Domain (NASA)",
                "url": thumb or item.get("href"),
            }
        )
    return hits


def search_wikimedia(query: str, limit: int = 5) -> list[dict[str, Any]]:
    os_url = (
        "https://commons.wikimedia.org/w/api.php?action=opensearch"
        f"&search={urllib.parse.quote('File:' + query)}&limit={limit}&format=json"
    )
    os_res = http_get_json(os_url)
    titles = os_res[1] if isinstance(os_res, list) and len(os_res) > 1 else []
    if not titles:
        ai_url = (
            "https://commons.wikimedia.org/w/api.php?action=query&list=allimages"
            f"&aiprefix={urllib.parse.quote(query.capitalize())}&ailimit={limit}&format=json"
        )
        ai_res = http_get_json(ai_url)
        return [
            {
                "source": "wikimedia",
                "slug": img.get("name"),
                "title": img.get("name"),
                "license": "Check Wikimedia File Page",
                "url": img.get("url"),
            }
            for img in ai_res.get("query", {}).get("allimages", [])
        ]

    ii_url = (
        "https://commons.wikimedia.org/w/api.php?action=query"
        f"&titles={urllib.parse.quote('|'.join(titles))}"
        "&prop=imageinfo&iiprop=url|mime|size|extmetadata&format=json"
    )
    ii_res = http_get_json(ii_url)
    hits = []
    for page in ii_res.get("query", {}).get("pages", {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        lic = info.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "Unknown")
        hits.append(
            {
                "source": "wikimedia",
                "slug": page.get("title"),
                "title": f"{page.get('title')} ({info.get('mime', 'file')})",
                "license": lic,
                "size_bytes": info.get("size"),
                "url": info.get("url"),
            }
        )
    return hits[:limit]


def run_search(query: str, source: str, limit: int) -> int:
    dispatch = {
        "mint": search_mint,
        "3dassets": search_3dassets,
        "polyhaven": search_polyhaven,
        "nasa": search_nasa,
        "wikimedia": search_wikimedia,
    }
    sources = list(dispatch.keys()) if source == "all" else [source]
    total_hits = 0
    for src in sources:
        try:
            results = dispatch[src](query, limit=limit)
        except Exception as exc:
            print(f"[{src}] error: {exc}", file=sys.stderr)
            continue
        print(f"\n=== {src.upper()} ({len(results)} results for '{query}') ===")
        for hit in results:
            total_hits += 1
            sz = f" | {hit['size_bytes']/1024:.1f} KB" if hit.get("size_bytes") else ""
            print(f"- [{hit.get('slug')}] {hit.get('title')} | {hit.get('license')}{sz}")
            print(f"  {hit.get('url')}")
    return 0 if total_hits > 0 else 1


def download_glb(slug: str, out_dir: Path, max_bytes: int) -> Path:
    clean_slug = slug.removesuffix(".glb")
    url = f"https://mint.gg/free-3d-models/download/{urllib.parse.quote(clean_slug)}.glb?ref=github-free-3d-models"
    dest = out_dir / f"{clean_slug}.glb"
    nbytes = download_capped(url, dest, max_bytes=max_bytes)
    anims = inspect_glb_animations(dest)
    print(f"Downloaded GLB: {dest} ({nbytes / 1024:.1f} KB, animations={len(anims)}: {anims})")
    return dest


def download_hdri(slug: str, out_dir: Path, max_bytes: int) -> Path:
    files = http_get_json(f"https://api.polyhaven.com/files/{urllib.parse.quote(slug)}")
    hdri = files.get("hdri")
    if not hdri:
        raise ValueError(f"No HDRI entry found on Poly Haven for '{slug}'")
    for res in ("2k", "1k"):
        entry = hdri.get(res, {}).get("hdr")
        if entry and entry.get("size", 0) <= max_bytes:
            dest = out_dir / f"{slug}_{res}.hdr"
            nbytes = download_capped(entry["url"], dest, max_bytes=max_bytes)
            print(f"Downloaded HDRI: {dest} ({nbytes / 1024:.1f} KB)")
            return dest
    raise ValueError(f"No 1k/2k .hdr for '{slug}' fits within {max_bytes / (1024*1024):.1f} MB cap")


def download_pbr(slug: str, out_dir: Path, max_bytes: int) -> list[Path]:
    files = http_get_json(f"https://api.polyhaven.com/files/{urllib.parse.quote(slug)}")
    channel_map = [("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")]
    saved: list[Path] = []
    for api_key, suffix in channel_map:
        entry = files.get(api_key, {}).get("1k", {}).get("jpg")
        if not entry:
            continue
        dest = out_dir / f"{slug}_{suffix}.jpg"
        nbytes = download_capped(entry["url"], dest, max_bytes=max_bytes)
        print(f"Downloaded PBR map: {dest} ({nbytes / 1024:.1f} KB)")
        saved.append(dest)
    if not saved:
        raise ValueError(f"No 1k JPG PBR maps (Diffuse/nor_gl/Rough) found for '{slug}'")
    return saved


def dir_size_bytes(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def install_starter_pack(base_dir: Path, max_bytes: int) -> int:
    pack_dir = base_dir / "assets" / "ready_packs"
    models_dir = pack_dir / "models"
    sfx_dir = pack_dir / "sfx"
    models_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {
        "cap_bytes": STARTER_PACK_CAP_BYTES,
        "models": [],
        "sfx": [],
    }

    for m in STARTER_MODELS:
        dest = models_dir / m["filename"]
        nbytes = download_capped(m["url"], dest, max_bytes=max_bytes)
        anims = inspect_glb_animations(dest)
        if not anims:
            raise RuntimeError(f"Expected pre-animated GLB, got 0 animations in {dest}")
        manifest["models"].append(
            {
                "file": str(dest.relative_to(pack_dir)),
                "bytes": nbytes,
                "license": m["license"],
                "pack": m["pack"],
                "source_url": m["url"],
                "animations": anims,
            }
        )
        print(f"[GLB] {m['filename']} ({nbytes / 1024:.1f} KB) | anims={len(anims)} {anims[:4]}...")

    for s in STARTER_SFX:
        dest = sfx_dir / s["category"] / s["filename"]
        url = f"{SAT0OSHI_RAW_BASE}/{s['path']}"
        nbytes = download_capped(url, dest, max_bytes=max_bytes)
        manifest["sfx"].append(
            {
                "file": str(dest.relative_to(pack_dir)),
                "category": s["category"],
                "bytes": nbytes,
                "license": "CC0-1.0",
                "source_url": url,
            }
        )
        print(f"[SFX] {s['category']}/{s['filename']} ({nbytes / 1024:.1f} KB)")

    total = dir_size_bytes(pack_dir)
    if total > STARTER_PACK_CAP_BYTES:
        raise RuntimeError(
            f"Starter pack exceeded 35 MB cap: {total / (1024 * 1024):.2f} MB"
        )
    manifest["total_bytes"] = total
    (pack_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"\nStarter pack installed in {pack_dir} | "
        f"{len(manifest['models'])} animated GLBs + {len(manifest['sfx'])} CC0 SFX | "
        f"total={total / (1024 * 1024):.2f} MB (cap 35.00 MB)"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Fetch free CC0/PD 3D, HDRI, PBR, SFX & media assets.")
    p.add_argument("--search", type=str, help="Search query across free asset APIs")
    p.add_argument(
        "--source",
        choices=["all", "mint", "3dassets", "polyhaven", "nasa", "wikimedia"],
        default="all",
        help="Target search source (default: all)",
    )
    p.add_argument("--limit", type=int, default=5, help="Max results per source (default: 5)")
    p.add_argument("--download-glb", type=str, help="Download CC0 .glb by mint.gg slug")
    p.add_argument("--download-hdri", type=str, help="Download CC0 HDRI by Poly Haven slug")
    p.add_argument("--download-pbr", type=str, help="Download CC0 1k PBR maps by Poly Haven slug")
    p.add_argument("--out", type=Path, help="Output directory for downloads")
    p.add_argument(
        "--max-mb",
        type=float,
        default=15.0,
        help="Max per-file download cap in MB (default: 15.0)",
    )
    p.add_argument(
        "--install-starter-pack",
        action="store_true",
        help="Download curated <=35 MB CC0 starter pack into assets/ready_packs/",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    max_bytes = int(args.max_mb * 1024 * 1024)
    base_dir = Path(__file__).resolve().parent

    if args.search:
        return run_search(args.search, args.source, args.limit)
    if args.download_glb:
        out = args.out or (base_dir / "assets" / "ready_packs" / "models")
        download_glb(args.download_glb, out, max_bytes=max_bytes)
        return 0
    if args.download_hdri:
        out = args.out or (base_dir / "assets" / "ready_packs" / "hdri")
        download_hdri(args.download_hdri, out, max_bytes=max_bytes)
        return 0
    if args.download_pbr:
        out = args.out or (base_dir / "assets" / "ready_packs" / "tex")
        download_pbr(args.download_pbr, out, max_bytes=max_bytes)
        return 0
    if args.install_starter_pack:
        return install_starter_pack(base_dir, max_bytes=max_bytes)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
