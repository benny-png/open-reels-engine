#!/usr/bin/env python3
"""Universal data-driven 9:16 Reels/Shorts/TikTok renderer (Chromium + GSAP).

Reads any script entry from a JSON queue (`queue/scripts_pack_20.json`) and renders
one of 4 studio-grade templates at 1080x1920, 30 fps with Edge-TTS WordBoundary
sync, Kenney/Mixkit SFX, and two-pass -14 LUFS / -1.5 dBTP mastering:

  1. clip_remix    — Real fair-use video clip frame + callout pills + Hormozi captions
  2. vox_editorial — Tilted newspaper clipping + itemized receipt + bars + flow + slam
  3. chat_drama    — Titanium .phone2 hardware mockup + lockscreen + DM thread + terminal
  4. versus_debate — Dark-arena VS split matchup + 3 stat-bar rounds + verdict slam
  5. obsidian_stage — Ribbed obsidian spotlight stage + glossy floor reflections + top
                      Figma-boxed word-timed captions + 6 luxury beats (@reelsuniai Era 4)
  6. paper_roundup  — Warm cream paper + // 01 monospace breadcrumbs + live STARS/STEP
                      counter + 4 Paid-to-OSS cards with cursor clicking CANCEL (@reelsuniai Era 2)
  7. story_explainer — 2D-in-3D thick plum-ink parallax cartoon world + X-ray/thermal/blueprint
                       diagnostics + counter badges + safe-zone captions (@tuskanderrore + Rick's Clips)

Works identically on local Node 22 (npx hyperframes@0.8.127) and inside Docker VPS
(globally installed `hyperframes` binary).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from tts import synthesize_beat

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
NODE22_BIN = os.environ.get("NODE_BIN_DIR", "")
HYPERFRAMES_VERSION = "0.8.127"
LEAD_IN = 0.14
BEAT_GAP = 0.20
TAIL_OUT = 0.85


def norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "", w.lower())


def group_chunks(words: list[dict[str, Any]], max_words: int = 4, max_chars: int = 23) -> list[list[dict[str, Any]]]:
    chunks: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    cur_len = 0
    for w in words:
        t = w["text"].strip()
        if not t:
            continue
        add_len = len(t) + (1 if cur else 0)
        if cur and (len(cur) >= max_words or cur_len + add_len > max_chars):
            chunks.append(cur)
            cur = [w]
            cur_len = len(t)
        else:
            cur.append(w)
            cur_len += add_len
        if t.endswith((".", "?", "!", ",", ":")):
            chunks.append(cur)
            cur = []
            cur_len = 0
    if cur:
        chunks.append(cur)
    return chunks


def copy_base_assets(comp_dir: Path) -> None:
    a_dir = comp_dir / "a"
    f_dir = a_dir / "fonts"
    f_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ASSETS / "gsap.min.js", a_dir / "gsap.min.js")
    for fp in (ASSETS / "fonts").iterdir():
        if fp.is_file():
            shutil.copy2(fp, f_dir / fp.name)


def build_audio_master(
    beat_metas: list[dict[str, Any]],
    beat_starts: list[float],
    sfx_events: list[tuple[str, float, float]],
    total_dur: float,
    out_wav: Path,
    dark_bed: bool = False,
) -> None:
    inputs: list[str] = []
    filters: list[str] = []
    labels: list[str] = []
    idx = 0

    if dark_bed:
        bed_expr = "0.019*sin(2*PI*55*t)+0.013*sin(2*PI*82.41*t)+0.008*sin(2*PI*110*t)"
        lp = 190
    else:
        bed_expr = "0.014*sin(2*PI*110*t)+0.010*sin(2*PI*164.81*t)+0.006*sin(2*PI*220*t)"
        lp = 320

    inputs += ["-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", f"aevalsrc='{bed_expr}':s=48000:c=mono"]
    filters.append(
        f"[{idx}]lowpass=f={lp},afade=t=in:st=0:d=0.35,afade=t=out:st={max(0, total_dur-0.65):.3f}:d=0.65,volume=0.80[bed]"
    )
    labels.append("[bed]")
    idx += 1

    for bi, (meta, st) in enumerate(zip(beat_metas, beat_starts)):
        inputs += ["-i", meta["wav"]]
        delay_ms = int(st * 1000)
        filters.append(
            f"[{idx}]aresample=48000,aformat=sample_fmts=fltp,highpass=f=80,"
            f"equalizer=f=6800:t=q:w=1.5:g=-2.0,volume=1.0,adelay={delay_ms}|{delay_ms}[vo{bi}]"
        )
        labels.append(f"[vo{bi}]")
        idx += 1

    for si, (fname, ts, vol) in enumerate(sfx_events):
        sp = ASSETS / "sfx" / fname
        if not sp.exists():
            continue
        inputs += ["-i", str(sp)]
        delay_ms = max(0, int(ts * 1000))
        filters.append(
            f"[{idx}]aresample=48000,aformat=sample_fmts=fltp,volume={vol:.3f},adelay={delay_ms}|{delay_ms}[sx{si}]"
        )
        labels.append(f"[sx{si}]")
        idx += 1

    mix_raw = out_wav.with_suffix(".raw.wav")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0[out]")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-ac", "2", "-ar", "48000", str(mix_raw)],
        check=True,
    )
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(mix_raw), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if m:
        s = json.loads(m.group(0))
        ln = (
            f"loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:"
            f"measured_I={s['input_i']}:measured_TP={s['input_tp']}:"
            f"measured_LRA={s['input_lra']}:measured_thresh={s['input_thresh']}:"
            f"offset={s['target_offset']}"
        )
    else:
        ln = "loudnorm=I=-14:TP=-1.5:LRA=11"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(mix_raw), "-af", ln, "-ar", "48000", "-ac", "2", str(out_wav)],
        check=True,
    )
    mix_raw.unlink(missing_ok=True)


def compute_timings(beat_metas: list[dict[str, Any]]) -> tuple[list[float], list[float], float]:
    starts, ends = [], []
    t = LEAD_IN
    for m in beat_metas:
        starts.append(round(t, 4))
        t += m["duration"] + BEAT_GAP
        ends.append(round(t, 4))
    total_dur = round(t - BEAT_GAP + TAIL_OUT, 3)
    return starts, ends, total_dur


def build_captions_block(
    beats: list[dict[str, Any]],
    beat_metas: list[dict[str, Any]],
    beat_starts: list[float],
    emph_class: str = "emph-y",
) -> tuple[str, list[str]]:
    html_parts: list[str] = []
    js_lines: list[str] = []
    for i, (beat, meta, st) in enumerate(zip(beats, beat_metas, beat_starts)):
        emph = {norm_word(x) for x in beat.get("emphasis", [])}
        chunks = group_chunks(meta["words"])
        for ci, chunk in enumerate(chunks):
            c_start = st + chunk[0]["start"]
            c_end = st + (chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else meta["duration"] + 0.14)
            cid = f"cap_{i}_{ci}"
            spans = []
            for wi, w in enumerate(chunk):
                cls = f"cw {emph_class}" if norm_word(w["text"]) in emph else "cw"
                spans.append(f'<span class="{cls}" id="{cid}_w{wi}">{html.escape(w["text"])}</span>')
            html_parts.append(f'<div class="cap-pill" id="{cid}">{" ".join(spans)}</div>')
            js_lines.append(f'tl.set("#{cid}", {{opacity:0}}, 0);')
            js_lines.append(
                f'tl.fromTo("#{cid}", {{opacity:0, y:16}}, {{opacity:1, y:0, duration:.14, ease:"power3.out", immediateRender:false}}, {c_start:.3f});'
            )
            for wi, w in enumerate(chunk):
                wt = st + w["start"]
                js_lines.append(
                    f'tl.fromTo("#{cid}_w{wi}", {{opacity:.50}}, {{opacity:1, duration:.07, immediateRender:false}}, {wt:.3f});'
                )
            js_lines.append(f'tl.set("#{cid}", {{opacity:0}}, {max(c_start + 0.16, c_end - 0.02):.3f});')
    return "".join(html_parts), js_lines


def highlight_phrase(line: str, phrase: str | None, hl_id: str) -> tuple[str, bool]:
    esc_line = html.escape(line)
    if not phrase:
        return esc_line, False
    esc_p = html.escape(phrase)
    if esc_p in esc_line:
        return esc_line.replace(esc_p, f'<span class="hl-wrap"><i class="hlbg" id="{hl_id}"></i>{esc_p}</span>', 1), True
    return esc_line, False


def ffprobe_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(r.stdout.strip())


def prepare_clip_asset(clip_src: dict[str, Any], allow_download: bool) -> Path | None:
    rel = clip_src.get("clip_file") or ""
    if not rel:
        return None
    p = Path(rel)
    if not p.is_absolute():
        p = ROOT / rel
    if p.exists() and p.stat().st_size > 20_000:
        return p
    if not allow_download:
        return None

    yt_id = clip_src.get("youtube_id")
    if not yt_id:
        return None
    start_s = int(clip_src.get("start_sec", 0))
    dur_s = int(clip_src.get("duration_sec", 18))
    ytdlp_bin = str(ROOT / ".venv" / "bin" / "yt-dlp") if (ROOT / ".venv" / "bin" / "yt-dlp").exists() else (shutil.which("yt-dlp") or "yt-dlp")
    p.parent.mkdir(parents=True, exist_ok=True)
    raw_mp4 = p.with_suffix(".raw.mp4")
    section = f"*{start_s}-{start_s + dur_s}"
    cmd = [
        ytdlp_bin,
        "--no-warnings",
        "-f",
        "bv*[height<=720][ext=mp4]/b[height<=720][ext=mp4]/bv*[height<=720]/b",
        "--download-sections",
        section,
        "--force-keyframes-at-cuts",
        "-o",
        str(raw_mp4),
        f"https://www.youtube.com/watch?v={yt_id}",
    ]
    print(f"[CLIP] Downloading {yt_id} ({section}) ...")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not raw_mp4.exists() or raw_mp4.stat().st_size < 10_000:
        print(f"[CLIP] Download failed for {yt_id}: {r.stderr.strip()[:220]}")
        raw_mp4.unlink(missing_ok=True)
        return None

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(raw_mp4),
            "-vf",
            "scale=960:960:force_original_aspect_ratio=increase,crop=960:960,fps=30",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-g",
            "1",
            "-keyint_min",
            "1",
            "-pix_fmt",
            "yuv420p",
            "-an",
            "-movflags",
            "+faststart",
            str(p),
        ],
        check=True,
    )
    raw_mp4.unlink(missing_ok=True)
    return p if p.exists() else None


def build_clip_remix_html(
    spec: dict[str, Any],
    beat_metas: list[dict[str, Any]],
    comp_dir: Path,
    clip_path: Path,
) -> float:
    copy_base_assets(comp_dir)
    starts, ends, total_dur = compute_timings(beat_metas)
    accent = spec.get("accent", "#FACC15")
    accent2 = spec.get("accent2", "#EF4444")
    clip_badge = (spec.get("clip_source") or {}).get("badge", "VIRAL CLIP")
    cta_kw = spec.get("cta_keyword", "MORE")

    # Loop/extend prepped clip cleanly to cover total_dur with all-intraframe -g 1 for crisp seeking
    dst_clip = comp_dir / "a" / "clip.mp4"
    src_dur = max(1.0, ffprobe_duration(clip_path))
    if src_dur < total_dur:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-stream_loop",
                "-1",
                "-i",
                str(clip_path),
                "-t",
                f"{total_dur + 0.5:.2f}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "22",
                "-g",
                "1",
                "-keyint_min",
                "1",
                "-pix_fmt",
                "yuv420p",
                "-an",
                str(dst_clip),
            ],
            check=True,
        )
    else:
        shutil.copy2(clip_path, dst_clip)

    sfx: list[tuple[str, float, float]] = [("whoosh-impact.mp3", 0.04, 0.22)]
    for st in starts[1:]:
        sfx.append(("light-pop-whoosh.mp3", max(0.0, st - 0.06), 0.16))
    sfx.append(("confirmation_001.ogg", starts[-1] + 0.25, 0.20))

    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=True)
    caps_html, js = build_captions_block(spec["beats"], beat_metas, starts, emph_class="emph-a")

    beats_html = []
    for bi, (beat, st, en) in enumerate(zip(spec["beats"], starts, ends)):
        tag = html.escape(beat.get("tag", f"0{bi+1}"))
        callout = html.escape(beat.get("callout", ""))
        beats_html.append(
            f'<div class="btag-item" id="bt{bi}">'
            f'<span class="btag-k">{tag}</span>'
            f'<span class="btag-c">{callout}</span>'
            f"</div>"
        )
        js.append(
            f'tl.fromTo("#bt{bi}", {{opacity:0, y:-18, scale:.95}}, {{opacity:1, y:0, scale:1, duration:.24, ease:"power3.out", immediateRender:false}}, {max(0.0, st - 0.05):.3f});'
        )
        if bi < len(starts) - 1:
            js.append(f'tl.set("#bt{bi}", {{opacity:0}}, {en - 0.04:.3f});')

    # Subtle dynamic punch-zoom across beats so the footage feels actively edited
    for bi, (st, en) in enumerate(zip(starts, ends)):
        z = 1.07 if bi % 2 == 0 else 1.01
        js.append(
            f'tl.to("#clip-vid", {{scale:{z:.2f}, duration:{max(0.4, en - st):.3f}, ease:"none"}}, {st:.3f});'
        )

    # Progress bar + flash + final CTA pill
    js += [
        'tl.set("#flash", {opacity:0}, 0);',
        f'tl.to("#prog", {{scaleX:1, duration:{total_dur:.3f}, ease:"none"}}, 0);',
        f'tl.fromTo("#flash", {{opacity:.42}}, {{opacity:0, duration:.20, ease:"power2.out", immediateRender:false}}, {starts[-1]:.3f});',
        f'tl.fromTo("#cta-chip", {{opacity:0, y:24, scale:.90}}, {{opacity:1, y:0, scale:1, duration:.32, ease:"back.out(1.8)", immediateRender:false}}, {starts[-1] + 0.10:.3f});',
    ]
    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"260px 190px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')

    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<title>{html.escape(spec["title"])}</title>
<script src="a/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Clash Display"; src: url("a/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "Satoshi"; src: url("a/fonts/Satoshi-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Space Grotesk"; src: url("a/fonts/SpaceGrotesk.ttf") format("truetype"); font-weight: 300 700; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#07090F; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#07090F; color:#F8FAFC; font-family:"Satoshi", sans-serif; }}
.bg-glow {{ position:absolute; inset:0; background:
  radial-gradient(65% 42% at 50% 42%, {accent}26 0%, transparent 72%),
  radial-gradient(55% 40% at 80% 15%, {accent2}24 0%, transparent 65%),
  linear-gradient(180deg, #0E1320 0%, #07090F 70%, #040509 100%); }}
.bg-grid {{ position:absolute; inset:0; background-image:
  linear-gradient(rgba(255,255,255,.04) 1px, transparent 1px),
  linear-gradient(90deg, rgba(255,255,255,.04) 1px, transparent 1px);
  background-size: 48px 48px; }}
.grain {{ position:absolute; inset:-60px; opacity:.045; pointer-events:none; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}

.topbar {{ position:absolute; top:86px; left:60px; right:60px; display:flex; justify-content:space-between; align-items:center;
  padding-bottom:16px; border-bottom:2px solid rgba(255,255,255,.16); }}
.tb-l {{ display:flex; align-items:center; gap:12px; font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; color:#F8FAFC; }}
.live-dot {{ width:12px; height:12px; border-radius:50%; background:{accent2}; box-shadow:0 0 14px {accent2}; }}
.tb-r {{ padding:9px 18px; border-radius:999px; background:{accent}; color:#07090F; font:800 18px/1 "Space Grotesk", sans-serif; letter-spacing:.10em; }}

.btag-lane {{ position:absolute; top:166px; left:60px; right:60px; height:146px; display:flex; align-items:center; justify-content:center; }}
.btag-item {{ position:absolute; opacity:0; text-align:center; display:flex; flex-direction:column; align-items:center; gap:10px; }}
.btag-k {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:{accent}; }}
.btag-c {{ font:700 62px/1.02 "Clash Display", sans-serif; letter-spacing:-.025em; color:#FFFFFF; text-shadow:0 12px 34px rgba(0,0,0,.6); }}

.clip-frame {{ position:absolute; left:60px; top:342px; width:960px; height:960px; border-radius:36px; overflow:hidden;
  border:3px solid rgba(255,255,255,.22); background:#000;
  box-shadow: 0 36px 90px rgba(0,0,0,.72), 0 0 0 1px rgba(255,255,255,.08), 0 0 60px {accent}22; }}
#clip-vid {{ width:100%; height:100%; object-fit:cover; transform-origin:50% 50%; display:block; }}
.clip-badge {{ position:absolute; top:22px; left:22px; padding:10px 18px; border-radius:999px;
  background:rgba(7,9,15,.82); border:1.5px solid rgba(255,255,255,.24); color:#F8FAFC;
  font:700 18px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; backdrop-filter:blur(8px); }}
.cta-chip {{ position:absolute; bottom:28px; left:50%; transform:translateX(-50%); opacity:0;
  padding:18px 40px; border-radius:999px; background:{accent}; color:#07090F; border:3px solid #07090F;
  font:800 30px/1 "Space Grotesk", sans-serif; letter-spacing:.10em; white-space:nowrap;
  box-shadow: 0 14px 36px rgba(0,0,0,.55); }}

.prog-track {{ position:absolute; left:60px; right:60px; top:1330px; height:6px; border-radius:999px; background:rgba(255,255,255,.14); overflow:hidden; }}
#prog {{ width:100%; height:100%; background:linear-gradient(90deg, {accent}, {accent2}); transform-origin:0 50%; transform:scaleX(0); }}

.cap-zone {{ position:absolute; left:56px; right:56px; bottom:255px; height:180px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:940px; padding:20px 36px; border-radius:22px; background:rgba(7,9,15,.92);
  border:2px solid {accent}; text-align:center; font:800 46px/1.20 "Satoshi", sans-serif; color:#F1F5F9;
  box-shadow:0 16px 40px rgba(0,0,0,.55); }}
.cw {{ display:inline-block; margin:0 6px; }}
.cw.emph-a {{ color:{accent}; font-weight:900; }}
.foot {{ position:absolute; bottom:160px; left:60px; right:60px; text-align:center; font:700 20px/1 "Space Grotesk", sans-serif; letter-spacing:.16em; color:rgba(255,255,255,.38); }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div class="bg-glow"></div>
  <div class="bg-grid"></div>
  <div class="topbar">
    <span class="tb-l"><i class="live-dot"></i>{html.escape(spec["topic"])}</span>
    <span class="tb-r">{html.escape(spec.get("niche", "TRENDING").upper().replace("_", " "))}</span>
  </div>
  <div class="btag-lane">{"".join(beats_html)}</div>
  <div class="clip-frame">
    <video id="clip-vid" src="a/clip.mp4" data-start="0" data-duration="{total_dur:.3f}" muted playsinline preload="auto"></video>
    <div class="clip-badge">{html.escape(clip_badge)}</div>
    <div class="cta-chip" id="cta-chip">COMMENT “{html.escape(cta_kw)}”</div>
  </div>
  <div class="prog-track"><div id="prog"></div></div>
  <div class="cap-zone">{caps_html}</div>
  <div class="foot">OPEN-REELS-ENGINE · 30 FPS · TRANSFORMATIVE COMMENTARY</div>
  <div class="grain" id="grain"></div>
  <div class="flash" id="flash"></div>
  <audio id="mix" src="mix.wav" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
    (comp_dir / "index.html").write_text(page, encoding="utf-8")
    (comp_dir / "hyperframes.json").write_text(
        json.dumps({"name": spec["id"], "hyperframes": HYPERFRAMES_VERSION}, indent=2), encoding="utf-8"
    )
    return total_dur


def build_vox_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    copy_base_assets(comp_dir)
    starts, ends, total_dur = compute_timings(beat_metas)
    vd = spec.get("vox_data") or {}
    cta_kw = spec.get("cta_keyword", "MORE")

    # Derive safe fallback values if invoked as fallback for a clip_remix item
    hl_lines = vd.get("headline_lines") or [spec["title"][:18].upper(), spec["title"][18:36].upper() or "BREAKDOWN"]
    hl_w1 = vd.get("hl_word_1")
    hl_w2 = vd.get("hl_word_2")
    hl_rendered = []
    used1 = used2 = False
    for ln in hl_lines[:3]:
        s = html.escape(ln)
        if hl_w1 and not used1 and html.escape(hl_w1) in s:
            s = s.replace(html.escape(hl_w1), f'<span class="hl-wrap"><i class="hlbg" id="hl0"></i>{html.escape(hl_w1)}</span>', 1)
            used1 = True
        if hl_w2 and not used2 and html.escape(hl_w2) in s:
            s = s.replace(html.escape(hl_w2), f'<span class="hl-wrap"><i class="hlbg" id="hl1"></i>{html.escape(hl_w2)}</span>', 1)
            used2 = True
        hl_rendered.append(s)

    rows = vd.get("rows") or [[b.get("callout", b["id"].upper()), f"0{i+1}"] for i, b in enumerate(spec["beats"][:4])]
    while len(rows) < 4:
        rows.append(["Key Takeaway", "LIVE"])
    nodes = vd.get("nodes") or [[f"0{i+1}", r[0], "Core breakdown point"] for i, r in enumerate(rows[:4])]

    sfx: list[tuple[str, float, float]] = [
        ("whoosh-impact.mp3", starts[0] + 0.02, 0.22),
        ("whoosh-fast-transition.mp3", max(0.0, starts[1] - 0.10), 0.16),
        ("tick_001.ogg", starts[1] + 0.65, 0.18),
        ("tick_001.ogg", starts[1] + 1.15, 0.18),
        ("tick_001.ogg", starts[1] + 1.65, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, starts[2] - 0.10), 0.16),
        ("light-pop-whoosh.mp3", starts[2] + 0.45, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, starts[min(3, len(starts)-1)] - 0.10), 0.16),
        ("whoosh-impact.mp3", starts[-1] + 0.05, 0.24),
        ("confirmation_001.ogg", starts[-1] + 0.55, 0.20),
    ]
    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=False)
    caps_html, js = build_captions_block(spec["beats"], beat_metas, starts, emph_class="emph-y")

    # Handle 4 or 5 beats cleanly
    s0 = starts[0]
    e0 = ends[0]
    s1 = starts[1] if len(starts) > 1 else s0 + 4.0
    e1 = ends[1] if len(ends) > 1 else s1 + 4.0
    s2 = starts[2] if len(starts) > 2 else s1 + 4.0
    e2 = ends[2] if len(ends) > 2 else s2 + 4.0
    s3 = starts[3] if len(starts) > 3 else s2 + 4.0
    e3 = ends[3] if len(ends) > 3 else s3 + 4.0
    s4 = starts[-1]
    five_beats = len(starts) >= 5

    for sid in ("sc1", "sc2", "sc3", "sc4"):
        js.append(f'tl.set("#{sid}", {{opacity:0}}, 0);')
    js.append('tl.set("#flash", {opacity:0}, 0);')

    # Ambient sunlit desk & drafting grid parallax (keeps every single frame alive)
    js += [
        f'tl.to("#grid-bg", {{y:-72, x:-32, duration:{total_dur:.3f}, ease:"none"}}, 0);',
        f'tl.fromTo("#sun-wash", {{x:-180, opacity:.68}}, {{x:220, opacity:.92, duration:{total_dur:.3f}, ease:"sine.inOut"}}, 0);',
        f'tl.to("#specks", {{y:-90, duration:{total_dur:.3f}, ease:"none"}}, 0);',
    ]

    # Scene 0: Torn-paper newspaper clipping with masking tape + pushpin + yellow marker + red SVG annotations
    d0 = max(0.8, e0 - s0)
    js.append(
        'tl.fromTo("#paper-wrap", {y:64, rotation:-5.4, scale:.93, opacity:1}, {y:0, rotation:-2.2, scale:1, opacity:1, duration:.44, ease:"power4.out"}, 0);'
    )
    js.append(
        f'tl.to("#paper-wrap", {{y:-16, rotation:-0.7, duration:{d0:.3f}, ease:"none"}}, 0.44);'
    )
    if used1:
        js.append(f'tl.fromTo("#hl0", {{width:"0%"}}, {{width:"100%", duration:.38, ease:"power3.out", immediateRender:false}}, {s0+0.36:.3f});')
    if used2:
        js.append(f'tl.fromTo("#hl1", {{width:"0%"}}, {{width:"100%", duration:.34, ease:"power3.out", immediateRender:false}}, {s0+0.78:.3f});')
    js += [
        f'tl.fromTo("#hl-under", {{strokeDashoffset:440}}, {{strokeDashoffset:0, duration:.48, ease:"power2.out", immediateRender:false}}, {s0+0.56:.3f});',
        f'tl.fromTo("#stamp0", {{scale:2.4, opacity:0, rotation:-18}}, {{scale:1, opacity:1, rotation:-8, duration:.24, ease:"power4.out", immediateRender:false}}, {s0+1.18:.3f});',
        f'tl.fromTo("#stamp-ring", {{strokeDashoffset:580}}, {{strokeDashoffset:0, duration:.52, ease:"power2.out", immediateRender:false}}, {s0+1.34:.3f});',
        f'tl.fromTo("#cam", {{x:-9, y:5}}, {{x:0, y:0, duration:.18, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, {s0+1.18:.3f});',
        f'tl.fromTo("#paper-sheen", {{left:"-45%"}}, {{left:"140%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s0+0.52:.3f});',
        f'tl.to("#sc0", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.26, ease:"power3.in"}}, {e0-0.26:.3f});',
    ]

    # Scene 1: Serrated thermal receipt + masking tape + red oval around total
    d1 = max(0.8, e1 - s1)
    js += [
        f'tl.fromTo("#sc1", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.28, ease:"power3.out", immediateRender:false}}, {s1-0.08:.3f});',
        f'tl.fromTo("#rcpt-wrap", {{y:62, rotation:3.6}}, {{y:0, rotation:1.3, duration:.42, ease:"power3.out", immediateRender:false}}, {s1:.3f});',
        f'tl.to("#rcpt-wrap", {{y:-16, rotation:-0.4, duration:{d1:.3f}, ease:"none"}}, {s1+0.42:.3f});',
    ]
    for ri in range(4):
        js.append(f'tl.fromTo("#str{ri}", {{width:"0%"}}, {{width:"104%", duration:.24, ease:"power2.out", immediateRender:false}}, {s1+0.52+ri*0.40:.3f});')
    js += [
        f'tl.fromTo("#tot-oval", {{strokeDashoffset:620}}, {{strokeDashoffset:0, duration:.54, ease:"power2.out", immediateRender:false}}, {s1+2.10:.3f});',
        f'tl.fromTo("#rcpt-badge", {{scale:1.85, opacity:0}}, {{scale:1, opacity:1, duration:.26, ease:"back.out(2)", immediateRender:false}}, {s1+2.28:.3f});',
        f'tl.fromTo("#rcpt-sheen", {{left:"-45%"}}, {{left:"140%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s1+0.60:.3f});',
        f'tl.to("#sc1", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.26, ease:"power3.in"}}, {e1-0.26:.3f});',
    ]

    # Scene 2: Taped comparison collage + curved red hand-drawn arrow + bar sheen
    d2 = max(0.8, e2 - s2)
    js += [
        f'tl.fromTo("#sc2", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.28, ease:"power3.out", immediateRender:false}}, {s2-0.08:.3f});',
        f'tl.fromTo("#cmp-wrap", {{y:50, rotation:-2.2}}, {{y:0, rotation:-0.8, duration:.40, ease:"power3.out", immediateRender:false}}, {s2:.3f});',
        f'tl.to("#cmp-wrap", {{y:-15, rotation:0.7, duration:{d2:.3f}, ease:"none"}}, {s2+0.40:.3f});',
        f'tl.fromTo("#bar-l", {{scaleY:0}}, {{scaleY:1, duration:.50, ease:"power3.out", immediateRender:false}}, {s2+0.28:.3f});',
        f'tl.fromTo("#tag-l", {{y:20, opacity:0}}, {{y:0, opacity:1, duration:.26, immediateRender:false}}, {s2+0.60:.3f});',
        f'tl.fromTo("#bar-r", {{scaleY:0}}, {{scaleY:1, duration:.60, ease:"back.out(1.25)", immediateRender:false}}, {s2+1.35:.3f});',
        f'tl.fromTo("#tag-r", {{y:20, opacity:0}}, {{y:0, opacity:1, duration:.26, immediateRender:false}}, {s2+1.72:.3f});',
        f'tl.fromTo("#cmp-arrow", {{strokeDashoffset:420}}, {{strokeDashoffset:0, duration:.54, ease:"power2.out", immediateRender:false}}, {s2+1.52:.3f});',
        f'tl.fromTo("#cmp-sheen", {{left:"-45%"}}, {{left:"140%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s2+1.82:.3f});',
        f'tl.to("#sc2", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.26, ease:"power3.in"}}, {e2-0.26:.3f});',
    ]

    # Scene 3: Pinned torn-edge playbook cards with continuous alternating drift
    if five_beats:
        d3 = max(0.8, e3 - s3)
        js.append(f'tl.fromTo("#sc3", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.28, ease:"power3.out", immediateRender:false}}, {s3-0.08:.3f});')
        js.append(f'tl.fromTo("#flow-wrap", {{y:14}}, {{y:-16, duration:{d3:.3f}, ease:"none"}}, {s3:.3f});')
        for ni in range(min(4, len(nodes))):
            nt = s3 + 0.14 + ni * 0.72
            ang = -1.6 if ni % 2 == 0 else 1.5
            drift_ang = 0.7 if ni % 2 == 0 else -0.6
            drift_dur = max(0.8, e3 - nt - 0.30)
            js.append(f'tl.fromTo("#node{ni}", {{y:42, opacity:0, rotation:{ang*2:.1f}, scale:.92}}, {{y:0, opacity:1, rotation:{ang:.1f}, scale:1, duration:.32, ease:"back.out(1.7)", immediateRender:false}}, {nt:.3f});')
            js.append(f'tl.to("#node{ni}", {{x:{-6 if ni % 2 == 0 else 6}, rotation:{drift_ang:.1f}, duration:{drift_dur:.3f}, ease:"sine.inOut"}}, {nt+0.34:.3f});')
            if ni < min(4, len(nodes)) - 1:
                js.append(f'tl.fromTo("#arr{ni}", {{strokeDashoffset:180}}, {{strokeDashoffset:0, duration:.26, ease:"power2.out", immediateRender:false}}, {nt+0.24:.3f});')
        js.append(f'tl.fromTo("#ncheck", {{strokeDashoffset:80}}, {{strokeDashoffset:0, duration:.34, ease:"power2.out", immediateRender:false}}, {s3+2.85:.3f});')
        js.append(f'tl.to("#sc3", {{scale:1.10, opacity:0, duration:.22, ease:"power3.in"}}, {e3-0.22:.3f});')

    # Scene 4: Pocket-Theory ripped yellow marker slab + red strike + torn confetti + CTA sheen
    confetti_html = []
    colors = ["#FFE042", "#10B981", "#111318", "#D92B2B", "#FBF6EA", "#3B82F6"]
    for k in range(28):
        dx = int(170 + (k % 6) * 66) * (1 if k % 2 == 0 else -1) * (0.62 + (k % 3) * 0.24)
        dy = -int(150 + (k % 4) * 105)
        rot = (k * 53) % 360
        sz = 14 + (k % 3) * 7
        confetti_html.append(f'<i class="cf" id="cf{k}" style="background:{colors[k % len(colors)]};width:{sz}px;height:{int(sz*0.62)}px;"></i>')
        js.append(f'tl.fromTo("#cf{k}", {{x:0, y:0, opacity:0, scale:.5, rotation:0}}, {{x:{dx:.0f}, y:{dy:.0f}, opacity:1, scale:1, rotation:{rot}, duration:.76, ease:"power3.out", immediateRender:false}}, {s4+0.36:.3f});')
        js.append(f'tl.to("#cf{k}", {{opacity:0, y:{dy+190:.0f}, duration:.48, ease:"power2.in"}}, {s4+1.06:.3f});')

    tail_d = max(0.8, total_dur - s4)
    js += [
        f'tl.set("#sc4", {{opacity:1}}, {s4-0.05:.3f});',
        f'tl.fromTo("#flash", {{opacity:.52}}, {{opacity:0, duration:.24, ease:"power2.out", immediateRender:false}}, {s4+0.30:.3f});',
        f'tl.fromTo("#old-price", {{opacity:0, y:-20}}, {{opacity:1, y:0, duration:.22, immediateRender:false}}, {s4:.3f});',
        f'tl.fromTo("#old-strike", {{width:"0%"}}, {{width:"106%", duration:.22, ease:"power2.out", immediateRender:false}}, {s4+0.16:.3f});',
        f'tl.fromTo("#hero-slab", {{scale:2.1, opacity:0, rotation:-6}}, {{scale:1, opacity:1, rotation:-1.8, duration:.28, ease:"power4.out", immediateRender:false}}, {s4+0.28:.3f});',
        f'tl.to("#hero-slab", {{y:-10, rotation:0.8, duration:{tail_d:.3f}, ease:"sine.inOut"}}, {s4+0.58:.3f});',
        f'tl.fromTo("#sub-under", {{strokeDashoffset:520}}, {{strokeDashoffset:0, duration:.46, ease:"power2.out", immediateRender:false}}, {s4+0.64:.3f});',
        f'tl.fromTo("#cam", {{x:10, y:-8}}, {{x:0, y:0, duration:.22, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, {s4+0.30:.3f});',
        f'tl.fromTo("#cta-pill", {{y:44, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.34, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.68:.3f});',
        f'tl.fromTo("#cta-sheen", {{left:"-45%"}}, {{left:"140%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s4+1.08:.3f});',
    ]
    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"260px 180px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')

    hero_big = str(vd.get("hero_big", cta_kw))
    hero_fs = 230 if len(hero_big) <= 4 else (160 if len(hero_big) <= 6 else 118)

    rows_html = "".join(
        f'<div class="rrow"><span>{html.escape(str(r[0]))}</span><span class="pr">{html.escape(str(r[1]))}</span><i class="rstrike" id="str{i}"></i></div>'
        for i, r in enumerate(rows[:4])
    )
    nodes_html = []
    for i, nd in enumerate(nodes[:4]):
        num_cls = "nnum g" if i == len(nodes[:4]) - 1 else "nnum"
        tape_cls = "ntape l" if i % 2 == 0 else "ntape r"
        check_svg = (
            '<svg class="ncheck-svg" viewBox="0 0 42 42"><circle cx="21" cy="21" r="17" fill="#ECFDF5" stroke="#059669" stroke-width="3.5"/>'
            '<path id="ncheck" d="M12 22 L18 28 L31 14" stroke="#059669" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="80" stroke-dashoffset="80"/></svg>'
            if i == len(nodes[:4]) - 1 else ""
        )
        nodes_html.append(
            f'<div class="node-drop" id="node{i}"><i class="{tape_cls}"></i>'
            f'<div class="node"><div class="{num_cls}">{html.escape(str(nd[0]))}</div>'
            f'<div class="ntxt"><b>{html.escape(str(nd[1]))}</b><span>{html.escape(str(nd[2]))}</span></div>'
            f'{check_svg}</div></div>'
        )
        if i < len(nodes[:4]) - 1:
            curve = "M58 4 C54 22 65 36 60 54" if i % 2 == 0 else "M62 4 C66 22 55 36 60 54"
            nodes_html.append(
                f'<svg class="arr-svg" viewBox="0 0 120 62"><path id="arr{i}" d="{curve} M46 40 L60 56 L74 40" stroke="#D92B2B" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="180" stroke-dashoffset="180"/></svg>'
            )

    # Ambient tiny tactile paper specks drifting slowly
    speck_html = []
    for sp_i in range(16):
        sx = (sp_i * 71 + 43) % 1020 + 30
        sy = (sp_i * 137 + 120) % 1750 + 80
        ss = 4 + (sp_i % 4) * 2
        op = 0.14 + (sp_i % 3) * 0.06
        col = "#D92B2B" if sp_i % 5 == 0 else ("#059669" if sp_i % 4 == 0 else "#8C7D65")
        speck_html.append(f'<i class="sp" style="left:{sx}px;top:{sy}px;width:{ss}px;height:{ss}px;background:{col};opacity:{op:.2f};"></i>')

    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<title>{html.escape(spec["title"])}</title>
<script src="a/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Clash Display"; src: url("a/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "Satoshi"; src: url("a/fonts/Satoshi-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Space Grotesk"; src: url("a/fonts/SpaceGrotesk.ttf") format("truetype"); font-weight: 300 700; }}
@font-face {{ font-family: "Instrument Serif"; src: url("a/fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; font-weight: 400; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#F3ECDC; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#F3ECDC; color:#111318; font-family:"Satoshi", sans-serif; }}
#cam {{ position:absolute; inset:0; }}

/* Warm sunlit drafting desk backdrop (Pocket-Theory tactile palette) */
.paper-bg {{ position:absolute; inset:0; background:
  radial-gradient(64% 48% at 18% 12%, rgba(255,224,66,.26) 0%, transparent 52%),
  radial-gradient(58% 44% at 86% 78%, rgba(16,185,129,.14) 0%, transparent 54%),
  radial-gradient(80% 60% at 50% 45%, rgba(255,253,245,.55) 0%, transparent 72%),
  linear-gradient(175deg, #FAF4E6 0%, #EFE6D1 55%, #E7DCC2 100%); }}
.grid-bg {{ position:absolute; inset:-100px; background-image:
  linear-gradient(rgba(30,27,20,.058) 1.5px, transparent 1.5px),
  linear-gradient(90deg, rgba(30,27,20,.058) 1.5px, transparent 1.5px),
  linear-gradient(rgba(30,27,20,.028) 1px, transparent 1px),
  linear-gradient(90deg, rgba(30,27,20,.028) 1px, transparent 1px);
  background-size: 96px 96px, 96px 96px, 24px 24px, 24px 24px; }}
.sun-wash {{ position:absolute; top:-220px; left:-180px; width:720px; height:2400px; transform:rotate(18deg); pointer-events:none;
  background:linear-gradient(90deg, transparent 0%, rgba(255,250,224,.34) 45%, rgba(255,248,210,.14) 68%, transparent 100%); filter:blur(26px); }}
.specks {{ position:absolute; inset:0; pointer-events:none; }}
.sp {{ position:absolute; border-radius:2px; transform:rotate(24deg); }}
.vignette {{ position:absolute; inset:0; pointer-events:none; box-shadow:inset 0 0 180px rgba(72,56,30,.14); }}
.grain {{ position:absolute; inset:-60px; opacity:.075; pointer-events:none; mix-blend-mode:multiply;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.82' numOctaves='3' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}

/* Tactile translucent masking tape & pushpin hardware */
.tape-strip {{ position:absolute; width:176px; height:44px; z-index:12; pointer-events:none;
  background:linear-gradient(135deg, rgba(239,228,196,.88) 0%, rgba(224,209,170,.78) 55%, rgba(236,225,190,.85) 100%);
  box-shadow:0 4px 10px rgba(45,35,18,.18), inset 0 1px 0 rgba(255,255,255,.55);
  border-left:1px dashed rgba(110,92,58,.25); border-right:1px dashed rgba(110,92,58,.25);
  clip-path:polygon(0 6%, 4% 0, 100% 3%, 97% 100%, 2% 96%, 0 88%); }}
.tape-top {{ top:-22px; left:50%; transform:translateX(-50%) rotate(-1.5deg); }}
.tape-tl {{ top:-18px; left:36px; width:136px; height:38px; transform:rotate(-11deg); }}
.tape-tr {{ top:-16px; right:38px; width:132px; height:36px; transform:rotate(8deg); }}
.tape-bl {{ bottom:-14px; left:28px; width:128px; height:36px; transform:rotate(5deg); }}
.pin-dot {{ position:absolute; top:-16px; left:50%; transform:translateX(-50%); width:34px; height:34px; z-index:15; pointer-events:none;
  filter:drop-shadow(0 6px 6px rgba(30,20,10,.35)); }}

.topbar {{ position:absolute; top:94px; left:64px; right:64px; display:flex; justify-content:space-between; align-items:center;
  padding-bottom:16px; border-bottom:3px solid #141310; z-index:20; }}
.tb-l {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; color:#141310; }}
.tb-r {{ padding:9px 18px; border-radius:4px; background:#141310; color:#FFE042; font:700 19px/1 "Space Grotesk", sans-serif; letter-spacing:.12em;
  box-shadow:4px 4px 0 rgba(217,43,43,.85); }}

/* Editorial margin crop ticks */
.crop {{ position:absolute; width:24px; height:24px; border-color:rgba(20,19,16,.24); border-style:solid; pointer-events:none; z-index:10; }}
.crop.tl {{ top:154px; left:40px; border-width:2px 0 0 2px; }}
.crop.tr {{ top:154px; right:40px; border-width:2px 2px 0 0; }}
.crop.bl {{ bottom:452px; left:40px; border-width:0 0 2px 2px; }}
.crop.br {{ bottom:452px; right:40px; border-width:0 2px 2px 0; }}

.scene {{ position:absolute; left:60px; right:60px; top:188px; bottom:468px; display:flex; flex-direction:column; align-items:center; justify-content:center; }}
#sc0 {{ opacity:1; }} #sc1, #sc2, #sc3, #sc4 {{ opacity:0; }}

/* Shared card sheen sweep */
.c-sheen {{ position:absolute; top:-20%; left:-45%; width:38%; height:140%; pointer-events:none; z-index:8;
  background:linear-gradient(108deg, transparent 0%, rgba(255,255,255,.45) 48%, rgba(255,248,210,.20) 62%, transparent 100%);
  transform:skewX(-16deg); }}

/* Scene 0: Torn-edge newspaper clipping */
.clip-drop {{ position:relative; filter:drop-shadow(16px 18px 0 rgba(18,17,14,.92)) drop-shadow(0 30px 44px rgba(48,38,20,.24)); }}
.news-card {{ position:relative; width:904px; background:#FFFCF4; padding:60px 56px 142px; overflow:hidden;
  border:3px solid #141310;
  clip-path:polygon(0% 1.2%, 3% 0%, 11% 0.8%, 22% 0%, 34% 0.7%, 48% 0.1%, 63% 0.9%, 76% 0%, 88% 0.8%, 97% 0.1%, 100% 1.4%,
    99.4% 16%, 100% 34%, 99.3% 56%, 100% 78%, 99.5% 98.4%,
    95% 100%, 86% 98.8%, 74% 100%, 61% 98.7%, 49% 99.8%, 35% 98.6%, 22% 100%, 10% 98.9%, 2% 99.8%, 0% 98.2%,
    0.6% 74%, 0% 51%, 0.7% 28%); }}
.news-mast {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.20em; color:#6B6559; padding-bottom:18px; border-bottom:2px dashed #CFC5B2; display:flex; justify-content:space-between; }}
.news-hl {{ margin-top:38px; font:700 84px/1.04 "Clash Display", sans-serif; letter-spacing:-.035em; color:#141310; position:relative; z-index:2; }}
.hl-wrap {{ position:relative; display:inline-block; z-index:1; padding:0 10px; }}
.hlbg {{ position:absolute; left:0; width:0%; top:8px; bottom:2px; background:#FFE042; z-index:-1;
  transform:skewX(-5deg) rotate(-0.6deg);
  clip-path:polygon(1% 8%, 99% 0%, 100% 92%, 0% 100%); box-shadow:2px 3px 0 rgba(18,17,14,.10); }}
.hl-under-svg {{ width:430px; height:24px; margin-top:12px; display:block; overflow:visible; }}
.news-sub {{ margin-top:16px; font:600 32px/1.34 "Satoshi", sans-serif; color:#2F2D27; max-width:740px; position:relative; z-index:2; }}
.stamp-zone {{ position:absolute; right:38px; bottom:30px; width:340px; height:106px; display:flex; align-items:center; justify-content:center; z-index:5; }}
.stamp-ring-svg {{ position:absolute; inset:-14px -18px; width:calc(100% + 36px); height:calc(100% + 28px); pointer-events:none; overflow:visible; }}
.stamp {{ padding:14px 30px; border:7px solid #D92B2B; border-radius:8px; opacity:0;
  color:#D92B2B; font:800 44px/1 "Space Grotesk", sans-serif; letter-spacing:.10em; background:rgba(255,252,244,.94); }}

/* Scene 1: Serrated thermal paper receipt */
.rcpt-drop {{ position:relative; filter:drop-shadow(14px 16px 0 rgba(18,17,14,.92)) drop-shadow(0 28px 42px rgba(48,38,20,.24)); }}
.rcpt {{ position:relative; width:848px; background:#FFFDF7; border:3px solid #141310; border-bottom:0; padding:52px 50px 76px; overflow:hidden;
  clip-path:polygon(0% 0%, 100% 0%, 100% 96.5%,
    96% 100%, 92% 96.2%, 88% 100%, 84% 96.2%, 80% 100%, 76% 96.2%, 72% 100%, 68% 96.2%, 64% 100%,
    60% 96.2%, 56% 100%, 52% 96.2%, 48% 100%, 44% 96.2%, 40% 100%, 36% 96.2%, 32% 100%, 28% 96.2%,
    24% 100%, 20% 96.2%, 16% 100%, 12% 96.2%, 8% 100%, 4% 96.2%, 0% 100%); }}
.rcpt-head {{ text-align:center; padding-bottom:22px; border-bottom:3px dashed #A89F8D; }}
.rcpt-k {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.2em; color:#D92B2B; }}
.rcpt-t {{ margin-top:10px; font:700 50px/1.05 "Clash Display", sans-serif; color:#141310; }}
.rcpt-rows {{ margin-top:26px; display:flex; flex-direction:column; gap:24px; }}
.rrow {{ position:relative; display:flex; justify-content:space-between; font:700 33px/1.1 "Satoshi", sans-serif; color:#1F201C; padding:6px 4px; border-bottom:1.5px dotted rgba(168,159,141,.55); }}
.rrow .pr {{ font-family:"Space Grotesk", sans-serif; font-variant-numeric:tabular-nums; color:#141310; }}
.rstrike {{ position:absolute; left:-6px; width:0%; top:50%; height:6px; background:#D92B2B; border-radius:3px; transform:rotate(-0.8deg); }}
.rcpt-tot {{ position:relative; margin-top:32px; padding-top:24px; border-top:4px solid #141310; display:flex; justify-content:space-between; align-items:center; }}
.rcpt-tot .lbl {{ font:700 26px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; color:#6B6559; }}
.tot-val-wrap {{ position:relative; display:inline-block; padding:8px 18px; }}
.rcpt-tot .val {{ font:700 58px/1 "Clash Display", sans-serif; color:#D92B2B; position:relative; z-index:2; }}
.tot-oval-svg {{ position:absolute; inset:-14px -18px; width:calc(100% + 36px); height:calc(100% + 28px); pointer-events:none; overflow:visible; z-index:3; }}
.rcpt-badge {{ margin-top:30px; text-align:center; padding:18px 26px; background:#141310; color:#FFE042; opacity:0;
  font:800 26px/1 "Space Grotesk", sans-serif; letter-spacing:.10em;
  clip-path:polygon(1% 0%, 99% 4%, 100% 96%, 0% 100%); }}

/* Scene 2: Taped collage comparison chart */
.cmp-card {{ position:relative; width:904px; background:#FFFCF4; border:3px solid #141310; padding:54px 54px; overflow:hidden;
  clip-path:polygon(0% 1%, 4% 0%, 18% 0.8%, 35% 0%, 54% 0.7%, 72% 0%, 88% 0.9%, 100% 0.2%,
    99.5% 42%, 100% 82%, 99.6% 99.2%, 82% 100%, 60% 99%, 34% 100%, 12% 99%, 0% 99.6%, 0.5% 58%); }}
.cmp-k {{ font:700 23px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:#6B6559; }}
.cmp-t {{ margin-top:12px; font:700 58px/1.05 "Clash Display", sans-serif; color:#141310; }}
.cmp-grid {{ position:relative; margin-top:42px; height:510px; display:flex; align-items:flex-end; justify-content:space-around; gap:50px; padding-bottom:20px; border-bottom:4px solid #141310;
  background-image:repeating-linear-gradient(to top, rgba(20,19,16,.09) 0px, rgba(20,19,16,.09) 2px, transparent 2px, transparent 102px); }}
.cmp-arrow-svg {{ position:absolute; left:185px; top:38px; width:340px; height:250px; pointer-events:none; z-index:4; overflow:visible; }}
.bcol {{ display:flex; flex-direction:column; align-items:center; width:330px; gap:18px; position:relative; z-index:2; }}
.btag {{ padding:12px 22px; font:800 26px/1 "Space Grotesk", sans-serif; color:#fff; white-space:nowrap; opacity:0;
  clip-path:polygon(2% 0%, 98% 4%, 100% 96%, 0% 100%); box-shadow:4px 4px 0 rgba(18,17,14,.85); }}
.btag.r {{ background:#D92B2B; }} .btag.g {{ background:#059669; }}
.bbar {{ width:232px; border:4px solid #141310; border-radius:12px 12px 0 0; transform-origin:bottom center; transform:scaleY(0); }}
.bbar.r {{ height:105px; background:repeating-linear-gradient(45deg,#D92B2B,#D92B2B 14px,#B91C1C 14px,#B91C1C 28px); }}
.bbar.g {{ height:390px; background:linear-gradient(180deg,#10B981,#047857); box-shadow:0 -10px 36px rgba(16,185,129,.28); }}
.cmp-lbls {{ margin-top:20px; display:flex; justify-content:space-around; gap:50px; }}
.blbl {{ width:330px; text-align:center; font:800 28px/1.25 "Satoshi", sans-serif; color:#141310; }}
.blbl span {{ display:block; font:600 22px/1.3 "Space Grotesk", sans-serif; color:#6B6559; margin-top:6px; }}

/* Scene 3: Pinned torn-edge playbook cards */
.flow-wrap {{ position:relative; width:904px; display:flex; flex-direction:column; align-items:center; }}
.flow-k-wrap {{ position:relative; align-self:flex-start; margin-bottom:26px; }}
.flow-k {{ padding:12px 26px; background:#FFE042; border:3px solid #141310; font:800 24px/1 "Space Grotesk", sans-serif; letter-spacing:.14em;
  box-shadow:7px 7px 0 #141310; transform:rotate(-1.2deg);
  clip-path:polygon(0% 4%, 3% 0%, 98% 2%, 100% 94%, 97% 100%, 2% 97%); }}
.node-drop {{ position:relative; opacity:0; filter:drop-shadow(10px 12px 0 rgba(18,17,14,.90)) drop-shadow(0 18px 26px rgba(48,38,20,.16)); }}
.ntape {{ position:absolute; top:-13px; width:88px; height:26px; z-index:10; pointer-events:none;
  background:rgba(235,222,188,.88); box-shadow:0 3px 6px rgba(40,30,15,.16); }}
.ntape.l {{ left:32px; transform:rotate(-6deg); }} .ntape.r {{ right:36px; transform:rotate(5deg); }}
.node {{ width:864px; background:#FFFCF6; border:3.5px solid #141310; border-radius:8px; padding:26px 32px; display:flex; align-items:center; gap:26px;
  clip-path:polygon(0% 2%, 2% 0%, 99% 1%, 100% 98%, 98% 100%, 1% 99%); }}
.nnum {{ width:74px; height:74px; border-radius:12px; background:#141310; color:#FFE042; display:flex; align-items:center; justify-content:center; font:800 34px/1 "Space Grotesk", sans-serif; flex-shrink:0; }}
.nnum.g {{ background:#059669; color:#fff; }}
.ntxt {{ flex:1; }}
.ntxt b {{ display:block; font:700 40px/1.08 "Clash Display", sans-serif; color:#141310; }}
.ntxt span {{ display:block; margin-top:6px; font:600 24px/1.2 "Satoshi", sans-serif; color:#4B4840; }}
.ncheck-svg {{ width:48px; height:48px; flex-shrink:0; }}
.arr-svg {{ width:120px; height:58px; margin:-2px 0; }}

/* Scene 4: Pocket-Theory ripped yellow slab + red underline + CTA */
.cta-wrap {{ position:relative; display:flex; flex-direction:column; align-items:center; text-align:center; gap:26px; }}
.old-p {{ position:relative; display:inline-block; opacity:0; font:700 58px/1 "Space Grotesk", sans-serif; color:#6B6559; padding:0 18px; }}
.old-s {{ position:absolute; left:-6px; width:0%; top:50%; height:10px; background:#D92B2B; border-radius:4px; transform:rotate(-1.5deg); }}
.hero-slab-drop {{ position:relative; filter:drop-shadow(14px 16px 0 rgba(18,17,14,.92)) drop-shadow(0 28px 46px rgba(48,38,20,.24)); }}
.hero-slab {{ position:relative; opacity:0; padding:34px 74px 40px; background:#FFE042; border:4px solid #141310;
  clip-path:polygon(0% 5%, 3% 0%, 14% 2%, 28% 0%, 44% 3%, 62% 0%, 78% 2%, 94% 0%, 100% 6%,
    98.2% 28%, 100% 56%, 98% 82%, 100% 96%,
    93% 100%, 79% 97.5%, 64% 100%, 48% 97.8%, 31% 100%, 15% 97.2%, 3% 100%, 0% 94%,
    1.8% 66%, 0% 38%); }}
.hero-z {{ font:700 {hero_fs}px/0.88 "Clash Display", sans-serif; letter-spacing:-.04em; color:#141310; }}
.cta-sub-wrap {{ position:relative; display:flex; flex-direction:column; align-items:center; gap:8px; }}
.cta-sub {{ font:italic 400 44px/1.15 "Instrument Serif", serif; color:#2B2923; max-width:800px; }}
.sub-under-svg {{ width:480px; height:22px; overflow:visible; }}
.cta-pill {{ position:relative; overflow:hidden; margin-top:16px; opacity:0; padding:26px 56px; border-radius:999px; background:#141310; color:#FFE042; border:4px solid #141310; font:800 42px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 16px 0 #059669, 0 28px 60px rgba(0,0,0,.22); }}
.cf-origin {{ position:absolute; left:50%; top:42%; width:0; height:0; pointer-events:none; }}
.cf {{ position:absolute; left:0; top:0; border-radius:2px; opacity:0; }}

.cap-zone {{ position:absolute; left:56px; right:56px; bottom:265px; height:175px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:16px; background:rgba(20,19,16,.95); border:3px solid #FFE042; text-align:center; font:700 46px/1.22 "Satoshi", sans-serif; color:#F5F2EB; box-shadow:8px 8px 0 rgba(16,185,129,.78), 0 18px 38px rgba(0,0,0,.24); }}
.cw {{ display:inline-block; margin:0 6px; }} .cw.emph-y {{ color:#FFE042; font-weight:800; }}
.foot {{ position:absolute; bottom:168px; left:68px; right:68px; text-align:center; font:700 21px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:#6B6559; }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div id="cam">
    <div class="paper-bg"></div>
    <div class="grid-bg" id="grid-bg"></div>
    <div class="sun-wash" id="sun-wash"></div>
    <div class="specks" id="specks">{"".join(speck_html)}</div>
    <div class="crop tl"></div><div class="crop tr"></div><div class="crop bl"></div><div class="crop br"></div>
    <div class="topbar"><span class="tb-l">{html.escape(spec["topic"])}</span><span class="tb-r">30 FPS · 9:16</span></div>
    <div class="scene" id="sc0">
      <div class="clip-drop" id="paper-wrap">
        <i class="tape-strip tape-top"></i>
        <i class="tape-strip tape-bl"></i>
        <svg class="pin-dot" viewBox="0 0 36 36"><circle cx="18" cy="18" r="14" fill="#D92B2B" stroke="#141310" stroke-width="3"/><circle cx="13" cy="13" r="4" fill="#FF9E9E"/></svg>
        <div class="news-card" id="paper-card">
          <div class="c-sheen" id="paper-sheen"></div>
          <div class="news-mast"><span>{html.escape(vd.get("masthead_l", "DAILY DISPATCH"))}</span><span>{html.escape(vd.get("masthead_r", "TRENDING · 2026"))}</span></div>
          <div class="news-hl">{"<br>".join(hl_rendered)}</div>
          <svg class="hl-under-svg" viewBox="0 0 430 24"><path id="hl-under" d="M4 14 Q115 4 218 14 T424 10" stroke="#D92B2B" stroke-width="6" stroke-linecap="round" fill="none" stroke-dasharray="440" stroke-dashoffset="440"/></svg>
          <div class="news-sub">{html.escape(vd.get("news_sub", spec["title"]))}</div>
          <div class="stamp-zone">
            <svg class="stamp-ring-svg" viewBox="0 0 360 130"><path id="stamp-ring" d="M26 68 C18 22, 120 10, 218 14 C318 18, 348 48, 338 78 C326 112, 210 120, 108 116 C28 112, 8 92, 34 52" stroke="#D92B2B" stroke-width="4.5" stroke-linecap="round" fill="none" opacity="0.82" stroke-dasharray="580" stroke-dashoffset="580"/></svg>
            <div class="stamp" id="stamp0">{html.escape(vd.get("stamp", "TRENDING"))}</div>
          </div>
        </div>
      </div>
    </div>
    <div class="scene" id="sc1">
      <div class="rcpt-drop" id="rcpt-wrap">
        <i class="tape-strip tape-top"></i>
        <div class="rcpt" id="rcpt">
          <div class="c-sheen" id="rcpt-sheen"></div>
          <div class="rcpt-head"><div class="rcpt-k">{html.escape(vd.get("receipt_k", "KEY BREAKDOWN"))}</div><div class="rcpt-t">{html.escape(vd.get("receipt_t", "What Changed"))}</div></div>
          <div class="rcpt-rows">{rows_html}</div>
          <div class="rcpt-tot">
            <span class="lbl">{html.escape(vd.get("tot_lbl", "RESULT"))}</span>
            <span class="tot-val-wrap">
              <svg class="tot-oval-svg" viewBox="0 0 340 104"><path id="tot-oval" d="M22 54 C14 14, 118 6, 206 10 C298 14, 332 38, 320 66 C306 94, 198 98, 96 94 C22 90, 4 74, 30 40" stroke="#D92B2B" stroke-width="4.5" stroke-linecap="round" fill="none" opacity="0.88" stroke-dasharray="620" stroke-dashoffset="620"/></svg>
              <span class="val">{html.escape(vd.get("tot_val", "LIVE"))}</span>
            </span>
          </div>
          <div class="rcpt-badge" id="rcpt-badge">{html.escape(vd.get("rcpt_badge", "DATA > OPINIONS"))}</div>
        </div>
      </div>
    </div>
    <div class="scene" id="sc2">
      <div class="clip-drop" id="cmp-wrap">
        <i class="tape-strip tape-tl"></i>
        <i class="tape-strip tape-tr"></i>
        <div class="cmp-card">
          <div class="c-sheen" id="cmp-sheen"></div>
          <div class="cmp-k">{html.escape(vd.get("cmp_k", "SIDE BY SIDE"))}</div>
          <div class="cmp-t">{html.escape(vd.get("cmp_t", "Old vs New"))}</div>
          <div class="cmp-grid">
            <svg class="cmp-arrow-svg" viewBox="0 0 340 250"><path id="cmp-arrow" d="M18 225 C75 110, 195 36, 306 58 M282 36 L310 58 L278 78" stroke="#D92B2B" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="420" stroke-dashoffset="420"/></svg>
            <div class="bcol"><div class="btag r" id="tag-l">{html.escape(vd.get("bar_l_tag", "OLD · 1×"))}</div><div class="bbar r" id="bar-l"></div></div>
            <div class="bcol"><div class="btag g" id="tag-r">{html.escape(vd.get("bar_r_tag", "NEW · 5×"))}</div><div class="bbar g" id="bar-r"></div></div>
          </div>
          <div class="cmp-lbls">
            <div class="blbl">{html.escape(vd.get("bar_l_lbl", "Baseline"))}<span>{html.escape(vd.get("bar_l_sub", "Slow growth"))}</span></div>
            <div class="blbl">{html.escape(vd.get("bar_r_lbl", "Breakout"))}<span>{html.escape(vd.get("bar_r_sub", "High retention"))}</span></div>
          </div>
        </div>
      </div>
    </div>
    <div class="scene" id="sc3"><div class="flow-wrap" id="flow-wrap"><div class="flow-k-wrap"><svg class="pin-dot" style="top:-18px;left:18px;transform:none;" viewBox="0 0 36 36"><circle cx="18" cy="18" r="13" fill="#D92B2B" stroke="#141310" stroke-width="3"/><circle cx="13" cy="13" r="3.5" fill="#FF9E9E"/></svg><div class="flow-k">{html.escape(vd.get("flow_k", "THE PLAYBOOK"))}</div></div>{"".join(nodes_html)}</div></div>
    <div class="scene" id="sc4">
      <div class="cta-wrap">
        <div class="cf-origin">{"".join(confetti_html)}</div>
        <div class="old-p" id="old-price">{html.escape(vd.get("old_price", "OLD WAY"))}<i class="old-s" id="old-strike"></i></div>
        <div class="hero-slab-drop">
          <div class="hero-slab" id="hero-slab">
            <i class="tape-strip tape-top" style="top:-20px;width:142px;height:36px;"></i>
            <div class="hero-z" id="hero-big">{html.escape(hero_big)}</div>
          </div>
        </div>
        <div class="cta-sub-wrap">
          <div class="cta-sub">{html.escape(vd.get("cta_sub", ""))}</div>
          <svg class="sub-under-svg" viewBox="0 0 480 22"><path id="sub-under" d="M8 14 Q140 4 244 12 T472 9" stroke="#D92B2B" stroke-width="5.5" stroke-linecap="round" fill="none" stroke-dasharray="520" stroke-dashoffset="520"/></svg>
        </div>
        <div class="cta-pill" id="cta-pill"><div class="c-sheen" id="cta-sheen" style="background:linear-gradient(108deg,transparent 0%,rgba(255,255,255,.35) 50%,transparent 100%);"></div>COMMENT “{html.escape(cta_kw)}”</div>
      </div>
    </div>
    <div class="cap-zone">{caps_html}</div>
    <div class="foot">OPEN-REELS-ENGINE · 30 FPS · EDITORIAL 2D</div>
    <div class="vignette"></div>
    <div class="grain" id="grain"></div>
    <div class="flash" id="flash"></div>
  </div>
  <audio id="mix" src="mix.wav" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
    (comp_dir / "index.html").write_text(page, encoding="utf-8")
    (comp_dir / "hyperframes.json").write_text(
        json.dumps({"name": spec["id"], "hyperframes": HYPERFRAMES_VERSION}, indent=2), encoding="utf-8"
    )
    return total_dur


def build_chat_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    copy_base_assets(comp_dir)
    starts, ends, total_dur = compute_timings(beat_metas)
    cd = spec["chat_data"]
    cta_kw = spec.get("cta_keyword", "MORE")

    sfx: list[tuple[str, float, float]] = [
        ("tick_001.ogg", starts[0] + 0.28, 0.20),
        ("tick_001.ogg", starts[0] + 0.80, 0.20),
        ("tick_001.ogg", starts[0] + 1.32, 0.20),
        ("whoosh-fast-transition.mp3", max(0.0, starts[1] - 0.10), 0.15),
        ("click_002.ogg", starts[1] + 0.22, 0.22),
        ("click_002.ogg", starts[1] + 1.40, 0.22),
        ("whoosh-fast-transition.mp3", max(0.0, starts[2] - 0.10), 0.15),
        ("light-pop-whoosh.mp3", starts[2] + 0.25, 0.16),
        ("whoosh-fast-transition.mp3", max(0.0, starts[3] - 0.10), 0.15),
        ("select_002.ogg", starts[3] + 0.30, 0.20),
        ("whoosh-impact.mp3", starts[4] + 0.05, 0.24),
        ("confirmation_001.ogg", starts[4] + 0.45, 0.22),
    ]
    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=True)
    caps_html, js = build_captions_block(spec["beats"], beat_metas, starts, emph_class="emph-g")
    s0, s1, s2, s3, s4 = starts
    e0, e1, e2, e3, _ = ends

    js += [
        'tl.set("#flash", {opacity:0}, 0);',
        'tl.set("#scr1, #scr2, #scr3, #cta-layer, #stat-strip, #typ-bar", {opacity:0}, 0);',
        'tl.set(".banner-item", {opacity:0}, 0);',
        # Ambient background spotlight drift
        f'tl.fromTo("#bg-orb1", {{x:-80, y:-40}}, {{x:110, y:60, duration:{total_dur:.3f}, ease:"sine.inOut"}}, 0);',
        f'tl.fromTo("#bg-orb2", {{x:90, y:50}}, {{x:-90, y:-70, duration:{total_dur:.3f}, ease:"sine.inOut"}}, 0);',
    ]
    for bi, st in enumerate(starts):
        js.append(f'tl.fromTo("#bn{bi}", {{opacity:0, y:-16, scale:.94}}, {{opacity:1, y:0, scale:1, duration:.22, ease:"power3.out", immediateRender:false}}, {max(0.0, st-0.06):.3f});')
        if bi < 4:
            js.append(f'tl.set("#bn{bi}", {{opacity:0}}, {ends[bi]-0.04:.3f});')

    # Phone entrance + subtle continuous 3D titanium perspective breathing tilt
    js += [
        'tl.fromTo("#phone", {y:120, scale:.92, rotateX:6, rotateY:-8, opacity:1}, {y:0, scale:1, rotateX:2, rotateY:-3.5, opacity:1, duration:.46, ease:"power4.out"}, 0);',
        f'tl.to("#phone", {{rotateY:3.5, rotateX:-1.5, y:-10, duration:{max(1.2, (s4-0.5)/2):.3f}, ease:"sine.inOut", yoyo:true, repeat:1}}, 0.46);',
        # Diagonal glass sheen sweeping across Titanium bezel + display on each scene
        f'tl.fromTo("#bz-sheen", {{left:"-55%"}}, {{left:"145%", duration:1.10, ease:"power2.inOut", immediateRender:false}}, {s0+0.35:.3f});',
        f'tl.fromTo("#bz-sheen", {{left:"-55%"}}, {{left:"145%", duration:1.00, ease:"power2.inOut", immediateRender:false}}, {s1+0.08:.3f});',
        f'tl.fromTo("#bz-sheen", {{left:"-55%"}}, {{left:"145%", duration:1.00, ease:"power2.inOut", immediateRender:false}}, {s2+0.08:.3f});',
        f'tl.fromTo("#bz-sheen", {{left:"-55%"}}, {{left:"145%", duration:1.00, ease:"power2.inOut", immediateRender:false}}, {s3+0.08:.3f});',
    ]

    # Lockscreen glowing notifications
    for ni in range(len(cd["notifs"])):
        nt_t = s0 + 0.24 + ni * 0.48
        js.append(f'tl.fromTo("#ntf{ni}", {{y:32, opacity:0, scale:.94}}, {{y:0, opacity:1, scale:1, duration:.28, ease:"back.out(1.65)", immediateRender:false}}, {nt_t:.3f});')

    # DM Thread + animated 3-dot typing indicator right before incoming replies pop in
    js += [
        f'tl.set("#scr0", {{opacity:0}}, {s1-0.06:.3f});',
        f'tl.set("#scr1", {{opacity:1}}, {s1-0.06:.3f});',
        f'tl.to("#online-dot", {{scale:1.35, opacity:.55, duration:.65, yoyo:true, repeat:{max(2, int((e1-s1)/0.65))}, ease:"sine.inOut"}}, {s1:.3f});',
    ]
    for mi, m in enumerate(cd["messages"]):
        mt = s1 + 0.42 + mi * 0.96
        if str(m[0]).lower() == "in":
            typ_st = max(s1 + 0.02, mt - 0.56)
            typ_en = mt - 0.04
            js.append(f'tl.fromTo("#typ-bar", {{opacity:0, y:10}}, {{opacity:1, y:0, duration:.12, ease:"power2.out", immediateRender:false}}, {typ_st:.3f});')
            for di in range(3):
                js.append(
                    f'tl.fromTo("#td{di}", {{y:0, opacity:.4}}, {{y:-6, opacity:1, duration:.20, yoyo:true, repeat:2, ease:"sine.inOut", immediateRender:false}}, {typ_st+0.04+di*0.09:.3f});'
                )
            js.append(f'tl.to("#typ-bar", {{opacity:0, y:6, duration:.10, ease:"power2.in"}}, {typ_en:.3f});')
        js.append(f'tl.fromTo("#m{mi}", {{y:26, opacity:0, scale:.95}}, {{y:0, opacity:1, scale:1, duration:.26, ease:"back.out(1.5)", immediateRender:false}}, {mt:.3f});')

    # Terminal screen + blinking cursor
    js += [
        f'tl.set("#scr1", {{opacity:0}}, {s2-0.06:.3f});',
        f'tl.set("#scr2", {{opacity:1}}, {s2-0.06:.3f});',
        f'tl.to("#term-cur", {{opacity:0, duration:.36, yoyo:true, repeat:{max(4, int((e2-s2)/0.36))}, ease:"steps(1)"}}, {s2:.3f});',
    ]
    for li in range(len(cd["logs"])):
        js.append(f'tl.fromTo("#lg{li}", {{x:-18, opacity:0}}, {{x:0, opacity:1, duration:.24, ease:"power2.out", immediateRender:false}}, {s2+0.20+li*0.54:.3f});')

    # Platform cards screen + sheen + stat strip
    js += [f'tl.set("#scr2", {{opacity:0}}, {s3-0.06:.3f});', f'tl.set("#scr3", {{opacity:1}}, {s3-0.06:.3f});']
    for ci in range(len(cd["cards"])):
        js.append(f'tl.fromTo("#ch{ci}", {{y:22, opacity:0, scale:.96}}, {{y:0, opacity:1, scale:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s3+0.18+ci*0.34:.3f});')
    js += [
        f'tl.fromTo("#stat-strip", {{y:24, opacity:0}}, {{y:0, opacity:1, duration:.32, ease:"back.out(1.7)", immediateRender:false}}, {s3+0.40:.3f});',
        f'tl.set("#stat-strip", {{opacity:0}}, {e3-0.06:.3f});',
        f'tl.to("#phone", {{y:1860, duration:.26, ease:"power3.in"}}, {s4-0.28:.3f});',
        f'tl.set("#phone", {{opacity:0}}, {s4-0.01:.3f});',
        f'tl.set("#cta-layer", {{opacity:1}}, {s4-0.04:.3f});',
        f'tl.fromTo("#flash", {{opacity:.50}}, {{opacity:0, duration:.22, ease:"power2.out", immediateRender:false}}, {s4+0.02:.3f});',
        f'tl.fromTo("#cta-ring", {{scale:.35, opacity:.9}}, {{scale:2.4, opacity:0, duration:.78, ease:"power3.out", immediateRender:false}}, {s4+0.08:.3f});',
        f'tl.fromTo("#cl1", {{y:46, opacity:0, filter:"blur(10px)"}}, {{y:0, opacity:1, filter:"blur(0px)", duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.04:.3f});',
        f'tl.fromTo("#cl2", {{scale:1.9, opacity:0}}, {{scale:1, opacity:1, duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.32:.3f});',
        f'tl.fromTo("#cta-btn", {{y:40, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.36, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.72:.3f});',
        f'tl.fromTo("#cbtn-sheen", {{left:"-50%"}}, {{left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s4+1.12:.3f});',
    ]
    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"280px 210px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')

    banners_html = "".join(f'<div class="banner-item" id="bn{i}">{html.escape(b["banner"])}</div>' for i, b in enumerate(spec["beats"]))
    notifs_html = "".join(
        f'<div class="ntf" id="ntf{i}" style="border-color:{html.escape(n[1])}66;box-shadow:0 12px 30px rgba(0,0,0,.40),0 0 26px {html.escape(n[1])}22,inset 0 1px 0 rgba(255,255,255,.16);">'
        f'<div class="nic" style="background:{html.escape(n[1])};box-shadow:0 0 20px {html.escape(n[1])}77;">{html.escape(n[0])}</div>'
        f'<div class="ntxt"><b>{html.escape(n[2])}</b><span>{html.escape(n[3])}</span></div><span class="ntf-now">now</span></div>'
        for i, n in enumerate(cd["notifs"])
    )
    msgs_html = "".join(f'<div class="bub {html.escape(m[0])}" id="m{i}">{html.escape(m[1])}</div>' for i, m in enumerate(cd["messages"]))
    logs_html = "".join(
        f'<div class="lg" id="lg{i}"><span class="ts">{html.escape(l[0])}</span> <span class="ok">{html.escape(l[1])}</span><br>→ {html.escape(l[2])}</div>'
        for i, l in enumerate(cd["logs"])
    )
    cards_html = "".join(
        f'<div class="ch-card" id="ch{i}" style="border-color:{html.escape(c[1])}55;"><div class="ch-l"><div class="nic" style="background:{html.escape(c[1])};box-shadow:0 0 18px {html.escape(c[1])}66;">{html.escape(c[0])}</div>'
        f'<div><b>{html.escape(c[2])}</b><span>{html.escape(c[3])}</span></div></div><span class="pill-live">{html.escape(c[4])}</span></div>'
        for i, c in enumerate(cd["cards"])
    )
    stats_html = "".join(f'<div class="st-pill"><b>{html.escape(s[0])}</b><span>{html.escape(s[1])}</span></div>' for s in cd["stats"])

    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<title>{html.escape(spec["title"])}</title>
<script src="a/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Clash Display"; src: url("a/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "Satoshi"; src: url("a/fonts/Satoshi-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Inter"; src: url("a/fonts/Inter-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Space Grotesk"; src: url("a/fonts/SpaceGrotesk.ttf") format("truetype"); font-weight: 300 700; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#070A12; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#070A12; color:#F8FAFC; font-family:"Satoshi", sans-serif; }}
.bg-rad {{ position:absolute; inset:0; background:linear-gradient(180deg,#0A1120 0%,#060910 72%,#040509 100%); }}
.bg-orb {{ position:absolute; border-radius:50%; filter:blur(90px); pointer-events:none; }}
#bg-orb1 {{ width:640px; height:640px; left:-100px; top:220px; background:rgba(16,185,129,.22); }}
#bg-orb2 {{ width:660px; height:660px; right:-120px; top:560px; background:rgba(59,130,246,.22); }}
.bg-dots {{ position:absolute; inset:0; background-image:radial-gradient(rgba(255,255,255,.07) 1.5px, transparent 1.8px); background-size:40px 40px; -webkit-mask-image:radial-gradient(ellipse 80% 65% at 50% 45%,#000 10%,transparent 100%); }}
.grain {{ position:absolute; inset:-60px; opacity:.05; pointer-events:none; mix-blend-mode:overlay; background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}
.banner-lane {{ position:absolute; top:104px; left:68px; right:68px; height:76px; display:flex; align-items:center; justify-content:center; z-index:20; }}
.banner-item {{ position:absolute; padding:16px 32px; border-radius:999px; background:rgba(15,23,42,.92); border:2px solid rgba(52,211,153,.62); color:#6EE7B7; font:700 25px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; box-shadow:0 12px 30px rgba(0,0,0,.45), 0 0 28px rgba(16,185,129,.22); }}

/* 3D Titanium iPhone Stage */
.phone-stage {{ position:absolute; inset:0; perspective:1800px; display:flex; justify-content:center; pointer-events:none; }}
.phone2 {{ position:absolute; top:214px; width:536px; height:1098px; border-radius:74px; padding:15px; transform-style:preserve-3d;
  background:linear-gradient(145deg,#5a606a 0%,#262a30 28%,#121417 65%,#343942 100%);
  box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.30),inset 0 0 0 4.5px #0b0c0d,0 60px 110px rgba(0,0,0,.74),0 0 80px rgba(16,185,129,.16); }}
.bezel-sheen-wrap {{ position:absolute; inset:0; border-radius:74px; overflow:hidden; pointer-events:none; z-index:60; }}
#bz-sheen {{ position:absolute; top:-20%; left:-55%; width:44%; height:140%; transform:skewX(-18deg);
  background:linear-gradient(105deg, transparent 0%, rgba(255,255,255,.16) 45%, rgba(255,255,255,.30) 52%, transparent 65%); }}
.pbtn {{ position:absolute; width:6px; border-radius:3px; background:linear-gradient(180deg,#6c727d,#202328); }}
.pbtn.mute {{ left:-5px; top:190px; height:42px; }} .pbtn.vu {{ left:-5px; top:264px; height:78px; }} .pbtn.vd {{ left:-5px; top:360px; height:78px; }} .pbtn.pwr {{ right:-5px; top:290px; height:112px; }}
.pscreen {{ position:relative; width:100%; height:100%; border-radius:60px; overflow:hidden; background:#090D16; }}
.island2 {{ position:absolute; top:20px; left:50%; transform:translateX(-50%); width:146px; height:38px; border-radius:20px; background:#000; z-index:40; display:flex; align-items:center; justify-content:flex-end; padding-right:14px; box-shadow:inset 0 0 0 1px rgba(255,255,255,.08); }}
.cam-lens {{ width:11px; height:11px; border-radius:50%; background:radial-gradient(circle at 35% 35%, #38BDF8 0%, #1E293B 48%, #020617 100%); box-shadow:0 0 4px rgba(56,189,248,.4); }}
.sbar {{ position:absolute; top:23px; left:36px; right:30px; display:flex; justify-content:space-between; align-items:center; z-index:35; color:#fff; font:700 20px/1 "Inter", sans-serif; letter-spacing:-.01em; }}
.sb-icons {{ display:flex; align-items:center; gap:8px; }}
.sheen {{ position:absolute; inset:0; pointer-events:none; z-index:45; background:linear-gradient(118deg,transparent 0%,rgba(255,255,255,.075) 38%,transparent 58%); }}
.home-ind {{ position:absolute; bottom:12px; left:50%; transform:translateX(-50%); width:156px; height:5px; border-radius:99px; background:rgba(255,255,255,.55); z-index:48; }}

.scr {{ position:absolute; inset:0; padding:88px 24px 36px; display:flex; flex-direction:column; }}
.lock-bg {{ background:radial-gradient(90% 55% at 50% 22%,rgba(52,211,153,.32),transparent 65%),radial-gradient(75% 40% at 80% 78%,rgba(59,130,246,.22),transparent 68%),linear-gradient(180deg,#111827 0%,#06090F 100%); }}
.lock-date {{ text-align:center; margin-top:26px; font:600 22px/1 "Inter", sans-serif; color:rgba(255,255,255,.82); letter-spacing:.01em; }}
.lock-time {{ text-align:center; margin-top:6px; font:800 108px/1 "Clash Display", sans-serif; letter-spacing:-.04em; color:#fff; text-shadow:0 8px 34px rgba(16,185,129,.25); }}
.ntf-list {{ margin-top:38px; display:flex; flex-direction:column; gap:18px; }}
.ntf {{ background:rgba(22,32,50,.86); backdrop-filter:blur(16px); border:1.5px solid rgba(255,255,255,.18); border-radius:24px; padding:17px 18px; display:flex; align-items:center; gap:14px; position:relative; }}
.nic {{ width:46px; height:46px; border-radius:12px; display:flex; align-items:center; justify-content:center; font:800 20px/1 "Inter", sans-serif; color:#fff; flex-shrink:0; }}
.ntxt {{ flex:1; min-width:0; }}
.ntxt b {{ display:block; font:700 20px/1.15 "Inter", sans-serif; color:#F8FAFC; }}
.ntxt span {{ display:block; margin-top:4px; font:500 16.5px/1.22 "Inter", sans-serif; color:#CBD5E1; }}
.ntf-now {{ font:600 14px/1 "Inter", sans-serif; color:rgba(203,213,225,.58); align-self:flex-start; margin-top:2px; }}
.lock-actions {{ margin-top:auto; margin-bottom:26px; display:flex; justify-content:space-between; padding:0 18px; }}
.la-btn {{ width:54px; height:54px; border-radius:50%; background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.18); display:flex; align-items:center; justify-content:center; }}

.chat-hdr {{ padding:8px 8px 18px; border-bottom:1px solid rgba(255,255,255,.12); display:flex; align-items:center; gap:14px; }}
.av {{ width:54px; height:54px; border-radius:50%; background:linear-gradient(135deg,#22C55E,#0EA5E9); display:flex; align-items:center; justify-content:center; font:800 24px/1 "Inter", sans-serif; box-shadow:0 0 22px rgba(34,197,94,.42); }}
.chat-hdr b {{ display:block; font:700 24px/1.1 "Inter", sans-serif; }}
.chat-sub-row {{ display:flex; align-items:center; gap:7px; margin-top:3px; font:500 16.5px/1 "Inter", sans-serif; color:#34D399; }}
#online-dot {{ width:9px; height:9px; border-radius:50%; background:#34D399; box-shadow:0 0 10px #34D399; display:inline-block; }}
.chat-body {{ margin-top:22px; display:flex; flex-direction:column; gap:16px; flex:1; }}
.bub {{ max-width:88%; padding:16px 20px; border-radius:22px; font:600 23.5px/1.30 "Inter", sans-serif; }}
.bub.in {{ align-self:flex-start; background:#1E293B; color:#F8FAFC; border:1px solid rgba(255,255,255,.08); border-bottom-left-radius:7px; }}
.bub.out {{ align-self:flex-end; background:linear-gradient(135deg,#10B981,#047857); color:#FFFFFF; border-bottom-right-radius:7px; box-shadow:0 6px 20px rgba(16,185,129,.28); }}
.chat-ts {{ align-self:center; font:600 15px/1 "Inter", sans-serif; color:#64748B; margin:2px 0 4px; letter-spacing:.04em; }}
.chat-dock {{ margin-top:auto; padding-bottom:26px; display:flex; flex-direction:column; gap:10px; }}
.typ-bar {{ align-self:flex-start; display:flex; align-items:center; gap:10px; padding:11px 18px; border-radius:999px; background:#1E293B; border:1px solid rgba(52,211,153,.35); opacity:0; }}
.typ-lbl {{ font:600 14.5px/1 "Inter", sans-serif; color:#94A3B8; }}
.typ-dots {{ display:flex; align-items:center; gap:5px; }}
.td {{ width:8px; height:8px; border-radius:50%; background:#34D399; display:inline-block; }}
.composer {{ padding:12px 18px; border-radius:999px; background:rgba(30,41,59,.7); border:1px solid rgba(255,255,255,.14); display:flex; justify-content:space-between; align-items:center; font:500 17px/1 "Inter", sans-serif; color:#64748B; }}
.send-dot {{ width:32px; height:32px; border-radius:50%; background:#10B981; display:flex; align-items:center; justify-content:center; color:#04060A; font:800 18px/1 "Inter", sans-serif; }}

.ssh-hdr {{ padding:12px 18px; border-radius:16px 16px 0 0; background:#171E2E; border:1px solid rgba(255,255,255,.14); border-bottom:0; font:700 18px/1 "Space Grotesk", sans-serif; color:#94A3B8; display:flex; justify-content:space-between; }}
.ssh-box {{ flex:1; margin-bottom:24px; background:#050911; border:1px solid rgba(52,211,153,.22); border-radius:0 0 18px 18px; padding:26px 20px; font-family:"Space Grotesk", monospace; font-size:21px; line-height:1.58; color:#CBD5E1; display:flex; flex-direction:column; gap:20px; box-shadow:inset 0 0 40px rgba(16,185,129,.05); }}
.lg .ts {{ color:#64748B; }} .lg .ok {{ color:#34D399; font-weight:700; }}
.term-prompt {{ margin-top:auto; font:700 20px/1 "Space Grotesk", monospace; color:#34D399; display:flex; align-items:center; gap:8px; }}
#term-cur {{ display:inline-block; width:12px; height:22px; background:#34D399; box-shadow:0 0 10px #34D399; }}

.st-title {{ margin-top:26px; text-align:center; font:700 42px/1.05 "Clash Display", sans-serif; color:#fff; }}
.st-sub {{ margin-top:10px; text-align:center; font:600 19px/1 "Space Grotesk", sans-serif; color:#34D399; letter-spacing:.14em; }}
.ch-list {{ margin-top:42px; display:flex; flex-direction:column; gap:22px; }}
.ch-card {{ background:linear-gradient(135deg,rgba(17,24,39,.96),rgba(9,13,22,.96)); border:1.5px solid rgba(52,211,153,.35); border-radius:24px; padding:22px; display:flex; align-items:center; justify-content:space-between; box-shadow:0 16px 32px rgba(0,0,0,.38); }}
.ch-l {{ display:flex; align-items:center; gap:14px; }} .ch-l b {{ display:block; font:700 24px/1.1 "Inter", sans-serif; }} .ch-l span {{ display:block; margin-top:4px; font:500 16.5px/1 "Inter", sans-serif; color:#94A3B8; }}
.pill-live {{ padding:8px 14px; border-radius:999px; background:rgba(16,185,129,.20); border:1px solid rgba(52,211,153,.45); color:#34D399; font:700 16px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 0 16px rgba(16,185,129,.22); }}
.stat-strip {{ position:absolute; top:1352px; left:68px; right:68px; display:flex; justify-content:center; gap:22px; opacity:0; z-index:20; }}
.st-pill {{ padding:18px 28px; border-radius:18px; background:rgba(15,23,42,.92); border:2px solid rgba(52,211,153,.50); text-align:center; min-width:210px; box-shadow:0 14px 32px rgba(0,0,0,.45), 0 0 24px rgba(16,185,129,.16); }}
.st-pill b {{ display:block; font:700 38px/1 "Clash Display", sans-serif; color:#34D399; }} .st-pill span {{ display:block; margin-top:6px; font:600 17px/1 "Space Grotesk", sans-serif; color:#94A3B8; letter-spacing:.12em; }}
.cta-layer {{ position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding-bottom:140px; opacity:0; }}
#cta-ring {{ position:absolute; width:340px; height:340px; border-radius:50%; border:5px solid #34D399; box-shadow:0 0 40px #34D399; opacity:0; pointer-events:none; }}
.cl1 {{ font:700 124px/0.96 "Clash Display", sans-serif; color:#FFFFFF; letter-spacing:-.01em; position:relative; }}
.cl2 {{ font:700 128px/0.98 "Clash Display", sans-serif; color:#34D399; letter-spacing:-.01em; text-shadow:0 0 80px rgba(16,185,129,.52); position:relative; }}
.cta-btn {{ position:relative; overflow:hidden; margin-top:52px; padding:28px 54px; border-radius:999px; background:#FFFFFF; color:#070A12; font:800 42px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 22px 60px rgba(16,185,129,.40); }}
#cbtn-sheen {{ position:absolute; top:-20%; left:-50%; width:40%; height:140%; transform:skewX(-18deg); background:linear-gradient(105deg, transparent 0%, rgba(16,185,129,.35) 50%, transparent 100%); pointer-events:none; }}
.cap-zone {{ position:absolute; left:56px; right:56px; bottom:255px; height:170px; display:flex; align-items:center; justify-content:center; z-index:25; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:20px; background:rgba(7,10,18,.92); border:1.5px solid rgba(52,211,153,.35); text-align:center; font:700 44px/1.22 "Satoshi", sans-serif; color:#E2E8F0; box-shadow:0 16px 38px rgba(0,0,0,.45); }}
.cw {{ display:inline-block; margin:0 6px; }} .cw.emph-g {{ color:#34D399; font-weight:800; }}
.foot {{ position:absolute; bottom:160px; left:68px; right:68px; text-align:center; font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:rgba(255,255,255,.32); }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; z-index:70; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div class="bg-rad"></div>
  <div class="bg-orb" id="bg-orb1"></div>
  <div class="bg-orb" id="bg-orb2"></div>
  <div class="bg-dots"></div>
  <div class="banner-lane">{banners_html}</div>
  <div class="phone-stage">
    <div class="phone2" id="phone">
      <i class="pbtn mute"></i><i class="pbtn vu"></i><i class="pbtn vd"></i><i class="pbtn pwr"></i>
      <div class="bezel-sheen-wrap"><div id="bz-sheen"></div></div>
      <div class="pscreen">
        <div class="sbar"><span>9:41</span><div class="sb-icons">
          <svg width="20" height="14" viewBox="0 0 20 14"><rect x="0" y="9" width="3.5" height="5" rx="1" fill="#fff"/><rect x="5" y="6" width="3.5" height="8" rx="1" fill="#fff"/><rect x="10" y="3" width="3.5" height="11" rx="1" fill="#fff"/><rect x="15" y="0" width="3.5" height="14" rx="1" fill="#fff"/></svg>
          <svg width="19" height="14" viewBox="0 0 20 14"><path d="M1.5 4.8 C6.5 0.6, 13.5 0.6, 18.5 4.8" stroke="#fff" stroke-width="2" stroke-linecap="round" fill="none"/><path d="M4.6 8.2 C7.8 5.4, 12.2 5.4, 15.4 8.2" stroke="#fff" stroke-width="2" stroke-linecap="round" fill="none"/><circle cx="10" cy="11.8" r="1.9" fill="#fff"/></svg>
          <svg width="28" height="14" viewBox="0 0 28 14"><rect x="1" y="1" width="22" height="12" rx="3.5" stroke="#fff" stroke-width="1.6" fill="none"/><rect x="3" y="3" width="18" height="8" rx="1.8" fill="#34D399"/><rect x="24.5" y="4.5" width="2.5" height="5" rx="1" fill="#fff"/></svg>
        </div></div>
        <div class="island2"><i class="cam-lens"></i></div>
        <div class="scr lock-bg" id="scr0">
          <div class="lock-date">{html.escape(cd["date_lbl"])}</div>
          <div class="lock-time">{html.escape(cd["time_lbl"])}</div>
          <div class="ntf-list">{notifs_html}</div>
          <div class="lock-actions">
            <div class="la-btn"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><path d="M9 2h6v5l-2 3v12h-2V10L9 7z"/></svg></div>
            <div class="la-btn"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><rect x="3" y="6" width="18" height="13" rx="3"/><circle cx="12" cy="12.5" r="3.5"/></svg></div>
          </div>
        </div>
        <div class="scr" id="scr1">
          <div class="chat-hdr"><div class="av">{html.escape(cd["contact_badge"])}</div><div><b>{html.escape(cd["contact"])}</b><div class="chat-sub-row"><i id="online-dot"></i><span>{html.escape(cd["contact_sub"])}</span></div></div></div>
          <div class="chat-body"><div class="chat-ts">{html.escape(cd["chat_ts"])}</div>{msgs_html}</div>
          <div class="chat-dock">
            <div class="typ-bar" id="typ-bar"><span class="typ-lbl">{html.escape(cd["contact"])} is typing</span><span class="typ-dots"><i class="td" id="td0"></i><i class="td" id="td1"></i><i class="td" id="td2"></i></span></div>
            <div class="composer"><span>iMessage...</span><span class="send-dot">↑</span></div>
          </div>
        </div>
        <div class="scr" id="scr2">
          <div class="ssh-hdr"><span>{html.escape(cd["term_hdr"])}</span><span>{html.escape(cd["term_tag"])}</span></div>
          <div class="ssh-box">{logs_html}<div class="term-prompt"><span>$</span><i id="term-cur"></i></div></div>
        </div>
        <div class="scr" id="scr3">
          <div class="st-title">{html.escape(cd["card_title"])}</div>
          <div class="st-sub">{html.escape(cd["card_sub"])}</div>
          <div class="ch-list">{cards_html}</div>
        </div>
        <div class="sheen"></div>
        <div class="home-ind"></div>
      </div>
    </div>
  </div>
  <div class="stat-strip" id="stat-strip">{stats_html}</div>
  <div class="cta-layer" id="cta-layer"><div id="cta-ring"></div><div class="cl1" id="cl1">{html.escape(cd["cl1"])}</div><div class="cl2" id="cl2">{html.escape(cd["cl2"])}</div><div class="cta-btn" id="cta-btn"><div id="cbtn-sheen"></div>COMMENT “{html.escape(cta_kw)}”</div></div>
  <div class="cap-zone">{caps_html}</div>
  <div class="foot">OPEN-REELS-ENGINE · 30 FPS · CHAT DRAMA</div>
  <div class="grain" id="grain"></div>
  <div class="flash" id="flash"></div>
  <audio id="mix" src="mix.wav" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
    (comp_dir / "index.html").write_text(page, encoding="utf-8")
    (comp_dir / "hyperframes.json").write_text(
        json.dumps({"name": spec["id"], "hyperframes": HYPERFRAMES_VERSION}, indent=2), encoding="utf-8"
    )
    return total_dur


def build_versus_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    copy_base_assets(comp_dir)
    starts, ends, total_dur = compute_timings(beat_metas)
    vd = spec["vs_data"]
    lf, rt = vd["left"], vd["right"]
    lc, rc = lf["color"], rt["color"]
    cta_kw = spec.get("cta_keyword", "VOTE")

    def _shield_svg(uid: str, badge: str, col: str, size: int = 180) -> str:
        # Faceted armored heraldic monogram shield with beveled metallic rim + energy core (unique gradient IDs!)
        b_esc = html.escape(str(badge)[:2].upper())
        fs = 88 if len(b_esc) == 1 else 62
        return (
            f'<svg class="shield-svg" width="{size}" height="{size}" viewBox="0 0 180 196">'
            f'<defs>'
            f'<linearGradient id="sr_{uid}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0%" stop-color="#FFFFFF"/><stop offset="30%" stop-color="{col}"/>'
            f'<stop offset="70%" stop-color="#1E293B"/><stop offset="100%" stop-color="{col}"/>'
            f'</linearGradient>'
            f'<radialGradient id="sc_{uid}" cx="50%" cy="38%" r="62%">'
            f'<stop offset="0%" stop-color="{col}" stop-opacity="0.92"/>'
            f'<stop offset="52%" stop-color="{col}" stop-opacity="0.34"/>'
            f'<stop offset="100%" stop-color="#070A14" stop-opacity="0.96"/>'
            f'</radialGradient>'
            f'<linearGradient id="st_{uid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="#FFFFFF"/><stop offset="55%" stop-color="#E2E8F0"/>'
            f'<stop offset="100%" stop-color="{col}"/>'
            f'</linearGradient>'
            f'</defs>'
            f'<path d="M90 6 L166 34 L158 118 C154 152 126 176 90 190 C54 176 26 152 22 118 L14 34 Z" fill="url(#sr_{uid})" stroke="rgba(255,255,255,.35)" stroke-width="2.5"/>'
            f'<path d="M90 17 L154 41 L147 115 C144 144 120 164 90 177 C60 164 36 144 33 115 L26 41 Z" fill="url(#sc_{uid})" stroke="{col}" stroke-width="2"/>'
            f'<path d="M90 26 L142 46 L138 64 L90 48 L42 64 L38 46 Z" fill="rgba(255,255,255,.16)"/>'
            f'<line x1="90" y1="17" x2="90" y2="177" stroke="rgba(255,255,255,.12)" stroke-width="1.5"/>'
            f'<path d="M36 96 L56 96 M124 96 L144 96" stroke="{col}" stroke-width="3" stroke-linecap="round" opacity="0.85"/>'
            f'<circle cx="90" cy="34" r="4" fill="#FFFFFF" opacity="0.9"/>'
            f'<text x="90" y="122" text-anchor="middle" font-family="Clash Display, sans-serif" font-weight="700" font-size="{fs}" fill="#05070E" opacity="0.55" transform="translate(3,5)">{b_esc}</text>'
            f'<text x="90" y="122" text-anchor="middle" font-family="Clash Display, sans-serif" font-weight="700" font-size="{fs}" fill="url(#st_{uid})" stroke="rgba(255,255,255,.32)" stroke-width="1">{b_esc}</text>'
            f'</svg>'
        )

    def _crown_svg(col: str, size: int = 34) -> str:
        return (
            f'<svg width="{size}" height="{int(size*0.82)}" viewBox="0 0 36 28" style="flex-shrink:0;">'
            f'<path d="M3 23 L6 7 L13 15 L18 3 L23 15 L30 7 L33 23 Z" fill="{col}" stroke="#FFFFFF" stroke-width="1.8" stroke-linejoin="round"/>'
            f'<rect x="4" y="23" width="28" height="3.5" rx="1.5" fill="#FFFFFF" opacity="0.9"/>'
            f'</svg>'
        )

    def _try_int(txt: Any) -> int | None:
        m = re.match(r"^\s*(\d+)\s*$", str(txt))
        return int(m.group(1)) if m else None

    sfx: list[tuple[str, float, float]] = [
        ("whoosh-impact.mp3", 0.05, 0.26),
        ("whoosh-fast-transition.mp3", max(0.0, starts[1] - 0.10), 0.18),
        ("light-pop-whoosh.mp3", starts[1] + 0.35, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, starts[2] - 0.10), 0.18),
        ("light-pop-whoosh.mp3", starts[2] + 0.35, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, starts[3] - 0.10), 0.18),
        ("light-pop-whoosh.mp3", starts[3] + 0.35, 0.18),
        ("whoosh-impact.mp3", starts[4] + 0.04, 0.28),
        ("confirmation_001.ogg", starts[4] + 0.50, 0.24),
    ]
    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=True)
    caps_html, js = build_captions_block(spec["beats"], beat_metas, starts, emph_class="emph-v")

    s0, s1, s2, s3, s4 = starts
    e0, e1, e2, e3, _ = ends

    # Compute overall winner for verdict crest & color halo
    l_wins = sum(1 for rd in vd["rounds"][:3] if rd["win"].upper() in lf["name"].upper())
    r_wins = sum(1 for rd in vd["rounds"][:3] if rd["win"].upper() in rt["name"].upper())
    v_right_wins = r_wins > l_wins or (r_wins == l_wins and rt["name"].split()[-1].upper() in vd["verdict_big"].upper())
    vc = rc if v_right_wins else lc
    v_badge = rt["badge"] if v_right_wins else lf["badge"]
    l_short = lf["name"].split()[0]
    r_short = rt["name"].split()[-1]

    # Ambient volumetric spotlights + floating arena dust/embers across entire reel
    dust_html = []
    for di in range(24):
        dx = (di * 89 + 37) % 1020 + 30
        dy = (di * 113 + 90) % 1620 + 160
        sz = 4 + (di % 4) * 3
        col = lc if di % 3 == 0 else (rc if di % 3 == 1 else "#FFFFFF")
        dust_html.append(f'<i class="dust" id="dust{di}" style="left:{dx}px;top:{dy}px;width:{sz}px;height:{sz}px;background:{col};box-shadow:0 0 {sz*3}px {col};"></i>')
        rise = -140 - (di % 4) * 65
        sway = 26 if di % 2 == 0 else -26
        js.append(f'tl.fromTo("#dust{di}", {{y:0, x:0, opacity:0.18}}, {{y:{rise}, x:{sway}, opacity:{0.72 if di % 2 == 0 else 0.42:.2f}, duration:{total_dur:.3f}, ease:"none"}}, 0);')

    js += [
        f'tl.fromTo("#beam-l", {{rotation:-18, opacity:.55}}, {{rotation:-6, opacity:.92, duration:{total_dur/2:.3f}, yoyo:true, repeat:1, ease:"sine.inOut"}}, 0);',
        f'tl.fromTo("#beam-r", {{rotation:18, opacity:.55}}, {{rotation:6, opacity:.92, duration:{total_dur/2:.3f}, yoyo:true, repeat:1, ease:"sine.inOut"}}, 0);',
        f'tl.fromTo("#beam-c", {{opacity:.22, scaleX:.85}}, {{opacity:.48, scaleX:1.15, duration:{total_dur/2:.3f}, yoyo:true, repeat:1, ease:"sine.inOut"}}, 0);',
        f'tl.to("#floor-grid", {{backgroundPosition:"0px 180px", duration:{total_dur:.3f}, ease:"none"}}, 0);',
    ]

    # Beat 0: 3D Hero Crest Matchup + SVG Lightning Clash Arcs + Metallic VS Orb + Shockwave
    js += [
        'tl.set("#rnd0, #rnd1, #rnd2, #verdict", {opacity:0}, 0);',
        'tl.set("#flash", {opacity:0}, 0);',
        'tl.fromTo("#fc-l", {x:-240, rotateY:-22, rotateZ:-7, opacity:1}, {x:0, rotateY:-6, rotateZ:-2.2, rotateX:6, opacity:1, duration:.38, ease:"power4.out"}, 0);',
        'tl.fromTo("#fc-r", {x:240, rotateY:22, rotateZ:7, opacity:1}, {x:0, rotateY:6, rotateZ:2.2, rotateX:6, opacity:1, duration:.38, ease:"power4.out"}, 0);',
        f'tl.to("#fc-l", {{y:-10, rotateY:4, rotateZ:-1.2, duration:{max(0.8, e0-0.42):.3f}, ease:"sine.inOut"}}, 0.42);',
        f'tl.to("#fc-r", {{y:10, rotateY:-4, rotateZ:1.2, duration:{max(0.8, e0-0.42):.3f}, ease:"sine.inOut"}}, 0.42);',
        'tl.fromTo("#fsh-l", {left:"-50%"}, {left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}, 0.42);',
        'tl.fromTo("#fsh-r", {left:"-50%"}, {left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}, 0.56);',
        'tl.fromTo("#vs-orb", {scale:2.6, opacity:0, rotation:-28}, {scale:1, opacity:1, rotation:0, duration:.28, ease:"back.out(2.2)", immediateRender:false}, 0.22);',
        'tl.fromTo("#vs-ring", {scale:.3, opacity:1}, {scale:2.8, opacity:0, duration:.62, ease:"power3.out", immediateRender:false}, 0.26);',
        'tl.fromTo("#flash", {opacity:.34}, {opacity:0, duration:.18, ease:"power2.out", immediateRender:false}, 0.26);',
        'tl.fromTo("#cam", {x:-12, y:9}, {x:0, y:0, duration:.24, ease:"elastic.out(1.25,0.28)", immediateRender:false}, 0.26);',
        # Lightning arcs ignite + crackle across beat 0
        'tl.fromTo(".bolt-arc", {strokeDashoffset:520, opacity:0}, {strokeDashoffset:0, opacity:1, duration:.22, stagger:.03, ease:"power2.out", immediateRender:false}, 0.24);',
        f'tl.to(".bolt-arc", {{opacity:.42, duration:.14, yoyo:true, repeat:{max(3, int((e0-0.6)/0.14))}, ease:"steps(2)"}}, 0.52);',
        f'tl.to("#sc-vs", {{scale:1.10, opacity:0, filter:"blur(14px)", duration:.22, ease:"power3.in"}}, {e0-0.22:.3f});',
    ]

    # Beats 1-3: Armored Glossy Stat-Bar Rounds + Ticking Counters + Winner Crown + Confetti
    rounds_html = []
    for i, rd in enumerate(vd["rounds"][:3]):
        rs = starts[i + 1]
        re_ = ends[i + 1]
        rd_dur = max(0.8, re_ - rs)
        left_won = rd["win"].upper() in lf["name"].upper()
        win_col = lc if left_won else rc
        l_val = max(4, min(100, int(rd["l_val"])))
        r_val = max(4, min(100, int(rd["r_val"])))
        l_int = _try_int(rd["l_txt"])
        r_int = _try_int(rd["r_txt"])
        edge_tag = ""
        if l_int is not None and r_int is not None and l_int != r_int:
            edge_tag = f' · +{abs(l_int - r_int)}'

        dots_html = "".join(
            f'<i class="rdot{" on" if di <= i else ""}" style="{"background:"+win_col+";box-shadow:0 0 12px "+win_col+";" if di <= i else ""}"></i>'
            for di in range(3)
        )
        # Winner mini confetti burst (16 sparks)
        rcf_html = []
        cf_cols = [win_col, "#FFFFFF", "#FFE042", lc if not left_won else rc]
        for k in range(16):
            ang = (k / 16.0) * 6.28318
            dist = 95 + (k % 3) * 58
            dx = int(math.cos(ang) * dist * 1.45)
            dy = int(math.sin(ang) * dist * 0.72) - 24
            rot = (k * 61) % 360
            sz = 9 + (k % 3) * 4
            rcf_html.append(f'<i class="rcf" id="rcf_{i}_{k}" style="background:{cf_cols[k % len(cf_cols)]};width:{sz}px;height:{int(sz*0.58)}px;"></i>')
            js.append(f'tl.fromTo("#rcf_{i}_{k}", {{x:0, y:0, opacity:0, scale:.4, rotation:0}}, {{x:{dx}, y:{dy}, opacity:1, scale:1, rotation:{rot}, duration:.56, ease:"power3.out", immediateRender:false}}, {rs+1.12:.3f});')
            js.append(f'tl.to("#rcf_{i}_{k}", {{opacity:0, y:{dy+45}, duration:.32, ease:"power2.in"}}, {rs+1.58:.3f});')

        rounds_html.append(
            f'<div class="rnd-stage" id="rnd{i}">'
            f'<div class="rnd-card">'
            f'<div class="rnd-rim"></div><div class="card-sheen" id="rsh{i}"></div>'
            f'<div class="brk tl"></div><div class="brk tr"></div><div class="brk bl"></div><div class="brk br"></div>'
            f'<div class="rnd-hdr"><span class="rnd-k">ROUND 0{i+1} / 03</span><span class="rdots">{dots_html}</span></div>'
            f'<div class="rnd-t">{html.escape(rd["label"])}</div>'
            f'<div class="meter-block" id="mb-l-{i}">'
            f'<div class="m-row"><div class="m-id">{_shield_svg(f"rl_{i}", lf["badge"], lc, 54)}<span class="m-nm" style="color:{lc};">{html.escape(lf["name"])}</span></div>'
            f'<span class="m-val" id="mvl{i}">{html.escape(str(rd["l_txt"]))}</span></div>'
            f'<div class="m-track"><div class="m-ticks"></div>'
            f'<div class="m-fill" id="fl{i}" style="background:linear-gradient(90deg,{lc}99,{lc});box-shadow:0 0 28px {lc}88;">'
            f'<div class="m-gloss"></div><i class="lead-cap" style="box-shadow:0 0 22px 7px {lc},0 0 8px 2px #fff;"></i>'
            f'</div></div>'
            f'</div>'
            f'<div class="meter-block" id="mb-r-{i}">'
            f'<div class="m-row"><div class="m-id">{_shield_svg(f"rr_{i}", rt["badge"], rc, 54)}<span class="m-nm" style="color:{rc};">{html.escape(rt["name"])}</span></div>'
            f'<span class="m-val" id="mvr{i}">{html.escape(str(rd["r_txt"]))}</span></div>'
            f'<div class="m-track"><div class="m-ticks"></div>'
            f'<div class="m-fill" id="fr{i}" style="background:linear-gradient(90deg,{rc}99,{rc});box-shadow:0 0 28px {rc}88;">'
            f'<div class="m-gloss"></div><i class="lead-cap" style="box-shadow:0 0 22px 7px {rc},0 0 8px 2px #fff;"></i>'
            f'</div></div>'
            f'</div>'
            f'<div class="win-zone"><div class="rcf-origin">{"".join(rcf_html)}</div>'
            f'<div class="win-pill" id="wp{i}" style="border-color:{win_col};color:{win_col};box-shadow:0 0 38px {win_col}55,inset 0 0 18px {win_col}22;">'
            f'{_crown_svg(win_col, 32)}<span>WINNER · {html.escape(rd["win"])}{edge_tag}</span></div></div>'
            f'</div></div>'
        )
        loser_sel = f"#mb-r-{i}" if left_won else f"#mb-l-{i}"
        winner_sel = f"#mb-l-{i}" if left_won else f"#mb-r-{i}"
        js += [
            f'tl.fromTo("#rnd{i}", {{x:860, opacity:0, rotateY:14, filter:"blur(14px)"}}, {{x:0, opacity:1, rotateY:-1.8, filter:"blur(0px)", duration:.28, ease:"power3.out", immediateRender:false}}, {rs-0.06:.3f});',
            f'tl.to("#rnd{i}", {{rotateY:1.8, y:-8, duration:{max(0.8, rd_dur-0.30):.3f}, ease:"sine.inOut"}}, {rs+0.24:.3f});',
            f'tl.fromTo("#rsh{i}", {{left:"-50%"}}, {{left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {rs+0.18:.3f});',
            f'tl.fromTo("#fl{i}", {{width:"0%"}}, {{width:"{l_val}%", duration:.58, ease:"power3.out", immediateRender:false}}, {rs+0.22:.3f});',
            f'tl.fromTo("#fr{i}", {{width:"0%"}}, {{width:"{r_val}%", duration:.58, ease:"power3.out", immediateRender:false}}, {rs+0.42:.3f});',
            f'tl.fromTo("#wp{i}", {{scale:1.9, opacity:0, y:10}}, {{scale:1, opacity:1, y:0, duration:.24, ease:"back.out(2.2)", immediateRender:false}}, {rs+1.10:.3f});',
            f'tl.to("{loser_sel}", {{opacity:.74, duration:.28, ease:"power2.out"}}, {rs+1.10:.3f});',
            f'tl.to("{winner_sel}", {{scale:1.02, duration:.24, ease:"power2.out"}}, {rs+1.10:.3f});',
            f'tl.to("#rnd{i}", {{x:-900, opacity:0, filter:"blur(14px)", duration:.20, ease:"power3.in"}}, {re_-0.20:.3f});',
        ]
        # Deterministic ticking numeric counters via GSAP proxy onUpdate
        if l_int is not None:
            js.append(
                f'(() => {{ const o={{v:0}}, el=document.getElementById("mvl{i}"); '
                f'tl.to(o, {{v:{l_int}, duration:.56, ease:"power3.out", onUpdate:()=>{{ if(el) el.textContent=Math.round(o.v); }}}}, {rs+0.22:.3f}); }})();'
            )
        if r_int is not None:
            js.append(
                f'(() => {{ const o={{v:0}}, el=document.getElementById("mvr{i}"); '
                f'tl.to(o, {{v:{r_int}, duration:.56, ease:"power3.out", onUpdate:()=>{{ if(el) el.textContent=Math.round(o.v); }}}}, {rs+0.42:.3f}); }})();'
            )

    # Beat 4: Verdict Slam + Champion Crest + Dual Shockwave Rings + 32-piece Confetti Burst
    v_cf_html = []
    v_cols = [vc, "#FFFFFF", "#FFE042", rc if not v_right_wins else lc]
    for k in range(32):
        ang = (k / 32.0) * 6.28318
        dist = 200 + (k % 4) * 95
        dx = int(math.cos(ang) * dist * 1.15)
        dy = int(math.sin(ang) * dist * 0.90) - 40
        rot = (k * 43) % 360
        sz = 11 + (k % 3) * 6
        v_cf_html.append(f'<i class="vcf" id="vcf{k}" style="background:{v_cols[k % len(v_cols)]};width:{sz}px;height:{int(sz*0.58)}px;"></i>')
        js.append(f'tl.fromTo("#vcf{k}", {{x:0, y:0, opacity:0, scale:.4, rotation:0}}, {{x:{dx}, y:{dy}, opacity:1, scale:1, rotation:{rot}, duration:.78, ease:"power3.out", immediateRender:false}}, {s4+0.16:.3f});')
        js.append(f'tl.to("#vcf{k}", {{opacity:0, y:{dy+160}, duration:.46, ease:"power2.in"}}, {s4+0.88:.3f});')

    tail_d = max(0.8, total_dur - s4)
    js += [
        f'tl.set("#verdict", {{opacity:1}}, {s4-0.04:.3f});',
        f'tl.fromTo("#flash", {{opacity:.62}}, {{opacity:0, duration:.24, ease:"power2.out", immediateRender:false}}, {s4+0.08:.3f});',
        f'tl.fromTo("#v-ring1", {{scale:.25, opacity:1}}, {{scale:3.0, opacity:0, duration:.74, ease:"power3.out", immediateRender:false}}, {s4+0.10:.3f});',
        f'tl.fromTo("#v-ring2", {{scale:.15, opacity:.9}}, {{scale:2.2, opacity:0, duration:.62, ease:"power2.out", immediateRender:false}}, {s4+0.20:.3f});',
        f'tl.fromTo("#v-crest", {{scale:1.9, y:-40, opacity:0}}, {{scale:1, y:0, opacity:1, duration:.34, ease:"back.out(2)", immediateRender:false}}, {s4+0.04:.3f});',
        f'tl.to("#v-crest", {{y:-10, duration:{tail_d:.3f}, ease:"sine.inOut"}}, {s4+0.40:.3f});',
        f'tl.fromTo("#v-big", {{scale:2.4, opacity:0, filter:"blur(10px)"}}, {{scale:1, opacity:1, filter:"blur(0px)", duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.10:.3f});',
        f'tl.fromTo("#cam", {{x:14, y:-10}}, {{x:0, y:0, duration:.24, ease:"elastic.out(1.25,0.28)", immediateRender:false}}, {s4+0.10:.3f});',
        f'tl.fromTo("#v-score", {{scale:.75, opacity:0}}, {{scale:1, opacity:1, duration:.28, ease:"back.out(1.8)", immediateRender:false}}, {s4+0.38:.3f});',
        f'tl.fromTo("#v-cta", {{y:38, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.34, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.58:.3f});',
        f'tl.fromTo("#vcta-sheen", {{left:"-50%"}}, {{left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s4+0.96:.3f});',
    ]
    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"260px 180px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')

    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<title>{html.escape(spec["title"])}</title>
<script src="a/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Clash Display"; src: url("a/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "Satoshi"; src: url("a/fonts/Satoshi-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Space Grotesk"; src: url("a/fonts/SpaceGrotesk.ttf") format("truetype"); font-weight: 300 700; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#05070E; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#05070E; color:#F8FAFC; font-family:"Satoshi", sans-serif; }}
#cam {{ position:absolute; inset:0; }}

/* Theatrical dual-color volumetric spotlight arena */
.arena-bg {{ position:absolute; inset:0; background:
  radial-gradient(62% 46% at 14% 28%, {lc}42 0%, transparent 72%),
  radial-gradient(62% 46% at 86% 68%, {rc}42 0%, transparent 72%),
  radial-gradient(50% 35% at 50% 48%, rgba(255,255,255,.06) 0%, transparent 70%),
  linear-gradient(180deg, #0D1220 0%, #05070E 66%, #020308 100%); }}
.beam {{ position:absolute; top:-220px; width:460px; height:1580px; transform-origin:50% 0%; pointer-events:none; filter:blur(28px); mix-blend-mode:screen; }}
#beam-l {{ left:-40px; background:conic-gradient(from 180deg at 50% 0%, transparent 0deg, {lc}58 14deg, transparent 34deg); }}
#beam-r {{ right:-40px; background:conic-gradient(from 180deg at 50% 0%, transparent 0deg, {rc}58 14deg, transparent 34deg); }}
#beam-c {{ left:310px; top:-180px; background:radial-gradient(50% 60% at 50% 0%, rgba(255,255,255,.22), transparent 72%); }}

/* Perspective 3D arena grid floor + glowing split horizon */
.horizon-glow {{ position:absolute; top:1264px; left:0; right:0; height:3px; z-index:2;
  background:linear-gradient(90deg, transparent 0%, {lc} 28%, #FFFFFF 50%, {rc} 72%, transparent 100%);
  box-shadow:0 0 38px {lc}88, 0 0 38px {rc}88; opacity:.62; }}
.floor-persp {{ position:absolute; top:1265px; left:-260px; right:-260px; height:760px; perspective:680px; overflow:hidden; pointer-events:none; z-index:1; }}
#floor-grid {{ width:100%; height:100%; transform-origin:50% 0%; transform:rotateX(70deg);
  background-image:
    linear-gradient(rgba(255,255,255,.11) 2px, transparent 2px),
    linear-gradient(90deg, rgba(255,255,255,.09) 2px, transparent 2px);
  background-size:90px 90px;
  -webkit-mask-image:linear-gradient(to bottom, rgba(0,0,0,.9) 0%, transparent 78%); }}
.arena-grid {{ position:absolute; inset:0; background-image:
  linear-gradient(rgba(255,255,255,.032) 1px, transparent 1px),
  linear-gradient(90deg, rgba(255,255,255,.032) 1px, transparent 1px);
  background-size:54px 54px; }}
.dust-layer {{ position:absolute; inset:0; pointer-events:none; z-index:3; }}
.dust {{ position:absolute; border-radius:50%; opacity:.3; }}
.grain {{ position:absolute; inset:-60px; opacity:.048; pointer-events:none; mix-blend-mode:overlay; z-index:55;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}

.topbar {{ position:absolute; top:94px; left:64px; right:64px; display:flex; justify-content:space-between; align-items:center; padding-bottom:18px;
  border-bottom:2px solid rgba(255,255,255,.18); z-index:20; }}
.tb-l {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.16em; color:#F8FAFC; display:flex; align-items:center; gap:12px; }}
.tb-split {{ display:inline-block; width:12px; height:12px; border-radius:50%; background:linear-gradient(135deg,{lc} 50%,{rc} 50%); box-shadow:0 0 14px {lc}; }}
.tb-r {{ padding:10px 20px; border-radius:999px; background:linear-gradient(90deg,{lc},{rc}); color:#05070E; font:800 18px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; box-shadow:0 0 24px {lc}55; }}

.scene {{ position:absolute; left:52px; right:52px; top:190px; bottom:470px; display:flex; align-items:center; justify-content:center; perspective:1600px; z-index:12; }}

/* Shared card sheen + armored corner brackets */
.card-sheen {{ position:absolute; top:-25%; left:-50%; width:40%; height:150%; pointer-events:none; z-index:8;
  background:linear-gradient(108deg, transparent 0%, rgba(255,255,255,.18) 46%, rgba(255,255,255,.32) 52%, transparent 64%);
  transform:skewX(-18deg); }}
.brk {{ position:absolute; width:26px; height:26px; border-color:rgba(255,255,255,.55); border-style:solid; pointer-events:none; z-index:6; }}
.brk.tl {{ top:16px; left:16px; border-width:3px 0 0 3px; }}
.brk.tr {{ top:16px; right:16px; border-width:3px 3px 0 0; }}
.brk.bl {{ bottom:16px; left:16px; border-width:0 0 3px 3px; }}
.brk.br {{ bottom:16px; right:16px; border-width:0 3px 3px 0; }}

/* Beat 0: 3D Perspective-Tilted Hero Crest Cards + Lightning Clash + Metallic VS Orb */
.vs-wrap {{ width:100%; display:flex; flex-direction:column; align-items:center; gap:30px; position:relative; transform-style:preserve-3d; }}
.fcard {{ position:relative; width:924px; padding:42px 46px; border-radius:30px; overflow:hidden; transform-style:preserve-3d;
  border:3px solid; display:flex; align-items:center; gap:36px; }}
.fcard.l {{ background:linear-gradient(135deg,{lc}36 0%,rgba(12,18,32,.96) 50%,rgba(6,9,18,.98) 100%);
  box-shadow:0 0 0 1.5px rgba(255,255,255,.22),0 0 58px {lc}50,0 36px 80px rgba(0,0,0,.78),inset 0 2px 0 rgba(255,255,255,.32); }}
.fcard.r {{ background:linear-gradient(225deg,{rc}36 0%,rgba(12,18,32,.96) 50%,rgba(6,9,18,.98) 100%);
  box-shadow:0 0 0 1.5px rgba(255,255,255,.22),0 0 58px {rc}50,0 36px 80px rgba(0,0,0,.78),inset 0 2px 0 rgba(255,255,255,.32); }}
.crest-halo {{ position:relative; width:188px; height:198px; display:flex; align-items:center; justify-content:center; flex-shrink:0; }}
.crest-glow {{ position:absolute; inset:8px; border-radius:50%; filter:blur(26px); opacity:.55; }}
.shield-svg {{ position:relative; z-index:2; filter:drop-shadow(0 12px 24px rgba(0,0,0,.72)); }}
.finfo {{ flex:1; min-width:0; position:relative; z-index:2; }}
.fcorner {{ display:inline-block; padding:6px 14px; border-radius:6px; font:800 17px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; margin-bottom:14px; border:1.5px solid; }}
.finfo b {{ display:block; font:700 66px/0.98 "Clash Display", sans-serif; color:#FFFFFF; letter-spacing:-.02em; text-shadow:0 8px 24px rgba(0,0,0,.65); }}
.finfo .fsub {{ display:block; margin-top:12px; font:600 25px/1.2 "Space Grotesk", sans-serif; color:#CBD5E1; letter-spacing:.06em; }}
.fbar-deco {{ margin-top:20px; width:100%; height:7px; border-radius:99px; background:rgba(255,255,255,.10); overflow:hidden; }}
.fbar-deco i {{ display:block; height:100%; border-radius:99px; }}

/* Electric SVG lightning clash spanning behind metallic VS orb */
.clash-mid {{ position:relative; width:960px; height:136px; display:flex; align-items:center; justify-content:center; margin:-18px 0; z-index:15; }}
.bolts-svg {{ position:absolute; left:-60px; right:-60px; top:-92px; width:1080px; height:320px; pointer-events:none; overflow:visible; z-index:1; }}
.bolt-arc {{ stroke-dasharray:520; stroke-dashoffset:520; opacity:0; }}
#vs-ring {{ position:absolute; width:152px; height:152px; border-radius:50%; border:6px solid #FFFFFF; box-shadow:0 0 40px {lc}, 0 0 40px {rc}; opacity:0; pointer-events:none; z-index:2; }}
.vs-orb {{ position:relative; width:154px; height:154px; border-radius:50%; z-index:5; opacity:0;
  background:conic-gradient(from 45deg, {lc}, #FFFFFF 22%, {rc} 52%, #FFFFFF 76%, {lc});
  padding:8px; box-shadow:0 0 70px rgba(255,255,255,.55), 0 0 110px {lc}66, 0 0 110px {rc}66; }}
.vs-orb-in {{ width:100%; height:100%; border-radius:50%; background:radial-gradient(circle at 32% 28%, #273247 0%, #090C14 64%, #020308 100%);
  border:2px solid rgba(255,255,255,.42); display:flex; align-items:center; justify-content:center;
  font:800 54px/1 "Clash Display", sans-serif; color:#FFFFFF; text-shadow:0 0 22px rgba(255,255,255,.7), 0 4px 10px rgba(0,0,0,.9); }}

/* Beats 1-3: Armored Glossy Stat-Bar Rounds */
.rnd-stage {{ position:absolute; width:924px; opacity:0; transform-style:preserve-3d; }}
.rnd-card {{ position:relative; width:100%; padding:48px 50px 52px; border-radius:32px; overflow:hidden;
  background:linear-gradient(155deg, rgba(20,28,46,.95) 0%, rgba(8,11,20,.98) 100%);
  border:2.5px solid rgba(255,255,255,.20);
  box-shadow:0 40px 90px rgba(0,0,0,.78), inset 0 1px 0 rgba(255,255,255,.24), 0 0 60px {lc}18; }}
.rnd-rim {{ position:absolute; top:0; left:0; right:0; height:7px; background:linear-gradient(90deg,{lc} 0%,rgba(255,255,255,.8) 50%,{rc} 100%); }}
.rnd-hdr {{ display:flex; justify-content:space-between; align-items:center; }}
.rnd-k {{ font:800 22px/1 "Space Grotesk", sans-serif; letter-spacing:.22em; color:#94A3B8; }}
.rdots {{ display:flex; gap:10px; align-items:center; }}
.rdot {{ width:14px; height:14px; border-radius:50%; background:rgba(255,255,255,.16); border:1.5px solid rgba(255,255,255,.25); display:block; }}
.rnd-t {{ margin-top:16px; font:700 66px/1.02 "Clash Display", sans-serif; color:#FFFFFF; margin-bottom:44px; letter-spacing:-.01em; word-spacing:.08em; }}
.meter-block {{ margin-bottom:34px; transform-origin:0 50%; }}
.m-row {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; }}
.m-id {{ display:flex; align-items:center; gap:14px; }}
.m-nm {{ font:800 30px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; }}
.m-val {{ font:700 60px/1 "Clash Display", sans-serif; color:#FFFFFF; font-variant-numeric:tabular-nums; text-shadow:0 4px 16px rgba(0,0,0,.55); }}
.m-track {{ position:relative; width:100%; height:52px; border-radius:999px; background:#070A12; overflow:hidden;
  border:2px solid rgba(255,255,255,.18); box-shadow:inset 0 6px 14px rgba(0,0,0,.78); }}
.m-ticks {{ position:absolute; inset:0; z-index:3; pointer-events:none;
  background-image:repeating-linear-gradient(90deg, transparent 0%, transparent calc(10% - 1.5px), rgba(255,255,255,.12) calc(10% - 1.5px), rgba(255,255,255,.12) 10%); }}
.m-fill {{ position:relative; height:100%; width:0%; border-radius:999px; overflow:visible; z-index:2; }}
.m-gloss {{ position:absolute; inset:0; border-radius:999px;
  background:linear-gradient(180deg, rgba(255,255,255,.42) 0%, rgba(255,255,255,.08) 46%, rgba(0,0,0,.22) 100%); }}
.lead-cap {{ position:absolute; right:-4px; top:3px; bottom:3px; width:11px; border-radius:999px; background:#FFFFFF; z-index:4; }}
.win-zone {{ position:relative; margin-top:34px; display:inline-flex; align-items:center; }}
.rcf-origin {{ position:absolute; left:50%; top:50%; width:0; height:0; pointer-events:none; z-index:1; }}
.rcf {{ position:absolute; left:0; top:0; border-radius:2px; opacity:0; }}
.win-pill {{ position:relative; z-index:2; display:inline-flex; align-items:center; gap:14px; padding:17px 36px; border-radius:999px; border:3px solid;
  font:800 32px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; background:rgba(6,8,15,.92); opacity:0; }}

/* Beat 4: Verdict Slam + Champion Crest + Dual Shockwaves + Confetti */
.verdict-wrap {{ position:absolute; display:flex; flex-direction:column; align-items:center; text-align:center; gap:24px; opacity:0; }}
.v-fx {{ position:absolute; left:50%; top:46%; width:0; height:0; pointer-events:none; z-index:0; }}
.v-ring {{ position:absolute; left:-170px; top:-170px; width:340px; height:340px; border-radius:50%; border:7px solid {vc}; box-shadow:0 0 60px {vc}; opacity:0; }}
#v-ring2 {{ border-color:#FFFFFF; box-shadow:0 0 40px #FFFFFF; }}
.vcf {{ position:absolute; left:0; top:0; border-radius:3px; opacity:0; }}
#v-crest {{ position:relative; z-index:2; margin-bottom:4px; }}
.v-k {{ position:relative; z-index:2; font:800 25px/1 "Space Grotesk", sans-serif; letter-spacing:.26em; color:{vc}; }}
.v-big {{ position:relative; z-index:2; font:700 120px/0.92 "Clash Display", sans-serif; letter-spacing:-.01em; word-spacing:.08em; color:#FFFFFF; max-width:950px;
  text-shadow:0 10px 0 rgba(0,0,0,.65), 0 0 70px {vc}99, 0 0 120px {vc}55; opacity:0; }}
.v-sub {{ position:relative; z-index:2; font:600 35px/1.3 "Satoshi", sans-serif; color:#CBD5E1; max-width:820px; }}
.v-score {{ position:relative; z-index:2; padding:12px 28px; border-radius:999px; background:rgba(15,23,42,.92); border:2px solid rgba(255,255,255,.22);
  font:800 24px/1 "Space Grotesk", sans-serif; letter-spacing:.16em; color:#F8FAFC; opacity:0; }}
.v-cta {{ position:relative; overflow:hidden; z-index:2; margin-top:14px; opacity:0; padding:28px 58px; border-radius:999px;
  background:{vc}; color:#05070E; border:3px solid #FFFFFF;
  font:800 42px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 20px 64px {vc}66; }}

.cap-zone {{ position:absolute; left:56px; right:56px; bottom:255px; height:175px; display:flex; align-items:center; justify-content:center; z-index:25; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:20px; background:rgba(6,8,15,.94);
  border:2px solid {vc}; text-align:center; font:800 44px/1.22 "Satoshi", sans-serif; color:#E2E8F0;
  box-shadow:0 16px 38px rgba(0,0,0,.55), 0 0 26px {vc}28; }}
.cw {{ display:inline-block; margin:0 6px; }} .cw.emph-v {{ color:{lc}; font-weight:900; }}
.foot {{ position:absolute; bottom:160px; left:68px; right:68px; text-align:center; font:700 20px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:rgba(255,255,255,.35); z-index:20; }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; z-index:70; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div id="cam">
    <div class="arena-bg"></div>
    <div class="arena-grid"></div>
    <div class="beam" id="beam-l"></div>
    <div class="beam" id="beam-r"></div>
    <div class="beam" id="beam-c"></div>
    <div class="horizon-glow"></div>
    <div class="floor-persp"><div id="floor-grid"></div></div>
    <div class="dust-layer">{"".join(dust_html)}</div>
    <div class="topbar"><span class="tb-l"><i class="tb-split"></i>{html.escape(spec["topic"])}</span><span class="tb-r">VS DEBATE</span></div>
    <div class="scene" id="sc-vs">
      <div class="vs-wrap">
        <div class="fcard l" id="fc-l" style="border-color:{lc};">
          <div class="card-sheen" id="fsh-l"></div>
          <div class="brk tl"></div><div class="brk br"></div>
          <div class="crest-halo"><div class="crest-glow" style="background:{lc};"></div>{_shield_svg("lhero", lf["badge"], lc, 180)}</div>
          <div class="finfo">
            <span class="fcorner" style="color:{lc};border-color:{lc}88;background:{lc}18;">CORNER 01</span>
            <b>{html.escape(lf["name"])}</b>
            <span class="fsub">{html.escape(lf["sub"])}</span>
            <div class="fbar-deco"><i style="width:88%;background:linear-gradient(90deg,{lc},#FFFFFF);"></i></div>
          </div>
        </div>
        <div class="clash-mid">
          <svg class="bolts-svg" viewBox="0 0 1080 320">
            <path class="bolt-arc" d="M20 75 L155 128 L120 156 L290 142 L262 170 L460 160" fill="none" stroke="{lc}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" style="filter:drop-shadow(0 0 18px {lc});"/>
            <path class="bolt-arc" d="M20 75 L155 128 L120 156 L290 142 L262 170 L460 160" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
            <path class="bolt-arc" d="M90 258 L218 202 L202 224 L374 176 L354 198 L468 164" fill="none" stroke="{lc}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" style="filter:drop-shadow(0 0 14px {lc});"/>
            <path class="bolt-arc" d="M1060 245 L924 192 L960 164 L792 178 L818 150 L620 160" fill="none" stroke="{rc}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" style="filter:drop-shadow(0 0 18px {rc});"/>
            <path class="bolt-arc" d="M1060 245 L924 192 L960 164 L792 178 L818 150 L620 160" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
            <path class="bolt-arc" d="M990 62 L862 118 L878 96 L708 144 L728 122 L612 156" fill="none" stroke="{rc}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" style="filter:drop-shadow(0 0 14px {rc});"/>
          </svg>
          <div id="vs-ring"></div>
          <div class="vs-orb" id="vs-orb"><div class="vs-orb-in">VS</div></div>
        </div>
        <div class="fcard r" id="fc-r" style="border-color:{rc};">
          <div class="card-sheen" id="fsh-r"></div>
          <div class="brk tr"></div><div class="brk bl"></div>
          <div class="crest-halo"><div class="crest-glow" style="background:{rc};"></div>{_shield_svg("rhero", rt["badge"], rc, 180)}</div>
          <div class="finfo">
            <span class="fcorner" style="color:{rc};border-color:{rc}88;background:{rc}18;">CORNER 02</span>
            <b>{html.escape(rt["name"])}</b>
            <span class="fsub">{html.escape(rt["sub"])}</span>
            <div class="fbar-deco"><i style="width:88%;background:linear-gradient(90deg,{rc},#FFFFFF);"></i></div>
          </div>
        </div>
      </div>
    </div>
    <div class="scene">{"".join(rounds_html)}</div>
    <div class="scene">
      <div class="verdict-wrap" id="verdict">
        <div class="v-fx"><div class="v-ring" id="v-ring1"></div><div class="v-ring" id="v-ring2"></div>{"".join(v_cf_html)}</div>
        <div id="v-crest"><div class="crest-glow" style="background:{vc};inset:-10px;"></div>{_shield_svg("vhero", v_badge, vc, 174)}</div>
        <div class="v-k">{html.escape(vd["verdict_kicker"])}</div>
        <div class="v-big" id="v-big">{html.escape(vd["verdict_big"])}</div>
        <div class="v-sub">{html.escape(vd["verdict_sub"])}</div>
        <div class="v-score" id="v-score"><span style="color:{lc};">{html.escape(l_short)} {l_wins}</span> &nbsp;—&nbsp; <span style="color:{rc};">{r_wins} {html.escape(r_short)}</span></div>
        <div class="v-cta" id="v-cta"><div class="card-sheen" id="vcta-sheen"></div>COMMENT “{html.escape(cta_kw)}”</div>
      </div>
    </div>
    <div class="cap-zone">{caps_html}</div>
    <div class="foot">OPEN-REELS-ENGINE · 30 FPS · VS DEBATE</div>
    <div class="grain" id="grain"></div>
    <div class="flash" id="flash"></div>
  </div>
  <audio id="mix" src="mix.wav" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
    (comp_dir / "index.html").write_text(page, encoding="utf-8")
    (comp_dir / "hyperframes.json").write_text(
        json.dumps({"name": spec["id"], "hyperframes": HYPERFRAMES_VERSION}, indent=2), encoding="utf-8"
    )
    return total_dur


def build_obsidian_captions_block(
    beats: list[dict[str, Any]],
    beat_metas: list[dict[str, Any]],
    beat_starts: list[float],
) -> tuple[str, list[str]]:
    """Top-mounted floating captions (zero pill box) with a Figma selection box on 1 emphasis word per chunk."""
    html_parts: list[str] = []
    js_lines: list[str] = []
    for i, (beat, meta, st) in enumerate(zip(beats, beat_metas, beat_starts)):
        emph = {norm_word(x) for x in beat.get("emphasis", [])}
        chunks = group_chunks(meta["words"], max_words=4, max_chars=22)
        for ci, chunk in enumerate(chunks):
            c_start = st + chunk[0]["start"]
            c_end = st + (chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else meta["duration"] + 0.14)
            cid = f"ocap_{i}_{ci}"
            picked_box = False
            spans: list[str] = []
            for wi, w in enumerate(chunk):
                raw_txt = html.escape(w["text"])
                is_emph = (not picked_box) and (norm_word(w["text"]) in emph)
                if is_emph:
                    picked_box = True
                    spans.append(
                        f'<span class="ocw figma-box" id="{cid}_w{wi}">'
                        f'<i class="fh tl"></i><i class="fh tr"></i><i class="fh bl"></i><i class="fh br"></i>'
                        f'<span class="ftxt">{raw_txt}</span></span>'
                    )
                else:
                    spans.append(f'<span class="ocw" id="{cid}_w{wi}">{raw_txt}</span>')
            html_parts.append(f'<div class="ocap-chunk" id="{cid}">{"".join(spans)}</div>')
            js_lines.append(f'tl.set("#{cid}", {{opacity:0}}, 0);')
            js_lines.append(
                f'tl.fromTo("#{cid}", {{opacity:0, y:18, filter:"blur(6px)"}}, '
                f'{{opacity:1, y:0, filter:"blur(0px)", duration:.16, ease:"power3.out", immediateRender:false}}, {c_start:.3f});'
            )
            for wi, w in enumerate(chunk):
                wt = st + w["start"]
                js_lines.append(
                    f'tl.fromTo("#{cid}_w{wi}", {{opacity:.38, scale:.96}}, '
                    f'{{opacity:1, scale:1, duration:.09, ease:"power2.out", immediateRender:false}}, {wt:.3f});'
                )
            js_lines.append(f'tl.set("#{cid}", {{opacity:0}}, {max(c_start + 0.18, c_end - 0.02):.3f});')
    return "".join(html_parts), js_lines


def build_obsidian_stage_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    copy_base_assets(comp_dir)
    starts, ends, total_dur = compute_timings(beat_metas)
    od = spec.get("obs_data") or {}
    accent = spec.get("accent", "#3B82F6")
    accent2 = spec.get("accent2", "#10B981")
    cta_kw = spec.get("cta_keyword", "SKILLS").upper()

    # Map any 4..6 beat script safely onto the 6 luxury visual scenes
    nb = len(starts)
    s0, e0 = starts[0], ends[0]
    s1, e1 = (starts[1], ends[1]) if nb > 1 else (s0 + 3.5, s0 + 7.0)
    s2, e2 = (starts[2], ends[2]) if nb > 2 else (s1 + 3.5, s1 + 7.0)
    s3, e3 = (starts[3], ends[3]) if nb > 3 else (s2 + 3.5, s2 + 7.0)
    s4, e4 = (starts[4], ends[4]) if nb > 4 else (s3 + 3.5, s3 + 7.0)
    s5 = starts[-1] if nb >= 6 else (e4 + 0.05)

    sfx: list[tuple[str, float, float]] = [
        ("whoosh-impact.mp3", 0.04, 0.24),
        ("whoosh-fast-transition.mp3", max(0.0, s1 - 0.08), 0.16),
        ("light-pop-whoosh.mp3", s1 + 0.36, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, s2 - 0.08), 0.16),
        ("select_002.ogg", s2 + 0.25, 0.20),
        ("whoosh-fast-transition.mp3", max(0.0, s3 - 0.08), 0.16),
        ("tick_001.ogg", s3 + 0.24, 0.18),
        ("tick_001.ogg", s3 + 0.62, 0.18),
        ("tick_001.ogg", s3 + 1.00, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, s4 - 0.08), 0.16),
        ("click_002.ogg", s4 + 0.22, 0.18),
        ("tick_001.ogg", s4 + 0.78, 0.16),
        ("whoosh-impact.mp3", max(0.0, s5 - 0.04), 0.20),
        ("click_002.ogg", s5 + 0.90, 0.22),
        ("confirmation_001.ogg", s5 + 1.48, 0.24),
    ]
    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=True)
    caps_html, js = build_obsidian_captions_block(spec["beats"], beat_metas, starts)

    # Beat 0: Hook clash tiles
    tl_l = od.get("tile_l") or {"glyph": "$$", "label": "PAID", "color": "#EF4444"}
    tl_r = od.get("tile_r") or {"glyph": "OS", "label": "FREE", "color": accent2}
    eyebrow = od.get("hook_eyebrow", "OPEN SOURCE REPLACEMENT")

    # Beat 1: Angled 3D pricing / GitHub card
    card = od.get("angled_card") or {}
    card_k = card.get("kicker", "MONTHLY BILL VS GITHUB")
    card_title = card.get("title", "Open Stack")
    card_old = card.get("old_price", "$129/mo")
    card_new = card.get("new_price", "$0")
    card_meta = card.get("meta", "MIT · LOCAL · UNLIMITED")
    card_rows = card.get("rows") or [["Templates", "FREE"], ["Watermark", "NONE"], ["License", "OPEN"]]

    # Beat 2: Hero tile on glowing pedestal
    hero = od.get("hero_tile") or {}
    hero_glyph = hero.get("glyph", "FX")
    hero_name = hero.get("name", spec.get("topic", "OPEN ENGINE"))
    hero_sub = hero.get("sub", "FREE · LOCAL · 30 FPS")
    hero_b1 = hero.get("badge_l", "ZERO API COST")
    hero_b2 = hero.get("badge_r", "MIT / APACHE")

    # Beat 3: Cable or 4-slot dock
    dock_mode = od.get("dock_mode", "dock")
    dock_items = od.get("dock_items") or [
        ["01", "GSAP", "Real easing", "#22C55E"],
        ["02", "MOTION", "56 templates", "#3B82F6"],
        ["03", "HOOKS", "26 formulas", "#A855F7"],
        ["04", "DESIGN", "Anti-slop", "#F59E0B"],
    ]
    cable_l = od.get("cable_l") or ["SRC", "RAW SCRIPT", "#3B82F6"]
    cable_r = od.get("cable_r") or ["OUT", "1080P REEL", accent2]

    # Beat 4: Prompt bar + 6-tile gallery
    prompt_txt = od.get("prompt_text", "Build a 24s obsidian reel with GSAP physics...")
    prompt_badge = od.get("prompt_badge", "0 CREDITS | UNLIMITED")
    gallery = od.get("gallery") or [
        ["01", "HOOK", "Clash", "#3B82F6"],
        ["02", "CARD", "3D Tilt", "#EF4444"],
        ["03", "HERO", "Pedestal", "#10B981"],
        ["04", "DOCK", "4-Slot", "#A855F7"],
        ["05", "GRID", "Outputs", "#F59E0B"],
        ["06", "DM", "Auto-Reply", "#06B6D4"],
    ]

    # Beat 5: Dark IG Comment + DM CTA
    ig_handle = od.get("ig_handle", "cg_nyota_")
    ig_dm_title = od.get("dm_title", "Sent to your DMs")
    ig_dm_sub = od.get("dm_sub", "All GitHub links + ready setup guide.")
    ig_dm_link = od.get("dm_link", "github.com/benny-png/open-reels-engine")

    # GSAP choreography (Beat 0 visible immediately at t=0, no conflicting duplicate tl.set)
    js += [
        'tl.set("#obs1, #obs2, #obs3, #obs4, #obs5", {opacity:0}, 0);',
        'tl.set("#flash", {opacity:0}, 0);',
        'tl.fromTo("#clash-l", {x:-240, rotation:-18, opacity:1}, {x:0, rotation:-9, opacity:1, duration:.36, ease:"power4.out"}, 0);',
        'tl.fromTo("#clash-r", {x:240, rotation:18, opacity:1}, {x:0, rotation:9, opacity:1, duration:.36, ease:"power4.out"}, 0);',
        'tl.fromTo("#clash-bolt", {scale:0, opacity:0}, {scale:1.15, opacity:1, duration:.20, ease:"back.out(2.2)", immediateRender:false}, 0.28);',
        'tl.to("#clash-bolt", {scale:1, duration:.18, ease:"power2.out"}, 0.48);',
        'tl.fromTo("#obs-sparks", {scale:.2, opacity:0}, {scale:1.18, opacity:1, duration:.34, ease:"power3.out", immediateRender:false}, 0.28);',
        'tl.to("#obs-sparks", {opacity:.25, duration:.50}, 0.62);',
        f'tl.fromTo("#cam", {{x:-9, y:7}}, {{x:0, y:0, duration:.20, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, 0.30);',
        f'tl.to("#obs0", {{scale:1.08, opacity:0, filter:"blur(18px)", duration:.26, ease:"power3.in"}}, {max(0.45, e0 - 0.26):.3f});',
    ]

    # Beat 1: Angled 3D pricing/GitHub card
    js += [
        f'tl.fromTo("#obs1", {{opacity:0, y:70, filter:"blur(14px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:.32, ease:"power3.out", immediateRender:false}}, {s1 - 0.08:.3f});',
        f'tl.fromTo("#ac-wrap", {{rotationY:-24, rotationX:14, rotationZ:-4}}, {{rotationY:-9, rotationX:5, rotationZ:-1.5, duration:{max(0.8, e1 - s1):.2f}, ease:"power2.out", immediateRender:false}}, {s1:.3f});',
        f'tl.fromTo("#old-bar", {{scaleX:0}}, {{scaleX:1, duration:.28, ease:"power3.out", immediateRender:false}}, {s1 + 0.42:.3f});',
        f'tl.fromTo("#ac-new", {{scale:1.8, opacity:0}}, {{scale:1, opacity:1, duration:.30, ease:"back.out(2)", immediateRender:false}}, {s1 + 0.72:.3f});',
        f'tl.to("#obs1", {{x:-920, opacity:0, filter:"blur(18px)", duration:.26, ease:"power3.in"}}, {max(s1 + 0.5, e1 - 0.26):.3f});',
    ]

    # Beat 2: Hero tile on glowing pedestal
    js += [
        f'tl.fromTo("#obs2", {{opacity:0, scale:.88, filter:"blur(14px)"}}, {{opacity:1, scale:1, filter:"blur(0px)", duration:.32, ease:"power3.out", immediateRender:false}}, {s2 - 0.08:.3f});',
        f'tl.fromTo("#hero-cube", {{y:-44, scale:.86}}, {{y:0, scale:1, duration:.46, ease:"back.out(1.6)", immediateRender:false}}, {s2:.3f});',
        f'tl.fromTo(".pring", {{scale:.75, opacity:0}}, {{scale:1.08, opacity:.85, duration:.65, stagger:.12, ease:"power2.out", immediateRender:false}}, {s2 + 0.14:.3f});',
        f'tl.fromTo("#hb1", {{x:-40, opacity:0}}, {{x:0, opacity:1, duration:.28, ease:"power3.out", immediateRender:false}}, {s2 + 0.55:.3f});',
        f'tl.fromTo("#hb2", {{x:40, opacity:0}}, {{x:0, opacity:1, duration:.28, ease:"power3.out", immediateRender:false}}, {s2 + 0.72:.3f});',
        f'tl.to("#obs2", {{scale:1.08, opacity:0, filter:"blur(18px)", duration:.26, ease:"power3.in"}}, {max(s2 + 0.5, e2 - 0.26):.3f});',
    ]

    # Beat 3: Cable or 4-slot dock
    js.append(
        f'tl.fromTo("#obs3", {{opacity:0, x:780, filter:"blur(14px)"}}, {{opacity:1, x:0, filter:"blur(0px)", duration:.30, ease:"power3.out", immediateRender:false}}, {s3 - 0.08:.3f});'
    )
    if dock_mode == "cable":
        js += [
            f'tl.fromTo("#fiber-glow", {{strokeDashoffset:100}}, {{strokeDashoffset:0, duration:1.05, ease:"power2.inOut", immediateRender:false}}, {s3 + 0.26:.3f});',
            f'tl.fromTo("#cab-r", {{scale:.85, boxShadow:"0 24px 60px rgba(0,0,0,.6)"}}, {{scale:1.04, boxShadow:"0 0 70px {accent2}66, 0 24px 60px rgba(0,0,0,.7)", duration:.38, ease:"back.out(1.8)", immediateRender:false}}, {s3 + 1.05:.3f});',
        ]
    else:
        for di in range(4):
            js.append(
                f'tl.fromTo("#dslot{di}", {{y:34, opacity:0, scale:.92}}, {{y:0, opacity:1, scale:1, duration:.28, ease:"back.out(1.6)", immediateRender:false}}, {s3 + 0.16 + di * 0.28:.3f});'
            )
    js.append(
        f'tl.to("#obs3", {{x:-900, opacity:0, filter:"blur(18px)", duration:.26, ease:"power3.in"}}, {max(s3 + 0.5, e3 - 0.26):.3f});'
    )

    # Beat 4: Prompt bar + 6-tile gallery
    js += [
        f'tl.fromTo("#obs4", {{opacity:0, y:56, filter:"blur(14px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:.30, ease:"power3.out", immediateRender:false}}, {s4 - 0.08:.3f});',
        f'tl.fromTo("#prompt-clip", {{scaleX:0}}, {{scaleX:1, duration:1.10, ease:"steps(26)", immediateRender:false}}, {s4 + 0.18:.3f});',
        f'tl.fromTo("#p-badge", {{scale:.82, opacity:0}}, {{scale:1, opacity:1, duration:.26, ease:"back.out(1.8)", immediateRender:false}}, {s4 + 0.52:.3f});',
    ]
    for gi in range(min(6, len(gallery))):
        js.append(
            f'tl.fromTo("#gtile{gi}", {{y:28, opacity:0, scale:.90}}, {{y:0, opacity:1, scale:1, duration:.26, ease:"back.out(1.5)", immediateRender:false}}, {s4 + 0.42 + gi * 0.12:.3f});'
        )
    js.append(
        f'tl.to("#obs4", {{scale:.92, opacity:0, filter:"blur(16px)", duration:.24, ease:"power3.in"}}, {max(s4 + 0.5, s5 - 0.28):.3f});'
    )

    # Beat 5: Dark IG Comment + DM Auto-Reply drawer + animated cursor clicking Following
    js += [
        f'tl.fromTo("#flash", {{opacity:.42}}, {{opacity:0, duration:.20, ease:"power2.out", immediateRender:false}}, {s5:.3f});',
        f'tl.fromTo("#obs5", {{opacity:0, y:60, scale:.94}}, {{opacity:1, y:0, scale:1, duration:.32, ease:"power4.out", immediateRender:false}}, {s5 - 0.04:.3f});',
        f'tl.fromTo("#ig-cursor", {{x:150, y:260, opacity:0}}, {{x:0, y:0, opacity:1, duration:.52, ease:"power3.inOut", immediateRender:false}}, {s5 + 0.34:.3f});',
        f'tl.to("#ig-fbtn", {{scale:.88, duration:.08, ease:"power2.in"}}, {s5 + 0.88:.3f});',
        f'tl.set("#btn-follow-on", {{opacity:0}}, {s5 + 0.94:.3f});',
        f'tl.set("#btn-follow-off", {{opacity:1}}, {s5 + 0.94:.3f});',
        f'tl.to("#ig-fbtn", {{scale:1, duration:.18, ease:"back.out(2.2)"}}, {s5 + 0.96:.3f});',
        f'tl.fromTo("#ig-cmt", {{y:24, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s5 + 1.06:.3f});',
        f'tl.fromTo("#ig-dm", {{y:34, opacity:0, scale:.94}}, {{y:0, opacity:1, scale:1, duration:.34, ease:"back.out(1.7)", immediateRender:false}}, {s5 + 1.46:.3f});',
        f'tl.fromTo("#obs-cta-pill", {{y:26, opacity:0, scale:.90}}, {{y:0, opacity:1, scale:1, duration:.34, ease:"back.out(1.9)", immediateRender:false}}, {s5 + 1.68:.3f});',
    ]

    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"260px 180px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')
    js.append(f'tl.to("#obs-prog", {{scaleX:1, duration:{total_dur:.3f}, ease:"none"}}, 0);')
    # Ambient spotlight breathing + crisp diagonal sheen sweeps (zero layout/schema changes)
    js += [
        f'tl.fromTo("#obs-spot", {{opacity:.62, scale:.92, y:-20}}, {{opacity:1, scale:1.12, y:30, duration:{max(1.8, total_dur/3):.3f}, yoyo:true, repeat:2, ease:"sine.inOut"}}, 0);',
        'tl.fromTo("#osh-l", {left:"-50%"}, {left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}, 0.44);',
        'tl.fromTo("#osh-r", {left:"-50%"}, {left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}, 0.58);',
        f'tl.fromTo("#osh-card", {{left:"-50%"}}, {{left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s1+0.48:.3f});',
        f'tl.fromTo("#osh-hero", {{left:"-50%"}}, {{left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s2+0.46:.3f});',
        f'tl.fromTo("#osh-cta", {{left:"-50%"}}, {{left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s5+1.90:.3f});',
    ]

    spark_lines: list[str] = []
    for i in range(12):
        rad = 155 * (1.0 if i % 2 == 0 else 0.72)
        ang = i * 0.5236
        sx = 200 + int(rad * math.cos(ang))
        sy = 200 + int(rad * math.sin(ang))
        scol = accent if i % 2 == 0 else "#FFFFFF"
        sw = 4 if i % 2 == 0 else 2.5
        spark_lines.append(
            f'<line x1="200" y1="200" x2="{sx}" y2="{sy}" stroke="{scol}" stroke-width="{sw}" stroke-linecap="round"/>'
        )
    sparks_svg = "".join(spark_lines)

    card_rows_html = "".join(
        f'<div class="ac-row"><span>{html.escape(str(r[0]))}</span><b style="color:{accent2};">{html.escape(str(r[1]))}</b></div>'
        for r in card_rows[:3]
    )

    if dock_mode == "cable":
        dock_inner = f"""
        <div class="cable-stage">
          <div class="cab-tile" style="border-color:{html.escape(str(cable_l[2]))};box-shadow:0 0 48px {html.escape(str(cable_l[2]))}40,0 26px 58px rgba(0,0,0,.68);">
            <div class="cab-glyph" style="color:{html.escape(str(cable_l[2]))};">{html.escape(str(cable_l[0]))}</div>
            <div class="cab-lbl">{html.escape(str(cable_l[1]))}</div>
          </div>
          <svg class="fiber-svg" viewBox="0 0 260 120" preserveAspectRatio="none">
            <path d="M8,60 C86,12 174,108 252,60" stroke="rgba(255,255,255,.16)" stroke-width="10" fill="none" stroke-linecap="round"/>
            <path id="fiber-glow" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" d="M8,60 C86,12 174,108 252,60" stroke="{accent2}" stroke-width="7" fill="none" stroke-linecap="round" style="filter:drop-shadow(0 0 12px {accent2});"/>
          </svg>
          <div class="cab-tile" id="cab-r" style="border-color:{html.escape(str(cable_r[2]))};">
            <div class="cab-glyph" style="color:{html.escape(str(cable_r[2]))};">{html.escape(str(cable_r[0]))}</div>
            <div class="cab-lbl">{html.escape(str(cable_r[1]))}</div>
          </div>
        </div>
        <div class="floor-refl-wide"></div>
        """
    else:
        slots_html = "".join(
            f'<div class="dslot" id="dslot{i}">'
            f'<div class="ds-top"><span class="ds-num" style="color:{html.escape(str(d[3]))};">{html.escape(str(d[0]))}</span>'
            f'<i class="ds-led" style="background:{html.escape(str(d[3]))};box-shadow:0 0 14px {html.escape(str(d[3]))};"></i></div>'
            f'<div class="ds-name">{html.escape(str(d[1]))}</div>'
            f'<div class="ds-sub">{html.escape(str(d[2]))}</div></div>'
            for i, d in enumerate(dock_items[:4])
        )
        dock_inner = f'<div class="dock-tray"><div class="dock-hdr">MODULAR STACK · 01–04</div><div class="dock-grid">{slots_html}</div></div><div class="floor-refl-wide"></div>'

    gallery_html = "".join(
        f'<div class="gtile" id="gtile{i}" style="background:linear-gradient(155deg,{html.escape(str(g[3]))}32 0%, rgba(12,16,24,.94) 68%);border-color:{html.escape(str(g[3]))}55;">'
        f'<span class="gt-k" style="color:{html.escape(str(g[3]))};">{html.escape(str(g[0]))} · {html.escape(str(g[1]))}</span>'
        f'<b class="gt-t">{html.escape(str(g[2]))}</b></div>'
        for i, g in enumerate(gallery[:6])
    )

    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<title>{html.escape(spec["title"])}</title>
<script src="a/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Clash Display"; src: url("a/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "Inter"; src: url("a/fonts/Inter-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Instrument Serif"; src: url("a/fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; font-weight: 400; }}
@font-face {{ font-family: "JetBrains Mono"; src: url("a/fonts/JetBrainsMono-Variable.ttf") format("truetype"); font-weight: 300 800; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#04060A; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#04060A; color:#F8FAFC; font-family:"Inter", sans-serif; }}
#cam {{ position:absolute; inset:0; }}

/* Obsidian ribbed architectural wall + spotlight pool */
.obs-wall {{ position:absolute; top:0; left:0; right:0; height:1330px; background:
  radial-gradient(62% 46% at 50% 24%, {accent}26 0%, rgba(255,255,255,.085) 38%, transparent 74%),
  radial-gradient(48% 36% at 50% 72%, {accent2}1E 0%, transparent 72%),
  linear-gradient(180deg, #0B0F17 0%, #05070C 78%, #020305 100%); }}
.obs-ribs {{ position:absolute; top:0; left:0; right:0; height:1330px; background-image:
  repeating-linear-gradient(90deg, rgba(255,255,255,.042) 0px, rgba(255,255,255,.042) 1px, transparent 1px, transparent 18px, rgba(0,0,0,.44) 18px, rgba(0,0,0,.44) 24px, transparent 24px, transparent 36px);
  -webkit-mask-image:radial-gradient(ellipse 88% 72% at 50% 42%, #000 18%, transparent 100%); }}
.obs-horizon {{ position:absolute; top:1328px; left:0; right:0; height:2px; background:
  linear-gradient(90deg, transparent 0%, rgba(255,255,255,.28) 50%, transparent 100%); box-shadow:0 0 36px {accent}40; }}
.obs-spot {{ position:absolute; top:-160px; left:50%; transform:translateX(-50%); width:960px; height:1060px; pointer-events:none;
  background:radial-gradient(50% 62% at 50% 24%, {accent}2A 0%, {accent2}16 42%, transparent 72%); filter:blur(26px); mix-blend-mode:screen; }}
.obs-sheen {{ position:absolute; top:-25%; left:-50%; width:42%; height:150%; pointer-events:none; z-index:9;
  background:linear-gradient(108deg, transparent 0%, rgba(255,255,255,.16) 46%, rgba(255,255,255,.32) 52%, transparent 64%);
  transform:skewX(-18deg); }}
.obs-floor {{ position:absolute; top:1330px; left:0; right:0; bottom:0; background:
  radial-gradient(65% 58% at 50% 0%, {accent}1A 0%, rgba(255,255,255,.045) 32%, transparent 70%),
  linear-gradient(180deg, #070A11 0%, #030407 100%); }}
.grain {{ position:absolute; inset:-60px; opacity:.038; pointer-events:none; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.90' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}

.topbar {{ position:absolute; top:84px; left:64px; right:64px; display:flex; justify-content:space-between; align-items:center; z-index:20; }}
.tb-l {{ display:flex; align-items:center; gap:10px; font:600 19px/1 "JetBrains Mono", monospace; letter-spacing:.10em; color:rgba(248,250,252,.72); }}
.tb-dot {{ width:9px; height:9px; border-radius:50%; background:{accent2}; box-shadow:0 0 12px {accent2}; }}
.tb-r {{ font:600 18px/1 "JetBrains Mono", monospace; letter-spacing:.10em; color:rgba(248,250,252,.48); }}

/* Signature Top-Mounted Floating Word-Timed Captions (Zero Pill Box) */
.ocap-zone {{ position:absolute; top:154px; left:54px; right:54px; height:228px; display:flex; align-items:center; justify-content:center; z-index:30; }}
.ocap-chunk {{ position:absolute; max-width:972px; display:flex; flex-wrap:wrap; justify-content:center; align-items:center; gap:10px 22px; text-align:center; }}
.ocw {{ display:inline-block; font:600 58px/1.15 "Inter", sans-serif; letter-spacing:-.03em; color:#FFFFFF;
  text-shadow:0 10px 30px rgba(0,0,0,.65); }}
.figma-box {{ position:relative; padding:2px 18px 8px; border:2.5px solid #3B82F6; background:rgba(59,130,246,.16);
  box-shadow:0 0 36px rgba(59,130,246,.32); border-radius:2px; }}
.figma-box .ftxt {{ font:italic 400 72px/1.0 "Instrument Serif", serif; letter-spacing:-.01em; color:#FFFFFF; }}
.fh {{ position:absolute; width:10px; height:10px; background:#FFFFFF; border:2px solid #3B82F6; }}
.fh.tl {{ left:-6px; top:-6px; }} .fh.tr {{ right:-6px; top:-6px; }} .fh.bl {{ left:-6px; bottom:-6px; }} .fh.br {{ right:-6px; bottom:-6px; }}

/* Stage Scenes */
.obs-scene {{ position:absolute; left:52px; right:52px; top:398px; height:930px; display:flex; flex-direction:column; align-items:center; justify-content:center; z-index:15; }}
#obs0 {{ opacity:1; }} #obs1, #obs2, #obs3, #obs4, #obs5 {{ opacity:0; }}

/* Beat 0: Hook Clash */
.hook-eyebrow {{ font:italic 400 44px/1.1 "Instrument Serif", serif; color:rgba(248,250,252,.78); letter-spacing:.01em; margin-bottom:46px; text-align:center; }}
.clash-row {{ position:relative; width:900px; height:430px; display:flex; align-items:center; justify-content:center; gap:52px; }}
.tile3d {{ position:relative; width:300px; height:300px; border-radius:64px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:14px;
  border:2px solid rgba(255,255,255,.28); overflow:hidden; }}
.tile3d::before {{ content:""; position:absolute; inset:0; background:linear-gradient(160deg, rgba(255,255,255,.24) 0%, transparent 45%, rgba(0,0,0,.30) 100%); pointer-events:none; }}
.tile-l {{ background:linear-gradient(155deg, {tl_l["color"]}EE, #111622 92%); box-shadow:inset 0 2px 0 rgba(255,255,255,.35), 0 22px 0 rgba(0,0,0,.65), 0 42px 90px {tl_l["color"]}42; }}
.tile-r {{ background:linear-gradient(155deg, {tl_r["color"]}EE, #0D171B 92%); box-shadow:inset 0 2px 0 rgba(255,255,255,.35), 0 22px 0 rgba(0,0,0,.65), 0 42px 90px {tl_r["color"]}42; }}
.t-glyph {{ position:relative; font:700 104px/1 "Clash Display", sans-serif; color:#FFFFFF; letter-spacing:-.04em; text-shadow:0 8px 24px rgba(0,0,0,.45); }}
.t-lbl {{ position:relative; font:700 22px/1 "JetBrains Mono", monospace; letter-spacing:.18em; color:rgba(255,255,255,.88); }}
.clash-bolt {{ position:absolute; width:96px; height:96px; border-radius:50%; background:#FFFFFF; color:#04060A;
  display:flex; align-items:center; justify-content:center; font:700 34px/1 "Clash Display", sans-serif; z-index:10;
  box-shadow:0 0 60px rgba(255,255,255,.72), 0 0 110px {accent}88; opacity:0; }}
.obs-sparks {{ position:absolute; width:400px; height:400px; pointer-events:none; opacity:0; }}
.refl-row {{ position:absolute; bottom:-24px; display:flex; gap:52px; opacity:.26; transform:scaleY(-1); filter:blur(6px); pointer-events:none;
  -webkit-mask-image:linear-gradient(to bottom, rgba(0,0,0,.85), transparent 68%); }}
.refl-sq {{ width:300px; height:120px; border-radius:54px; }}

/* Beat 1: Angled 3D Pricing / GitHub Card */
.persp {{ perspective:1400px; display:flex; flex-direction:column; align-items:center; }}
.acard {{ position:relative; overflow:hidden; width:820px; padding:54px 56px; border-radius:36px; transform-style:preserve-3d;
  background:linear-gradient(155deg, rgba(24,30,44,.94), rgba(10,13,20,.96));
  border:2px solid rgba(255,255,255,.18); box-shadow:0 50px 110px rgba(0,0,0,.78), inset 0 1px 0 rgba(255,255,255,.22), 0 0 80px {accent}22; }}
.ac-k {{ font:600 19px/1 "JetBrains Mono", monospace; letter-spacing:.18em; color:{accent}; }}
.ac-t {{ margin-top:16px; font:700 56px/1.04 "Clash Display", sans-serif; color:#FFFFFF; }}
.ac-price-box {{ margin-top:34px; display:flex; align-items:baseline; gap:28px; padding-bottom:28px; border-bottom:1.5px solid rgba(255,255,255,.12); }}
.ac-old {{ position:relative; font:700 52px/1 "JetBrains Mono", monospace; color:#94A3B8; }}
.old-bar {{ position:absolute; left:-8px; right:-8px; top:52%; height:7px; border-radius:4px; background:#EF4444; transform-origin:0 50%; transform:scaleX(0); box-shadow:0 0 20px rgba(239,68,68,.75); }}
.ac-arr {{ font:700 44px/1 "Inter", sans-serif; color:rgba(255,255,255,.45); }}
.ac-new {{ font:700 104px/1 "Clash Display", sans-serif; color:{accent2}; text-shadow:0 0 46px {accent2}66; opacity:0; }}
.ac-rows {{ margin-top:26px; display:flex; flex-direction:column; gap:18px; }}
.ac-row {{ display:flex; justify-content:space-between; font:600 26px/1.2 "Inter", sans-serif; color:#CBD5E1; }}
.ac-row b {{ font-family:"JetBrains Mono", monospace; letter-spacing:.08em; }}
.ac-meta {{ margin-top:28px; padding:12px 20px; display:inline-block; border-radius:999px; background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.14);
  font:600 18px/1 "JetBrains Mono", monospace; letter-spacing:.12em; color:#94A3B8; }}
.floor-refl-card {{ width:740px; height:96px; margin-top:16px; border-radius:26px;
  background:linear-gradient(180deg, {accent}28 0%, transparent 90%); filter:blur(14px); opacity:.55; }}

/* Beat 2: Hero Tile on Pedestal */
.ped-stage {{ position:relative; width:900px; height:760px; display:flex; flex-direction:column; align-items:center; justify-content:center; }}
.pring {{ position:absolute; top:385px; border-radius:50%; border:2px solid {accent}55; pointer-events:none; opacity:0; }}
.pring.p1 {{ width:420px; height:118px; }} .pring.p2 {{ width:600px; height:166px; border-color:{accent2}44; }} .pring.p3 {{ width:780px; height:216px; border-color:rgba(255,255,255,.18); }}
.hero-cube {{ position:relative; overflow:hidden; width:340px; height:340px; border-radius:74px; z-index:5;
  background:linear-gradient(150deg, {accent}F0 0%, #10172A 62%, #070A12 100%);
  border:2.5px solid rgba(255,255,255,.32); display:flex; flex-direction:column; align-items:center; justify-content:center;
  box-shadow:inset 0 2px 0 rgba(255,255,255,.45), 0 28px 0 #0A0E17, 0 54px 120px {accent}58; }}
.hero-glyph {{ font:700 124px/1 "Clash Display", sans-serif; color:#FFFFFF; letter-spacing:-.05em; text-shadow:0 12px 30px rgba(0,0,0,.5); }}
.hero-title {{ margin-top:78px; font:700 62px/1.02 "Clash Display", sans-serif; text-align:center; color:#FFFFFF; z-index:6; }}
.hero-sub {{ margin-top:14px; font:600 21px/1 "JetBrains Mono", monospace; letter-spacing:.16em; color:{accent2}; z-index:6; }}
.hbadges {{ margin-top:34px; display:flex; gap:20px; z-index:6; }}
.hbadge {{ padding:13px 24px; border-radius:999px; background:rgba(15,23,42,.9); border:1.5px solid rgba(255,255,255,.2);
  font:600 18px/1 "JetBrains Mono", monospace; letter-spacing:.10em; color:#E2E8F0; opacity:0; }}

/* Beat 3: Dock or Fiber Cable */
.dock-tray {{ width:920px; padding:38px; border-radius:36px; background:linear-gradient(180deg, rgba(18,22,32,.95), rgba(8,10,16,.98));
  border:2px solid rgba(255,255,255,.16); box-shadow:0 44px 100px rgba(0,0,0,.78), inset 0 1px 0 rgba(255,255,255,.18); }}
.dock-hdr {{ font:600 19px/1 "JetBrains Mono", monospace; letter-spacing:.18em; color:#94A3B8; margin-bottom:28px; text-align:center; }}
.dock-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
.dslot {{ padding:32px 28px; border-radius:24px; background:rgba(255,255,255,.04); border:1.5px solid rgba(255,255,255,.14); opacity:0; }}
.ds-top {{ display:flex; justify-content:space-between; align-items:center; }}
.ds-num {{ font:700 24px/1 "JetBrains Mono", monospace; letter-spacing:.10em; }}
.ds-led {{ width:12px; height:12px; border-radius:50%; }}
.ds-name {{ margin-top:22px; font:700 40px/1.02 "Clash Display", sans-serif; color:#FFFFFF; }}
.ds-sub {{ margin-top:8px; font:500 22px/1.25 "Inter", sans-serif; color:#94A3B8; }}
.cable-stage {{ width:940px; display:flex; align-items:center; justify-content:space-between; gap:10px; }}
.cab-tile {{ width:310px; height:310px; border-radius:64px; background:linear-gradient(155deg,#192133,#090C14); border:2.5px solid;
  display:flex; flex-direction:column; align-items:center; justify-content:center; gap:16px; }}
.cab-glyph {{ font:700 84px/1 "Clash Display", sans-serif; }}
.cab-lbl {{ font:700 20px/1 "JetBrains Mono", monospace; letter-spacing:.14em; color:#E2E8F0; }}
.fiber-svg {{ width:270px; height:120px; overflow:visible; }}
.floor-refl-wide {{ width:860px; height:84px; margin-top:20px; border-radius:999px; background:radial-gradient(50% 60% at 50% 0%, {accent2}2B, transparent 80%); filter:blur(12px); }}

/* Beat 4: macOS Prompt Bar + 6-Tile Gallery */
.pbar-wrap {{ width:920px; border-radius:26px; background:rgba(13,17,26,.96); border:2px solid rgba(255,255,255,.18);
  padding:22px 26px 26px; box-shadow:0 36px 80px rgba(0,0,0,.72); }}
.pbar-top {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:18px; }}
.dots {{ display:flex; gap:9px; }} .dots i {{ width:13px; height:13px; border-radius:50%; display:block; }}
.p-badge {{ padding:8px 16px; border-radius:999px; background:{accent2}22; border:1.5px solid {accent2}88; color:{accent2};
  font:700 16px/1 "JetBrains Mono", monospace; letter-spacing:.10em; opacity:0; }}
.prompt-line {{ position:relative; padding:18px 20px; border-radius:16px; background:#06090F; border:1.5px solid rgba(255,255,255,.10); overflow:hidden; }}
#prompt-clip {{ font:500 24px/1.3 "JetBrains Mono", monospace; color:#F8FAFC; white-space:nowrap; transform-origin:0 50%; overflow:hidden; }}
.gal-grid {{ margin-top:28px; width:920px; display:grid; grid-template-columns:repeat(3, 1fr); gap:18px; }}
.gtile {{ height:186px; border-radius:24px; border:1.5px solid; padding:24px; display:flex; flex-direction:column; justify-content:space-between; opacity:0;
  box-shadow:0 22px 46px rgba(0,0,0,.52); }}
.gt-k {{ font:700 16px/1 "JetBrains Mono", monospace; letter-spacing:.10em; }}
.gt-t {{ font:700 32px/1.05 "Clash Display", sans-serif; color:#FFFFFF; }}

/* Beat 5: Dark IG Comment + DM Auto-Reply Drawer */
.ig-wrap {{ position:relative; width:860px; display:flex; flex-direction:column; align-items:center; gap:24px; }}
.ig-card {{ position:relative; width:860px; border-radius:34px; background:#0D1017; border:2px solid rgba(255,255,255,.16);
  padding:32px 34px; box-shadow:0 44px 100px rgba(0,0,0,.82), 0 0 80px {accent}22; }}
.ig-hdr {{ display:flex; justify-content:space-between; align-items:center; padding-bottom:24px; border-bottom:1.5px solid rgba(255,255,255,.10); }}
.ig-user {{ display:flex; align-items:center; gap:16px; }}
.ig-av {{ width:64px; height:64px; border-radius:50%; background:linear-gradient(135deg, {accent}, {accent2}); display:flex; align-items:center; justify-content:center;
  font:800 28px/1 "Clash Display", sans-serif; color:#04060A; border:2px solid #FFFFFF; }}
.ig-user b {{ display:block; font:700 27px/1.1 "Inter", sans-serif; color:#FFFFFF; }}
.ig-user span {{ display:block; margin-top:4px; font:500 18px/1 "Inter", sans-serif; color:#94A3B8; }}
.ig-fbtn {{ position:relative; width:176px; height:58px; border-radius:14px; overflow:hidden; }}
.fstate {{ position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font:700 22px/1 "Inter", sans-serif; border-radius:14px; }}
#btn-follow-on {{ background:#3B82F6; color:#FFFFFF; opacity:1; }}
#btn-follow-off {{ background:#1F2937; color:#E2E8F0; border:1.5px solid rgba(255,255,255,.16); opacity:0; }}
.ig-cursor {{ position:absolute; right:74px; top:56px; width:44px; height:44px; z-index:20; opacity:0; filter:drop-shadow(0 6px 14px rgba(0,0,0,.7)); }}
.ig-cmt {{ margin-top:26px; display:flex; align-items:center; gap:16px; padding:18px 22px; border-radius:20px; background:rgba(255,255,255,.05); opacity:0; }}
.ig-cmt-av {{ width:44px; height:44px; border-radius:50%; background:#334155; display:flex; align-items:center; justify-content:center; font:700 19px/1 "Inter", sans-serif; }}
.ig-cmt-txt {{ font:600 25px/1.2 "Inter", sans-serif; color:#F8FAFC; }}
.ig-cmt-txt b {{ color:{accent}; font-family:"JetBrains Mono", monospace; }}
.ig-dm {{ margin-top:20px; padding:24px; border-radius:22px; background:linear-gradient(135deg, {accent}24, {accent2}1C); border:1.5px solid {accent2}77; opacity:0; }}
.dm-top {{ display:flex; justify-content:space-between; align-items:center; font:700 17px/1 "JetBrains Mono", monospace; color:{accent2}; letter-spacing:.10em; }}
.dm-b {{ margin-top:12px; font:700 28px/1.15 "Inter", sans-serif; color:#FFFFFF; }}
.dm-link {{ margin-top:10px; font:600 20px/1.2 "JetBrains Mono", monospace; color:#93C5FD; }}
.obs-cta-pill {{ position:relative; overflow:hidden; padding:24px 52px; border-radius:999px; background:#FFFFFF; color:#04060A; opacity:0;
  font:800 38px/1 "JetBrains Mono", monospace; letter-spacing:.08em; box-shadow:0 0 60px {accent}66, 0 18px 46px rgba(0,0,0,.6); }}

.obs-prog-track {{ position:absolute; left:64px; right:64px; bottom:214px; height:5px; border-radius:999px; background:rgba(255,255,255,.12); overflow:hidden; z-index:20; }}
#obs-prog {{ width:100%; height:100%; background:linear-gradient(90deg, {accent}, {accent2}); transform-origin:0 50%; transform:scaleX(0); }}
.foot {{ position:absolute; bottom:152px; left:64px; right:64px; text-align:center; font:600 18px/1 "JetBrains Mono", monospace; letter-spacing:.14em; color:rgba(255,255,255,.32); z-index:20; }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; z-index:50; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div id="cam">
    <div class="obs-wall"></div>
    <div class="obs-spot" id="obs-spot"></div>
    <div class="obs-ribs"></div>
    <div class="obs-horizon"></div>
    <div class="obs-floor"></div>

    <div class="topbar">
      <span class="tb-l"><i class="tb-dot"></i>{html.escape(spec["topic"])}</span>
      <span class="tb-r">OBSIDIAN · 30 FPS</span>
    </div>

    <div class="ocap-zone">{caps_html}</div>

    <div class="obs-scene" id="obs0">
      <div class="hook-eyebrow">{html.escape(eyebrow)}</div>
      <div class="clash-row">
        <svg class="obs-sparks" id="obs-sparks" viewBox="0 0 400 400">{sparks_svg}</svg>
        <div class="tile3d tile-l" id="clash-l"><div class="obs-sheen" id="osh-l"></div><span class="t-glyph">{html.escape(str(tl_l["glyph"]))}</span><span class="t-lbl">{html.escape(str(tl_l["label"]))}</span></div>
        <div class="clash-bolt" id="clash-bolt">→</div>
        <div class="tile3d tile-r" id="clash-r"><div class="obs-sheen" id="osh-r"></div><span class="t-glyph">{html.escape(str(tl_r["glyph"]))}</span><span class="t-lbl">{html.escape(str(tl_r["label"]))}</span></div>
        <div class="refl-row"><div class="refl-sq" style="background:{tl_l["color"]}66;"></div><div class="refl-sq" style="background:{tl_r["color"]}66;"></div></div>
      </div>
    </div>

    <div class="obs-scene" id="obs1">
      <div class="persp">
        <div class="acard" id="ac-wrap">
          <div class="obs-sheen" id="osh-card"></div>
          <div class="ac-k">{html.escape(str(card_k))}</div>
          <div class="ac-t">{html.escape(str(card_title))}</div>
          <div class="ac-price-box">
            <span class="ac-old">{html.escape(str(card_old))}<i class="old-bar" id="old-bar"></i></span>
            <span class="ac-arr">→</span>
            <span class="ac-new" id="ac-new">{html.escape(str(card_new))}</span>
          </div>
          <div class="ac-rows">{card_rows_html}</div>
          <div class="ac-meta">{html.escape(str(card_meta))}</div>
        </div>
        <div class="floor-refl-card"></div>
      </div>
    </div>

    <div class="obs-scene" id="obs2">
      <div class="ped-stage">
        <div class="pring p1"></div><div class="pring p2"></div><div class="pring p3"></div>
        <div class="hero-cube" id="hero-cube"><div class="obs-sheen" id="osh-hero"></div><span class="hero-glyph">{html.escape(str(hero_glyph))}</span></div>
        <div class="hero-title">{html.escape(str(hero_name))}</div>
        <div class="hero-sub">{html.escape(str(hero_sub))}</div>
        <div class="hbadges"><span class="hbadge" id="hb1">{html.escape(str(hero_b1))}</span><span class="hbadge" id="hb2">{html.escape(str(hero_b2))}</span></div>
      </div>
    </div>

    <div class="obs-scene" id="obs3">{dock_inner}</div>

    <div class="obs-scene" id="obs4">
      <div class="pbar-wrap">
        <div class="pbar-top">
          <div class="dots"><i style="background:#EF4444;"></i><i style="background:#F59E0B;"></i><i style="background:#10B981;"></i></div>
          <span class="p-badge" id="p-badge">{html.escape(str(prompt_badge))}</span>
        </div>
        <div class="prompt-line"><div id="prompt-clip">&gt; {html.escape(str(prompt_txt))}</div></div>
      </div>
      <div class="gal-grid">{gallery_html}</div>
    </div>

    <div class="obs-scene" id="obs5">
      <div class="ig-wrap">
        <div class="ig-card">
          <div class="ig-hdr">
            <div class="ig-user"><div class="ig-av">N</div><div><b>@{html.escape(str(ig_handle))}</b><span>Automated DM drop · Instant</span></div></div>
            <div class="ig-fbtn" id="ig-fbtn"><span class="fstate" id="btn-follow-on">Follow</span><span class="fstate" id="btn-follow-off">Following</span></div>
          </div>
          <svg class="ig-cursor" id="ig-cursor" viewBox="0 0 36 36"><path d="M7 4 L30 16 L18 19 L14 31 Z" fill="#FFFFFF" stroke="#04060A" stroke-width="2.5" stroke-linejoin="round"/></svg>
          <div class="ig-cmt" id="ig-cmt"><div class="ig-cmt-av">U</div><div class="ig-cmt-txt">Just commented <b>{html.escape(cta_kw)}</b>!</div></div>
          <div class="ig-dm" id="ig-dm">
            <div class="dm-top"><span>DM AUTO-REPLY</span><span>SENT · 0.4s</span></div>
            <div class="dm-b">{html.escape(str(ig_dm_title))} — {html.escape(str(ig_dm_sub))}</div>
            <div class="dm-link">{html.escape(str(ig_dm_link))}</div>
          </div>
        </div>
        <div class="obs-cta-pill" id="obs-cta-pill"><div class="obs-sheen" id="osh-cta" style="background:linear-gradient(108deg,transparent 0%,rgba(59,130,246,.32) 50%,transparent 100%);"></div>COMMENT “{html.escape(cta_kw)}”</div>
      </div>
    </div>

    <div class="obs-prog-track"><div id="obs-prog"></div></div>
    <div class="foot">OPEN-REELS-ENGINE · OBSIDIAN STAGE · $0 STACK</div>
    <div class="grain" id="grain"></div>
    <div class="flash" id="flash"></div>
  </div>
  <audio id="mix" src="mix.wav" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
    (comp_dir / "index.html").write_text(page, encoding="utf-8")
    (comp_dir / "hyperframes.json").write_text(
        json.dumps({"name": spec["id"], "hyperframes": HYPERFRAMES_VERSION}, indent=2), encoding="utf-8"
    )
    return total_dur


def build_paper_roundup_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    """@reelsuniai Era 2 (#38-#45): ultra-fast cream paper Paid-to-OSS stack roundup with cursor CANCEL stamps."""
    copy_base_assets(comp_dir)
    starts, ends, total_dur = compute_timings(beat_metas)
    rd = spec.get("roundup_data") or {}
    cta_kw = spec.get("cta_keyword", "REPO").upper()
    cards = rd.get("cards") or [
        {"paid": "Higgsfield", "price": "$129/mo", "free": "Freefield", "repo": "neuregex/freefield", "stars": "2.5k", "sub": "120 open ComfyUI apps", "color": "#10B981"},
        {"paid": "ElevenLabs", "price": "$99/mo", "free": "VoiceStudio", "repo": "debpalash/VoiceStudio", "stars": "137k", "sub": "Local cloning + 646 langs", "color": "#3B82F6"},
        {"paid": "InVideo", "price": "$60/mo", "free": "MoneyPrinterTurbo", "repo": "harry0703/MoneyPrinterTurbo", "stars": "151k", "sub": "1 keyword -> full Short", "color": "#A855F7"},
        {"paid": "Opus Clip", "price": "$29/mo", "free": "SupoClip", "repo": "FujiwaraChoki/supoclip", "stars": "4.7k", "sub": "Long video -> viral Shorts", "color": "#F59E0B"},
    ]
    headline = rd.get("headline", "Stop Paying For These 4")
    subhead = rd.get("subhead", "All 4 replaced by free open-source GitHub repos.")
    total_stars = rd.get("total_stars", "295K+ ★")

    nb = len(starts)
    s_hook = starts[0]
    e_hook = ends[0]
    # Map middle beats to 4 cards cleanly (supports 5 or 6 beats!)
    c_starts = [starts[min(i + 1, nb - 2)] for i in range(4)]
    s_cta = starts[-1]

    sfx: list[tuple[str, float, float]] = [
        ("whoosh-impact.mp3", 0.04, 0.22),
        ("whoosh-fast-transition.mp3", max(0.0, c_starts[0] - 0.08), 0.16),
    ]
    for cs in c_starts:
        sfx.append(("click_002.ogg", cs + 0.56, 0.22))
        sfx.append(("select_002.ogg", cs + 0.72, 0.18))
    sfx += [
        ("whoosh-impact.mp3", max(0.0, s_cta - 0.05), 0.22),
        ("confirmation_001.ogg", s_cta + 0.42, 0.22),
    ]
    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=False)
    caps_html, js = build_captions_block(spec["beats"], beat_metas, starts, emph_class="emph-r")

    # Initial states (hook & #bc0 & #step-n0 visible at t=0 via CSS — zero conflicting duplicate tl.set!)
    js += [
        'tl.set("#pr-stack, #pr-cta, #flash", {opacity:0}, 0);',
        'tl.fromTo("#pr-tape", {y:-34, rotation:-3, opacity:1}, {y:0, rotation:-1.2, opacity:1, duration:.34, ease:"power4.out"}, 0);',
        'tl.fromTo("#pr-hl", {y:24, opacity:1}, {y:0, opacity:1, duration:.30, ease:"power3.out"}, 0.04);',
        'tl.fromTo("#pr-ghosts", {y:40, opacity:0}, {y:0, opacity:1, duration:.38, stagger:.08, ease:"back.out(1.5)", immediateRender:false}, 0.22);',
        f'tl.to("#pr-hook", {{y:-80, opacity:0, filter:"blur(14px)", duration:.24, ease:"power3.in"}}, {max(0.45, e_hook - 0.24):.3f});',
        f'tl.set("#bc0", {{opacity:0}}, {max(0.45, c_starts[0] - 0.08):.3f});',
        f'tl.set("#pr-stack", {{opacity:1}}, {max(0.45, c_starts[0] - 0.06):.3f});',
    ]

    # Animate all 4 Paid -> CANCEL -> Free OSS cards inside the stack
    cards_html: list[str] = []
    bc_html: list[str] = [f'<span class="pr-bc" id="bc0">// 00 · stop paying for these</span>']
    for i, c in enumerate(cards[:4]):
        cs = c_starts[i]
        bc_html.append(f'<span class="pr-bc" id="bc{i+1}">// 0{i+1} · {html.escape(c["paid"].lower())} → {html.escape(c["free"].lower())}</span>')
        if i > 0:
            js.append(f'tl.set("#bc{i}", {{opacity:0}}, {cs - 0.05:.3f});')
        js.append(f'tl.set("#bc{i+1}", {{opacity:1}}, {cs - 0.04:.3f});')
        cards_html.append(
            f'<div class="pr-card" id="prc{i}">'
            f'  <div class="prc-paid" id="prp{i}">'
            f'    <div class="prc-l"><span class="paid-stamp" id="pst{i}">PAID</span><b>{html.escape(c["paid"])}</b></div>'
            f'    <span class="prc-price">{html.escape(c["price"])}</span>'
            f'    <div class="cancel-btn" id="cbtn{i}">CANCEL</div>'
            f'  </div>'
            f'  <div class="prc-free" id="prf{i}" style="border-left-color:{html.escape(c["color"])};">'
            f'    <div class="pr-sheen" id="prsh{i}"></div>'
            f'    <div class="prc-fl"><span class="free-badge" style="background:{html.escape(c["color"])};">FREE · OSS</span>'
            f'    <b>{html.escape(c["free"])}</b><small>{html.escape(c["repo"])}</small></div>'
            f'    <div class="prc-fr"><span class="star-pill">★ {html.escape(c["stars"])}</span><small>{html.escape(c["sub"])}</small></div>'
            f'  </div>'
            f'</div>'
        )
        y_off = i * 246
        js += [
            f'tl.fromTo("#prc{i}", {{x:-60, opacity:0, scale:.96}}, {{x:0, opacity:1, scale:1, duration:.26, ease:"power3.out", immediateRender:false}}, {cs - 0.04:.3f});',
            f'tl.fromTo("#pst{i}", {{scale:2.1, opacity:0, rotation:-18}}, {{scale:1, opacity:1, rotation:-8, duration:.18, ease:"power4.out", immediateRender:false}}, {cs + 0.14:.3f});',
            f'tl.fromTo("#pr-cursor", {{x:600, y:{y_off + 30}, opacity:0}}, {{x:812, y:{y_off + 108}, opacity:1, duration:.30, ease:"power2.out", immediateRender:false}}, {cs + 0.24:.3f});',
            f'tl.to("#cbtn{i}", {{scale:.86, duration:.08, ease:"power2.in"}}, {cs + 0.54:.3f});',
            f'tl.to("#prp{i}", {{opacity:0, y:-20, duration:.18, ease:"power2.in"}}, {cs + 0.62:.3f});',
            f'tl.to("#pr-cursor", {{opacity:0, duration:.16}}, {cs + 0.68:.3f});',
            f'tl.fromTo("#prf{i}", {{opacity:0, y:26, scale:.96}}, {{opacity:1, y:0, scale:1, duration:.28, ease:"back.out(1.7)", immediateRender:false}}, {cs + 0.66:.3f});',
            f'tl.fromTo("#prsh{i}", {{left:"-45%"}}, {{left:"145%", duration:.85, ease:"power2.inOut", immediateRender:false}}, {cs + 0.86:.3f});',
            f'tl.set("#step-n{i}", {{opacity:0}}, {cs + 0.65:.3f});',
            f'tl.set("#step-n{i+1}", {{opacity:1}}, {cs + 0.66:.3f});',
        ]

    bc_html.append('<span class="pr-bc" id="bc5">// 05 · get all 4 links</span>')
    js += [
        f'tl.set("#bc4", {{opacity:0}}, {s_cta - 0.05:.3f});',
        f'tl.set("#bc5", {{opacity:1}}, {s_cta - 0.04:.3f});',
        f'tl.to("#pr-stack", {{scale:.92, opacity:0, filter:"blur(14px)", duration:.24, ease:"power3.in"}}, {s_cta - 0.24:.3f});',
        f'tl.set("#pr-cta", {{opacity:1}}, {s_cta - 0.04:.3f});',
        f'tl.fromTo("#flash", {{opacity:.42}}, {{opacity:0, duration:.20, ease:"power2.out", immediateRender:false}}, {s_cta:.3f});',
        f'tl.fromTo("#pr-big", {{scale:1.9, opacity:0}}, {{scale:1, opacity:1, duration:.28, ease:"power4.out", immediateRender:false}}, {s_cta + 0.08:.3f});',
        f'tl.fromTo("#pr-cta-btn", {{y:34, opacity:0, scale:.9}}, {{y:0, opacity:1, scale:1, duration:.34, ease:"back.out(1.9)", immediateRender:false}}, {s_cta + 0.36:.3f});',
        f'tl.to("#pr-prog", {{scaleX:1, duration:{total_dur:.3f}, ease:"none"}}, 0);',
    ]
    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"240px 180px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')
    # Ambient warm spotlight breathing + tape & CTA sheen sweeps (zero schema/layout breakage)
    js += [
        f'tl.fromTo("#pr-spot", {{x:-140, opacity:.55}}, {{x:200, opacity:.95, duration:{total_dur:.3f}, ease:"sine.inOut"}}, 0);',
        f'tl.to("#pr-grid", {{y:-48, duration:{total_dur:.3f}, ease:"none"}}, 0);',
        f'tl.fromTo("#pr-cta-sheen", {{left:"-45%"}}, {{left:"145%", duration:.90, ease:"power2.inOut", immediateRender:false}}, {s_cta + 0.72:.3f});',
    ]

    ghosts_html = "".join(
        f'<div class="gh-chip"><b>{html.escape(c["paid"])}</b><span>{html.escape(c["price"])}</span></div>'
        for c in cards[:4]
    )

    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<title>{html.escape(spec["title"])}</title>
<script src="a/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Clash Display"; src: url("a/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "Inter"; src: url("a/fonts/Inter-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "JetBrains Mono"; src: url("a/fonts/JetBrainsMono-Variable.ttf") format("truetype"); font-weight: 300 800; }}
@font-face {{ font-family: "Instrument Serif"; src: url("a/fonts/InstrumentSerif-Italic.ttf") format("truetype"); font-style: italic; font-weight: 400; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#F3EDE2; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#F3EDE2; color:#111318; font-family:"Inter", sans-serif; }}
.pr-bg {{ position:absolute; inset:0; background:
  radial-gradient(60% 40% at 15% 12%, rgba(245,158,11,.14), transparent 65%),
  radial-gradient(55% 45% at 88% 82%, rgba(16,185,129,.12), transparent 68%),
  linear-gradient(180deg, #F8F3EA 0%, #ECE4D6 100%); }}
.pr-grid {{ position:absolute; inset:-60px; background-image:
  linear-gradient(rgba(17,19,24,.055) 1px, transparent 1px),
  linear-gradient(90deg, rgba(17,19,24,.055) 1px, transparent 1px);
  background-size:48px 48px; }}
.pr-spot {{ position:absolute; top:-180px; left:-160px; width:760px; height:2320px; transform:rotate(16deg); pointer-events:none;
  background:linear-gradient(90deg, transparent 0%, rgba(255,250,224,.34) 48%, transparent 100%); filter:blur(28px); }}
.pr-sheen {{ position:absolute; top:-25%; left:-45%; width:36%; height:150%; pointer-events:none; z-index:6;
  background:linear-gradient(108deg, transparent 0%, rgba(255,255,255,.65) 48%, transparent 64%);
  transform:skewX(-18deg); }}
.grain {{ position:absolute; inset:-60px; opacity:.055; pointer-events:none; mix-blend-mode:multiply;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}

.pr-hdr {{ position:absolute; top:86px; left:60px; right:60px; display:flex; justify-content:space-between; align-items:center;
  padding-bottom:16px; border-bottom:2.5px solid #111318; font:700 20px/1 "JetBrains Mono", monospace; }}
.bc-wrap {{ position:relative; height:24px; width:640px; }}
.pr-bc {{ position:absolute; left:0; top:0; color:#374151; letter-spacing:.04em; white-space:nowrap; opacity:0; }}
#bc0 {{ opacity:1; }}
.hdr-right {{ display:flex; align-items:center; gap:14px; }}
.step-box {{ position:relative; width:108px; height:28px; text-align:right; color:#111318; }}
.st-n {{ position:absolute; right:0; top:0; opacity:0; }}
#step-n0 {{ opacity:1; }}
.stars-pill {{ padding:7px 14px; border-radius:6px; background:#111318; color:#FFE14D; font:700 17px/1 "JetBrains Mono", monospace; }}

.pr-hook {{ position:absolute; left:60px; right:60px; top:220px; bottom:470px; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; gap:34px; }}
.pr-tape {{ padding:14px 34px; background:#E6D8B8; border:3px solid #111318; box-shadow:8px 8px 0 #111318;
  font:800 26px/1 "JetBrains Mono", monospace; letter-spacing:.14em; color:#111318; }}
.pr-hl {{ font:700 90px/1.00 "Clash Display", sans-serif; letter-spacing:-.02em; word-spacing:.06em; color:#111318; max-width:920px; }}
.pr-sub {{ font:italic 400 44px/1.15 "Instrument Serif", serif; color:#374151; max-width:820px; }}
.pr-ghosts {{ margin-top:16px; width:900px; display:grid; grid-template-columns:1fr 1fr; gap:20px; }}
.gh-chip {{ padding:24px 28px; background:#FFFDF9; border:3px solid #111318; border-radius:16px; box-shadow:8px 8px 0 #111318;
  display:flex; justify-content:space-between; align-items:center; }}
.gh-chip b {{ font:700 32px/1 "Clash Display", sans-serif; }}
.gh-chip span {{ font:700 22px/1 "JetBrains Mono", monospace; color:#DC2626; }}

.pr-stack {{ position:absolute; left:60px; right:60px; top:200px; height:1020px; }}
.pr-card {{ position:relative; width:960px; height:216px; margin-bottom:30px; opacity:0; }}
.prc-paid, .prc-free {{ position:absolute; inset:0; border-radius:20px; border:3.5px solid #111318; background:#FFFDF9;
  box-shadow:10px 10px 0 #111318; padding:28px 34px; display:flex; align-items:center; justify-content:space-between; }}
.prc-l {{ display:flex; align-items:center; gap:22px; }}
.paid-stamp {{ padding:9px 16px; border:4px solid #DC2626; color:#DC2626; font:800 22px/1 "JetBrains Mono", monospace; border-radius:6px; opacity:0; }}
.prc-l b {{ font:700 46px/1 "Clash Display", sans-serif; color:#111318; }}
.prc-price {{ font:700 30px/1 "JetBrains Mono", monospace; color:#DC2626; text-decoration:line-through; }}
.cancel-btn {{ padding:14px 26px; border-radius:12px; background:#DC2626; color:#FFFFFF; border:3px solid #111318;
  font:800 22px/1 "JetBrains Mono", monospace; letter-spacing:.08em; }}
.prc-free {{ opacity:0; border-left-width:14px; background:#FFFFFF; overflow:hidden; }}
.prc-fl b {{ display:block; font:700 42px/1.05 "Clash Display", sans-serif; color:#111318; margin-top:8px; }}
.prc-fl small {{ display:block; font:600 18px/1.2 "JetBrains Mono", monospace; color:#4B5563; margin-top:6px; }}
.free-badge {{ display:inline-block; padding:6px 14px; border-radius:6px; color:#FFFFFF; font:800 16px/1 "JetBrains Mono", monospace; letter-spacing:.10em; }}
.prc-fr {{ text-align:right; }}
.star-pill {{ display:inline-block; padding:10px 18px; border-radius:999px; background:#111318; color:#FFE14D; font:800 24px/1 "JetBrains Mono", monospace; }}
.prc-fr small {{ display:block; margin-top:10px; font:600 20px/1.2 "Inter", sans-serif; color:#374151; max-width:290px; }}
#pr-cursor {{ position:absolute; left:0; top:0; width:46px; height:46px; z-index:30; opacity:0; pointer-events:none; filter:drop-shadow(0 6px 10px rgba(0,0,0,.35)); }}

.pr-cta {{ position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; padding-bottom:140px; text-align:center; gap:26px; opacity:0; }}
.pr-old {{ font:700 42px/1 "JetBrains Mono", monospace; color:#DC2626; text-decoration:line-through; }}
.pr-big {{ font:700 148px/0.92 "Clash Display", sans-serif; color:#111318; text-shadow:10px 10px 0 #FFE14D; }}
.pr-cta-sub {{ font:600 32px/1.25 "Inter", sans-serif; color:#374151; max-width:820px; }}
.pr-cta-btn {{ position:relative; overflow:hidden; margin-top:16px; padding:26px 54px; border-radius:999px; background:#111318; color:#FFE14D; border:4px solid #111318;
  font:800 40px/1 "JetBrains Mono", monospace; letter-spacing:.08em; box-shadow:0 14px 0 #10B981; }}

.pr-prog-track {{ position:absolute; left:60px; right:60px; bottom:438px; height:6px; border-radius:999px; background:rgba(17,19,24,.14); overflow:hidden; }}
#pr-prog {{ width:100%; height:100%; background:#111318; transform-origin:0 50%; transform:scaleX(0); }}
.cap-zone {{ position:absolute; left:54px; right:54px; bottom:240px; height:172px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:960px; padding:18px 34px; border-radius:18px; background:#111318; border:3px solid #111318;
  text-align:center; font:700 42px/1.22 "Inter", sans-serif; color:#E5E7EB; box-shadow:8px 8px 0 rgba(16,185,129,.85); }}
.cw {{ display:inline-block; margin:0 6px; }} .cw.emph-r {{ color:#FFE14D; font-weight:800; }}
.foot {{ position:absolute; bottom:158px; left:60px; right:60px; text-align:center; font:700 18px/1 "JetBrains Mono", monospace; letter-spacing:.14em; color:#6B7280; }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; z-index:40; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div class="pr-bg"></div><div class="pr-grid" id="pr-grid"></div><div class="pr-spot" id="pr-spot"></div>
  <div class="pr-hdr">
    <div class="bc-wrap">{"".join(bc_html)}</div>
    <div class="hdr-right">
      <div class="step-box"><span class="st-n" id="step-n0">0/4</span><span class="st-n" id="step-n1">1/4</span><span class="st-n" id="step-n2">2/4</span><span class="st-n" id="step-n3">3/4</span><span class="st-n" id="step-n4">4/4</span></div>
      <span class="stars-pill">{html.escape(total_stars)}</span>
    </div>
  </div>
  <div class="pr-hook" id="pr-hook">
    <div class="pr-tape" id="pr-tape">STOP PAYING FOR THESE</div>
    <div class="pr-hl" id="pr-hl">{html.escape(headline)}</div>
    <div class="pr-sub">{html.escape(subhead)}</div>
    <div class="pr-ghosts" id="pr-ghosts">{ghosts_html}</div>
  </div>
  <div class="pr-stack" id="pr-stack">
    {"".join(cards_html)}
    <svg id="pr-cursor" viewBox="0 0 36 36"><path d="M7 4 L30 16 L18 19 L14 31 Z" fill="#111318" stroke="#FFFFFF" stroke-width="2.5" stroke-linejoin="round"/></svg>
  </div>
  <div class="pr-cta" id="pr-cta">
    <div class="pr-old">{html.escape(rd.get("old_total", "$317 / MONTH"))}</div>
    <div class="pr-big" id="pr-big">$0 OSS</div>
    <div class="pr-cta-sub">{html.escape(rd.get("cta_sub", "All 4 open-source GitHub links in one reply."))}</div>
    <div class="pr-cta-btn" id="pr-cta-btn"><div class="pr-sheen" id="pr-cta-sheen" style="background:linear-gradient(108deg,transparent 0%,rgba(255,225,77,.35) 50%,transparent 100%);"></div>COMMENT “{html.escape(cta_kw)}”</div>
  </div>
  <div class="pr-prog-track"><div id="pr-prog"></div></div>
  <div class="cap-zone">{caps_html}</div>
  <div class="foot">OPEN-REELS-ENGINE · PAPER ROUNDUP · 30 FPS</div>
  <div class="grain" id="grain"></div>
  <div class="flash" id="flash"></div>
  <audio id="mix" src="mix.wav" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
    (comp_dir / "index.html").write_text(page, encoding="utf-8")
    (comp_dir / "hyperframes.json").write_text(
        json.dumps({"name": spec["id"], "hyperframes": HYPERFRAMES_VERSION}, indent=2), encoding="utf-8"
    )
    return total_dur


def _story_svg_backdrop(scene: str, light: str, uid: int = 0) -> str:
    """Layered illustrated SVG world (sky + clouds + horizon haze + midground prop + foreground)."""
    pal = {
        "day":    ("#3e7fd2", "#8fb7e8", "#b8d0ec", "#6fa66a", "#4e8050", "#2f5734", "#f8f4e3"),
        "golden": ("#4d4776", "#d48973", "#ffc47c", "#7f6356", "#59434d", "#342736", "#ffcf9e"),
        "midnight": ("#0d152c", "#1e2c52", "#32467a", "#263656", "#1a2540", "#10182b", "#eef4ff"),
        "alert":  ("#2a0f18", "#66202e", "#a83c38", "#5b2f35", "#3c1d24", "#241016", "#ffd38a"),
    }.get(light, ("#3e7fd2", "#8fb7e8", "#b8d0ec", "#6fa66a", "#4e8050", "#2f5734", "#f8f4e3"))
    sky_top, sky_mid, sky_hor, hill_far, hill_mid, fg_col, sun_col = pal
    sky_id = f"sgSky_{uid}"
    ocean_id = f"sgOcean_{uid}"
    # Atmospheric prop silhouettes per scene (positioned above hill_mid/fg_col so clearly visible)
    props = {
        "bridge": """
          <path d="M-40 1090 Q540 1065 1120 1090 L1120 1940 L-40 1940 Z" fill="#35689e" opacity="0.90"/>
          <path d="M0 1165 Q270 1148 540 1165 T1080 1165" fill="none" stroke="#b8d9f8" stroke-width="5" opacity="0.50"/>
          <rect x="92" y="810" width="48" height="310" rx="6" fill="#5e524c" stroke="#241726" stroke-width="6"/>
          <rect x="940" y="810" width="48" height="310" rx="6" fill="#5e524c" stroke="#241726" stroke-width="6"/>
          <path d="M116 822 Q540 1045 964 822" fill="none" stroke="#2b262d" stroke-width="10"/>
          <line x1="230" y1="882" x2="230" y2="1032" stroke="#2b262d" stroke-width="5"/>
          <line x1="380" y1="926" x2="380" y2="1032" stroke="#2b262d" stroke-width="5"/>
          <line x1="540" y1="940" x2="540" y2="1032" stroke="#2b262d" stroke-width="5"/>
          <line x1="700" y1="926" x2="700" y2="1032" stroke="#2b262d" stroke-width="5"/>
          <line x1="850" y1="882" x2="850" y2="1032" stroke="#2b262d" stroke-width="5"/>
          <rect x="-20" y="1024" width="1120" height="38" fill="#c49456" stroke="#241726" stroke-width="6"/>
        """,
        "city": """
          <rect x="60" y="720" width="150" height="530" fill="#6f7e99" stroke="#241726" stroke-width="6"/>
          <rect x="235" y="590" width="170" height="660" fill="#5a6882" stroke="#241726" stroke-width="6"/>
          <rect x="680" y="650" width="180" height="600" fill="#65738c" stroke="#241726" stroke-width="6"/>
          <rect x="880" y="770" width="160" height="480" fill="#7c8aa3" stroke="#241726" stroke-width="6"/>
          <g fill="#ffe89c" opacity="0.65">
            <rect x="275" y="640" width="26" height="34" rx="4"/><rect x="335" y="640" width="26" height="34" rx="4"/>
            <rect x="275" y="710" width="26" height="34" rx="4"/><rect x="335" y="710" width="26" height="34" rx="4"/>
            <rect x="720" y="700" width="28" height="36" rx="4"/><rect x="780" y="700" width="28" height="36" rx="4"/>
          </g>
        """,
        "lab": """
          <rect x="0" y="1090" width="1080" height="830" fill="#4f5666" stroke="#241726" stroke-width="6"/>
          <rect x="80" y="690" width="920" height="350" rx="18" fill="#dbe6f2" stroke="#241726" stroke-width="6" opacity="0.88"/>
          <g stroke="#9ab0c7" stroke-width="2" opacity="0.65">
            <line x1="80" y1="770" x2="1000" y2="770"/><line x1="80" y1="860" x2="1000" y2="860"/><line x1="80" y1="950" x2="1000" y2="950"/>
            <line x1="280" y1="690" x2="280" y2="1040"/><line x1="540" y1="690" x2="540" y2="1040"/><line x1="800" y1="690" x2="800" y2="1040"/>
          </g>
          <rect x="-20" y="1145" width="1120" height="44" fill="#d0c6b5" stroke="#241726" stroke-width="6"/>
        """,
        "ocean": f"""
          <rect x="0" y="0" width="1080" height="1920" fill="url(#{ocean_id})" opacity="0.82"/>
          <g stroke="#9ee9ff" stroke-width="3" opacity="0.22">
            <polygon points="180,0 320,0 520,1100 60,1100" fill="#84dbff" opacity="0.16"/>
            <polygon points="620,0 790,0 960,1100 500,1100" fill="#84dbff" opacity="0.14"/>
          </g>
          <circle cx="210" cy="480" r="14" fill="none" stroke="#d8f5ff" stroke-width="4" opacity="0.5"/>
          <circle cx="830" cy="640" r="20" fill="none" stroke="#d8f5ff" stroke-width="4" opacity="0.45"/>
          <circle cx="760" cy="430" r="9" fill="none" stroke="#d8f5ff" stroke-width="3" opacity="0.45"/>
        """,
        "space": """
          <g fill="#ffffff" opacity="0.82">
            <circle cx="110" cy="240" r="3"/><circle cx="280" cy="180" r="2.2"/><circle cx="490" cy="290" r="3.2"/>
            <circle cx="760" cy="210" r="2.5"/><circle cx="940" cy="340" r="3.5"/><circle cx="160" cy="520" r="2.2"/>
            <circle cx="890" cy="560" r="2.8"/><circle cx="640" cy="420" r="2"/><circle cx="380" cy="460" r="2.5"/>
          </g>
          <circle cx="860" cy="380" r="115" fill="#d96b43" stroke="#241726" stroke-width="6"/>
          <ellipse cx="830" cy="355" rx="34" ry="18" fill="#c15532" opacity="0.65"/>
          <ellipse cx="895" cy="420" rx="22" ry="12" fill="#c15532" opacity="0.55"/>
        """,
        "vault": """
          <rect x="60" y="640" width="960" height="620" rx="24" fill="#465261" stroke="#241726" stroke-width="6"/>
          <circle cx="540" cy="950" r="210" fill="#8292a3" stroke="#241726" stroke-width="8"/>
          <circle cx="540" cy="950" r="158" fill="#5e6b78" stroke="#241726" stroke-width="6"/>
          <g stroke="#241726" stroke-width="10">
            <line x1="540" y1="795" x2="540" y2="1105"/><line x1="385" y1="950" x2="695" y2="950"/>
          </g>
          <circle cx="540" cy="950" r="34" fill="#e6b95c" stroke="#241726" stroke-width="6"/>
        """,
        "savanna": """
          <ellipse cx="200" cy="960" rx="145" ry="34" fill="#496e3b" stroke="#241726" stroke-width="5"/>
          <rect x="188" y="960" width="24" height="190" fill="#5c4033" stroke="#241726" stroke-width="5"/>
          <ellipse cx="885" cy="990" rx="125" ry="28" fill="#4f7540" stroke="#241726" stroke-width="5"/>
          <rect x="875" y="990" width="20" height="170" fill="#5c4033" stroke="#241726" stroke-width="5"/>
        """,
    }.get(scene, "")
    return f"""
    <svg class="world-svg" viewBox="0 0 1080 1920" preserveAspectRatio="xMidYMid slice">
      <defs>
        <linearGradient id="{sky_id}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="{sky_top}"/>
          <stop offset="52%" stop-color="{sky_mid}"/>
          <stop offset="100%" stop-color="{sky_hor}"/>
        </linearGradient>
        <linearGradient id="{ocean_id}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#1e6f8c"/>
          <stop offset="55%" stop-color="#0b3a55"/>
          <stop offset="100%" stop-color="#041826"/>
        </linearGradient>
      </defs>
      <rect width="1080" height="1920" fill="url(#{sky_id})"/>
      <circle cx="830" cy="310" r="95" fill="{sun_col}" opacity="0.88"/>
      <circle cx="830" cy="310" r="155" fill="{sun_col}" opacity="0.18"/>
      <g class="cloud-layer" fill="#ffffff" opacity="0.76">
        <ellipse cx="190" cy="330" rx="115" ry="42"/><ellipse cx="265" cy="315" rx="78" ry="38"/><ellipse cx="135" cy="340" rx="64" ry="28"/>
        <ellipse cx="760" cy="490" rx="135" ry="44"/><ellipse cx="845" cy="472" rx="85" ry="38"/>
      </g>
      <path d="M-80 960 Q220 820 540 910 T1160 870 L1160 1940 L-80 1940 Z" fill="{hill_far}" stroke="#241726" stroke-width="5" opacity="0.92"/>
      {props}
      <path d="M-80 1215 Q260 1165 540 1205 T1160 1180 L1160 1940 L-80 1940 Z" fill="{hill_mid}" stroke="#241726" stroke-width="6"/>
      <path d="M-80 1455 Q320 1405 680 1465 T1160 1435 L1160 1940 L-80 1940 Z" fill="{fg_col}" opacity="0.88"/>
    </svg>"""


def _story_bean_char(uid: str, expr: str = "neutral", coat: str = "#d95d4c", skin: str = "#f5d6bd", hat: str = "none", scale: float = 1.0) -> str:
    """Original plum-ink (#241726) bean-head 2D-in-3D cartoon SVG character (h/w=0.94, planted feet)."""
    ink = "#241726"
    mouth = {
        "neutral": f'<path d="M126 176 Q150 183 174 176" fill="none" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>',
        "smug":    f'<path d="M124 176 Q156 194 180 168" fill="none" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>',
        "shocked": f'<ellipse cx="150" cy="180" rx="18" ry="22" fill="#5e1f2d" stroke="{ink}" stroke-width="6"/>',
        "panic":   f'<path d="M122 184 Q150 164 178 184 Q150 198 122 184 Z" fill="#5e1f2d" stroke="{ink}" stroke-width="6"/>',
        "angry":   f'<path d="M124 186 Q150 168 176 186" fill="none" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>',
        "deadpan": f'<line x1="126" y1="178" x2="174" y2="178" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>',
        "eureka":  f'<path d="M120 168 Q150 206 180 168 Z" fill="#ffffff" stroke="{ink}" stroke-width="6"/>',
    }.get(expr, f'<line x1="128" y1="178" x2="172" y2="178" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>')
    brows = {
        "angry":   f'<path d="M108 112 L138 126" stroke="{ink}" stroke-width="7" stroke-linecap="round"/><path d="M192 112 L162 126" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>',
        "shocked": f'<path d="M108 106 Q124 94 140 106" fill="none" stroke="{ink}" stroke-width="6" stroke-linecap="round"/><path d="M160 106 Q176 94 192 106" fill="none" stroke="{ink}" stroke-width="6" stroke-linecap="round"/>',
        "panic":   f'<path d="M108 108 L138 96" stroke="{ink}" stroke-width="7" stroke-linecap="round"/><path d="M192 108 L162 96" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>',
        "smug":    f'<path d="M108 120 L138 120" stroke="{ink}" stroke-width="6" stroke-linecap="round"/><path d="M160 118 Q176 104 192 114" fill="none" stroke="{ink}" stroke-width="6" stroke-linecap="round"/>',
    }.get(expr, f'<path d="M112 118 Q126 112 138 118" fill="none" stroke="{ink}" stroke-width="5" stroke-linecap="round"/><path d="M162 118 Q174 112 188 118" fill="none" stroke="{ink}" stroke-width="5" stroke-linecap="round"/>')
    eye_r = "11" if expr in ("shocked", "panic") else "8.5"
    hat_svg = {
        "soldier":  f'<path d="M84 92 L92 32 L208 32 L216 92 Z" fill="#2c3340" stroke="{ink}" stroke-width="7"/><rect x="76" y="84" width="148" height="16" rx="6" fill="#d9a84e" stroke="{ink}" stroke-width="6"/>',
        "engineer": f'<path d="M74 96 C74 42 226 42 226 96 Z" fill="#f5c443" stroke="{ink}" stroke-width="7"/><rect x="64" y="88" width="172" height="16" rx="8" fill="#e0a922" stroke="{ink}" stroke-width="6"/>',
        "scientist": f'<path d="M80 94 C78 36 168 20 218 82 Z" fill="#5e4b3c" stroke="{ink}" stroke-width="6"/>',
        "founder":  f'<path d="M82 90 Q150 40 218 90 Q190 74 150 78 Q110 74 82 90 Z" fill="#3a2f2d" stroke="{ink}" stroke-width="6"/>',
        "explorer": f'<ellipse cx="150" cy="88" rx="92" ry="16" fill="#c79e61" stroke="{ink}" stroke-width="6"/><path d="M98 86 C100 44 200 44 202 86 Z" fill="#b3884d" stroke="{ink}" stroke-width="6"/>',
    }.get(hat, "")
    return f"""
    <svg id="{uid}" class="bean-char" viewBox="0 0 300 460" style="transform:scale({scale:.3f})">
      <ellipse cx="150" cy="436" rx="74" ry="16" fill="rgba(24,18,30,0.42)"/>
      <!-- Stick legs planted -->
      <line x1="126" y1="322" x2="116" y2="424" stroke="{ink}" stroke-width="14" stroke-linecap="round"/>
      <line x1="174" y1="322" x2="184" y2="424" stroke="{ink}" stroke-width="14" stroke-linecap="round"/>
      <ellipse cx="106" cy="428" rx="22" ry="10" fill="{ink}"/>
      <ellipse cx="194" cy="428" rx="22" ry="10" fill="{ink}"/>
      <!-- Torso / coat -->
      <path d="M98 228 Q150 214 202 228 L212 332 Q150 348 88 332 Z" fill="{coat}" stroke="{ink}" stroke-width="8" stroke-linejoin="round"/>
      <path d="M142 226 L150 264 L158 226" fill="#ffffff" stroke="{ink}" stroke-width="4" opacity="0.88"/>
      <!-- Arms -->
      <path class="arm-l" d="M100 244 Q62 280 70 326" fill="none" stroke="{ink}" stroke-width="13" stroke-linecap="round"/>
      <circle cx="70" cy="328" r="11" fill="{ink}"/>
      <path class="arm-r" d="M200 244 Q244 274 238 318" fill="none" stroke="{ink}" stroke-width="13" stroke-linecap="round"/>
      <circle cx="238" cy="320" r="11" fill="{ink}"/>
      <!-- Bean head (h/w ~0.94, plum ink) -->
      <path d="M76 144 C76 76 224 72 224 144 C224 206 188 222 150 222 C112 222 76 206 76 144 Z" fill="{skin}" stroke="{ink}" stroke-width="8"/>
      {brows}
      <g class="eyes-g">
        <circle cx="125" cy="146" r="{eye_r}" fill="{ink}"/>
        <circle cx="175" cy="146" r="{eye_r}" fill="{ink}"/>
      </g>
      <g class="mouth-g">{mouth}</g>
      {hat_svg}
    </svg>"""


def _story_cutaway_svg(kind: str) -> str:
    """Clean animated blueprint/X-ray icon diagram for the mechanism cutaway card."""
    return {
        "resonance": """<svg viewBox="0 0 260 110"><path d="M10 60 Q45 12 80 60 T150 60 T220 60 L250 60" fill="none" stroke="#63e6ff" stroke-width="6" stroke-linecap="round"/><path d="M10 60 Q45 96 80 60 T150 60 T220 60" fill="none" stroke="#ffd65a" stroke-width="3" stroke-dasharray="8 6" opacity="0.8"/></svg>""",
        "honeycomb": """<svg viewBox="0 0 260 110" fill="none" stroke="#63e6ff" stroke-width="4"><polygon points="60,25 84,12 108,25 108,52 84,65 60,52"/><polygon points="108,25 132,12 156,25 156,52 132,65 108,52"/><polygon points="84,65 108,52 132,65 132,92 108,105 84,92"/><polygon points="132,65 156,52 180,65 180,92 156,105 132,92" stroke="#ffd65a"/></svg>""",
        "orbit":     """<svg viewBox="0 0 260 110" fill="none"><ellipse cx="130" cy="58" rx="108" ry="34" stroke="#63e6ff" stroke-width="4" stroke-dasharray="9 6"/><circle cx="130" cy="58" r="22" fill="#d96b43" stroke="#ffffff" stroke-width="3"/><circle cx="222" cy="40" r="9" fill="#ffd65a"/></svg>""",
        "dopamine":  """<svg viewBox="0 0 260 110" fill="none"><polyline points="14,88 64,74 106,80 150,24 198,64 246,16" stroke="#ffd65a" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/><circle cx="150" cy="24" r="9" fill="#63e6ff"/><circle cx="246" cy="16" r="9" fill="#ff6b6b"/></svg>""",
        "vault":     """<svg viewBox="0 0 260 110" fill="none"><rect x="78" y="42" width="104" height="58" rx="12" stroke="#63e6ff" stroke-width="5"/><path d="M98 42 V28 A32 32 0 0 1 162 28 V42" stroke="#ffd65a" stroke-width="5"/><circle cx="130" cy="70" r="10" fill="#ffd65a"/></svg>""",
        "gear":      """<svg viewBox="0 0 260 110" fill="none"><circle cx="98" cy="56" r="32" stroke="#63e6ff" stroke-width="7" stroke-dasharray="14 8"/><circle cx="164" cy="56" r="24" stroke="#ffd65a" stroke-width="7" stroke-dasharray="10 7"/></svg>""",
    }.get(kind, """<svg viewBox="0 0 260 110" fill="none"><line x1="20" y1="84" x2="240" y2="26" stroke="#63e6ff" stroke-width="6" stroke-linecap="round"/><circle cx="220" cy="31" r="10" fill="#ffd65a"/></svg>""")


def _esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


def build_story_explainer_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    """7th template: 2D-in-3D thick-ink parallax story explainer + X-ray/stat diagnostics (@tuskanderrore + Rick's Clips)."""
    esc = _esc
    copy_base_assets(comp_dir)
    starts, ends, total_dur = compute_timings(beat_metas)
    sd = spec.get("story_data") or {}
    default_scene = str(sd.get("scene", "bridge"))
    default_light = str(sd.get("light", "day"))
    hero_coat = str(sd.get("hero_coat", "#d95d4c"))
    hero_hat = str(sd.get("hero_hat", "engineer"))
    rival_coat = str(sd.get("rival_coat", "#3b6ea5"))
    rival_hat = str(sd.get("rival_hat", "none"))
    title_badge = str(sd.get("series_tag", spec.get("topic", "EXPLAINER")))

    sfx_events: list[tuple[str, float, float]] = [("whoosh-fast-transition.mp3", 0.0, 0.28)]
    beat_blocks: list[str] = []
    cap_blocks: list[str] = []
    tl_lines: list[str] = []
    n_beats = len(spec["beats"])

    for bi, (beat, meta, st, en) in enumerate(zip(spec["beats"], beat_metas, starts, ends)):
        b_scene = str(beat.get("scene") or default_scene)
        b_light = str(beat.get("light") or default_light)
        mode = str(beat.get("mode") or "normal").lower()  # normal|xray|thermal|crisis|reveal|blueprint
        expr = str(beat.get("expr") or ("shocked" if bi == 0 else "neutral"))
        tag = str(beat.get("tag") or ("HOOK" if bi == 0 else ("FIX" if "so" in beat["voiceover"].lower()[:18] else f"STEP {bi+1}")))
        stat = str(beat.get("stat") or "").strip()
        stat_label = str(beat.get("stat_label") or "").strip()
        cut_title = str(beat.get("cutaway_title") or "").strip()
        cut_sub = str(beat.get("cutaway_sub") or "").strip()
        cut_icon = str(beat.get("cutaway_icon") or "gear")
        two_chars = bool(beat.get("two_chars", False))
        rival_expr = str(beat.get("rival_expr") or "smug")
        headline = str(beat.get("headline") or "").strip()

        dur = max(0.3, en - st)
        if bi > 0:
            if mode in ("crisis", "impact"):
                sfx_events.append(("whoosh-impact.mp3", max(0.0, st - 0.04), 0.34))
            elif mode == "reveal":
                sfx_events.append(("confirmation_001.ogg", max(0.0, st + 0.05), 0.30))
            elif mode in ("xray", "thermal", "blueprint"):
                sfx_events.append(("select_002.ogg", max(0.0, st), 0.22))
            else:
                sfx_events.append(("light-pop-whoosh.mp3", max(0.0, st - 0.03), 0.20))

        # Overlay FX tint per diagnostic mode
        mode_cls = f"mode-{mode}"
        tag_color = {
            "HOOK": "#ffd65a", "BUT": "#ff6b6b", "PROBLEM": "#ff6b6b", "CRISIS": "#ff5454",
            "SO": "#63e6ff", "FIX": "#59e0a6", "X-RAY": "#63e6ff", "THERMAL": "#ff8e53",
            "REVEAL": "#ffd65a", "CALLBACK": "#ffd65a",
        }.get(tag.upper().split()[0], "#ffd65a")

        stat_html = ""
        if stat:
            stat_html = f'<div class="stat-pill" id="sp{bi}"><div class="stat-val">{esc(stat)}</div>' + (f'<div class="stat-lbl">{esc(stat_label)}</div>' if stat_label else "") + "</div>"

        cut_html = ""
        if cut_title:
            cut_cls = "cut-card centered" if not stat else "cut-card"
            cut_html = (
                f'<div class="{cut_cls}" id="cc{bi}">'
                f'<div class="cut-eyebrow">{esc(mode.upper() if mode != "normal" else "INSIDE VIEW")}</div>'
                f'<div class="cut-diag">{_story_cutaway_svg(cut_icon)}</div>'
                f'<div class="cut-title">{esc(cut_title)}</div>'
                + (f'<div class="cut-sub">{esc(cut_sub)}</div>' if cut_sub else "")
                + "</div>"
            )

        headline_html = f'<div class="beat-hl" id="hl{bi}">{esc(headline)}</div>' if headline else ""
        rival_html = _story_bean_char(f"rv{bi}", rival_expr, coat=rival_coat, hat=rival_hat, scale=0.86) if two_chars else ""

        beat_blocks.append(f"""
        <div class="sbeat {mode_cls}" id="sb{bi}" style="opacity:0;z-index:{bi+1}">
          {_story_svg_backdrop(b_scene, b_light, uid=bi)}
          <div class="diag-fx"></div>
          <div class="tag-pill" style="border-color:{tag_color};color:{tag_color}">{esc(tag)}</div>
          {headline_html}
          {stat_html}
          {cut_html}
          <div class="stage-chars {'pair' if two_chars else 'solo'}" id="ch{bi}">
            {_story_bean_char(f"hr{bi}", expr, coat=hero_coat, hat=hero_hat, scale=0.98 if not two_chars else 0.90)}
            {rival_html}
          </div>
        </div>""")

        # Word-synced safe-zone captions (~71% down, exact @tuskanderrore style)
        chunks = group_chunks(meta["words"], max_words=3, max_chars=20)
        for ci, ch in enumerate(chunks):
            c_st = st + ch[0]["start"]
            c_en = st + (chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else max(ch[-1]["end"] + 0.14, meta["duration"]))
            spans = " ".join(f'<span class="cw" id="cw{bi}_{ci}_{wi}">{esc(w["text"])}</span>' for wi, w in enumerate(ch))
            cap_blocks.append(f'<div class="scap" id="sc{bi}_{ci}" style="opacity:0">{spans}</div>')
            tl_lines.append(f'tl.set("#sc{bi}_{ci}",{{opacity:1}},{c_st:.3f});')
            tl_lines.append(f'tl.set("#sc{bi}_{ci}",{{opacity:0}},{min(total_dur, c_en):.3f});')
            for wi, w in enumerate(ch):
                ws = st + w["start"]
                we = st + max(w["end"], w["start"] + 0.08)
                tl_lines.append(f'tl.to("#cw{bi}_{ci}_{wi}",{{color:"#ffd65a",scale:1.10,duration:0.06}},{ws:.3f});')
                tl_lines.append(f'tl.to("#cw{bi}_{ci}_{wi}",{{color:"#ffffff",scale:1.0,duration:0.08}},{we:.3f});')

        # Beat visibility + continuous creeping push-in zoom (NO static holds!)
        tl_lines.append(f'tl.set("#sb{bi}",{{opacity:1}},{st:.3f});')
        tl_lines.append(f'tl.fromTo("#sb{bi} .world-svg",{{scale:1.0}},{{scale:1.075,duration:{dur:.3f},ease:"none"}},{st:.3f});')
        tl_lines.append(f'tl.fromTo("#sb{bi} .cloud-layer",{{x:0}},{{x:{-42 if bi % 2 == 0 else 42},duration:{dur:.3f},ease:"none"}},{st:.3f});')
        tl_lines.append(f'tl.fromTo("#ch{bi}",{{y:28,scale:0.92}},{{y:0,scale:1.0,duration:0.28,ease:"back.out(2.0)"}},{st:.3f});')
        # Subtle breathing motion
        tl_lines.append(f'tl.to("#hr{bi}",{{y:-6,duration:{max(0.45, dur/4):.3f},yoyo:true,repeat:{max(1, int(dur/0.9)-1)},ease:"sine.inOut"}},{st+0.25:.3f});')
        if stat:
            tl_lines.append(f'tl.fromTo("#sp{bi}",{{scale:0.45,opacity:0,y:-18}},{{scale:1,opacity:1,y:0,duration:0.30,ease:"back.out(2.3)"}},{st+0.12:.3f});')
        if cut_title:
            tl_lines.append(f'tl.fromTo("#cc{bi}",{{opacity:0,y:40,scale:0.93}},{{opacity:1,y:0,scale:1,duration:0.34,ease:"power3.out"}},{st+0.16:.3f});')
        if headline:
            tl_lines.append(f'tl.fromTo("#hl{bi}",{{opacity:0,y:22}},{{opacity:1,y:0,duration:0.26,ease:"power2.out"}},{st+0.06:.3f});')
        # Hook impact flash (immediateRender:false prevents washing out t=0!)
        if bi == 0:
            tl_lines.append('tl.set("#flash",{opacity:0},0);')
            tl_lines.append(f'tl.fromTo("#flash",{{opacity:0.86}},{{opacity:0,duration:0.20,ease:"power2.out",immediateRender:false}},{en-0.06:.3f});')
        # Crisis 7-frame decaying flip-shake on #cam
        if mode in ("crisis", "impact"):
            for fi, amp in enumerate((18, -14, 11, -8, 6, -4, 2)):
                tl_lines.append(f'tl.set("#cam",{{x:{amp},y:{int(amp*0.35)}}},{st + 0.08 + fi/30.0:.3f});')
            tl_lines.append(f'tl.set("#cam",{{x:0,y:0}},{st + 0.08 + 7/30.0:.3f});')
        # Hide previous beat right when next starts
        if bi < n_beats - 1:
            tl_lines.append(f'tl.set("#sb{bi}",{{opacity:0}},{ends[bi]:.3f});')

    # Top progress bar sweep
    tl_lines.append(f'tl.fromTo("#pfill",{{scaleX:0}},{{scaleX:1,duration:{total_dur:.3f},ease:"none"}},0);')

    out_wav = comp_dir / "a" / "mix.wav"
    build_audio_master(beat_metas, starts, sfx_events, total_dur, out_wav, dark_bed=False)

    page_html = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
@font-face {{ font-family:'SpaceGrotesk'; src:url('a/fonts/SpaceGrotesk.ttf'); font-weight:700; }}
@font-face {{ font-family:'Inter'; src:url('a/fonts/Inter-Variable.ttf'); font-weight:100 900; }}
@font-face {{ font-family:'JetBrains'; src:url('a/fonts/JetBrainsMono-Variable.ttf'); font-weight:400 800; }}
* {{ box-sizing:border-box; margin:0; padding:0; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#141824; font-family:'Inter',sans-serif; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; }}
#cam {{ position:absolute; inset:0; width:1080px; height:1920px; }}
.sbeat {{ position:absolute; inset:0; width:1080px; height:1920px; overflow:hidden; }}
.world-svg {{ position:absolute; inset:0; width:1080px; height:1920px; transform-origin:540px 1040px; }}
.diag-fx {{ position:absolute; inset:0; pointer-events:none; }}
.mode-xray .diag-fx {{ background:radial-gradient(circle at 50% 44%, rgba(20,90,130,0.42), rgba(7,22,42,0.82)); }}
.mode-thermal .diag-fx {{ background:linear-gradient(180deg, rgba(64,12,92,0.52), rgba(214,68,48,0.40) 58%, rgba(255,190,64,0.28)); mix-blend-mode:multiply; }}
.mode-blueprint .diag-fx {{ background:rgba(12,38,74,0.62); background-image:linear-gradient(rgba(99,230,255,0.14) 1px,transparent 1px),linear-gradient(90deg,rgba(99,230,255,0.14) 1px,transparent 1px); background-size:48px 48px; }}
.mode-crisis .diag-fx {{ box-shadow:inset 0 0 180px rgba(255,40,40,0.55); }}
.top-rail {{ position:absolute; top:86px; left:68px; right:68px; z-index:40; display:flex; flex-direction:column; gap:14px; }}
.series-lbl {{ font-family:'JetBrains',monospace; font-size:24px; font-weight:700; letter-spacing:3px; color:#fff; text-shadow:0 3px 10px rgba(0,0,0,0.65); text-transform:uppercase; }}
.pbar {{ width:100%; height:10px; border-radius:99px; background:rgba(24,18,30,0.48); overflow:hidden; border:2px solid rgba(255,255,255,0.35); }}
#pfill {{ width:100%; height:100%; background:#ffd65a; transform-origin:0 50%; transform:scaleX(0); }}
.tag-pill {{ position:absolute; top:168px; left:68px; z-index:20; font-family:'JetBrains',monospace; font-size:26px; font-weight:800; letter-spacing:2px; padding:12px 24px; border-radius:999px; background:rgba(24,18,30,0.82); border:3px solid #ffd65a; text-transform:uppercase; }}
.beat-hl {{ position:absolute; top:250px; left:68px; right:68px; z-index:20; font-family:'SpaceGrotesk',sans-serif; font-size:58px; line-height:1.08; font-weight:700; color:#fff; -webkit-text-stroke:9px #241726; paint-order:stroke fill; text-shadow:0 6px 0 #241726, 0 10px 24px rgba(0,0,0,0.45); }}
.stat-pill {{ position:absolute; top:384px; right:68px; z-index:24; background:#18121e; border:5px solid #ffd65a; border-radius:26px; padding:18px 30px; box-shadow:8px 8px 0 #241726; text-align:right; }}
.stat-val {{ font-family:'SpaceGrotesk',sans-serif; font-size:66px; line-height:1; color:#ffd65a; font-weight:800; }}
.stat-lbl {{ font-family:'JetBrains',monospace; font-size:20px; color:#dce6f7; margin-top:6px; letter-spacing:1px; text-transform:uppercase; }}
.cut-card {{ position:absolute; top:392px; left:68px; width:560px; z-index:22; background:rgba(13,26,44,0.92); border:4px solid #63e6ff; border-radius:26px; padding:26px; box-shadow:0 18px 42px rgba(0,0,0,0.42); }}
.cut-card.centered {{ left:130px; width:820px; text-align:center; }}
.cut-eyebrow {{ font-family:'JetBrains',monospace; font-size:20px; letter-spacing:2px; color:#63e6ff; font-weight:800; margin-bottom:10px; }}
.cut-diag svg {{ width:100%; height:130px; display:block; margin-bottom:12px; }}
.cut-title {{ font-family:'SpaceGrotesk',sans-serif; font-size:38px; line-height:1.12; color:#fff; font-weight:700; }}
.cut-sub {{ font-size:25px; line-height:1.35; color:#c8d9ee; margin-top:8px; }}
.stage-chars {{ position:absolute; left:0; right:0; bottom:565px; height:580px; z-index:16; display:flex; align-items:flex-end; justify-content:center; gap:24px; pointer-events:none; }}
.bean-char {{ width:390px; height:596px; transform-origin:50% 95%; filter:drop-shadow(0 12px 18px rgba(0,0,0,0.28)); }}
.stage-chars.pair .bean-char {{ width:340px; height:520px; }}
.scap {{ position:absolute; left:88px; right:88px; top:1405px; z-index:50; text-align:center; font-family:'SpaceGrotesk',sans-serif; font-size:62px; line-height:1.12; font-weight:800; color:#fff; -webkit-text-stroke:11px #18121e; paint-order:stroke fill; text-shadow:0 6px 18px rgba(0,0,0,0.55); }}
.cw {{ display:inline-block; margin:0 6px; }}
#flash {{ position:absolute; inset:0; background:#ffffff; opacity:0; z-index:80; pointer-events:none; }}
#vignette {{ position:absolute; inset:0; box-shadow:inset 0 0 180px rgba(10,12,20,0.34); z-index:30; pointer-events:none; }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <audio src="a/mix.wav" data-start="0" data-duration="{total_dur:.3f}"></audio>
  <div id="cam">
    {"".join(beat_blocks)}
  </div>
  <div id="vignette"></div>
  <div class="top-rail">
    <div class="series-lbl">{esc(title_badge)}</div>
    <div class="pbar"><div id="pfill"></div></div>
  </div>
  {"".join(cap_blocks)}
  <div id="flash"></div>
</div>
<script src="a/gsap.min.js"></script>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tl_lines)}
window.__timelines = {{ main: tl }};
</script>
</body></html>"""
    (comp_dir / "index.html").write_text(page_html, encoding="utf-8")
    return total_dur


def make_qa_strip(mp4_path: Path, out_jpg: Path, duration: float) -> None:
    times = [duration * p for p in (0.08, 0.25, 0.44, 0.62, 0.80, 0.93)]
    tmp_dir = out_jpg.parent / "_qa_frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for i, ts in enumerate(times):
        fp = tmp_dir / f"f{i}.png"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(fp)], check=True)
        frames.append(fp)
    inputs = []
    for fp in frames:
        inputs += ["-i", str(fp)]
    fc = (
        "[0:v]scale=360:640[v0];[1:v]scale=360:640[v1];[2:v]scale=360:640[v2];"
        "[3:v]scale=360:640[v3];[4:v]scale=360:640[v4];[5:v]scale=360:640[v5];"
        "[v0][v1][v2]hstack=inputs=3[top];[v3][v4][v5]hstack=inputs=3[bot];[top][bot]vstack=inputs=2[out]"
    )
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[out]", "-q:v", "3", str(out_jpg)], check=True)
    shutil.rmtree(tmp_dir, ignore_errors=True)


def resolve_hyperframes_cmd(final_mp4: Path) -> tuple[list[str], dict[str, str]]:
    env = os.environ.copy()
    hf = shutil.which("hyperframes")
    if hf:
        return [hf, "render", "-q", "delivery", "-o", str(final_mp4)], env
    if Path(NODE22_BIN).exists():
        env["PATH"] = f"{NODE22_BIN}:{env.get('PATH', '')}"
    return ["npx", "-y", f"hyperframes@{HYPERFRAMES_VERSION}", "render", "-q", "delivery", "-o", str(final_mp4)], env


def render_entry(
    spec: dict[str, Any],
    out_dir: Path,
    allow_download: bool = False,
    strict_clip: bool = False,
    skip_render: bool = False,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = out_dir / "audio"
    comp_dir = out_dir / "composition"
    if comp_dir.exists():
        shutil.rmtree(comp_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)

    fmt = spec["format"]
    if fmt in ("animal_3d_build", "ps2_cutscene_3d"):
        spec_3d = dict(spec)
        if not spec_3d.get("caption") and spec_3d.get("caption_lines"):
            spec_3d["caption"] = "\n".join(spec_3d["caption_lines"])
        if fmt == "animal_3d_build":
            import engine_3d_animal  # lazy import so 2D paths stay lightweight
            if skip_render:
                resolved = engine_3d_animal.resolve_spec(spec_3d)
                metas_3d, starts_3d, ends_3d, total_dur = engine_3d_animal.synthesize_or_estimate_audio(
                    resolved, out_dir, skip_tts=True
                )
                chunks_3d = engine_3d_animal.build_caption_chunks(metas_3d, starts_3d, max_words=3)
                (out_dir / "index.html").write_text(
                    engine_3d_animal.build_scene_html(resolved, starts_3d, ends_3d, total_dur, chunks_3d),
                    encoding="utf-8",
                )
                (out_dir / "spec.json").write_text(json.dumps(spec_3d, indent=2), encoding="utf-8")
                (out_dir / "caption.txt").write_text(spec_3d.get("caption", "").strip() + "\n", encoding="utf-8")
                (out_dir / "meta.json").write_text(
                    json.dumps(
                        {
                            "id": spec_3d["id"],
                            "title": spec_3d.get("title", spec_3d["id"]),
                            "format": fmt,
                            "species": resolved["species"],
                            "duration": total_dur,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                print(f"[{spec['id']}] SKIP-RENDER 3D HTML -> {out_dir / 'index.html'} (est {total_dur:.2f}s, format={fmt})")
                return out_dir / "final_reel.mp4"
            return engine_3d_animal.render_animal_3d_build(spec_3d, out_dir=out_dir, probe=False)
        else:
            import engine_3d_ps2  # lazy import so 2D paths stay lightweight
            ps2_spec = dict(spec_3d)
            for b in ps2_spec.get("beats") or []:
                if "text" not in b and "voiceover" in b:
                    b["text"] = b["voiceover"]
            engine_3d_ps2.render_ps2_cutscene(ps2_spec, out_dir=out_dir, probe=False, skip_render=skip_render)
            return out_dir / "final_reel.mp4"

    if (
        fmt == "story_explainer"
        and (spec.get("id") == "story_01_bridge_soldiers_song" or spec.get("engine") == "cartoon_3d")
        and (ROOT / "engine_3d_cartoon.py").exists()
        and (ROOT / "assets" / "three" / "three.module.js").exists()
        and (shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser") or os.environ.get("CHROME_BIN"))
        and not skip_render
    ):
        import engine_3d_cartoon
        print(f"[{spec['id']}] Dispatching story_explainer -> engine_3d_cartoon (3D WebGL2)")
        engine_3d_cartoon.run_engine(spec["id"], probe=False, render=True)
        return out_dir / "final_reel.mp4"

    voice = spec.get("voice", "storyteller")
    rate = spec.get("rate", "+8%")
    tts_engine = spec.get("tts_engine", "auto")
    style_prompt = spec.get("style_prompt")
    metas = []
    for i, b in enumerate(spec["beats"]):
        wav = audio_dir / f"beat_{i:02d}_{b['id']}.wav"
        meta = synthesize_beat(
            b["voiceover"],
            wav,
            voice=voice,
            rate=rate,
            engine=tts_engine,
            style_prompt=style_prompt,
        )
        metas.append(meta)
        print(f"[{spec['id']}] TTS[{meta.get('engine','edge')}:{meta.get('voice',voice)}] beat {i} ({b['id']}): {meta['duration']:.2f}s, {len(meta['words'])}w")

    if fmt == "clip_remix":
        clip_path = prepare_clip_asset(spec.get("clip_source") or {}, allow_download=allow_download)
        if clip_path is None:
            if strict_clip:
                raise RuntimeError(f"Clip asset unavailable for {spec['id']}")
            print(f"[{spec['id']}] WARN: clip unavailable; falling back to vox_editorial")
            total_dur = build_vox_html(spec, metas, comp_dir)
        else:
            total_dur = build_clip_remix_html(spec, metas, comp_dir, clip_path)
    elif fmt == "vox_editorial":
        total_dur = build_vox_html(spec, metas, comp_dir)
    elif fmt == "chat_drama":
        total_dur = build_chat_html(spec, metas, comp_dir)
    elif fmt == "versus_debate":
        total_dur = build_versus_html(spec, metas, comp_dir)
    elif fmt == "obsidian_stage":
        total_dur = build_obsidian_stage_html(spec, metas, comp_dir)
    elif fmt == "paper_roundup":
        total_dur = build_paper_roundup_html(spec, metas, comp_dir)
    elif fmt == "story_explainer":
        total_dur = build_story_explainer_html(spec, metas, comp_dir)
    else:
        raise SystemExit(f"Unsupported format: {fmt}")

    (out_dir / "caption.txt").write_text("\n".join(spec["caption_lines"]) + "\n", encoding="utf-8")
    (out_dir / "meta.json").write_text(json.dumps({"id": spec["id"], "title": spec["title"], "format": fmt, "duration": total_dur}, indent=2) + "\n", encoding="utf-8")
    print(f"[{spec['id']}] Wrote {comp_dir / 'index.html'} (total {total_dur:.2f}s, format={fmt})")

    final_mp4 = out_dir / "final_reel.mp4"
    if skip_render:
        return final_mp4

    cmd, env = resolve_hyperframes_cmd(final_mp4)
    print(f"[{spec['id']}] RENDER: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=comp_dir, env=env, check=True)
    make_qa_strip(final_mp4, out_dir / "qa_strip.jpg", total_dur)
    print(f"[{spec['id']}] DONE -> {final_mp4} + {out_dir / 'qa_strip.jpg'}")
    return final_mp4


def main() -> None:
    ap = argparse.ArgumentParser(description="Render a trending script from JSON queue")
    ap.add_argument("--queue", type=Path, default=ROOT / "queue" / "scripts_pack_20.json")
    ap.add_argument("--id", default=None, help="Script ID to render")
    ap.add_argument("--next", action="store_true", help="Render first pending entry")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--allow-download", action="store_true", help="Download missing clip slices with yt-dlp")
    ap.add_argument("--strict-clip", action="store_true", help="Fail instead of falling back if clip is missing")
    ap.add_argument("--skip-render", action="store_true")
    args = ap.parse_args()

    items = json.loads(args.queue.read_text(encoding="utf-8"))
    chosen = None
    if args.id:
        for it in items:
            if it["id"] == args.id:
                chosen = it
                break
        if not chosen:
            raise SystemExit(f"Script id not found: {args.id}")
    elif args.next:
        for it in items:
            if it.get("status", "pending") == "pending":
                chosen = it
                break
        if not chosen:
            raise SystemExit("No pending scripts left in queue.")
    else:
        raise SystemExit("Provide --id <id> or --next")

    render_entry(
        chosen,
        args.out.resolve(),
        allow_download=args.allow_download,
        strict_clip=args.strict_clip,
        skip_render=args.skip_render,
    )


if __name__ == "__main__":
    main()
