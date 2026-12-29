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
NODE22_BIN = "/usr/local/bin"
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

    js.append(
        'tl.fromTo("#paper-card", {y:56, rotation:-5.2, scale:.94, opacity:1}, {y:0, rotation:-2.2, scale:1, opacity:1, duration:.44, ease:"power4.out"}, 0);'
    )
    if used1:
        js.append(f'tl.fromTo("#hl0", {{scaleX:0}}, {{scaleX:1, duration:.42, ease:"power3.out", immediateRender:false}}, {s0+0.42:.3f});')
    if used2:
        js.append(f'tl.fromTo("#hl1", {{scaleX:0}}, {{scaleX:1, duration:.36, ease:"power3.out", immediateRender:false}}, {s0+0.90:.3f});')
    js += [
        f'tl.fromTo("#stamp0", {{scale:2.4, opacity:0, rotation:-18}}, {{scale:1, opacity:1, rotation:-8, duration:.24, ease:"power4.out", immediateRender:false}}, {s0+1.45:.3f});',
        f'tl.fromTo("#cam", {{x:-10, y:6}}, {{x:0, y:0, duration:.18, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, {s0+1.45:.3f});',
        f'tl.to("#sc0", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.28, ease:"power3.in"}}, {e0-0.28:.3f});',
    ]

    js += [
        f'tl.fromTo("#sc1", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.30, ease:"power3.out", immediateRender:false}}, {s1-0.08:.3f});',
        f'tl.fromTo("#rcpt", {{y:60, rotation:3}}, {{y:0, rotation:1.2, duration:.42, ease:"power3.out", immediateRender:false}}, {s1:.3f});',
    ]
    for ri in range(4):
        js.append(f'tl.fromTo("#str{ri}", {{scaleX:0}}, {{scaleX:1, duration:.26, ease:"power2.out", immediateRender:false}}, {s1+0.55+ri*0.42:.3f});')
    js += [
        f'tl.fromTo("#rcpt-badge", {{scale:1.9, opacity:0}}, {{scale:1, opacity:1, duration:.25, ease:"back.out(2)", immediateRender:false}}, {s1+2.35:.3f});',
        f'tl.to("#sc1", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.28, ease:"power3.in"}}, {e1-0.28:.3f});',
    ]

    js += [
        f'tl.fromTo("#sc2", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.30, ease:"power3.out", immediateRender:false}}, {s2-0.08:.3f});',
        f'tl.fromTo("#bar-l", {{scaleY:0}}, {{scaleY:1, duration:.52, ease:"power3.out", immediateRender:false}}, {s2+0.30:.3f});',
        f'tl.fromTo("#tag-l", {{y:20, opacity:0}}, {{y:0, opacity:1, duration:.28, immediateRender:false}}, {s2+0.62:.3f});',
        f'tl.fromTo("#bar-r", {{scaleY:0}}, {{scaleY:1, duration:.62, ease:"back.out(1.25)", immediateRender:false}}, {s2+1.45:.3f});',
        f'tl.fromTo("#tag-r", {{y:20, opacity:0}}, {{y:0, opacity:1, duration:.28, immediateRender:false}}, {s2+1.85:.3f});',
        f'tl.to("#sc2", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.28, ease:"power3.in"}}, {e2-0.28:.3f});',
    ]

    if five_beats:
        js.append(f'tl.fromTo("#sc3", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.30, ease:"power3.out", immediateRender:false}}, {s3-0.08:.3f});')
        for ni in range(min(4, len(nodes))):
            nt = s3 + 0.16 + ni * 0.80
            ang = -1.5 if ni % 2 == 0 else 1.4
            js.append(f'tl.fromTo("#node{ni}", {{y:44, opacity:0, rotation:{ang*2:.1f}, scale:.92}}, {{y:0, opacity:1, rotation:{ang:.1f}, scale:1, duration:.32, ease:"back.out(1.7)", immediateRender:false}}, {nt:.3f});')
            if ni < min(4, len(nodes)) - 1:
                js.append(f'tl.fromTo("#arr{ni}", {{strokeDashoffset:160}}, {{strokeDashoffset:0, duration:.26, ease:"power2.out", immediateRender:false}}, {nt+0.26:.3f});')
        js.append(f'tl.to("#sc3", {{scale:1.12, opacity:0, duration:.24, ease:"power3.in"}}, {e3-0.24:.3f});')

    confetti_html = []
    colors = ["#FFE14D", "#10B981", "#111318", "#D92B2B", "#3B82F6"]
    for k in range(24):
        dx = int(180 + (k % 5) * 74) * (1 if k % 2 == 0 else -1) * (0.65 + (k % 3) * 0.25)
        dy = -int(160 + (k % 4) * 100)
        rot = (k * 47) % 360
        sz = 14 + (k % 3) * 6
        confetti_html.append(f'<i class="cf" id="cf{k}" style="background:{colors[k % len(colors)]};width:{sz}px;height:{int(sz*0.65)}px;"></i>')
        js.append(f'tl.fromTo("#cf{k}", {{x:0, y:0, opacity:0, scale:.5, rotation:0}}, {{x:{dx:.0f}, y:{dy:.0f}, opacity:1, scale:1, rotation:{rot}, duration:.78, ease:"power3.out", immediateRender:false}}, {s4+0.38:.3f});')
        js.append(f'tl.to("#cf{k}", {{opacity:0, y:{dy+180:.0f}, duration:.45, ease:"power2.in"}}, {s4+1.10:.3f});')

    js += [
        f'tl.set("#sc4", {{opacity:1}}, {s4-0.05:.3f});',
        f'tl.fromTo("#flash", {{opacity:.55}}, {{opacity:0, duration:.24, ease:"power2.out", immediateRender:false}}, {s4+0.32:.3f});',
        f'tl.fromTo("#old-price", {{opacity:0, y:-20}}, {{opacity:1, y:0, duration:.22, immediateRender:false}}, {s4:.3f});',
        f'tl.fromTo("#old-strike", {{scaleX:0}}, {{scaleX:1, duration:.22, ease:"power2.out", immediateRender:false}}, {s4+0.18:.3f});',
        f'tl.fromTo("#hero-big", {{scale:2.2, opacity:0}}, {{scale:1, opacity:1, duration:.28, ease:"power4.out", immediateRender:false}}, {s4+0.32:.3f});',
        f'tl.fromTo("#cam", {{x:10, y:-8}}, {{x:0, y:0, duration:.22, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, {s4+0.32:.3f});',
        f'tl.fromTo("#cta-pill", {{y:44, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.36, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.72:.3f});',
    ]
    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"260px 180px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')

    hero_big = str(vd.get("hero_big", cta_kw))
    hero_fs = 240 if len(hero_big) <= 4 else (168 if len(hero_big) <= 6 else 124)

    rows_html = "".join(
        f'<div class="rrow"><span>{html.escape(str(r[0]))}</span><span class="pr">{html.escape(str(r[1]))}</span><i class="rstrike" id="str{i}"></i></div>'
        for i, r in enumerate(rows[:4])
    )
    nodes_html = []
    for i, nd in enumerate(nodes[:4]):
        num_cls = "nnum g" if i == len(nodes[:4]) - 1 else "nnum"
        nodes_html.append(
            f'<div class="node" id="node{i}"><div class="{num_cls}">{html.escape(str(nd[0]))}</div>'
            f'<div class="ntxt"><b>{html.escape(str(nd[1]))}</b><span>{html.escape(str(nd[2]))}</span></div></div>'
        )
        if i < len(nodes[:4]) - 1:
            nodes_html.append(
                f'<svg class="arr-svg" viewBox="0 0 120 62"><path id="arr{i}" d="M60 4 L60 54 M44 40 L60 56 L76 40" stroke="#111318" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="160" stroke-dashoffset="160"/></svg>'
            )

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
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#F4EFE6; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#F4EFE6; color:#111318; font-family:"Satoshi", sans-serif; }}
#cam {{ position:absolute; inset:0; }}
.paper-bg {{ position:absolute; inset:0; background:
  radial-gradient(circle at 20% 15%, rgba(255,225,77,.18) 0%, transparent 45%),
  radial-gradient(circle at 82% 80%, rgba(16,185,129,.12) 0%, transparent 45%),
  linear-gradient(180deg, #F7F2E9 0%, #EFE8DB 100%); }}
.grid-bg {{ position:absolute; inset:0; background-image:
  linear-gradient(rgba(17,19,24,.055) 1.5px, transparent 1.5px),
  linear-gradient(90deg, rgba(17,19,24,.055) 1.5px, transparent 1.5px);
  background-size: 56px 56px; }}
.grain {{ position:absolute; inset:-60px; opacity:.055; pointer-events:none; mix-blend-mode:multiply;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}
.topbar {{ position:absolute; top:96px; left:68px; right:68px; display:flex; justify-content:space-between; align-items:center;
  padding-bottom:18px; border-bottom:3px solid #111318; }}
.tb-l {{ font:700 24px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; color:#111318; }}
.tb-r {{ padding:9px 18px; border-radius:6px; background:#111318; color:#FFE14D; font:700 20px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; }}
.scene {{ position:absolute; left:68px; right:68px; top:190px; bottom:470px; display:flex; flex-direction:column; align-items:center; justify-content:center; }}
#sc0 {{ opacity:1; }} #sc1, #sc2, #sc3, #sc4 {{ opacity:0; }}
.news-card {{ position:relative; width:900px; background:#FFFDF9; border:4px solid #111318; padding:56px 54px 128px; box-shadow:18px 18px 0 #111318; transform:rotate(-2.2deg); }}
.news-mast {{ font:700 24px/1 "Space Grotesk", sans-serif; letter-spacing:.20em; color:#6B7280; padding-bottom:18px; border-bottom:2px solid #D6CFC2; display:flex; justify-content:space-between; }}
.news-hl {{ margin-top:38px; font:700 84px/1.03 "Clash Display", sans-serif; letter-spacing:-.035em; color:#111318; }}
.hl-wrap {{ position:relative; display:inline-block; z-index:1; padding:0 8px; }}
.hlbg {{ position:absolute; left:0; right:0; top:10px; bottom:4px; background:#FFE14D; z-index:-1; transform-origin:0 50%; transform:scaleX(0); border-radius:4px; }}
.news-sub {{ margin-top:30px; font:600 32px/1.35 "Satoshi", sans-serif; color:#374151; }}
.stamp {{ position:absolute; right:40px; bottom:32px; padding:14px 30px; border:7px solid #D92B2B; border-radius:10px; opacity:0;
  color:#D92B2B; font:800 48px/1 "Space Grotesk", sans-serif; letter-spacing:.10em; background:rgba(255,253,249,.95); }}
.rcpt {{ width:840px; background:#FFFDF8; border:3.5px solid #111318; padding:46px 50px 50px; box-shadow:16px 16px 0 #111318; }}
.rcpt-head {{ text-align:center; padding-bottom:22px; border-bottom:3px dashed #9CA3AF; }}
.rcpt-k {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.2em; color:#D92B2B; }}
.rcpt-t {{ margin-top:10px; font:700 50px/1.05 "Clash Display", sans-serif; color:#111318; }}
.rcpt-rows {{ margin-top:24px; display:flex; flex-direction:column; gap:24px; }}
.rrow {{ position:relative; display:flex; justify-content:space-between; font:700 33px/1.1 "Satoshi", sans-serif; color:#1F2937; padding:6px 4px; }}
.rrow .pr {{ font-family:"Space Grotesk", sans-serif; font-variant-numeric:tabular-nums; color:#111318; }}
.rstrike {{ position:absolute; left:-6px; right:-6px; top:50%; height:5px; background:#D92B2B; border-radius:3px; transform-origin:0 50%; transform:scaleX(0); }}
.rcpt-tot {{ margin-top:30px; padding-top:22px; border-top:4px solid #111318; display:flex; justify-content:space-between; align-items:baseline; }}
.rcpt-tot .lbl {{ font:700 26px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; color:#6B7280; }}
.rcpt-tot .val {{ font:700 62px/1 "Clash Display", sans-serif; color:#D92B2B; }}
.rcpt-badge {{ margin-top:30px; text-align:center; padding:18px 26px; border-radius:12px; background:#111318; color:#FFE14D; opacity:0;
  font:800 27px/1 "Space Grotesk", sans-serif; letter-spacing:.10em; }}
.cmp-card {{ width:900px; background:#FFFDF9; border:4px solid #111318; padding:52px 54px; box-shadow:18px 18px 0 #111318; }}
.cmp-k {{ font:700 24px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:#6B7280; }}
.cmp-t {{ margin-top:12px; font:700 58px/1.05 "Clash Display", sans-serif; color:#111318; }}
.cmp-grid {{ margin-top:44px; height:510px; display:flex; align-items:flex-end; justify-content:space-around; gap:50px; padding-bottom:20px; border-bottom:4px solid #111318; }}
.bcol {{ display:flex; flex-direction:column; align-items:center; width:330px; gap:18px; }}
.btag {{ padding:12px 20px; border-radius:10px; font:800 27px/1 "Space Grotesk", sans-serif; color:#fff; white-space:nowrap; opacity:0; }}
.btag.r {{ background:#D92B2B; }} .btag.g {{ background:#059669; }}
.bbar {{ width:230px; border:4px solid #111318; border-radius:14px 14px 0 0; transform-origin:bottom center; transform:scaleY(0); }}
.bbar.r {{ height:105px; background:repeating-linear-gradient(45deg,#D92B2B,#D92B2B 14px,#B91C1C 14px,#B91C1C 28px); }}
.bbar.g {{ height:390px; background:linear-gradient(180deg,#10B981,#047857); box-shadow:0 -10px 40px rgba(16,185,129,.25); }}
.cmp-lbls {{ margin-top:20px; display:flex; justify-content:space-around; gap:50px; }}
.blbl {{ width:330px; text-align:center; font:800 28px/1.25 "Satoshi", sans-serif; color:#111318; }}
.blbl span {{ display:block; font:600 22px/1.3 "Space Grotesk", sans-serif; color:#6B7280; margin-top:6px; }}
.flow-wrap {{ position:relative; width:900px; display:flex; flex-direction:column; align-items:center; }}
.flow-k {{ align-self:flex-start; margin-bottom:24px; padding:10px 20px; background:#FFE14D; border:3px solid #111318; font:800 24px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; box-shadow:6px 6px 0 #111318; }}
.node {{ width:860px; opacity:0; background:#FFFFFF; border:4px solid #111318; border-radius:18px; padding:26px 34px; display:flex; align-items:center; gap:26px; box-shadow:12px 12px 0 rgba(17,19,24,.9); }}
.nnum {{ width:74px; height:74px; border-radius:14px; background:#111318; color:#FFE14D; display:flex; align-items:center; justify-content:center; font:800 34px/1 "Space Grotesk", sans-serif; flex-shrink:0; }}
.nnum.g {{ background:#059669; color:#fff; }}
.ntxt b {{ display:block; font:700 40px/1.08 "Clash Display", sans-serif; color:#111318; }}
.ntxt span {{ display:block; margin-top:6px; font:600 24px/1.2 "Satoshi", sans-serif; color:#4B5563; }}
.arr-svg {{ width:120px; height:58px; margin:-2px 0; }}
.cta-wrap {{ position:relative; display:flex; flex-direction:column; align-items:center; text-align:center; gap:22px; }}
.old-p {{ position:relative; display:inline-block; opacity:0; font:700 58px/1 "Space Grotesk", sans-serif; color:#6B7280; padding:0 16px; }}
.old-s {{ position:absolute; left:0; right:0; top:50%; height:9px; background:#D92B2B; border-radius:4px; transform-origin:0 50%; transform:scaleX(0); }}
.hero-z {{ position:relative; opacity:0; font:700 {hero_fs}px/0.9 "Clash Display", sans-serif; letter-spacing:-.04em; color:#111318; text-shadow:12px 12px 0 #FFE14D; }}
.cta-sub {{ font:700 36px/1.25 "Satoshi", sans-serif; color:#374151; max-width:820px; }}
.cta-pill {{ margin-top:20px; opacity:0; padding:26px 52px; border-radius:999px; background:#111318; color:#FFE14D; border:4px solid #111318; font:800 42px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 16px 0 #059669, 0 28px 60px rgba(0,0,0,.22); }}
.cf-origin {{ position:absolute; left:50%; top:42%; width:0; height:0; pointer-events:none; }}
.cf {{ position:absolute; left:0; top:0; border-radius:3px; opacity:0; }}
.cap-zone {{ position:absolute; left:56px; right:56px; bottom:265px; height:175px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:20px; background:rgba(17,19,24,.94); border:2.5px solid #FFE14D; text-align:center; font:700 46px/1.22 "Satoshi", sans-serif; color:#E5E7EB; box-shadow:0 16px 38px rgba(0,0,0,.24); }}
.cw {{ display:inline-block; margin:0 6px; }} .cw.emph-y {{ color:#FFE14D; font-weight:800; }}
.foot {{ position:absolute; bottom:168px; left:68px; right:68px; text-align:center; font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:#6B7280; }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div id="cam">
    <div class="paper-bg"></div><div class="grid-bg"></div>
    <div class="topbar"><span class="tb-l">{html.escape(spec["topic"])}</span><span class="tb-r">30 FPS · 9:16</span></div>
    <div class="scene" id="sc0">
      <div class="news-card" id="paper-card">
        <div class="news-mast"><span>{html.escape(vd.get("masthead_l", "DAILY DISPATCH"))}</span><span>{html.escape(vd.get("masthead_r", "TRENDING · 2026"))}</span></div>
        <div class="news-hl">{"<br>".join(hl_rendered)}</div>
        <div class="news-sub">{html.escape(vd.get("news_sub", spec["title"]))}</div>
        <div class="stamp" id="stamp0">{html.escape(vd.get("stamp", "TRENDING"))}</div>
      </div>
    </div>
    <div class="scene" id="sc1">
      <div class="rcpt" id="rcpt">
        <div class="rcpt-head"><div class="rcpt-k">{html.escape(vd.get("receipt_k", "KEY BREAKDOWN"))}</div><div class="rcpt-t">{html.escape(vd.get("receipt_t", "What Changed"))}</div></div>
        <div class="rcpt-rows">{rows_html}</div>
        <div class="rcpt-tot"><span class="lbl">{html.escape(vd.get("tot_lbl", "RESULT"))}</span><span class="val">{html.escape(vd.get("tot_val", "LIVE"))}</span></div>
        <div class="rcpt-badge" id="rcpt-badge">{html.escape(vd.get("rcpt_badge", "DATA > OPINIONS"))}</div>
      </div>
    </div>
    <div class="scene" id="sc2">
      <div class="cmp-card">
        <div class="cmp-k">{html.escape(vd.get("cmp_k", "SIDE BY SIDE"))}</div>
        <div class="cmp-t">{html.escape(vd.get("cmp_t", "Old vs New"))}</div>
        <div class="cmp-grid">
          <div class="bcol"><div class="btag r" id="tag-l">{html.escape(vd.get("bar_l_tag", "OLD · 1×"))}</div><div class="bbar r" id="bar-l"></div></div>
          <div class="bcol"><div class="btag g" id="tag-r">{html.escape(vd.get("bar_r_tag", "NEW · 5×"))}</div><div class="bbar g" id="bar-r"></div></div>
        </div>
        <div class="cmp-lbls">
          <div class="blbl">{html.escape(vd.get("bar_l_lbl", "Baseline"))}<span>{html.escape(vd.get("bar_l_sub", "Slow growth"))}</span></div>
          <div class="blbl">{html.escape(vd.get("bar_r_lbl", "Breakout"))}<span>{html.escape(vd.get("bar_r_sub", "High retention"))}</span></div>
        </div>
      </div>
    </div>
    <div class="scene" id="sc3"><div class="flow-wrap"><div class="flow-k">{html.escape(vd.get("flow_k", "THE PLAYBOOK"))}</div>{"".join(nodes_html)}</div></div>
    <div class="scene" id="sc4">
      <div class="cta-wrap">
        <div class="cf-origin">{"".join(confetti_html)}</div>
        <div class="old-p" id="old-price">{html.escape(vd.get("old_price", "OLD WAY"))}<i class="old-s" id="old-strike"></i></div>
        <div class="hero-z" id="hero-big">{html.escape(hero_big)}</div>
        <div class="cta-sub">{html.escape(vd.get("cta_sub", ""))}</div>
        <div class="cta-pill" id="cta-pill">COMMENT “{html.escape(cta_kw)}”</div>
      </div>
    </div>
    <div class="cap-zone">{caps_html}</div>
    <div class="foot">OPEN-REELS-ENGINE · 30 FPS · EDITORIAL 2D</div>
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
        'tl.set("#scr1, #scr2, #scr3, #cta-layer, #stat-strip", {opacity:0}, 0);',
        'tl.set(".banner-item", {opacity:0}, 0);',
    ]
    for bi, st in enumerate(starts):
        js.append(f'tl.fromTo("#bn{bi}", {{opacity:0, y:-16}}, {{opacity:1, y:0, duration:.22, ease:"power3.out", immediateRender:false}}, {max(0.0, st-0.06):.3f});')
        if bi < 4:
            js.append(f'tl.set("#bn{bi}", {{opacity:0}}, {ends[bi]-0.04:.3f});')
    js.append('tl.fromTo("#phone", {y:120, scale:.92, opacity:1}, {y:0, scale:1, opacity:1, duration:.44, ease:"power4.out"}, 0);')
    for ni in range(len(cd["notifs"])):
        js.append(f'tl.fromTo("#ntf{ni}", {{y:32, opacity:0, scale:.95}}, {{y:0, opacity:1, scale:1, duration:.28, ease:"back.out(1.6)", immediateRender:false}}, {s0+0.26+ni*0.50:.3f});')
    js += [f'tl.set("#scr0", {{opacity:0}}, {s1-0.06:.3f});', f'tl.set("#scr1", {{opacity:1}}, {s1-0.06:.3f});']
    for mi in range(len(cd["messages"])):
        js.append(f'tl.fromTo("#m{mi}", {{y:26, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s1+0.18+mi*0.95:.3f});')
    js += [f'tl.set("#scr1", {{opacity:0}}, {s2-0.06:.3f});', f'tl.set("#scr2", {{opacity:1}}, {s2-0.06:.3f});']
    for li in range(len(cd["logs"])):
        js.append(f'tl.fromTo("#lg{li}", {{x:-18, opacity:0}}, {{x:0, opacity:1, duration:.24, ease:"power2.out", immediateRender:false}}, {s2+0.22+li*0.58:.3f});')
    js += [f'tl.set("#scr2", {{opacity:0}}, {s3-0.06:.3f});', f'tl.set("#scr3", {{opacity:1}}, {s3-0.06:.3f});']
    for ci in range(len(cd["cards"])):
        js.append(f'tl.fromTo("#ch{ci}", {{y:22, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s3+0.18+ci*0.36:.3f});')
    js += [
        f'tl.fromTo("#stat-strip", {{y:24, opacity:0}}, {{y:0, opacity:1, duration:.32, ease:"back.out(1.7)", immediateRender:false}}, {s3+0.40:.3f});',
        f'tl.set("#stat-strip", {{opacity:0}}, {e3-0.06:.3f});',
        f'tl.to("#phone", {{y:1860, duration:.26, ease:"power3.in"}}, {s4-0.28:.3f});',
        f'tl.set("#phone", {{opacity:0}}, {s4-0.01:.3f});',
        f'tl.set("#cta-layer", {{opacity:1}}, {s4-0.04:.3f});',
        f'tl.fromTo("#flash", {{opacity:.52}}, {{opacity:0, duration:.22, ease:"power2.out", immediateRender:false}}, {s4+0.02:.3f});',
        f'tl.fromTo("#cl1", {{y:46, opacity:0, filter:"blur(10px)"}}, {{y:0, opacity:1, filter:"blur(0px)", duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.04:.3f});',
        f'tl.fromTo("#cl2", {{scale:1.9, opacity:0}}, {{scale:1, opacity:1, duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.34:.3f});',
        f'tl.fromTo("#cta-btn", {{y:40, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.36, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.74:.3f});',
    ]
    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"280px 210px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')

    banners_html = "".join(f'<div class="banner-item" id="bn{i}">{html.escape(b["banner"])}</div>' for i, b in enumerate(spec["beats"]))
    notifs_html = "".join(
        f'<div class="ntf" id="ntf{i}"><div class="nic" style="background:{html.escape(n[1])};">{html.escape(n[0])}</div>'
        f'<div class="ntxt"><b>{html.escape(n[2])}</b><span>{html.escape(n[3])}</span></div></div>'
        for i, n in enumerate(cd["notifs"])
    )
    msgs_html = "".join(f'<div class="bub {html.escape(m[0])}" id="m{i}">{html.escape(m[1])}</div>' for i, m in enumerate(cd["messages"]))
    logs_html = "".join(
        f'<div class="lg" id="lg{i}"><span class="ts">{html.escape(l[0])}</span> <span class="ok">{html.escape(l[1])}</span><br>→ {html.escape(l[2])}</div>'
        for i, l in enumerate(cd["logs"])
    )
    cards_html = "".join(
        f'<div class="ch-card" id="ch{i}"><div class="ch-l"><div class="nic" style="background:{html.escape(c[1])};">{html.escape(c[0])}</div>'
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
.bg-rad {{ position:absolute; inset:0; background:radial-gradient(60% 44% at 50% 38%, rgba(16,185,129,.18) 0%, transparent 72%), radial-gradient(75% 55% at 50% 10%, rgba(59,130,246,.16) 0%, transparent 70%), linear-gradient(180deg,#0B1222 0%,#070A12 72%,#04060A 100%); }}
.bg-dots {{ position:absolute; inset:0; background-image:radial-gradient(rgba(255,255,255,.065) 1.5px, transparent 1.8px); background-size:40px 40px; -webkit-mask-image:radial-gradient(ellipse 80% 65% at 50% 45%,#000 10%,transparent 100%); }}
.grain {{ position:absolute; inset:-60px; opacity:.05; pointer-events:none; mix-blend-mode:overlay; background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}
.banner-lane {{ position:absolute; top:104px; left:68px; right:68px; height:76px; display:flex; align-items:center; justify-content:center; }}
.banner-item {{ position:absolute; padding:16px 32px; border-radius:999px; background:rgba(15,23,42,.9); border:2px solid rgba(52,211,153,.55); color:#6EE7B7; font:700 26px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; box-shadow:0 12px 30px rgba(0,0,0,.45); }}
.phone2 {{ position:absolute; left:50%; top:216px; transform:translateX(-50%); width:536px; height:1098px; border-radius:74px; padding:15px; background:linear-gradient(145deg,#4b4f56 0%,#1d2024 38%,#0e1013 100%); box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.22),inset 0 0 0 4.5px #0b0c0d,0 54px 100px rgba(0,0,0,.68); }}
.pbtn {{ position:absolute; width:6px; border-radius:3px; background:linear-gradient(180deg,#5c616a,#23262b); }}
.pbtn.mute {{ left:-5px; top:190px; height:42px; }} .pbtn.vu {{ left:-5px; top:264px; height:78px; }} .pbtn.vd {{ left:-5px; top:360px; height:78px; }} .pbtn.pwr {{ right:-5px; top:290px; height:112px; }}
.pscreen {{ position:relative; width:100%; height:100%; border-radius:60px; overflow:hidden; background:#0B0F19; }}
.island2 {{ position:absolute; top:20px; left:50%; transform:translateX(-50%); width:146px; height:38px; border-radius:20px; background:#000; z-index:40; }}
.sbar {{ position:absolute; top:22px; left:36px; right:32px; display:flex; justify-content:space-between; align-items:center; z-index:35; color:#fff; font:700 21px/1 "Inter", sans-serif; }}
.sb-icons {{ display:flex; align-items:center; gap:9px; }}
.sheen {{ position:absolute; inset:0; pointer-events:none; z-index:45; background:linear-gradient(118deg,transparent 0%,rgba(255,255,255,.065) 42%,transparent 60%); }}
.scr {{ position:absolute; inset:0; padding:88px 26px 34px; display:flex; flex-direction:column; }}
.lock-bg {{ background:radial-gradient(80% 55% at 50% 25%,rgba(52,211,153,.26),transparent 65%),linear-gradient(180deg,#111827 0%,#06090F 100%); }}
.lock-date {{ text-align:center; margin-top:24px; font:600 22px/1 "Inter", sans-serif; color:rgba(255,255,255,.78); }}
.lock-time {{ text-align:center; margin-top:6px; font:800 104px/1 "Clash Display", sans-serif; letter-spacing:-.04em; color:#fff; }}
.ntf-list {{ margin-top:40px; display:flex; flex-direction:column; gap:18px; }}
.ntf {{ background:rgba(30,41,59,.88); border:1px solid rgba(255,255,255,.14); border-radius:24px; padding:18px 20px; display:flex; align-items:center; gap:16px; }}
.nic {{ width:46px; height:46px; border-radius:12px; display:flex; align-items:center; justify-content:center; font:800 20px/1 "Inter", sans-serif; color:#fff; flex-shrink:0; }}
.ntxt b {{ display:block; font:700 21px/1.15 "Inter", sans-serif; color:#F8FAFC; }}
.ntxt span {{ display:block; margin-top:4px; font:500 17px/1.2 "Inter", sans-serif; color:#CBD5E1; }}
.chat-hdr {{ padding:8px 8px 20px; border-bottom:1px solid rgba(255,255,255,.1); display:flex; align-items:center; gap:14px; }}
.av {{ width:54px; height:54px; border-radius:50%; background:linear-gradient(135deg,#22C55E,#0EA5E9); display:flex; align-items:center; justify-content:center; font:800 24px/1 "Inter", sans-serif; }}
.chat-hdr b {{ display:block; font:700 24px/1.1 "Inter", sans-serif; }} .chat-hdr span {{ font:500 17px/1 "Inter", sans-serif; color:#34D399; }}
.chat-body {{ margin-top:30px; display:flex; flex-direction:column; gap:20px; }}
.bub {{ max-width:88%; padding:18px 22px; border-radius:24px; font:600 25px/1.3 "Inter", sans-serif; }}
.bub.in {{ align-self:flex-start; background:#1E293B; color:#F8FAFC; border-bottom-left-radius:8px; }}
.bub.out {{ align-self:flex-end; background:#059669; color:#FFFFFF; border-bottom-right-radius:8px; }}
.chat-ts {{ align-self:center; font:600 16px/1 "Inter", sans-serif; color:#64748B; margin:6px 0; }}
.ssh-hdr {{ padding:12px 18px; border-radius:16px 16px 0 0; background:#171E2E; border:1px solid rgba(255,255,255,.12); border-bottom:0; font:700 18px/1 "Space Grotesk", sans-serif; color:#94A3B8; display:flex; justify-content:space-between; }}
.ssh-box {{ flex:1; background:#060A12; border:1px solid rgba(255,255,255,.12); border-radius:0 0 18px 18px; padding:26px 20px; font-family:"Space Grotesk", monospace; font-size:21px; line-height:1.6; color:#CBD5E1; display:flex; flex-direction:column; gap:22px; }}
.lg .ts {{ color:#64748B; }} .lg .ok {{ color:#34D399; font-weight:700; }}
.st-title {{ margin-top:26px; text-align:center; font:700 42px/1.05 "Clash Display", sans-serif; color:#fff; }}
.st-sub {{ margin-top:10px; text-align:center; font:600 20px/1 "Space Grotesk", sans-serif; color:#34D399; letter-spacing:.14em; }}
.ch-list {{ margin-top:44px; display:flex; flex-direction:column; gap:22px; }}
.ch-card {{ background:#111827; border:1.5px solid rgba(52,211,153,.35); border-radius:24px; padding:24px; display:flex; align-items:center; justify-content:space-between; }}
.ch-l {{ display:flex; align-items:center; gap:16px; }} .ch-l b {{ display:block; font:700 25px/1.1 "Inter", sans-serif; }} .ch-l span {{ display:block; margin-top:4px; font:500 17px/1 "Inter", sans-serif; color:#94A3B8; }}
.pill-live {{ padding:8px 14px; border-radius:999px; background:rgba(16,185,129,.18); color:#34D399; font:700 17px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; }}
.stat-strip {{ position:absolute; top:1352px; left:68px; right:68px; display:flex; justify-content:center; gap:22px; opacity:0; }}
.st-pill {{ padding:18px 28px; border-radius:18px; background:rgba(15,23,42,.92); border:2px solid rgba(52,211,153,.45); text-align:center; min-width:210px; }}
.st-pill b {{ display:block; font:700 38px/1 "Clash Display", sans-serif; color:#34D399; }} .st-pill span {{ display:block; margin-top:6px; font:600 17px/1 "Space Grotesk", sans-serif; color:#94A3B8; letter-spacing:.12em; }}
.cta-layer {{ position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding-bottom:140px; opacity:0; }}
.cl1 {{ font:700 124px/0.96 "Clash Display", sans-serif; color:#FFFFFF; letter-spacing:-.01em; }}
.cl2 {{ font:700 128px/0.98 "Clash Display", sans-serif; color:#34D399; letter-spacing:-.01em; text-shadow:0 0 80px rgba(16,185,129,.45); }}
.cta-btn {{ margin-top:52px; padding:28px 54px; border-radius:999px; background:#FFFFFF; color:#070A12; font:800 42px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 22px 60px rgba(16,185,129,.35); }}
.cap-zone {{ position:absolute; left:56px; right:56px; bottom:255px; height:170px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:20px; background:rgba(7,10,18,.90); border:1.5px solid rgba(255,255,255,.18); text-align:center; font:700 44px/1.22 "Satoshi", sans-serif; color:#E2E8F0; }}
.cw {{ display:inline-block; margin:0 6px; }} .cw.emph-g {{ color:#34D399; font-weight:800; }}
.foot {{ position:absolute; bottom:160px; left:68px; right:68px; text-align:center; font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:rgba(255,255,255,.32); }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div class="bg-rad"></div><div class="bg-dots"></div>
  <div class="banner-lane">{banners_html}</div>
  <div class="phone2" id="phone">
    <i class="pbtn mute"></i><i class="pbtn vu"></i><i class="pbtn vd"></i><i class="pbtn pwr"></i>
    <div class="pscreen">
      <div class="sbar"><span>9:41</span><div class="sb-icons"><svg width="20" height="14" viewBox="0 0 20 14"><rect x="0" y="9" width="3.5" height="5" rx="1" fill="#fff"/><rect x="5" y="6" width="3.5" height="8" rx="1" fill="#fff"/><rect x="10" y="3" width="3.5" height="11" rx="1" fill="#fff"/><rect x="15" y="0" width="3.5" height="14" rx="1" fill="#fff"/></svg><svg width="28" height="14" viewBox="0 0 28 14"><rect x="1" y="1" width="22" height="12" rx="3.5" stroke="#fff" stroke-width="1.6" fill="none"/><rect x="3" y="3" width="18" height="8" rx="1.8" fill="#34D399"/><rect x="24.5" y="4.5" width="2.5" height="5" rx="1" fill="#fff"/></svg></div></div>
      <div class="island2"></div>
      <div class="scr lock-bg" id="scr0"><div class="lock-date">{html.escape(cd["date_lbl"])}</div><div class="lock-time">{html.escape(cd["time_lbl"])}</div><div class="ntf-list">{notifs_html}</div></div>
      <div class="scr" id="scr1"><div class="chat-hdr"><div class="av">{html.escape(cd["contact_badge"])}</div><div><b>{html.escape(cd["contact"])}</b><span>{html.escape(cd["contact_sub"])}</span></div></div><div class="chat-body"><div class="chat-ts">{html.escape(cd["chat_ts"])}</div>{msgs_html}</div></div>
      <div class="scr" id="scr2"><div class="ssh-hdr"><span>{html.escape(cd["term_hdr"])}</span><span>{html.escape(cd["term_tag"])}</span></div><div class="ssh-box">{logs_html}</div></div>
      <div class="scr" id="scr3"><div class="st-title">{html.escape(cd["card_title"])}</div><div class="st-sub">{html.escape(cd["card_sub"])}</div><div class="ch-list">{cards_html}</div></div>
      <div class="sheen"></div>
    </div>
  </div>
  <div class="stat-strip" id="stat-strip">{stats_html}</div>
  <div class="cta-layer" id="cta-layer"><div class="cl1" id="cl1">{html.escape(cd["cl1"])}</div><div class="cl2" id="cl2">{html.escape(cd["cl2"])}</div><div class="cta-btn" id="cta-btn">COMMENT “{html.escape(cta_kw)}”</div></div>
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

    sfx: list[tuple[str, float, float]] = [
        ("whoosh-impact.mp3", 0.05, 0.24),
        ("whoosh-fast-transition.mp3", max(0.0, starts[1] - 0.10), 0.18),
        ("light-pop-whoosh.mp3", starts[1] + 0.35, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, starts[2] - 0.10), 0.18),
        ("light-pop-whoosh.mp3", starts[2] + 0.35, 0.18),
        ("whoosh-fast-transition.mp3", max(0.0, starts[3] - 0.10), 0.18),
        ("light-pop-whoosh.mp3", starts[3] + 0.35, 0.18),
        ("whoosh-impact.mp3", starts[4] + 0.04, 0.26),
        ("confirmation_001.ogg", starts[4] + 0.50, 0.22),
    ]
    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=True)
    caps_html, js = build_captions_block(spec["beats"], beat_metas, starts, emph_class="emph-v")

    s0, s1, s2, s3, s4 = starts
    e0, e1, e2, e3, _ = ends

    # Intro clash card visible at t=0 (no conflicting duplicate tl.set)
    js += [
        'tl.set("#rnd0, #rnd1, #rnd2, #verdict", {opacity:0}, 0);',
        'tl.set("#flash", {opacity:0}, 0);',
        'tl.fromTo("#fc-l", {x:-160, opacity:1}, {x:0, opacity:1, duration:.36, ease:"power4.out"}, 0);',
        'tl.fromTo("#fc-r", {x:160, opacity:1}, {x:0, opacity:1, duration:.36, ease:"power4.out"}, 0);',
        'tl.fromTo("#vs-orb", {scale:2.4, opacity:0}, {scale:1, opacity:1, duration:.28, ease:"back.out(2)", immediateRender:false}, 0.24);',
        f'tl.fromTo("#cam", {{x:-10, y:8}}, {{x:0, y:0, duration:.20, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, 0.32);',
        f'tl.to("#sc-vs", {{scale:1.08, opacity:0, duration:.24, ease:"power3.in"}}, {e0-0.24:.3f});',
    ]

    rounds_html = []
    for i, rd in enumerate(vd["rounds"][:3]):
        rs = starts[i + 1]
        re_ = ends[i + 1]
        win_col = lc if rd["win"].upper() in lf["name"].upper() else rc
        rounds_html.append(
            f'<div class="rnd-card" id="rnd{i}">'
            f'<div class="rnd-k">ROUND 0{i+1} / 03</div>'
            f'<div class="rnd-t">{html.escape(rd["label"])}</div>'
            f'<div class="meter-block">'
            f'<div class="m-row"><span class="m-nm" style="color:{lc};">{html.escape(lf["name"])}</span><span class="m-val">{html.escape(str(rd["l_txt"]))}</span></div>'
            f'<div class="m-track"><div class="m-fill" id="fl{i}" style="width:{int(rd["l_val"])}%;background:linear-gradient(90deg,{lc},{lc}bb);"></div></div>'
            f'</div>'
            f'<div class="meter-block">'
            f'<div class="m-row"><span class="m-nm" style="color:{rc};">{html.escape(rt["name"])}</span><span class="m-val">{html.escape(str(rd["r_txt"]))}</span></div>'
            f'<div class="m-track"><div class="m-fill" id="fr{i}" style="width:{int(rd["r_val"])}%;background:linear-gradient(90deg,{rc},{rc}bb);"></div></div>'
            f'</div>'
            f'<div class="win-pill" id="wp{i}" style="border-color:{win_col};color:{win_col};">WINNER · {html.escape(rd["win"])}</div>'
            f'</div>'
        )
        js += [
            f'tl.fromTo("#rnd{i}", {{x:860, opacity:0, filter:"blur(14px)"}}, {{x:0, opacity:1, filter:"blur(0px)", duration:.28, ease:"power3.out", immediateRender:false}}, {rs-0.06:.3f});',
            f'tl.fromTo("#fl{i}", {{scaleX:0}}, {{scaleX:1, duration:.55, ease:"power3.out", immediateRender:false}}, {rs+0.26:.3f});',
            f'tl.fromTo("#fr{i}", {{scaleX:0}}, {{scaleX:1, duration:.55, ease:"power3.out", immediateRender:false}}, {rs+0.48:.3f});',
            f'tl.fromTo("#wp{i}", {{scale:1.7, opacity:0}}, {{scale:1, opacity:1, duration:.24, ease:"back.out(2)", immediateRender:false}}, {rs+1.15:.3f});',
            f'tl.to("#rnd{i}", {{x:-860, opacity:0, filter:"blur(14px)", duration:.24, ease:"power3.in"}}, {re_-0.24:.3f});',
        ]

    js += [
        f'tl.set("#verdict", {{opacity:1}}, {s4-0.04:.3f});',
        f'tl.fromTo("#flash", {{opacity:.55}}, {{opacity:0, duration:.24, ease:"power2.out", immediateRender:false}}, {s4+0.04:.3f});',
        f'tl.fromTo("#v-big", {{scale:2.2, opacity:0}}, {{scale:1, opacity:1, duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.12:.3f});',
        f'tl.fromTo("#cam", {{x:10, y:-6}}, {{x:0, y:0, duration:.20, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, {s4+0.12:.3f});',
        f'tl.fromTo("#v-cta", {{y:36, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.34, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.62:.3f});',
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
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#06080F; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#06080F; color:#F8FAFC; font-family:"Satoshi", sans-serif; }}
#cam {{ position:absolute; inset:0; }}
.arena-bg {{ position:absolute; inset:0; background:
  radial-gradient(55% 42% at 15% 40%, {lc}38 0%, transparent 72%),
  radial-gradient(55% 42% at 85% 40%, {rc}38 0%, transparent 72%),
  linear-gradient(180deg, #0D111C 0%, #06080F 70%, #030408 100%); }}
.arena-grid {{ position:absolute; inset:0; background-image:
  linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px),
  linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px);
  background-size: 54px 54px; }}
.grain {{ position:absolute; inset:-60px; opacity:.05; pointer-events:none; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}
.topbar {{ position:absolute; top:96px; left:68px; right:68px; display:flex; justify-content:space-between; align-items:center; padding-bottom:18px; border-bottom:2px solid rgba(255,255,255,.16); }}
.tb-l {{ font:700 23px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; color:#F8FAFC; }}
.tb-r {{ padding:9px 18px; border-radius:999px; background:{lc}; color:#06080F; font:800 18px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; }}

.scene {{ position:absolute; left:64px; right:64px; top:200px; bottom:470px; display:flex; align-items:center; justify-content:center; }}
.vs-wrap {{ width:100%; display:flex; flex-direction:column; align-items:center; gap:34px; position:relative; }}
.fcard {{ width:900px; padding:48px 50px; border-radius:30px; background:rgba(15,23,42,.90); border:3px solid;
  display:flex; align-items:center; gap:34px; box-shadow:0 30px 70px rgba(0,0,0,.6); }}
.fbadge {{ width:126px; height:126px; border-radius:26px; display:flex; align-items:center; justify-content:center;
  font:800 72px/1 "Clash Display", sans-serif; color:#06080F; flex-shrink:0; }}
.finfo b {{ display:block; font:700 62px/1.02 "Clash Display", sans-serif; color:#FFFFFF; }}
.finfo span {{ display:block; margin-top:10px; font:600 26px/1.2 "Space Grotesk", sans-serif; color:#CBD5E1; letter-spacing:.06em; }}
.vs-orb {{ width:122px; height:122px; border-radius:50%; background:#FFFFFF; color:#06080F; border:6px solid #06080F;
  display:flex; align-items:center; justify-content:center; font:800 46px/1 "Clash Display", sans-serif;
  box-shadow:0 0 60px rgba(255,255,255,.45); z-index:10; margin:-18px 0; opacity:0; }}

.rnd-card {{ position:absolute; width:900px; opacity:0; padding:52px 54px; border-radius:32px;
  background:rgba(15,23,42,.92); border:2.5px solid rgba(255,255,255,.18); box-shadow:0 36px 80px rgba(0,0,0,.68); }}
.rnd-k {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.2em; color:#94A3B8; }}
.rnd-t {{ margin-top:14px; font:700 64px/1.04 "Clash Display", sans-serif; color:#FFFFFF; margin-bottom:46px; }}
.meter-block {{ margin-bottom:36px; }}
.m-row {{ display:flex; justify-content:space-between; align-items:baseline; margin-bottom:14px; }}
.m-nm {{ font:800 28px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; }}
.m-val {{ font:700 54px/1 "Clash Display", sans-serif; color:#FFFFFF; font-variant-numeric:tabular-nums; }}
.m-track {{ width:100%; height:44px; border-radius:999px; background:rgba(255,255,255,.10); overflow:hidden; border:2px solid rgba(255,255,255,.12); }}
.m-fill {{ height:100%; border-radius:999px; transform-origin:0 50%; transform:scaleX(0); }}
.win-pill {{ margin-top:34px; display:inline-block; padding:16px 34px; border-radius:999px; border:3px solid;
  font:800 32px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; background:rgba(6,8,15,.85); opacity:0; }}

.verdict-wrap {{ position:absolute; display:flex; flex-direction:column; align-items:center; text-align:center; gap:26px; opacity:0; }}
.v-k {{ font:700 26px/1 "Space Grotesk", sans-serif; letter-spacing:.22em; color:#CBD5E1; }}
.v-big {{ font:700 112px/0.94 "Clash Display", sans-serif; color:#FFFFFF; text-shadow:0 0 70px {lc}88; opacity:0; max-width:920px; }}
.v-sub {{ font:600 36px/1.3 "Satoshi", sans-serif; color:#CBD5E1; max-width:820px; }}
.v-cta {{ margin-top:26px; opacity:0; padding:28px 56px; border-radius:999px; background:{lc}; color:#06080F;
  font:800 42px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 20px 60px {lc}55; }}

.cap-zone {{ position:absolute; left:56px; right:56px; bottom:255px; height:175px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:20px; background:rgba(6,8,15,.92);
  border:2px solid {lc}; text-align:center; font:800 44px/1.22 "Satoshi", sans-serif; color:#E2E8F0; }}
.cw {{ display:inline-block; margin:0 6px; }} .cw.emph-v {{ color:{lc}; font-weight:900; }}
.foot {{ position:absolute; bottom:160px; left:68px; right:68px; text-align:center; font:700 20px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:rgba(255,255,255,.35); }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div id="cam">
    <div class="arena-bg"></div><div class="arena-grid"></div>
    <div class="topbar"><span class="tb-l">{html.escape(spec["topic"])}</span><span class="tb-r">VS DEBATE</span></div>
    <div class="scene" id="sc-vs">
      <div class="vs-wrap">
        <div class="fcard" id="fc-l" style="border-color:{lc};"><div class="fbadge" style="background:{lc};">{html.escape(lf["badge"])}</div><div class="finfo"><b>{html.escape(lf["name"])}</b><span>{html.escape(lf["sub"])}</span></div></div>
        <div class="vs-orb" id="vs-orb">VS</div>
        <div class="fcard" id="fc-r" style="border-color:{rc};"><div class="fbadge" style="background:{rc};">{html.escape(rt["badge"])}</div><div class="finfo"><b>{html.escape(rt["name"])}</b><span>{html.escape(rt["sub"])}</span></div></div>
      </div>
    </div>
    <div class="scene">{"".join(rounds_html)}</div>
    <div class="scene">
      <div class="verdict-wrap" id="verdict">
        <div class="v-k">{html.escape(vd["verdict_kicker"])}</div>
        <div class="v-big" id="v-big">{html.escape(vd["verdict_big"])}</div>
        <div class="v-sub">{html.escape(vd["verdict_sub"])}</div>
        <div class="v-cta" id="v-cta">COMMENT “{html.escape(cta_kw)}”</div>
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
    ig_handle = od.get("ig_handle", "your_ig_handle")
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
.acard {{ width:820px; padding:54px 56px; border-radius:36px; transform-style:preserve-3d;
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
.hero-cube {{ position:relative; width:340px; height:340px; border-radius:74px; z-index:5;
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
.obs-cta-pill {{ padding:24px 52px; border-radius:999px; background:#FFFFFF; color:#04060A; opacity:0;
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
        <div class="tile3d tile-l" id="clash-l"><span class="t-glyph">{html.escape(str(tl_l["glyph"]))}</span><span class="t-lbl">{html.escape(str(tl_l["label"]))}</span></div>
        <div class="clash-bolt" id="clash-bolt">→</div>
        <div class="tile3d tile-r" id="clash-r"><span class="t-glyph">{html.escape(str(tl_r["glyph"]))}</span><span class="t-lbl">{html.escape(str(tl_r["label"]))}</span></div>
        <div class="refl-row"><div class="refl-sq" style="background:{tl_l["color"]}66;"></div><div class="refl-sq" style="background:{tl_r["color"]}66;"></div></div>
      </div>
    </div>

    <div class="obs-scene" id="obs1">
      <div class="persp">
        <div class="acard" id="ac-wrap">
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
        <div class="hero-cube" id="hero-cube"><span class="hero-glyph">{html.escape(str(hero_glyph))}</span></div>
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
        <div class="obs-cta-pill" id="obs-cta-pill">COMMENT “{html.escape(cta_kw)}”</div>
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
.pr-grid {{ position:absolute; inset:0; background-image:
  linear-gradient(rgba(17,19,24,.055) 1px, transparent 1px),
  linear-gradient(90deg, rgba(17,19,24,.055) 1px, transparent 1px);
  background-size:48px 48px; }}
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
.prc-free {{ opacity:0; border-left-width:14px; background:#FFFFFF; }}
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
.pr-cta-btn {{ margin-top:16px; padding:26px 54px; border-radius:999px; background:#111318; color:#FFE14D; border:4px solid #111318;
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
  <div class="pr-bg"></div><div class="pr-grid"></div>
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
    <div class="pr-cta-btn" id="pr-cta-btn">COMMENT “{html.escape(cta_kw)}”</div>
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

    fmt = spec["format"]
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
