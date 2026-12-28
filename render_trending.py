#!/usr/bin/env python3
"""Universal data-driven 9:16 Reels/Shorts/TikTok renderer (Chromium + GSAP).

Reads any script entry from a JSON queue (`queue/scripts_pack_20.json`) and renders
one of 4 studio-grade templates at 1080x1920, 30 fps with Edge-TTS WordBoundary
sync, Kenney/Mixkit SFX, and two-pass -14 LUFS / -1.5 dBTP mastering:

  1. clip_remix    — Real fair-use video clip frame + callout pills + Hormozi captions
  2. vox_editorial — Tilted newspaper clipping + itemized receipt + bars + flow + slam
  3. chat_drama    — Titanium .phone2 hardware mockup + lockscreen + DM thread + terminal
  4. versus_debate — Dark-arena VS split matchup + 3 stat-bar rounds + verdict slam

Works identically on local Node 22 (npx hyperframes@0.8.127) and inside Docker VPS
(globally installed `hyperframes` binary).
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from tts import synthesize_beat

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
NODE22_BIN = "/home/ai-beast/.nvm/versions/node/v22.18.0/bin"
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

    voice = spec.get("voice", "en-US-BrianMultilingualNeural")
    rate = spec.get("rate", "+7%")
    metas = []
    for i, b in enumerate(spec["beats"]):
        wav = audio_dir / f"beat_{i:02d}_{b['id']}.wav"
        meta = synthesize_beat(b["voiceover"], wav, voice=voice, rate=rate)
        metas.append(meta)
        print(f"[{spec['id']}] TTS beat {i} ({b['id']}): {meta['duration']:.2f}s, {len(meta['words'])}w")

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
