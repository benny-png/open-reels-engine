#!/usr/bin/env python3
"""Studio-grade 2D Editorial (Vox) & Chat/Terminal Drama Reel renderer.

Uses Headless Chromium + GSAP via HyperFrames 0.8.127 (Node 22), Edge-TTS
WordBoundary sync, real studio fonts (Clash Display, Satoshi, Inter, Space
Grotesk), Kenney/Mixkit SFX, and two-pass -14 LUFS / -1.5 dBTP mastering.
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


REELS: dict[str, dict[str, Any]] = {
    "vox_editorial": {
        "title": "The $0 AI Trick Replacing $5,000 Video Agencies",
        "topic": "EDITORIAL 2D · $0 STACK",
        "keyword": "STACK",
        "voice": "en-US-BrianMultilingualNeural",
        "rate": "+6%",
        "caption_lines": [
            "Why are creators ditching $5,000 video agencies for a $0 HTML pipeline?",
            "",
            "COMMENT STACK to get the exact open-source workflow",
            "Rendered at 30 fps in Chromium + GSAP (no slow 3D required)",
            "Follow for daily AI automation builds",
        ],
        "beats": [
            {
                "id": "hook",
                "voiceover": "Stop paying five thousand dollars a month for AI video agencies.",
                "emphasis": ["five", "thousand", "agencies"],
            },
            {
                "id": "receipt",
                "voiceover": "Look at the invoice. Scriptwriter, 3D artist, editor, scheduler. All replaced by one open-source folder.",
                "emphasis": ["invoice", "3d", "editor", "replaced"],
            },
            {
                "id": "bars",
                "voiceover": "Local 3D renders at four frames per second and looks like homework. Chromium with GSAP hits thirty FPS in under two minutes.",
                "emphasis": ["four", "thirty", "fps", "two", "minutes"],
            },
            {
                "id": "flow",
                "voiceover": "Scout outliers with yt-dlp. Sync voice with Edge-TTS. Render motion graphics in HyperFrames. Schedule twenty-four seven with Postiz.",
                "emphasis": ["yt-dlp", "edge-tts", "hyperframes", "postiz"],
            },
            {
                "id": "cta",
                "voiceover": "Five thousand dollars down to zero. Comment STACK and I'll drop the setup.",
                "emphasis": ["zero", "stack"],
            },
        ],
    },
    "chat_drama": {
        "title": "POV: You Left an AI Agent Running Your Socials Overnight",
        "topic": "SERVER AGENT · 24/7",
        "keyword": "AGENT",
        "voice": "en-US-BrianMultilingualNeural",
        "rate": "+6%",
        "caption_lines": [
            "POV: You went to sleep at 11 PM and let an open-source AI agent run everything.",
            "",
            "COMMENT AGENT to get the 24/7 cron + Postiz blueprint",
            "Runs on a single server even when your laptop is shut",
            "Follow for more real autonomous systems",
        ],
        "beats": [
            {
                "id": "lockscreen",
                "banner": "01 · 6:58 AM WAKE-UP",
                "voiceover": "POV: you wake up at seven AM and your server already posted, replied to fourteen comments, and emailed your report.",
                "emphasis": ["seven", "posted", "fourteen", "emailed"],
            },
            {
                "id": "chat",
                "banner": "02 · REAL DM THREAD",
                "voiceover": "Your friend texts, bro did you stay up till four AM? Nah. Asleep since eleven. My server doesn't sleep.",
                "emphasis": ["four", "asleep", "eleven", "sleep"],
            },
            {
                "id": "ssh",
                "banner": "03 · LIVE CRON LOG",
                "voiceover": "Every five minutes the comment bot scans Instagram and YouTube. Every morning at nine it scouts viral outliers automatically.",
                "emphasis": ["five", "minutes", "instagram", "youtube", "outliers"],
            },
            {
                "id": "stats",
                "banner": "04 · ZERO SUBSCRIPTIONS",
                "voiceover": "Zero monthly SaaS fees. Native thirty FPS video. Three platforms running twenty-four seven with your laptop closed.",
                "emphasis": ["zero", "thirty", "three", "closed"],
            },
            {
                "id": "cta",
                "banner": "05 · YOUR TURN",
                "voiceover": "Sleep. It posts. Comment AGENT and I'll send the blueprint.",
                "emphasis": ["sleep", "posts", "agent"],
            },
        ],
    },
}


def norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "", w.lower())


def group_chunks(words: list[dict[str, Any]], max_words: int = 4, max_chars: int = 24) -> list[list[dict[str, Any]]]:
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


def copy_assets(comp_dir: Path) -> None:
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
        bed_expr = "0.020*sin(2*PI*52*t)+0.014*sin(2*PI*77.78*t)+0.008*sin(2*PI*104*t)"
        lp = 175
    else:
        bed_expr = "0.014*sin(2*PI*110*t)+0.011*sin(2*PI*164.81*t)+0.006*sin(2*PI*220*t)"
        lp = 320

    inputs += ["-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", f"aevalsrc='{bed_expr}':s=48000:c=mono"]
    filters.append(
        f"[{idx}]lowpass=f={lp},afade=t=in:st=0:d=0.4,afade=t=out:st={max(0, total_dur-0.7):.3f}:d=0.7,volume=0.80[bed]"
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
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[out]",
            "-ac",
            "2",
            "-ar",
            "48000",
            str(mix_raw),
        ],
        check=True,
    )

    p1 = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mix_raw),
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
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


def build_captions_block(
    beats: list[dict[str, Any]],
    beat_metas: list[dict[str, Any]],
    beat_starts: list[float],
    emph_class: str = "emph",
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
                    f'tl.fromTo("#{cid}_w{wi}", {{opacity:.48}}, {{opacity:1, duration:.07, immediateRender:false}}, {wt:.3f});'
                )
            js_lines.append(f'tl.set("#{cid}", {{opacity:0}}, {max(c_start + 0.16, c_end - 0.02):.3f});')
    return "".join(html_parts), js_lines


def build_vox_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    copy_assets(comp_dir)
    starts, ends = [], []
    t = LEAD_IN
    for m in beat_metas:
        starts.append(round(t, 4))
        t += m["duration"] + BEAT_GAP
        ends.append(round(t, 4))
    total_dur = round(t - BEAT_GAP + TAIL_OUT, 3)

    sfx: list[tuple[str, float, float]] = [
        ("whoosh-impact.mp3", starts[0] + 0.02, 0.22),
        ("whoosh-fast-transition.mp3", starts[1] - 0.10, 0.16),
        ("tick_001.ogg", starts[1] + 0.65, 0.18),
        ("tick_001.ogg", starts[1] + 1.15, 0.18),
        ("tick_001.ogg", starts[1] + 1.65, 0.18),
        ("whoosh-fast-transition.mp3", starts[2] - 0.10, 0.16),
        ("light-pop-whoosh.mp3", starts[2] + 0.45, 0.18),
        ("light-pop-whoosh.mp3", starts[2] + 1.65, 0.18),
        ("whoosh-fast-transition.mp3", starts[3] - 0.10, 0.16),
        ("click_002.ogg", starts[3] + 0.25, 0.16),
        ("click_002.ogg", starts[3] + 1.10, 0.16),
        ("click_002.ogg", starts[3] + 2.00, 0.16),
        ("click_002.ogg", starts[3] + 2.90, 0.16),
        ("whoosh-impact.mp3", starts[4] + 0.05, 0.24),
        ("confirmation_001.ogg", starts[4] + 0.55, 0.20),
    ]
    build_audio_master(beat_metas, starts, sfx, total_dur, comp_dir / "mix.wav", dark_bed=False)
    caps_html, js = build_captions_block(spec["beats"], beat_metas, starts, emph_class="emph-y")

    s0, s1, s2, s3, s4 = starts
    e0, e1, e2, e3, _ = ends

    # Initial visibility: sc0 stays visible in CSS (no conflicting tl.set at t=0)
    for sid in ("sc1", "sc2", "sc3", "sc4"):
        js.append(f'tl.set("#{sid}", {{opacity:0}}, 0);')
    js.append('tl.set("#flash", {opacity:0}, 0);')

    # Beat 0: Tilted newspaper clipping + yellow highlight + crimson stamp + micro shake
    js += [
        f'tl.fromTo("#paper-card", {{y:56, rotation:-5.2, scale:.94, opacity:1}}, {{y:0, rotation:-2.2, scale:1, opacity:1, duration:.44, ease:"power4.out"}}, 0);',
        f'tl.fromTo("#hl0", {{scaleX:0}}, {{scaleX:1, duration:.42, ease:"power3.out", immediateRender:false}}, {s0+0.42:.3f});',
        f'tl.fromTo("#hl1", {{scaleX:0}}, {{scaleX:1, duration:.36, ease:"power3.out", immediateRender:false}}, {s0+0.90:.3f});',
        f'tl.fromTo("#stamp0", {{scale:2.5, opacity:0, rotation:-18}}, {{scale:1, opacity:1, rotation:-9, duration:.24, ease:"power4.out", immediateRender:false}}, {s0+1.55:.3f});',
        f'tl.fromTo("#cam", {{x:-10, y:6}}, {{x:0, y:0, duration:.18, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, {s0+1.55:.3f});',
        f'tl.to("#sc0", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.28, ease:"power3.in"}}, {e0-0.28:.3f});',
    ]

    # Beat 1: Itemized agency receipt + red strikethroughs
    js += [
        f'tl.fromTo("#sc1", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.30, ease:"power3.out", immediateRender:false}}, {s1-0.08:.3f});',
        f'tl.fromTo("#rcpt", {{y:60, rotation:3}}, {{y:0, rotation:1.2, duration:.42, ease:"power3.out", immediateRender:false}}, {s1:.3f});',
    ]
    for ri in range(4):
        rt = s1 + 0.55 + ri * 0.42
        js.append(f'tl.fromTo("#str{ri}", {{scaleX:0}}, {{scaleX:1, duration:.26, ease:"power2.out", immediateRender:false}}, {rt:.3f});')
    js += [
        f'tl.fromTo("#rcpt-badge", {{scale:1.9, opacity:0}}, {{scale:1, opacity:1, duration:.25, ease:"back.out(2)", immediateRender:false}}, {s1+2.55:.3f});',
        f'tl.to("#sc1", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.28, ease:"power3.in"}}, {e1-0.28:.3f});',
    ]

    # Beat 2: 3D vs 2D comparison bars
    js += [
        f'tl.fromTo("#sc2", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.30, ease:"power3.out", immediateRender:false}}, {s2-0.08:.3f});',
        f'tl.fromTo("#bar-3d", {{scaleY:0}}, {{scaleY:1, duration:.52, ease:"power3.out", immediateRender:false}}, {s2+0.35:.3f});',
        f'tl.fromTo("#tag-3d", {{y:20, opacity:0}}, {{y:0, opacity:1, duration:.28, immediateRender:false}}, {s2+0.70:.3f});',
        f'tl.fromTo("#bar-2d", {{scaleY:0}}, {{scaleY:1, duration:.62, ease:"back.out(1.25)", immediateRender:false}}, {s2+1.70:.3f});',
        f'tl.fromTo("#tag-2d", {{y:20, opacity:0}}, {{y:0, opacity:1, duration:.28, immediateRender:false}}, {s2+2.15:.3f});',
        f'tl.to("#sc2", {{x:-1080, filter:"blur(22px)", opacity:0, duration:.28, ease:"power3.in"}}, {e2-0.28:.3f});',
    ]

    # Beat 3: 4-node neo-brutalist stack + SVG stroke-dashoffset connectors
    js += [
        f'tl.fromTo("#sc3", {{x:1080, filter:"blur(18px)", opacity:0}}, {{x:0, filter:"blur(0px)", opacity:1, duration:.30, ease:"power3.out", immediateRender:false}}, {s3-0.08:.3f});',
    ]
    for ni in range(4):
        nt = s3 + 0.18 + ni * 0.90
        ang = -1.6 if ni % 2 == 0 else 1.5
        js.append(
            f'tl.fromTo("#node{ni}", {{y:46, opacity:0, rotation:{ang*2:.1f}, scale:.92}}, {{y:0, opacity:1, rotation:{ang:.1f}, scale:1, duration:.34, ease:"back.out(1.7)", immediateRender:false}}, {nt:.3f});'
        )
        if ni < 3:
            js.append(
                f'tl.fromTo("#arr{ni}", {{strokeDashoffset:160}}, {{strokeDashoffset:0, duration:.28, ease:"power2.out", immediateRender:false}}, {nt+0.30:.3f});'
            )
    js.append(f'tl.to("#sc3", {{scale:1.12, opacity:0, duration:.24, ease:"power3.in"}}, {e3-0.24:.3f});')

    # Beat 4: $5,000 -> $0 Hero Slam + white flash + confetti + CTA pill
    confetti_html = []
    colors = ["#FFE14D", "#10B981", "#111318", "#D92B2B", "#3B82F6"]
    for k in range(28):
        ang = (k / 28.0) * 6.28318
        dx = int(190 + (k % 5) * 78) * (1 if k % 2 == 0 else -1) * (0.65 + (k % 3) * 0.25)
        dy = -int(180 + (k % 4) * 105)
        rot = (k * 47) % 360
        col = colors[k % len(colors)]
        sz = 14 + (k % 3) * 6
        confetti_html.append(
            f'<i class="cf" id="cf{k}" style="background:{col};width:{sz}px;height:{int(sz*0.65)}px;"></i>'
        )
        js.append(
            f'tl.fromTo("#cf{k}", {{x:0, y:0, opacity:0, scale:.5, rotation:0}}, {{x:{dx:.0f}, y:{dy:.0f}, opacity:1, scale:1, rotation:{rot}, duration:.78, ease:"power3.out", immediateRender:false}}, {s4+0.42:.3f});'
        )
        js.append(f'tl.to("#cf{k}", {{opacity:0, y:{dy+180:.0f}, duration:.45, ease:"power2.in"}}, {s4+1.15:.3f});')

    js += [
        f'tl.set("#sc4", {{opacity:1}}, {s4-0.05:.3f});',
        f'tl.fromTo("#flash", {{opacity:.62}}, {{opacity:0, duration:.24, ease:"power2.out", immediateRender:false}}, {s4+0.36:.3f});',
        f'tl.fromTo("#old-price", {{opacity:0, y:-20}}, {{opacity:1, y:0, duration:.22, immediateRender:false}}, {s4:.3f});',
        f'tl.fromTo("#old-strike", {{scaleX:0}}, {{scaleX:1, duration:.22, ease:"power2.out", immediateRender:false}}, {s4+0.20:.3f});',
        f'tl.fromTo("#hero-zero", {{scale:2.5, opacity:0}}, {{scale:1, opacity:1, duration:.28, ease:"power4.out", immediateRender:false}}, {s4+0.36:.3f});',
        f'tl.fromTo("#cam", {{x:10, y:-8}}, {{x:0, y:0, duration:.22, ease:"elastic.out(1.2,0.3)", immediateRender:false}}, {s4+0.36:.3f});',
        f'tl.fromTo("#cta-pill", {{y:44, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.36, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.78:.3f});',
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
#sc0 {{ opacity:1; }}
#sc1, #sc2, #sc3, #sc4 {{ opacity:0; }}

/* Beat 0: Newspaper clipping */
.news-card {{ position:relative; width:900px; background:#FFFDF9; border:4px solid #111318; padding:56px 54px 128px;
  box-shadow: 18px 18px 0 #111318; transform: rotate(-2.2deg); }}
.news-mast {{ font:700 24px/1 "Space Grotesk", sans-serif; letter-spacing:.22em; color:#6B7280; padding-bottom:18px; border-bottom:2px solid #D6CFC2; display:flex; justify-content:space-between; }}
.news-hl {{ margin-top:38px; font:700 92px/1.02 "Clash Display", sans-serif; letter-spacing:-.035em; color:#111318; }}
.hl-wrap {{ position:relative; display:inline-block; z-index:1; padding:0 8px; }}
.hlbg {{ position:absolute; left:0; right:0; top:12px; bottom:4px; background:#FFE14D; z-index:-1; transform-origin:0 50%; transform:scaleX(0); border-radius:4px; }}
.news-sub {{ margin-top:32px; font:600 34px/1.35 "Satoshi", sans-serif; color:#374151; }}
.stamp {{ position:absolute; right:40px; bottom:32px; padding:14px 32px; border:7px solid #D92B2B; border-radius:10px; opacity:0;
  color:#D92B2B; font:800 54px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; background:rgba(255,253,249,.94);
  box-shadow: 0 8px 24px rgba(217,43,43,.22); }}

/* Beat 1: Receipt */
.rcpt {{ width:820px; background:#FFFDF8; border:3.5px solid #111318; padding:48px 54px 52px; box-shadow: 16px 16px 0 #111318; }}
.rcpt-head {{ text-align:center; padding-bottom:24px; border-bottom:3px dashed #9CA3AF; }}
.rcpt-k {{ font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.2em; color:#D92B2B; }}
.rcpt-t {{ margin-top:10px; font:700 52px/1.05 "Clash Display", sans-serif; color:#111318; }}
.rcpt-rows {{ margin-top:26px; display:flex; flex-direction:column; gap:26px; }}
.rrow {{ position:relative; display:flex; justify-content:space-between; font:700 36px/1.1 "Satoshi", sans-serif; color:#1F2937; padding:6px 4px; }}
.rrow .pr {{ font-family:"Space Grotesk", sans-serif; font-variant-numeric:tabular-nums; color:#111318; }}
.rstrike {{ position:absolute; left:-6px; right:-6px; top:50%; height:6px; background:#D92B2B; border-radius:3px; transform-origin:0 50%; }}
.rcpt-tot {{ margin-top:32px; padding-top:24px; border-top:4px solid #111318; display:flex; justify-content:space-between; align-items:baseline; }}
.rcpt-tot .lbl {{ font:700 28px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; color:#6B7280; }}
.rcpt-tot .val {{ font:700 72px/1 "Clash Display", sans-serif; color:#D92B2B; }}
.rcpt-badge {{ margin-top:34px; text-align:center; padding:18px 28px; border-radius:12px; background:#111318; color:#FFE14D;
  font:800 30px/1 "Space Grotesk", sans-serif; letter-spacing:.12em; }}

/* Beat 2: Bars */
.cmp-card {{ width:900px; background:#FFFDF9; border:4px solid #111318; padding:52px 54px; box-shadow: 18px 18px 0 #111318; }}
.cmp-k {{ font:700 24px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:#6B7280; }}
.cmp-t {{ margin-top:12px; font:700 62px/1.05 "Clash Display", sans-serif; color:#111318; }}
.cmp-grid {{ margin-top:44px; height:520px; display:flex; align-items:flex-end; justify-content:space-around; gap:56px; padding-bottom:20px; border-bottom:4px solid #111318; }}
.bcol {{ display:flex; flex-direction:column; align-items:center; width:310px; gap:18px; }}
.btag {{ padding:12px 22px; border-radius:10px; font:800 32px/1 "Space Grotesk", sans-serif; color:#fff; white-space:nowrap; }}
.btag.r {{ background:#D92B2B; }} .btag.g {{ background:#059669; }}
.bbar {{ width:230px; border:4px solid #111318; border-radius:14px 14px 0 0; transform-origin:bottom center; }}
.bbar.r {{ height:95px; background: repeating-linear-gradient(45deg,#D92B2B,#D92B2B 14px,#B91C1C 14px,#B91C1C 28px); }}
.bbar.g {{ height:400px; background: linear-gradient(180deg, #10B981, #047857); box-shadow: 0 -10px 40px rgba(16,185,129,.25); }}
.cmp-lbls {{ margin-top:20px; display:flex; justify-content:space-around; gap:56px; }}
.blbl {{ width:310px; text-align:center; font:800 30px/1.25 "Satoshi", sans-serif; color:#111318; }}
.blbl span {{ display:block; font:600 24px/1.3 "Space Grotesk", sans-serif; color:#6B7280; margin-top:6px; }}

/* Beat 3: Stack flow */
.flow-wrap {{ position:relative; width:900px; display:flex; flex-direction:column; align-items:center; gap:0; }}
.flow-k {{ align-self:flex-start; margin-bottom:26px; padding:10px 20px; background:#FFE14D; border:3px solid #111318;
  font:800 24px/1 "Space Grotesk", sans-serif; letter-spacing:.14em; box-shadow:6px 6px 0 #111318; }}
.node {{ width:860px; background:#FFFFFF; border:4px solid #111318; border-radius:18px; padding:30px 38px;
  display:flex; align-items:center; gap:28px; box-shadow: 12px 12px 0 rgba(17,19,24,.9); }}
.nnum {{ width:78px; height:78px; border-radius:14px; background:#111318; color:#FFE14D; display:flex; align-items:center; justify-content:center;
  font:800 36px/1 "Space Grotesk", sans-serif; flex-shrink:0; }}
.nnum.g {{ background:#059669; color:#fff; }}
.ntxt b {{ display:block; font:700 42px/1.08 "Clash Display", sans-serif; color:#111318; }}
.ntxt span {{ display:block; margin-top:6px; font:600 26px/1.2 "Satoshi", sans-serif; color:#4B5563; }}
.arr-svg {{ width:120px; height:62px; margin:-2px 0; }}

/* Beat 4: Slam CTA */
.cta-wrap {{ position:relative; display:flex; flex-direction:column; align-items:center; text-align:center; gap:22px; }}
.old-p {{ position:relative; display:inline-block; font:700 66px/1 "Space Grotesk", sans-serif; color:#6B7280; padding:0 16px; }}
.old-s {{ position:absolute; left:0; right:0; top:50%; height:9px; background:#D92B2B; border-radius:4px; transform-origin:0 50%; }}
.hero-z {{ position:relative; font:700 280px/0.86 "Clash Display", sans-serif; letter-spacing:-.05em; color:#111318;
  text-shadow: 14px 14px 0 #FFE14D; }}
.cta-sub {{ font:700 40px/1.2 "Satoshi", sans-serif; color:#374151; }}
.cta-pill {{ margin-top:24px; padding:28px 54px; border-radius:999px; background:#111318; color:#FFE14D; border:4px solid #111318;
  font:800 44px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow: 0 18px 0 #059669, 0 28px 60px rgba(0,0,0,.22); }}
.cf-origin {{ position:absolute; left:50%; top:42%; width:0; height:0; pointer-events:none; }}
.cf {{ position:absolute; left:0; top:0; border-radius:3px; opacity:0; }}

/* Captions */
.cap-zone {{ position:absolute; left:56px; right:56px; bottom:265px; height:175px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:20px; background:rgba(17,19,24,.94);
  border:2.5px solid #FFE14D; text-align:center; font:700 46px/1.22 "Satoshi", sans-serif; color:#E5E7EB;
  box-shadow: 0 16px 38px rgba(0,0,0,.24); }}
.cw {{ display:inline-block; margin:0 6px; }}
.cw.emph-y {{ color:#FFE14D; font-weight:800; }}
.foot {{ position:absolute; bottom:168px; left:68px; right:68px; text-align:center; font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:#6B7280; }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div id="cam">
    <div class="paper-bg"></div>
    <div class="grid-bg"></div>
    <div class="topbar">
      <span class="tb-l">{html.escape(spec["topic"])}</span>
      <span class="tb-r">30 FPS · 9:16</span>
    </div>

    <div class="scene" id="sc0">
      <div class="news-card" id="paper-card">
        <div class="news-mast"><span>THE DAILY STACK</span><span>ISSUE #01 · 2026</span></div>
        <div class="news-hl">WHY <span class="hl-wrap"><i class="hlbg" id="hl0"></i>$5,000</span><br>VIDEO AGENCIES<br>ARE <span class="hl-wrap"><i class="hlbg" id="hl1"></i>OBSOLETE</span></div>
        <div class="news-sub">An open-source Chromium + GSAP pipeline now renders studio Reels at 30 fps for $0.</div>
        <div class="stamp" id="stamp0">REPLACED</div>
      </div>
    </div>

    <div class="scene" id="sc1">
      <div class="rcpt" id="rcpt">
        <div class="rcpt-head">
          <div class="rcpt-k">MONTHLY AGENCY INVOICE</div>
          <div class="rcpt-t">What You Were Paying For</div>
        </div>
        <div class="rcpt-rows">
          <div class="rrow"><span>Scriptwriter</span><span class="pr">$800</span><i class="rstrike" id="str0"></i></div>
          <div class="rrow"><span>3D Blender Artist</span><span class="pr">$2,200</span><i class="rstrike" id="str1"></i></div>
          <div class="rrow"><span>Motion Editor</span><span class="pr">$1,500</span><i class="rstrike" id="str2"></i></div>
          <div class="rrow"><span>Social Scheduler</span><span class="pr">$500</span><i class="rstrike" id="str3"></i></div>
        </div>
        <div class="rcpt-tot"><span class="lbl">OLD TOTAL</span><span class="val">$5,000/mo</span></div>
        <div class="rcpt-badge" id="rcpt-badge">NOW: 1 OPEN-SOURCE FOLDER</div>
      </div>
    </div>

    <div class="scene" id="sc2">
      <div class="cmp-card">
        <div class="cmp-k">MEASURED ON 4 GB GPU</div>
        <div class="cmp-t">Why We Parked Local 3D</div>
        <div class="cmp-grid">
          <div class="bcol"><div class="btag r" id="tag-3d">4 FPS · 60m+</div><div class="bbar r" id="bar-3d"></div></div>
          <div class="bcol"><div class="btag g" id="tag-2d">30 FPS · &lt;2m</div><div class="bbar g" id="bar-2d"></div></div>
        </div>
        <div class="cmp-lbls">
          <div class="blbl">Local Blender 3D<span>Slow &amp; loses to studios</span></div>
          <div class="blbl">Chromium + GSAP<span>Magazine-sharp 2D</span></div>
        </div>
      </div>
    </div>

    <div class="scene" id="sc3">
      <div class="flow-wrap">
        <div class="flow-k">THE $0 AUTONOMOUS PIPELINE</div>
        <div class="node" id="node0"><div class="nnum">01</div><div class="ntxt"><b>yt-dlp Outlier Scout</b><span>Finds 2×–5× breakout hooks daily</span></div></div>
        <svg class="arr-svg" viewBox="0 0 120 62"><path id="arr0" d="M60 4 L60 54 M44 40 L60 56 L76 40" stroke="#111318" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="160" stroke-dashoffset="160"/></svg>
        <div class="node" id="node1"><div class="nnum">02</div><div class="ntxt"><b>Edge-TTS + Word Sync</b><span>Frame-accurate captions at $0</span></div></div>
        <svg class="arr-svg" viewBox="0 0 120 62"><path id="arr1" d="M60 4 L60 54 M44 40 L60 56 L76 40" stroke="#111318" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="160" stroke-dashoffset="160"/></svg>
        <div class="node" id="node2"><div class="nnum">03</div><div class="ntxt"><b>HyperFrames 30 FPS</b><span>Real fonts, GSAP physics, -14 LUFS</span></div></div>
        <svg class="arr-svg" viewBox="0 0 120 62"><path id="arr2" d="M60 4 L60 54 M44 40 L60 56 L76 40" stroke="#111318" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-dasharray="160" stroke-dashoffset="160"/></svg>
        <div class="node" id="node3"><div class="nnum g">04</div><div class="ntxt"><b>Postiz 24/7 Server</b><span>IG + YouTube + TikTok auto-queued</span></div></div>
      </div>
    </div>

    <div class="scene" id="sc4">
      <div class="cta-wrap">
        <div class="cf-origin">{"".join(confetti_html)}</div>
        <div class="old-p" id="old-price">$5,000 / mo<i class="old-s" id="old-strike"></i></div>
        <div class="hero-z" id="hero-zero">$0</div>
        <div class="cta-sub">per month · 100% open-source</div>
        <div class="cta-pill" id="cta-pill">COMMENT “STACK”</div>
      </div>
    </div>

    <div class="cap-zone">{caps_html}</div>
    <div class="foot">HYPERFRAMES · GSAP · POSTIZ · $0</div>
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
        json.dumps({"name": "vox_editorial", "hyperframes": HYPERFRAMES_VERSION}, indent=2),
        encoding="utf-8",
    )
    return total_dur


def build_chat_html(spec: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    copy_assets(comp_dir)
    starts, ends = [], []
    t = LEAD_IN
    for m in beat_metas:
        starts.append(round(t, 4))
        t += m["duration"] + BEAT_GAP
        ends.append(round(t, 4))
    total_dur = round(t - BEAT_GAP + TAIL_OUT, 3)

    sfx: list[tuple[str, float, float]] = [
        ("tick_001.ogg", starts[0] + 0.30, 0.22),
        ("tick_001.ogg", starts[0] + 0.85, 0.22),
        ("tick_001.ogg", starts[0] + 1.40, 0.22),
        ("tick_001.ogg", starts[0] + 1.95, 0.22),
        ("whoosh-fast-transition.mp3", starts[1] - 0.10, 0.15),
        ("click_002.ogg", starts[1] + 0.22, 0.22),
        ("click_002.ogg", starts[1] + 1.45, 0.22),
        ("tick_001.ogg", starts[1] + 2.55, 0.22),
        ("click_002.ogg", starts[1] + 3.25, 0.22),
        ("whoosh-fast-transition.mp3", starts[2] - 0.10, 0.15),
        ("light-pop-whoosh.mp3", starts[2] + 0.30, 0.16),
        ("light-pop-whoosh.mp3", starts[2] + 1.35, 0.16),
        ("light-pop-whoosh.mp3", starts[2] + 2.40, 0.16),
        ("whoosh-fast-transition.mp3", starts[3] - 0.10, 0.15),
        ("select_002.ogg", starts[3] + 0.35, 0.20),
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
        'tl.set("#scr0", {opacity:1}, 0);',
        'tl.set(".banner-item", {opacity:0}, 0);',
    ]

    # Top step banners (Lane 1 — cleanly ABOVE phone2)
    for bi, st in enumerate(starts):
        en = ends[bi]
        js.append(
            f'tl.fromTo("#bn{bi}", {{opacity:0, y:-16}}, {{opacity:1, y:0, duration:.22, ease:"power3.out", immediateRender:false}}, {st-0.06:.3f});'
        )
        if bi < 4:
            js.append(f'tl.set("#bn{bi}", {{opacity:0}}, {en-0.04:.3f});')

    # Phone entrance
    js.append(
        f'tl.fromTo("#phone", {{y:140, scale:.92, opacity:0}}, {{y:0, scale:1, opacity:1, duration:.46, ease:"power4.out", immediateRender:false}}, 0.02);'
    )

    # Beat 0: Lockscreen notifications cascading
    for ni in range(4):
        nt = s0 + 0.28 + ni * 0.54
        js.append(
            f'tl.fromTo("#ntf{ni}", {{y:34, opacity:0, scale:.95}}, {{y:0, opacity:1, scale:1, duration:.30, ease:"back.out(1.6)", immediateRender:false}}, {nt:.3f});'
        )

    # Beat 1: Chat drama
    js += [
        f'tl.set("#scr0", {{opacity:0}}, {s1-0.06:.3f});',
        f'tl.set("#scr1", {{opacity:1}}, {s1-0.06:.3f});',
        f'tl.fromTo("#m0", {{y:28, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s1+0.18:.3f});',
        f'tl.fromTo("#m1", {{y:28, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s1+1.42:.3f});',
        f'tl.fromTo("#m2", {{y:28, opacity:0}}, {{y:0, opacity:1, duration:.24, ease:"back.out(1.6)", immediateRender:false}}, {s1+2.52:.3f});',
        f'tl.fromTo("#m3", {{y:28, opacity:0}}, {{y:0, opacity:1, duration:.28, ease:"power3.out", immediateRender:false}}, {s1+3.22:.3f});',
    ]

    # Beat 2: SSH Live Cron Log
    js += [
        f'tl.set("#scr1", {{opacity:0}}, {s2-0.06:.3f});',
        f'tl.set("#scr2", {{opacity:1}}, {s2-0.06:.3f});',
    ]
    for li in range(5):
        lt = s2 + 0.22 + li * 0.62
        js.append(
            f'tl.fromTo("#lg{li}", {{x:-18, opacity:0}}, {{x:0, opacity:1, duration:.24, ease:"power2.out", immediateRender:false}}, {lt:.3f});'
        )

    # Beat 3: Live 3-channel status inside phone + Stat pills cleanly BELOW phone (Lane 3)
    js += [
        f'tl.set("#scr2", {{opacity:0}}, {s3-0.06:.3f});',
        f'tl.set("#scr3", {{opacity:1}}, {s3-0.06:.3f});',
        f'tl.fromTo("#ch0", {{y:22, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s3+0.18:.3f});',
        f'tl.fromTo("#ch1", {{y:22, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s3+0.55:.3f});',
        f'tl.fromTo("#ch2", {{y:22, opacity:0}}, {{y:0, opacity:1, duration:.26, ease:"power3.out", immediateRender:false}}, {s3+0.92:.3f});',
        f'tl.fromTo("#stat-strip", {{y:24, opacity:0}}, {{y:0, opacity:1, duration:.32, ease:"back.out(1.7)", immediateRender:false}}, {s3+0.40:.3f});',
        f'tl.set("#stat-strip", {{opacity:0}}, {e3-0.06:.3f});',
    ]

    # Beat 4: Mechanical slide-down exit (NO ghost cross-fade!) + Hero Closer
    js += [
        f'tl.to("#phone", {{y:1860, duration:.26, ease:"power3.in"}}, {s4-0.28:.3f});',
        f'tl.set("#phone", {{opacity:0}}, {s4-0.01:.3f});',
        f'tl.set("#cta-layer", {{opacity:1}}, {s4-0.04:.3f});',
        f'tl.fromTo("#flash", {{opacity:.55}}, {{opacity:0, duration:.22, ease:"power2.out", immediateRender:false}}, {s4+0.02:.3f});',
        f'tl.fromTo("#cl1", {{y:46, opacity:0, filter:"blur(10px)"}}, {{y:0, opacity:1, filter:"blur(0px)", duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.04:.3f});',
        f'tl.fromTo("#cl2", {{scale:1.9, opacity:0}}, {{scale:1, opacity:1, duration:.30, ease:"power4.out", immediateRender:false}}, {s4+0.34:.3f});',
        f'tl.fromTo("#cta-btn", {{y:40, opacity:0, scale:.88}}, {{y:0, opacity:1, scale:1, duration:.36, ease:"back.out(1.9)", immediateRender:false}}, {s4+0.78:.3f});',
    ]

    n_grain = max(2, int(total_dur * 12))
    js.append(f'tl.to("#grain", {{backgroundPosition:"280px 210px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);')

    banners_html = "".join(
        f'<div class="banner-item" id="bn{i}">{html.escape(b["banner"])}</div>'
        for i, b in enumerate(spec["beats"])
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
@font-face {{ font-family: "Inter"; src: url("a/fonts/Inter-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Space Grotesk"; src: url("a/fonts/SpaceGrotesk.ttf") format("truetype"); font-weight: 300 700; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:#070A12; }}
#root {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:#070A12; color:#F8FAFC; font-family:"Satoshi", sans-serif; }}
.bg-rad {{ position:absolute; inset:0; background:
  radial-gradient(60% 44% at 50% 38%, rgba(16,185,129,.18) 0%, transparent 72%),
  radial-gradient(75% 55% at 50% 10%, rgba(59,130,246,.16) 0%, transparent 70%),
  linear-gradient(180deg, #0B1222 0%, #070A12 72%, #04060A 100%); }}
.bg-dots {{ position:absolute; inset:0; background-image:radial-gradient(rgba(255,255,255,.065) 1.5px, transparent 1.8px); background-size:40px 40px;
  -webkit-mask-image:radial-gradient(ellipse 80% 65% at 50% 45%, #000 10%, transparent 100%); }}
.grain {{ position:absolute; inset:-60px; opacity:.05; pointer-events:none; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}

/* Lane 1: Step banner cleanly ABOVE .phone2 */
.banner-lane {{ position:absolute; top:104px; left:68px; right:68px; height:76px; display:flex; align-items:center; justify-content:center; }}
.banner-item {{ position:absolute; padding:16px 32px; border-radius:999px; background:rgba(15,23,42,.9);
  border:2px solid rgba(52,211,153,.55); color:#6EE7B7; font:700 26px/1 "Space Grotesk", sans-serif; letter-spacing:.14em;
  box-shadow:0 12px 30px rgba(0,0,0,.45); }}

/* Lane 2: Brushed Titanium .phone2 hardware mockup */
.phone2 {{ position:absolute; left:50%; top:216px; transform:translateX(-50%); width:536px; height:1098px; border-radius:74px; padding:15px;
  background:linear-gradient(145deg, #4b4f56 0%, #1d2024 38%, #0e1013 100%);
  box-shadow: inset 0 0 0 1.5px rgba(255,255,255,.22), inset 0 0 0 4.5px #0b0c0d, 0 54px 100px rgba(0,0,0,.68), 0 18px 36px rgba(0,0,0,.45); }}
.pbtn {{ position:absolute; width:6px; border-radius:3px; background:linear-gradient(180deg, #5c616a, #23262b); }}
.pbtn.mute {{ left:-5px; top:190px; height:42px; }}
.pbtn.vu {{ left:-5px; top:264px; height:78px; }}
.pbtn.vd {{ left:-5px; top:360px; height:78px; }}
.pbtn.pwr {{ right:-5px; top:290px; height:112px; }}

.pscreen {{ position:relative; width:100%; height:100%; border-radius:60px; overflow:hidden; background:#090D16; }}
.sbar {{ position:absolute; top:0; left:0; right:0; height:64px; padding:0 36px; display:flex; justify-content:space-between; align-items:center; z-index:20;
  font:700 22px/1 "Inter", sans-serif; color:#F8FAFC; }}
.island2 {{ position:absolute; top:16px; left:50%; transform:translateX(-50%); width:146px; height:36px; border-radius:999px; background:#000; z-index:25; }}
.sb-icons {{ display:flex; align-items:center; gap:9px; }}
.sheen {{ position:absolute; inset:0; background:linear-gradient(118deg, rgba(255,255,255,.11) 0%, transparent 28%); pointer-events:none; z-index:30; }}

.scr {{ position:absolute; inset:68px 0 0 0; padding:26px 26px 30px; display:flex; flex-direction:column; }}

/* Screen 0: Lock screen */
.lock-bg {{ background:linear-gradient(180deg, #0D1B2A 0%, #101627 55%, #070A12 100%); }}
.lock-date {{ margin-top:46px; text-align:center; font:600 24px/1 "Inter", sans-serif; color:rgba(226,232,240,.78); letter-spacing:.04em; }}
.lock-time {{ margin-top:10px; text-align:center; font:700 128px/1 "Inter", sans-serif; color:#FFFFFF; letter-spacing:-.04em; }}
.ntf-list {{ margin-top:52px; display:flex; flex-direction:column; gap:18px; }}
.ntf {{ background:rgba(30,41,59,.86); border:1px solid rgba(255,255,255,.13); border-radius:24px; padding:18px 20px; display:flex; gap:14px; align-items:center;
  box-shadow:0 12px 24px rgba(0,0,0,.35); }}
.nic {{ width:48px; height:48px; border-radius:12px; display:flex; align-items:center; justify-content:center; font:800 18px/1 "Space Grotesk", sans-serif; flex-shrink:0; color:#fff; }}
.nic.yt {{ background:#EF4444; }} .nic.ig {{ background:linear-gradient(135deg,#F58529,#DD2A7B,#8134AF); }}
.nic.sc {{ background:#2563EB; }} .nic.em {{ background:#10B981; }}
.ntxt b {{ display:block; font:700 22px/1.15 "Inter", sans-serif; color:#F8FAFC; }}
.ntxt span {{ display:block; margin-top:4px; font:500 18px/1.25 "Inter", sans-serif; color:#CBD5E1; }}

/* Screen 1: Chat thread */
.chat-hdr {{ padding:8px 8px 20px; border-bottom:1px solid rgba(255,255,255,.1); display:flex; align-items:center; gap:14px; }}
.av {{ width:54px; height:54px; border-radius:50%; background:linear-gradient(135deg,#3B82F6,#1D4ED8); display:flex; align-items:center; justify-content:center; font:800 24px/1 "Inter", sans-serif; }}
.chat-hdr b {{ display:block; font:700 25px/1.1 "Inter", sans-serif; }}
.chat-hdr span {{ font:500 17px/1 "Inter", sans-serif; color:#34D399; }}
.chat-body {{ margin-top:34px; display:flex; flex-direction:column; gap:20px; }}
.bub {{ max-width:86%; padding:20px 24px; border-radius:26px; font:600 26px/1.3 "Inter", sans-serif; }}
.bub.in {{ align-self:flex-start; background:#1E293B; color:#F8FAFC; border-bottom-left-radius:8px; }}
.bub.out {{ align-self:flex-end; background:#059669; color:#FFFFFF; border-bottom-right-radius:8px; }}
.chat-ts {{ align-self:center; font:600 16px/1 "Inter", sans-serif; color:#64748B; margin:8px 0; }}

/* Screen 2: SSH Live Cron Log */
.ssh-hdr {{ padding:12px 18px; border-radius:16px 16px 0 0; background:#171E2E; border:1px solid rgba(255,255,255,.12); border-bottom:0;
  font:700 19px/1 "Space Grotesk", sans-serif; color:#94A3B8; display:flex; justify-content:space-between; }}
.ssh-box {{ flex:1; background:#060A12; border:1px solid rgba(255,255,255,.12); border-radius:0 0 18px 18px; padding:26px 20px;
  font-family:"Space Grotesk", monospace; font-size:21px; line-height:1.62; color:#CBD5E1; display:flex; flex-direction:column; gap:22px; }}
.lg .ts {{ color:#64748B; }} .lg .ok {{ color:#34D399; font-weight:700; }} .lg .cy {{ color:#38BDF8; font-weight:700; }}

/* Screen 3: 3-channel status */
.st-title {{ margin-top:26px; text-align:center; font:700 42px/1.05 "Clash Display", sans-serif; color:#fff; }}
.st-sub {{ margin-top:10px; text-align:center; font:600 20px/1 "Space Grotesk", sans-serif; color:#34D399; letter-spacing:.14em; }}
.ch-list {{ margin-top:44px; display:flex; flex-direction:column; gap:22px; }}
.ch-card {{ background:#111827; border:1.5px solid rgba(52,211,153,.35); border-radius:24px; padding:24px 24px; display:flex; align-items:center; justify-content:space-between; }}
.ch-l {{ display:flex; align-items:center; gap:16px; }}
.ch-l b {{ display:block; font:700 26px/1.1 "Inter", sans-serif; }}
.ch-l span {{ display:block; margin-top:4px; font:500 18px/1 "Inter", sans-serif; color:#94A3B8; }}
.pill-live {{ padding:8px 14px; border-radius:999px; background:rgba(16,185,129,.18); color:#34D399; font:700 17px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; }}

/* Lane 3: Stat strip cleanly BELOW .phone2 */
.stat-strip {{ position:absolute; top:1352px; left:68px; right:68px; display:flex; justify-content:center; gap:22px; }}
.st-pill {{ padding:18px 28px; border-radius:18px; background:rgba(15,23,42,.92); border:2px solid rgba(52,211,153,.45);
  text-align:center; min-width:210px; box-shadow:0 16px 36px rgba(0,0,0,.45); }}
.st-pill b {{ display:block; font:700 38px/1 "Clash Display", sans-serif; color:#34D399; }}
.st-pill span {{ display:block; margin-top:6px; font:600 17px/1 "Space Grotesk", sans-serif; color:#94A3B8; letter-spacing:.12em; }}

/* Beat 4: Closer */
.cta-layer {{ position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding-bottom:140px; }}
.cl1 {{ font:700 132px/0.96 "Clash Display", sans-serif; color:#FFFFFF; letter-spacing:-.01em; }}
.cl2 {{ font:700 140px/0.98 "Clash Display", sans-serif; color:#34D399; letter-spacing:-.01em; text-shadow:0 0 80px rgba(16,185,129,.45); }}
.cta-btn {{ margin-top:52px; padding:28px 54px; border-radius:999px; background:#FFFFFF; color:#070A12;
  font:800 42px/1 "Space Grotesk", sans-serif; letter-spacing:.08em; box-shadow:0 22px 60px rgba(16,185,129,.35); }}

/* Lane 4: Captions */
.cap-zone {{ position:absolute; left:56px; right:56px; bottom:255px; height:170px; display:flex; align-items:center; justify-content:center; }}
.cap-pill {{ position:absolute; max-width:940px; padding:18px 34px; border-radius:20px; background:rgba(7,10,18,.90);
  border:1.5px solid rgba(255,255,255,.18); text-align:center; font:700 44px/1.22 "Satoshi", sans-serif; color:#E2E8F0;
  box-shadow:0 16px 38px rgba(0,0,0,.55); }}
.cw {{ display:inline-block; margin:0 6px; }}
.cw.emph-g {{ color:#34D399; font-weight:800; }}
.foot {{ position:absolute; bottom:160px; left:68px; right:68px; text-align:center; font:700 22px/1 "Space Grotesk", sans-serif; letter-spacing:.18em; color:rgba(255,255,255,.32); }}
.flash {{ position:absolute; inset:0; background:#FFFFFF; opacity:0; pointer-events:none; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div class="bg-rad"></div>
  <div class="bg-dots"></div>
  <div class="banner-lane">{banners_html}</div>

  <div class="phone2" id="phone">
    <i class="pbtn mute"></i><i class="pbtn vu"></i><i class="pbtn vd"></i><i class="pbtn pwr"></i>
    <div class="pscreen">
      <div class="sbar">
        <span>9:41</span>
        <div class="sb-icons">
          <svg width="20" height="14" viewBox="0 0 20 14"><rect x="0" y="9" width="3.5" height="5" rx="1" fill="#fff"/><rect x="5" y="6" width="3.5" height="8" rx="1" fill="#fff"/><rect x="10" y="3" width="3.5" height="11" rx="1" fill="#fff"/><rect x="15" y="0" width="3.5" height="14" rx="1" fill="#fff"/></svg>
          <svg width="18" height="14" viewBox="0 0 18 14"><path d="M9 11.2a1.8 1.8 0 1 1 0 3.6 1.8 1.8 0 0 1 0-3.6zm-4.5-2.6a6.4 6.4 0 0 1 9 0l-1.5 1.5a4.3 4.3 0 0 0-6 0zM1 5.1a11.3 11.3 0 0 1 16 0L15.5 6.6a9.2 9.2 0 0 0-13 0z" fill="#fff"/></svg>
          <svg width="28" height="14" viewBox="0 0 28 14"><rect x="1" y="1" width="22" height="12" rx="3.5" stroke="#fff" stroke-width="1.6" fill="none"/><rect x="3" y="3" width="18" height="8" rx="1.8" fill="#34D399"/><rect x="24.5" y="4.5" width="2.5" height="5" rx="1" fill="#fff"/></svg>
        </div>
      </div>
      <div class="island2"></div>

      <div class="scr lock-bg" id="scr0">
        <div class="lock-date">Monday, Dec 28</div>
        <div class="lock-time">06:58</div>
        <div class="ntf-list">
          <div class="ntf" id="ntf0"><div class="nic yt">YT</div><div class="ntxt"><b>YT · PUBLISHED</b><span>3:14 AM · Short went live automatically</span></div></div>
          <div class="ntf" id="ntf1"><div class="nic ig">IG</div><div class="ntxt"><b>IG · 14 Replies</b><span>4:02 AM · Auto-replied to PIPELINE</span></div></div>
          <div class="ntf" id="ntf2"><div class="nic sc">AI</div><div class="ntxt"><b>Daily Outlier Scout</b><span>6:00 AM · Found 10 breakout hooks</span></div></div>
          <div class="ntf" id="ntf3"><div class="nic em">@</div><div class="ntxt"><b>alerts@yourdomain.com</b><span>6:58 AM · Morning digest emailed</span></div></div>
        </div>
      </div>

      <div class="scr" id="scr1">
        <div class="chat-hdr"><div class="av">M</div><div><b>Marcus</b><span>Active now</span></div></div>
        <div class="chat-body">
          <div class="chat-ts">TODAY · 07:04 AM</div>
          <div class="bub in" id="m0">Bro did you stay up till 4 AM posting?</div>
          <div class="bub out" id="m1">Nah. I was asleep since 11.</div>
          <div class="bub in" id="m2">WAIT HOW?!</div>
          <div class="bub out" id="m3">My server doesn’t sleep.</div>
        </div>
      </div>

      <div class="scr" id="scr2">
        <div class="ssh-hdr"><span>reels-vps</span><span>CRON</span></div>
        <div class="ssh-box">
          <div class="lg" id="lg0"><span class="ts">03:14</span> <span class="ok">postiz</span><br>→ YT + IG published OK</div>
          <div class="lg" id="lg1"><span class="ts">*/5m</span> <span class="cy">comment_bot.py</span><br>→ IG + YT comments scanned</div>
          <div class="lg" id="lg2"><span class="ts">06:00</span> <span class="cy">scout_outliers.py</span><br>→ 10 viral hooks saved</div>
          <div class="lg" id="lg3"><span class="ts">06:58</span> <span class="ok">notify_email.py</span><br>→ Digest sent via SMTP</div>
          <div class="lg" id="lg4"><span class="ok">STATUS:</span> 0 errors · 24/7 UP</div>
        </div>
      </div>

      <div class="scr" id="scr3">
        <div class="st-title">3 Platforms Live</div>
        <div class="st-sub">ZERO MONTHLY FEES</div>
        <div class="ch-list">
          <div class="ch-card" id="ch0"><div class="ch-l"><div class="nic yt">YT</div><div><b>Your YouTube</b><span>YouTube Shorts</span></div></div><span class="pill-live">LIVE</span></div>
          <div class="ch-card" id="ch1"><div class="ch-l"><div class="nic ig">IG</div><div><b>@your_ig</b><span>Instagram Reels</span></div></div><span class="pill-live">LIVE</span></div>
          <div class="ch-card" id="ch2"><div class="ch-l"><div class="nic sc" style="background:#0EA5E9;">TT</div><div><b>@your_tiktok</b><span>TikTok Inbox</span></div></div><span class="pill-live">SYNCED</span></div>
        </div>
      </div>

      <div class="sheen"></div>
    </div>
  </div>

  <div class="stat-strip" id="stat-strip">
    <div class="st-pill"><b>$0</b><span>PER MONTH</span></div>
    <div class="st-pill"><b>30</b><span>NATIVE FPS</span></div>
    <div class="st-pill"><b>24/7</b><span>SERVER CRON</span></div>
  </div>

  <div class="cta-layer" id="cta-layer">
    <div class="cl1" id="cl1">SLEEP.</div>
    <div class="cl2" id="cl2">IT POSTS.</div>
    <div class="cta-btn" id="cta-btn">COMMENT “AGENT”</div>
  </div>

  <div class="cap-zone">{caps_html}</div>
  <div class="foot">POSTIZ · HYPERFRAMES · OPEN REELS</div>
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
        json.dumps({"name": "chat_drama", "hyperframes": HYPERFRAMES_VERSION}, indent=2),
        encoding="utf-8",
    )
    return total_dur


def make_qa_strip(mp4_path: Path, out_jpg: Path, duration: float) -> None:
    times = [duration * p for p in (0.08, 0.27, 0.48, 0.68, 0.84, 0.94)]
    tmp_dir = out_jpg.parent / "_qa_frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for i, ts in enumerate(times):
        fp = tmp_dir / f"f{i}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(fp)],
            check=True,
        )
        frames.append(fp)
    inputs = []
    for fp in frames:
        inputs += ["-i", str(fp)]
    fc = (
        "[0:v]scale=360:640[v0];[1:v]scale=360:640[v1];[2:v]scale=360:640[v2];"
        "[3:v]scale=360:640[v3];[4:v]scale=360:640[v4];[5:v]scale=360:640[v5];"
        "[v0][v1][v2]hstack=inputs=3[top];[v3][v4][v5]hstack=inputs=3[bot];"
        "[top][bot]vstack=inputs=2[out]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[out]", "-q:v", "3", str(out_jpg)],
        check=True,
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)


def render_one(fmt: str, out_dir: Path, skip_render: bool = False) -> None:
    spec = REELS[fmt]
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = out_dir / "audio"
    comp_dir = out_dir / "composition"
    audio_dir.mkdir(parents=True, exist_ok=True)

    metas = []
    for i, b in enumerate(spec["beats"]):
        wav = audio_dir / f"beat_{i:02d}_{b['id']}.wav"
        meta = synthesize_beat(b["voiceover"], wav, voice=spec["voice"], rate=spec["rate"])
        metas.append(meta)
        print(f"[{fmt}] TTS beat {i} ({b['id']}): {meta['duration']:.2f}s, {len(meta['words'])}w")

    if fmt == "vox_editorial":
        total_dur = build_vox_html(spec, metas, comp_dir)
    elif fmt == "chat_drama":
        total_dur = build_chat_html(spec, metas, comp_dir)
    else:
        raise SystemExit(f"Unknown format: {fmt}")

    (out_dir / "caption.txt").write_text("\n".join(spec["caption_lines"]) + "\n", encoding="utf-8")
    print(f"[{fmt}] Wrote {comp_dir / 'index.html'} (total {total_dur:.2f}s)")

    if skip_render:
        return

    env = os.environ.copy()
    env["PATH"] = f"{NODE22_BIN}:{env.get('PATH', '')}"
    final_mp4 = out_dir / "final_reel.mp4"
    cmd = ["npx", "-y", f"hyperframes@{HYPERFRAMES_VERSION}", "render", "-q", "delivery", "-o", str(final_mp4)]
    print(f"[{fmt}] RENDER: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=comp_dir, env=env, check=True)
    make_qa_strip(final_mp4, out_dir / "qa_strip.jpg", total_dur)
    print(f"[{fmt}] DONE -> {final_mp4} + {out_dir / 'qa_strip.jpg'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("format", choices=list(REELS.keys()))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip-render", action="store_true")
    args = ap.parse_args()
    render_one(args.format, args.out.resolve(), skip_render=args.skip_render)


if __name__ == "__main__":
    main()
