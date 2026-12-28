#!/usr/bin/env python3
"""@speedy_devv-inspired HyperFrames + GSAP motion-graphics Reel builder.

Renders crisp 1080x1920 30fps vertical Reels in Headless Chromium (HyperFrames
0.8.127 on Node 22) with WordBoundary-synced two-tone kinetic captions, Figma
selection bounding boxes, dark macOS terminals, GitHub repo cards, exploded
isometric architecture stacks, animated growth charts, and -14 LUFS audio.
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
BEAT_GAP = 0.22
LEAD_IN = 0.14
TAIL_OUT = 0.70


def norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", w.lower())


def group_caption_chunks(words: list[dict[str, Any]], max_words: int = 3, max_chars: int = 20) -> list[list[dict[str, Any]]]:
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
        if t.endswith((".", "?", "!", ",")):
            chunks.append(cur)
            cur = []
            cur_len = 0
    if cur:
        chunks.append(cur)
    return chunks


def render_word_html(word_text: str, emph_set: set[str], box_norm: str, wid: str) -> str:
    esc = html.escape(word_text)
    nw = norm_word(word_text)
    is_box = bool(box_norm and nw == box_norm)
    is_emph = is_box or (nw in emph_set)
    if is_box:
        return (
            f'<span class="cw emph" id="{wid}">'
            f'<span class="fbox" id="{wid}_box">'
            f'<i class="h tl"></i><i class="h tr"></i><i class="h bl"></i><i class="h br"></i>'
            f'{esc}</span></span>'
        )
    cls = "cw emph" if is_emph else "cw"
    return f'<span class="{cls}" id="{wid}">{esc}</span>'


def build_scene_html(idx: int, beat: dict[str, Any], start: float, end: float) -> tuple[str, str]:
    """Return (section_html, gsap_js) for one visual beat."""
    sid = f"s{idx}"
    stype = beat["scene_type"]
    dur = end - start
    t_in = start
    js_lines: list[str] = []

    glow_colors = {
        "terminal": "rgba(239,68,68,0.16)",
        "github_card": "rgba(59,130,246,0.18)",
        "iso_stack": "rgba(139,92,246,0.19)",
        "chart": "rgba(16,185,129,0.18)",
        "callout": "rgba(99,102,241,0.22)",
    }
    glow = glow_colors.get(stype, "rgba(59,130,246,0.16)")

    body = ""
    if stype == "terminal":
        cfg = beat["terminal"]
        lines_html = ""
        for li, ln in enumerate(cfg["lines"]):
            lcls = {"err": "t-err", "ok": "t-ok", "dim": "t-dim"}.get(ln["type"], "t-dim")
            lines_html += f'<div class="tline {lcls}" id="{sid}_l{li}">{html.escape(ln["text"])}</div>\n'
        body = f"""
        <div class="stage-center" id="{sid}_stage">
          <div class="mac-win" id="{sid}_win">
            <div class="mac-bar">
              <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
              <span class="mac-title">{html.escape(cfg["title"])}</span>
            </div>
            <div class="term-body">
              <div class="term-cmd"><span class="prompt">$</span> <span id="{sid}_cmd">{html.escape(cfg["command"])}</span><span class="cursor" id="{sid}_cur"></span></div>
              <div class="term-lines">{lines_html}</div>
              <div class="term-footer"><span class="prompt">&gt;</span><span class="block-cur" id="{sid}_bcur"></span></div>
            </div>
          </div>
          <div class="alert-pill" id="{sid}_pill">PAYWALL DETECTED</div>
        </div>"""
        js_lines.append(
            f'tl.fromTo("#{sid}_win", {{y:90, opacity:0, scale:.92, rotateX:10}}, {{y:0, opacity:1, scale:1, rotateX:0, duration:.48, ease:"power3.out", immediateRender:false}}, {t_in:.3f});'
        )
        n_lines = len(cfg["lines"])
        step = min(0.55, max(0.32, (dur - 0.9) / max(n_lines, 1)))
        for li, ln in enumerate(cfg["lines"]):
            lt = t_in + 0.48 + li * step
            js_lines.append(
                f'tl.fromTo("#{sid}_l{li}", {{x:-28, opacity:0}}, {{x:0, opacity:1, duration:.28, ease:"power2.out", immediateRender:false}}, {lt:.3f});'
            )
            if ln["type"] == "err" and li == 1:
                js_lines.append(
                    f'tl.fromTo("#{sid}_pill", {{scale:.6, opacity:0, y:16}}, {{scale:1, opacity:1, y:0, duration:.32, ease:"back.out(2.0)", immediateRender:false}}, {lt:.3f});'
                )
                js_lines.append(
                    f'tl.to("#cam", {{x:-9, duration:.05, yoyo:true, repeat:3, ease:"none"}}, {lt:.3f});'
                )
                js_lines.append(f'tl.set("#cam", {{x:0}}, {lt + 0.24:.3f});')
        js_lines.append(
            f'tl.to("#{sid}_bcur", {{opacity:0, duration:.26, yoyo:true, repeat:{max(2, int(dur * 2))}, ease:"steps(1)"}}, {t_in + 0.1:.3f});'
        )

    elif stype == "github_card":
        g = beat["github"]
        tags_html = "".join(f'<span class="gtag" id="{sid}_tag{i}">{html.escape(t)}</span>' for i, t in enumerate(g["tags"]))
        body = f"""
        <div class="stage-center" id="{sid}_stage">
          <div class="gh-card" id="{sid}_card">
            <div class="gh-top">
              <div class="gh-id">
                <svg class="gh-ico" viewBox="0 0 24 24" fill="currentColor"><path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.57.11.78-.25.78-.55v-2.16c-3.2.7-3.87-1.36-3.87-1.36-.52-1.33-1.28-1.69-1.28-1.69-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.18 1.76 1.18 1.03 1.76 2.69 1.25 3.35.96.1-.74.4-1.25.73-1.54-2.55-.29-5.23-1.28-5.23-5.68 0-1.25.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .96-.31 3.15 1.18a10.9 10.9 0 0 1 5.74 0c2.19-1.49 3.15-1.18 3.15-1.18.62 1.58.23 2.75.11 3.04.73.8 1.18 1.83 1.18 3.08 0 4.41-2.69 5.39-5.25 5.67.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.79.55A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z"/></svg>
                <div>
                  <div class="gh-org">{html.escape(g["org"])} /</div>
                  <div class="gh-repo">{html.escape(g["repo"])}</div>
                </div>
              </div>
              <div class="gh-badge">{html.escape(g["badge"])}</div>
            </div>
            <div class="gh-desc">{html.escape(g["description"])}</div>
            <div class="gh-tags">{tags_html}</div>
            <div class="gh-meta">
              <span class="gh-lang"><i style="background:{g["lang_color"]}"></i>{html.escape(g["lang"])}</span>
              <span class="gh-stars">★ <span id="{sid}_stars">0</span></span>
            </div>
          </div>
          <div class="gh-subline" id="{sid}_sub">MCP SERVER · DOCKER · SELF-HOSTED</div>
        </div>"""
        js_lines.append(
            f'tl.fromTo("#{sid}_card", {{y:100, opacity:0, scale:.92}}, {{y:0, opacity:1, scale:1, duration:.52, ease:"back.out(1.4)", immediateRender:false}}, {t_in:.3f});'
        )
        for i in range(len(g["tags"])):
            js_lines.append(
                f'tl.fromTo("#{sid}_tag{i}", {{y:18, opacity:0, scale:.9}}, {{y:0, opacity:1, scale:1, duration:.28, ease:"back.out(1.8)", immediateRender:false}}, {t_in + 0.45 + i * 0.14:.3f});'
            )
        star_target = int(g["stars"])
        js_lines.append(
            f'(() => {{ const o = {{v:0}}; const el = document.getElementById("{sid}_stars"); '
            f'tl.to(o, {{v:{star_target}, duration:1.1, ease:"power2.out", onUpdate:() => {{ el.textContent = Math.round(o.v).toLocaleString(); }}}}, {t_in + 0.35:.3f}); }})();'
        )
        js_lines.append(
            f'tl.fromTo("#{sid}_sub", {{opacity:0, y:16}}, {{opacity:1, y:0, duration:.4, ease:"power3.out", immediateRender:false}}, {t_in + 0.95:.3f});'
        )

    elif stype == "iso_stack":
        layers = beat["layers"]
        n = len(layers)
        gap_y = 148
        top_start = 52
        slabs_html = ""
        for i, lay in enumerate(layers):
            y_pos = top_start + i * gap_y
            side = lay["side"]
            c = lay["color"]
            line_cls = "lead-l" if side == "left" else "lead-r"
            lbl_cls = "iso-lbl left" if side == "left" else "iso-lbl right"
            slabs_html += f"""
            <div class="iso-row" id="{sid}_row{i}" style="top:{y_pos}px;">
              <div class="iso-slab" style="--c:{c};">
                <div class="slab-face">
                  <span class="slab-idx">0{i+1}</span>
                </div>
                <div class="slab-edge"></div>
              </div>
              <div class="{line_cls}" style="background:{c};"></div>
              <div class="{lbl_cls}">
                <div class="iso-name" style="color:{c};">{html.escape(lay["label"])}</div>
                <div class="iso-sub">{html.escape(lay["sub"])}</div>
              </div>
            </div>"""
        total_h = top_start + (n - 1) * gap_y + 220
        body = f"""
        <div class="stage-center" id="{sid}_stage">
          <div class="iso-wrap" style="height:{total_h}px;">
            <div class="iso-guide" id="{sid}_guide"></div>
            {slabs_html}
          </div>
        </div>"""
        js_lines.append(
            f'tl.fromTo("#{sid}_guide", {{scaleY:0, opacity:0}}, {{scaleY:1, opacity:1, duration:.5, ease:"power2.out", immediateRender:false}}, {t_in + 0.1:.3f});'
        )
        step = min(0.45, max(0.24, (dur - 0.8) / max(n, 1)))
        for i in range(n):
            rt = t_in + 0.2 + i * step
            js_lines.append(
                f'tl.fromTo("#{sid}_row{i}", {{y:-48, opacity:0, scale:.92}}, {{y:0, opacity:1, scale:1, duration:.42, ease:"back.out(1.5)", immediateRender:false}}, {rt:.3f});'
            )

    elif stype == "chart":
        ch = beat["chart"]
        bars_html = ""
        for i, b in enumerate(ch["bars"]):
            h_px = int(b["value"] * 4.4)
            hi_cls = "bar-fill hi" if b["highlight"] else "bar-fill"
            bars_html += f"""
            <div class="bar-col">
              <div class="bar-val" id="{sid}_bv{i}">{b["value"]}%</div>
              <div class="bar-track">
                <div class="{hi_cls}" id="{sid}_bf{i}" style="height:{h_px}px;"></div>
              </div>
              <div class="bar-lbl">{html.escape(b["label"])}</div>
            </div>"""
        body = f"""
        <div class="stage-center" id="{sid}_stage">
          <div class="chart-card" id="{sid}_card">
            <div class="chart-head">
              <div>
                <div class="chart-eye">{html.escape(ch["eyebrow"])}</div>
                <div class="chart-title">{html.escape(ch["headline"])}</div>
              </div>
              <div class="chart-delta" id="{sid}_delta">{html.escape(ch["delta"])}</div>
            </div>
            <div class="chart-grid">{bars_html}</div>
            <div class="chart-foot">{html.escape(ch["sub"])}</div>
          </div>
        </div>"""
        js_lines.append(
            f'tl.fromTo("#{sid}_card", {{y:80, opacity:0, scale:.94}}, {{y:0, opacity:1, scale:1, duration:.45, ease:"power3.out", immediateRender:false}}, {t_in:.3f});'
        )
        for i in range(len(ch["bars"])):
            bt = t_in + 0.35 + i * 0.24
            js_lines.append(
                f'tl.fromTo("#{sid}_bf{i}", {{scaleY:0}}, {{scaleY:1, duration:.55, ease:"power3.out", immediateRender:false}}, {bt:.3f});'
            )
            js_lines.append(
                f'tl.fromTo("#{sid}_bv{i}", {{opacity:0, y:12}}, {{opacity:1, y:0, duration:.3, ease:"power2.out", immediateRender:false}}, {bt + 0.2:.3f});'
            )
        js_lines.append(
            f'tl.fromTo("#{sid}_delta", {{scale:.5, opacity:0}}, {{scale:1, opacity:1, duration:.38, ease:"back.out(2.2)", immediateRender:false}}, {t_in + 0.95:.3f});'
        )

    else:  # callout
        co = beat["callout"]
        body = f"""
        <div class="stage-center" id="{sid}_stage">
          <div class="co-wrap">
            <div class="co-badge" id="{sid}_badge">{html.escape(co["badge"])}</div>
            <div class="co-hero" id="{sid}_hero">{html.escape(co["hero"])}</div>
            <div class="co-sub" id="{sid}_sub">{html.escape(co["sub"])}</div>
            <div class="co-pill" id="{sid}_pill">
              <span class="co-dot"></span>
              <span>{html.escape(co["comment_prompt"])}</span>
              <svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
            </div>
          </div>
        </div>"""
        js_lines.append(
            f'tl.fromTo("#{sid}_badge", {{opacity:0, y:20}}, {{opacity:1, y:0, duration:.35, ease:"power3.out", immediateRender:false}}, {t_in + 0.05:.3f});'
        )
        js_lines.append(
            f'tl.fromTo("#{sid}_hero", {{scale:1.9, opacity:0, filter:"blur(14px)"}}, {{scale:1, opacity:1, filter:"blur(0px)", duration:.46, ease:"power4.out", immediateRender:false}}, {t_in + 0.22:.3f});'
        )
        js_lines.append(
            f'tl.fromTo("#flash", {{opacity:.32}}, {{opacity:0, duration:.24, ease:"power2.out", immediateRender:false}}, {t_in + 0.22:.3f});'
        )
        js_lines.append(
            f'tl.fromTo("#{sid}_sub", {{opacity:0, y:18}}, {{opacity:1, y:0, duration:.38, ease:"power3.out", immediateRender:false}}, {t_in + 0.55:.3f});'
        )
        js_lines.append(
            f'tl.fromTo("#{sid}_pill", {{opacity:0, y:34, scale:.9}}, {{opacity:1, y:0, scale:1, duration:.45, ease:"back.out(1.9)", immediateRender:false}}, {t_in + 0.9:.3f});'
        )
        js_lines.append(
            f'tl.to("#{sid}_pill", {{scale:1.05, duration:.42, yoyo:true, repeat:{max(1, int((dur - 1.3) / 0.84))}, ease:"sine.inOut"}}, {t_in + 1.4:.3f});'
        )

    # Clean fade/slide entrance and exit for each scene layer
    js_lines.insert(0, f'tl.set("#{sid}", {{opacity:0}}, 0);')
    js_lines.insert(1, f'tl.to("#{sid}", {{opacity:1, duration:.18, ease:"power2.out"}}, {t_in:.3f});')
    js_lines.append(f'tl.to("#{sid}", {{opacity:0, y:-26, duration:.2, ease:"power2.in"}}, {max(t_in + 0.2, end - 0.2):.3f});')

    section_html = f"""
    <section class="scene" id="{sid}" data-start="{t_in:.3f}" data-duration="{dur:.3f}">
      <div class="glow" style="background:radial-gradient(58% 42% at 50% 60%, {glow}, transparent 70%);"></div>
      {body}
    </section>"""
    return section_html, "\n".join(js_lines)


def build_audio_master(
    beat_metas: list[dict[str, Any]],
    beat_starts: list[float],
    total_dur: float,
    out_wav: Path,
) -> None:
    """Mix TTS beats + subtle low ambient drone + minimal UI SFX -> -14 LUFS."""
    inputs: list[str] = []
    filters: list[str] = []
    labels: list[str] = []
    idx = 0

    # Ambient dark sci-fi drone (very subtle, -26 dB)
    drone_expr = "0.022*sin(2*PI*55*t)+0.015*sin(2*PI*82.41*t)+0.008*sin(2*PI*110*t)"
    inputs += ["-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", f"aevalsrc='{drone_expr}':s=48000:c=mono"]
    filters.append(f"[{idx}]lowpass=f=180,afade=t=in:st=0:d=0.6,afade=t=out:st={max(0, total_dur-0.8):.3f}:d=0.8,volume=0.85[bed]")
    labels.append("[bed]")
    idx += 1

    # Voiceover beats
    for bi, (meta, st) in enumerate(zip(beat_metas, beat_starts)):
        inputs += ["-i", meta["wav"]]
        delay_ms = int(st * 1000)
        filters.append(
            f"[{idx}]aresample=48000,aformat=sample_fmts=fltp,highpass=f=75,equalizer=f=6800:t=q:w=1.5:g=-2.0,"
            f"volume=1.0,adelay={delay_ms}|{delay_ms}[vo{bi}]"
        )
        labels.append(f"[vo{bi}]")
        idx += 1

    # Subtle transition whoosh on scene cuts after beat 0
    whoosh_path = ASSETS / "sfx" / "whoosh-fast-transition.mp3"
    if whoosh_path.exists():
        for ci, st in enumerate(beat_starts[1:]):
            inputs += ["-i", str(whoosh_path)]
            delay_ms = max(0, int((st - 0.12) * 1000))
            filters.append(
                f"[{idx}]aresample=48000,aformat=sample_fmts=fltp,volume=0.14,adelay={delay_ms}|{delay_ms}[wh{ci}]"
            )
            labels.append(f"[wh{ci}]")
            idx += 1

    # Soft confirmation chime on final CTA beat
    conf_path = ASSETS / "sfx" / "confirmation_001.ogg"
    if conf_path.exists() and beat_starts:
        inputs += ["-i", str(conf_path)]
        delay_ms = int((beat_starts[-1] + 0.25) * 1000)
        filters.append(
            f"[{idx}]aresample=48000,aformat=sample_fmts=fltp,volume=0.18,adelay={delay_ms}|{delay_ms}[cf0]"
        )
        labels.append("[cf0]")
        idx += 1

    mix_raw = out_wav.with_suffix(".raw.wav")
    mix_str = "".join(labels) + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0[out]"
    filters.append(mix_str)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-ac", "2", "-ar", "48000", str(mix_raw)],
        check=True,
    )

    # Two-pass linear loudnorm to -14.0 LUFS / -1.5 dBTP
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
        stats = json.loads(m.group(0))
        ln = (
            f"loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}"
        )
    else:
        ln = "loudnorm=I=-14:TP=-1.5:LRA=11"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(mix_raw), "-af", ln, "-ar", "48000", "-ac", "2", str(out_wav)],
        check=True,
    )
    mix_raw.unlink(missing_ok=True)


def write_composition(storyboard: dict[str, Any], beat_metas: list[dict[str, Any]], comp_dir: Path) -> float:
    comp_dir.mkdir(parents=True, exist_ok=True)
    # Real file copies (HyperFrames does not follow symlinks outside comp_dir)
    a_dir = comp_dir / "a"
    f_dir = a_dir / "fonts"
    f_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ASSETS / "gsap.min.js", a_dir / "gsap.min.js")
    for font_file in (ASSETS / "fonts").iterdir():
        if font_file.is_file():
            shutil.copy2(font_file, f_dir / font_file.name)

    beat_starts: list[float] = []
    beat_ends: list[float] = []
    t = LEAD_IN
    for meta in beat_metas:
        beat_starts.append(round(t, 4))
        t += meta["duration"] + BEAT_GAP
        beat_ends.append(round(t, 4))
    total_dur = round(t - BEAT_GAP + TAIL_OUT, 3)

    mix_wav = comp_dir / "mix.wav"
    build_audio_master(beat_metas, beat_starts, total_dur, mix_wav)

    sections_html: list[str] = []
    captions_html: list[str] = []
    gsap_js: list[str] = []

    for i, (beat, meta, st, en) in enumerate(zip(storyboard["beats"], beat_metas, beat_starts, beat_ends)):
        s_html, s_js = build_scene_html(i, beat, st, en)
        sections_html.append(s_html)
        gsap_js.append(s_js)

        emph_set = {norm_word(x) for x in beat.get("emphasis_words", [])}
        box_norm = norm_word(beat.get("box_word", ""))
        chunks = group_caption_chunks(meta["words"])
        for ci, chunk in enumerate(chunks):
            c_start = st + chunk[0]["start"]
            c_end = st + (chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else meta["duration"] + 0.14)
            cid = f"cap_{i}_{ci}"
            words_html = " ".join(
                render_word_html(w["text"], emph_set, box_norm, f"{cid}_w{wi}") for wi, w in enumerate(chunk)
            )
            captions_html.append(f'<div class="cap-chunk" id="{cid}">{words_html}</div>')
            gsap_js.append(f'tl.set("#{cid}", {{opacity:0}}, 0);')
            gsap_js.append(
                f'tl.fromTo("#{cid}", {{opacity:0, y:18, filter:"blur(6px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:.14, ease:"power3.out", immediateRender:false}}, {c_start:.3f});'
            )
            for wi, w in enumerate(chunk):
                wt = st + w["start"]
                wid = f"{cid}_w{wi}"
                gsap_js.append(
                    f'tl.fromTo("#{wid}", {{opacity:.42}}, {{opacity:1, duration:.08, immediateRender:false}}, {wt:.3f});'
                )
                if box_norm and norm_word(w["text"]) == box_norm:
                    gsap_js.append(
                        f'tl.fromTo("#{wid}_box", {{scale:.86}}, {{scale:1, duration:.24, ease:"back.out(2.4)", immediateRender:false}}, {wt:.3f});'
                    )
            gsap_js.append(f'tl.set("#{cid}", {{opacity:0}}, {max(c_start + 0.18, c_end - 0.02):.3f});')

    # Subtle grain stepping at 12fps
    n_grain = max(2, int(total_dur * 12))
    gsap_js.append(
        f'tl.to("#grain", {{backgroundPosition:"320px 240px", duration:{total_dur:.3f}, ease:"steps({n_grain})"}}, 0);'
    )

    page_html = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=1080, height=1920">
<title>{html.escape(storyboard.get("title", "Speedy AI Reel"))}</title>
<script src="a/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Satoshi"; src: url("a/fonts/Satoshi-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Clash Display"; src: url("a/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "Space Grotesk"; src: url("a/fonts/SpaceGrotesk.ttf") format("truetype"); font-weight: 300 700; }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #0A0A0D; }}
#root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: #0A0A0D; color: #fff; font-family: "Satoshi", sans-serif; }}
#cam {{ position: absolute; inset: 0; }}
.bg-base {{ position: absolute; inset: 0; background: radial-gradient(80% 60% at 50% 42%, #141419 0%, #0A0A0D 68%, #060608 100%); }}
.bg-dots {{ position: absolute; inset: 0; background-image: radial-gradient(rgba(255,255,255,.065) 1.5px, transparent 1.8px); background-size: 38px 38px;
  -webkit-mask-image: radial-gradient(ellipse 75% 65% at 50% 52%, #000 15%, transparent 100%); }}
.grain {{ position: absolute; inset: -60px; opacity: .055; pointer-events: none; mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>"); }}
.scene {{ position: absolute; inset: 0; pointer-events: none; }}
.glow {{ position: absolute; inset: 0; }}
.top-brand {{ position: absolute; top: 96px; left: 72px; right: 72px; display: flex; justify-content: space-between; align-items: center;
  font: 600 26px/1 "Space Grotesk", sans-serif; letter-spacing: .12em; color: rgba(255,255,255,.42); text-transform: uppercase; }}
.top-pill {{ padding: 10px 20px; border-radius: 999px; border: 1px solid rgba(255,255,255,.14); background: rgba(255,255,255,.04); color: rgba(255,255,255,.72); }}
.cap-zone {{ position: absolute; top: 270px; left: 64px; right: 64px; height: 220px; display: flex; align-items: center; justify-content: center; }}
.cap-chunk {{ position: absolute; left: 0; right: 0; text-align: center; font: 500 72px/1.18 "Satoshi", sans-serif; letter-spacing: -0.025em;
  color: #7D8492; text-shadow: 0 12px 32px rgba(0,0,0,.65); }}
.cw {{ display: inline-block; margin: 0 7px; }}
.cw.emph {{ font-weight: 800; color: #FFFFFF; }}
.fbox {{ position: relative; display: inline-block; padding: 2px 16px 6px; margin: 0 4px; color: #fff; font-weight: 800;
  border: 3.5px solid #3B82F6; background: rgba(59,130,246,.14); border-radius: 4px; box-shadow: 0 0 28px rgba(59,130,246,.32); }}
.fbox .h {{ position: absolute; width: 13px; height: 13px; background: #fff; border: 3px solid #3B82F6; border-radius: 2px; }}
.fbox .tl {{ top: -8px; left: -8px; }} .fbox .tr {{ top: -8px; right: -8px; }}
.fbox .bl {{ bottom: -8px; left: -8px; }} .fbox .br {{ bottom: -8px; right: -8px; }}

.stage-center {{ position: absolute; left: 64px; right: 64px; top: 580px; height: 960px; display: flex; flex-direction: column; align-items: center; justify-content: center; perspective: 1400px; }}

/* Terminal */
.mac-win {{ width: 920px; border-radius: 26px; background: #101217; border: 1.5px solid rgba(255,255,255,.14);
  box-shadow: 0 44px 110px rgba(0,0,0,.78), 0 0 0 1px rgba(255,255,255,.04); overflow: hidden; }}
.mac-bar {{ height: 64px; padding: 0 26px; background: #171A21; border-bottom: 1px solid rgba(255,255,255,.08); display: flex; align-items: center; gap: 12px; }}
.mac-bar .dot {{ width: 16px; height: 16px; border-radius: 50%; }}
.mac-bar .r {{ background: #FF5F56; }} .mac-bar .y {{ background: #FFBD2E; }} .mac-bar .g {{ background: #27C93F; }}
.mac-title {{ margin-left: 16px; font: 600 24px/1 "Space Grotesk", sans-serif; color: rgba(255,255,255,.52); }}
.term-body {{ padding: 44px 44px 38px; font-family: "JetBrains Mono", Menlo, monospace; font-size: 31px; line-height: 1.65; }}
.term-cmd {{ color: #fff; font-weight: 700; margin-bottom: 34px; word-break: break-word; }}
.prompt {{ color: #EF4444; font-weight: 800; margin-right: 12px; }}
.term-lines {{ min-height: 290px; display: flex; flex-direction: column; gap: 22px; }}
.t-dim {{ color: #7C8494; }}
.t-err {{ color: #F87171; font-weight: 700; text-shadow: 0 0 24px rgba(239,68,68,.35); }}
.t-ok {{ color: #34D399; font-weight: 700; text-shadow: 0 0 24px rgba(52,211,153,.3); }}
.term-footer {{ margin-top: 28px; padding-top: 24px; border-top: 1px solid rgba(255,255,255,.08); display: flex; align-items: center; }}
.block-cur {{ display: inline-block; width: 18px; height: 34px; background: #fff; border-radius: 2px; }}
.alert-pill {{ margin-top: 40px; padding: 14px 30px; border-radius: 999px; background: rgba(239,68,68,.15); border: 1.5px solid rgba(239,68,68,.6);
  color: #FCA5A5; font: 700 24px/1 "Space Grotesk", sans-serif; letter-spacing: .12em; }}

/* GitHub card */
.gh-card {{ width: 920px; padding: 48px; border-radius: 28px; background: #161B22; border: 1.5px solid #30363D;
  box-shadow: 0 44px 110px rgba(0,0,0,.78), 0 0 60px rgba(59,130,246,.08); }}
.gh-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; margin-bottom: 32px; }}
.gh-id {{ display: flex; align-items: center; gap: 22px; }}
.gh-ico {{ width: 64px; height: 64px; color: #E6EDF3; flex: none; }}
.gh-org {{ font: 500 30px/1.1 "Satoshi", sans-serif; color: #8B949E; }}
.gh-repo {{ font: 800 50px/1.08 "Clash Display", sans-serif; color: #58A6FF; letter-spacing: -0.02em; }}
.gh-badge {{ padding: 12px 22px; border-radius: 999px; background: rgba(16,185,129,.14); border: 1.5px solid rgba(16,185,129,.55);
  color: #6EE7B7; font: 700 24px/1 "Space Grotesk", sans-serif; white-space: nowrap; }}
.gh-desc {{ font: 500 34px/1.4 "Satoshi", sans-serif; color: #C9D1D9; margin-bottom: 32px; }}
.gh-tags {{ display: flex; flex-wrap: wrap; gap: 14px; margin-bottom: 38px; }}
.gtag {{ padding: 10px 22px; border-radius: 999px; background: rgba(56,139,253,.14); border: 1px solid rgba(56,139,253,.35);
  color: #79C0FF; font: 600 24px/1 "Space Grotesk", sans-serif; }}
.gh-meta {{ display: flex; justify-content: space-between; align-items: center; padding-top: 28px; border-top: 1px solid #30363D; font: 700 32px/1 "Satoshi", sans-serif; }}
.gh-lang {{ display: flex; align-items: center; gap: 12px; color: #E6EDF3; }}
.gh-lang i {{ width: 20px; height: 20px; border-radius: 50%; display: inline-block; }}
.gh-stars {{ color: #F2CC60; font-variant-numeric: tabular-nums; font-size: 38px; }}
.gh-subline {{ margin-top: 38px; font: 600 24px/1 "Space Grotesk", sans-serif; letter-spacing: .16em; color: rgba(255,255,255,.45); }}

/* Exploded Isometric Stack */
.iso-wrap {{ position: relative; width: 920px; }}
.iso-guide {{ position: absolute; left: 50%; top: 90px; bottom: 80px; width: 2px; margin-left: -1px; transform-origin: top center;
  background: linear-gradient(180deg, rgba(255,255,255,.28), rgba(255,255,255,.06)); }}
.iso-row {{ position: absolute; left: 0; right: 0; height: 150px; display: flex; align-items: center; justify-content: center; }}
.iso-slab {{ position: relative; width: 230px; height: 145px; transform: rotateX(58deg) rotateZ(-30deg); transform-style: preserve-3d; }}
.slab-face {{ position: absolute; inset: 0; border-radius: 18px;
  background: linear-gradient(135deg, color-mix(in srgb, var(--c) 34%, #111318), #111318 85%);
  border: 2.5px solid var(--c); box-shadow: 0 0 34px color-mix(in srgb, var(--c) 32%, transparent);
  display: flex; align-items: center; justify-content: center; }}
.slab-idx {{ font: 800 50px/1 "Clash Display", sans-serif; color: var(--c); opacity: .9; transform: rotateZ(30deg); }}
.slab-edge {{ position: absolute; left: 6px; right: 6px; bottom: -14px; height: 18px; border-radius: 0 0 14px 14px;
  background: color-mix(in srgb, var(--c) 62%, #000); transform: translateZ(-8px); }}
.lead-l, .lead-r {{ position: absolute; top: 50%; width: 72px; height: 2.5px; opacity: .82; }}
.lead-l {{ right: 576px; }} .lead-r {{ left: 576px; }}
.iso-lbl {{ position: absolute; top: 50%; transform: translateY(-50%); width: 248px; }}
.iso-lbl.left {{ left: 6px; text-align: right; }} .iso-lbl.right {{ right: 6px; text-align: left; }}
.iso-name {{ font: 800 28px/1.1 "Space Grotesk", sans-serif; letter-spacing: .06em; }}
.iso-sub {{ margin-top: 6px; font: 500 22px/1.25 "Satoshi", sans-serif; color: rgba(255,255,255,.58); }}

/* Chart */
.chart-card {{ width: 920px; padding: 48px; border-radius: 28px; background: #101217; border: 1.5px solid rgba(255,255,255,.14);
  box-shadow: 0 44px 110px rgba(0,0,0,.78); }}
.chart-head {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 48px; }}
.chart-eye {{ font: 700 22px/1 "Space Grotesk", sans-serif; letter-spacing: .14em; color: rgba(255,255,255,.45); margin-bottom: 14px; }}
.chart-title {{ font: 700 44px/1.12 "Clash Display", sans-serif; letter-spacing: 0; word-spacing: .06em; color: #fff; }}
.chart-delta {{ padding: 14px 24px; border-radius: 18px; background: rgba(16,185,129,.16); border: 1.5px solid rgba(16,185,129,.55);
  color: #34D399; font: 800 42px/1 "Clash Display", sans-serif; }}
.chart-grid {{ height: 460px; display: flex; align-items: flex-end; justify-content: space-between; gap: 36px; padding: 0 18px 28px;
  border-bottom: 2px solid rgba(255,255,255,.14); }}
.bar-col {{ flex: 1; display: flex; flex-direction: column; align-items: center; gap: 16px; }}
.bar-val {{ font: 800 30px/1 "Satoshi", sans-serif; color: rgba(255,255,255,.82); font-variant-numeric: tabular-nums; }}
.bar-track {{ width: 100%; display: flex; justify-content: center; align-items: flex-end; }}
.bar-fill {{ width: 118px; border-radius: 16px 16px 4px 4px; transform-origin: bottom center;
  background: linear-gradient(180deg, #3B4252, #222630); border: 1.5px solid rgba(255,255,255,.1); }}
.bar-fill.hi {{ background: linear-gradient(180deg, #34D399, #059669); border-color: #6EE7B7; box-shadow: 0 0 42px rgba(16,185,129,.42); }}
.bar-lbl {{ font: 700 24px/1 "Space Grotesk", sans-serif; color: rgba(255,255,255,.52); letter-spacing: .08em; }}
.chart-foot {{ margin-top: 28px; text-align: center; font: 600 26px/1 "Satoshi", sans-serif; color: rgba(255,255,255,.52); }}

/* Callout */
.co-wrap {{ display: flex; flex-direction: column; align-items: center; text-align: center; gap: 30px; }}
.co-badge {{ padding: 12px 26px; border-radius: 999px; background: rgba(99,102,241,.16); border: 1.5px solid rgba(129,140,248,.5);
  color: #A5B4FC; font: 700 24px/1 "Space Grotesk", sans-serif; letter-spacing: .16em; }}
.co-hero {{ font: 700 184px/0.95 "Clash Display", sans-serif; letter-spacing: -0.04em; color: #FFFFFF;
  text-shadow: 0 0 80px rgba(99,102,241,.42); }}
.co-sub {{ font: 500 36px/1.3 "Satoshi", sans-serif; color: #9CA3AF; }}
.co-pill {{ margin-top: 26px; display: inline-flex; align-items: center; gap: 18px; padding: 26px 46px; border-radius: 999px;
  background: #FFFFFF; color: #0A0A0D; font: 800 38px/1 "Satoshi", sans-serif; box-shadow: 0 22px 60px rgba(99,102,241,.38); }}
.co-dot {{ width: 16px; height: 16px; border-radius: 50%; background: #10B981; }}

.flash {{ position: absolute; inset: 0; background: #fff; opacity: 0; pointer-events: none; }}
.bottom-meta {{ position: absolute; bottom: 130px; left: 72px; right: 72px; text-align: center; font: 600 22px/1 "Space Grotesk", sans-serif;
  letter-spacing: .16em; color: rgba(255,255,255,.28); text-transform: uppercase; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
  <div id="cam">
    <div class="bg-base"></div>
    <div class="bg-dots"></div>
    {"".join(sections_html)}
    <div class="top-brand">
      <span>{html.escape(storyboard.get("topic", "AI PIPELINE"))}</span>
      <span class="top-pill">LANE A · 9:16</span>
    </div>
    <div class="cap-zone">{"".join(captions_html)}</div>
    <div class="bottom-meta">BUILT WITH HYPERFRAMES · GSAP · $0 STACK</div>
    <div class="grain" id="grain"></div>
    <div class="flash" id="flash"></div>
  </div>
  <audio id="mix" src="mix.wav" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(gsap_js)}
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
    (comp_dir / "index.html").write_text(page_html, encoding="utf-8")
    (comp_dir / "hyperframes.json").write_text(
        json.dumps({"name": "speedy_ai_reel", "hyperframes": HYPERFRAMES_VERSION}, indent=2),
        encoding="utf-8",
    )
    return total_dur


def write_caption(storyboard: dict[str, Any], out_path: Path) -> None:
    cm = storyboard.get("caption_meta", {})
    hook = cm.get("hook_question", storyboard.get("title", ""))
    kw = cm.get("keyword", "SETUP")
    follow = cm.get("follow_line", "Follow for more")
    lines = [
        hook,
        "",
        f"COMMENT {kw} to get the setup",
        "Rendered 100% automatically with open-source tools + HyperFrames",
        follow,
    ]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip-render", action="store_true")
    args = ap.parse_args()

    storyboard = json.loads(args.storyboard.read_text(encoding="utf-8"))
    out_dir = args.out.resolve()
    audio_dir = out_dir / "audio"
    comp_dir = out_dir / "composition"
    audio_dir.mkdir(parents=True, exist_ok=True)

    voice = storyboard.get("voice", "en-US-AndrewMultilingualNeural")
    rate = storyboard.get("rate", "+5%")

    beat_metas: list[dict[str, Any]] = []
    for i, beat in enumerate(storyboard["beats"]):
        wav_path = audio_dir / f"beat_{i:02d}_{beat['id']}.wav"
        meta = synthesize_beat(beat["voiceover"], wav_path, voice=voice, rate=rate)
        beat_metas.append(meta)
        print(f"[TTS] beat {i} ({beat['id']}): {meta['duration']:.2f}s, {len(meta['words'])} words")

    total_dur = write_composition(storyboard, beat_metas, comp_dir)
    write_caption(storyboard, out_dir / "caption.txt")
    print(f"[COMP] Wrote {comp_dir / 'index.html'} (total {total_dur:.2f}s)")

    if args.skip_render:
        return

    env = os.environ.copy()
    env["PATH"] = f"{NODE22_BIN}:{env.get('PATH', '')}"
    final_mp4 = out_dir / "final_reel.mp4"
    cmd = [
        "npx",
        "-y",
        f"hyperframes@{HYPERFRAMES_VERSION}",
        "render",
        "-q",
        "delivery",
        "-o",
        str(final_mp4),
    ]
    print(f"[RENDER] {' '.join(cmd)}")
    subprocess.run(cmd, cwd=comp_dir, env=env, check=True)
    print(f"[DONE] {final_mp4}")


if __name__ == "__main__":
    main()
