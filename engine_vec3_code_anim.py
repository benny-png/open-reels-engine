#!/usr/bin/env python3
"""Standalone 10-Style 3D Zanzibar Dhow Showcase Engine (v2 — WebGL Three.js Rebuild).

Rebuilt directly from micro-forensic inspection of `vec3_felt.mp4` (1.6M views) & `rahul_jatayu.mp4` (1.0M):
  - REAL living animated 3D Zanzibar Dhow in Three.js (`assets/three/three.module.js`) inside
    Playwright/Chromium SwiftShader WebGL (`618x1040` native viewport = 3.2x faster & razor crisp!):
      * Lofted curved wooden dhow hull with ribs, deck, upturned stempost & glowing brass prow lantern
      * Forward-raked lateen mast, angled yard spar, rigging stays & fluttering Swahili mast pennant
      * High-res 24x24 wind-billowing triangular lateen sail with animated vertex wave + seam canvas tex
      * Multi-directional displaced ocean waves + trailing V-wake foam + 3 flapping 3D seabirds
      * Distant Stone Town dome/palm coastal silhouette + drifting clouds + continuous camera orbit/bob
      * SEPARATE real `THREE.InstancedMesh` 3D cube-built Voxel Dhow + stepped oscillating voxel waves!
  - 10 genuinely distinct shaders / render pipelines sliced mid-action by a glowing razor vertical
    split-wipe blade (0.24s) locked tightly to `groove_beat.mp3`:
      01 Clay Studio   | 02 Blueprint CAD | 03 Ink Woodcut  | 04 16-Bit Pixel | 05 Synthwave
      06 3D Voxel      | 07 PS1 Retro CRT | 08 Lidar Holo   | 09 Matrix ASCII | 10 Golden Cinema
  - Sleek dark charcoal `#08090C` editorial frame + progressive 1-column left rail (`1)..10)`)
    highlighting active style in coral `#FF6B4A` with unreached entries blank (zero SaaS clutter!).
  - Deep close-mic baritone VO (`tts.py` v3 Gemini `Fenrir` single cohesive call, Whisper-sliced &
    locked ±15ms to each style wipe + CTA `"Comment DHOW for the code."`), mixed via `sfx_engine.py` v2
    with `groove_beat.mp3` (13-15 dB ducking contrast), subtle `ocean_ambience` bed, and varied tactile
    wipe foley (`camera_shutter`, `whoosh_flip`, `paper_turn`, `type_key`, `boing_pop`, `wood_thud`,
    `click_snap`, `riser_1s` -> `impact_boom_drop`).
  - Living 2x5 tilted showcase end card (`13.00–16.00s`, ZERO frozen frames!): plays live cached
    animation loops captured from all 10 real WebGL shaders gliding in opposing horizontal motion!
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent
NODE_BIN = Path("$HOME/.nvm/versions/node/v22.18.0/bin/node")
RENDER_MJS = ROOT / "render_webgl.mjs"
OUT_ROOT = ROOT / "out"

from sfx_engine import SR, master_reel_audio, _read_audio_ffmpeg, _write_wav_stereo
from tts import synthesize_beat, _run_whisper_raw

STYLE_STEP_S = 1.30
ENDCARD_DUR_S = 3.00
TOTAL_DUR_S = 10 * STYLE_STEP_S + ENDCARD_DUR_S  # 16.00s

DEFAULT_STYLES: list[dict[str, str]] = [
    {"id": "clay",      "name": "Clay Studio",    "spoken": "Clay"},
    {"id": "blueprint", "name": "Blueprint CAD",  "spoken": "Blueprint"},
    {"id": "woodcut",   "name": "Ink Woodcut",    "spoken": "Woodcut"},
    {"id": "pixel",     "name": "16-Bit Pixel",   "spoken": "Pixel"},
    {"id": "synthwave", "name": "Synthwave",      "spoken": "Synthwave"},
    {"id": "voxel",     "name": "3D Voxel",       "spoken": "Voxel"},
    {"id": "ps1",       "name": "PS1 Retro CRT",  "spoken": "P S one"},
    {"id": "lidar",     "name": "Lidar Hologram", "spoken": "Lidar"},
    {"id": "ascii",     "name": "Matrix ASCII",   "spoken": "ASCII"},
    {"id": "cinema",    "name": "Golden Cinema",  "spoken": "Cinema"},
]


def _resolve_node() -> str:
    return str(NODE_BIN) if NODE_BIN.exists() else (shutil.which("node") or "node")


def _norm_w(s: str) -> str:
    return "".join(ch for ch in s.lower() if ch.isalnum())


def _trim_silence(arr: np.ndarray, thr_db: float = -40.0, pad_s: float = 0.035) -> np.ndarray:
    """Trim leading/trailing silence from a mono float32 clip."""
    if len(arr) < 128:
        return arr
    thr = 10.0 ** (thr_db / 20.0)
    idx = np.where(np.abs(arr) >= thr)[0]
    if len(idx) == 0:
        return arr
    pad = int(pad_s * SR)
    i0 = max(0, int(idx[0]) - pad)
    i1 = min(len(arr), int(idx[-1]) + pad)
    return arr[i0:i1].copy()


def _build_baritone_vo_stem(out_wav: Path, duration: float, styles: list[dict[str, str]], cta_spoken: str = "Comment DHOW for the code.") -> dict[str, Any]:
    """Synthesize ONE cohesive Gemini Fenrir baritone call, Whisper-slice each style word + CTA,
    and place each clip accurately onto a 48kHz mono VO stem locked to `i * STYLE_STEP_S + 0.08`!
    """
    full_prompt = (
        "Clay. ... Blueprint. ... Woodcut. ... Pixel. ... Synthwave. ... "
        "Voxel. ... P S one. ... Lidar. ... ASCII. ... Cinema. ... "
        f"{cta_spoken}"
    )
    style_prompt = (
        "Deep calm confident cinema baritone narrator, dry close-mic studio condenser. "
        "Speak each short style label with crisp falling finality and a distinct clean silence pause "
        "between every item. Finish naturally on the short call to action."
    )
    n_total = int(round(duration * SR))
    master_vo = np.zeros(n_total, dtype=np.float32)

    with tempfile.TemporaryDirectory(prefix="vec3_vo_") as td:
        raw_wav = Path(td) / "baritone_all.wav"
        meta = synthesize_beat(
            full_prompt,
            raw_wav,
            voice="dramatic",
            engine="gemini_tts",
            style_prompt=style_prompt,
            polish=True,
            align=False,
        )
        print(f"[VEC3 VO] Synthesized via {meta['engine']}/{meta['voice']} dur={meta['duration']:.2f}s")
        mono = _read_audio_ffmpeg(raw_wav, sr=SR, channels=1)

        # Find acoustic speech islands via RMS envelope (fallback/anchor for exact non-clipped cuts!)
        win = int(0.015 * SR)
        m = max(1, len(mono) // win)
        rms = np.sqrt(np.mean(mono[: m * win].reshape(m, win) ** 2, axis=1) + 1e-12)
        active = rms >= (10.0 ** (-37.0 / 20.0))

        # Run Whisper raw word timings to label & group spoken segments reliably
        try:
            asr = _run_whisper_raw(raw_wav)
        except Exception as e:
            print(f"[VEC3 VO] Whisper failed ({e}), relying on silence islands")
            asr = []
        print(f"[VEC3 VO] Whisper words ({len(asr)}): {[w[0] for w in asr[:24]]}")

        # Build islands merging tiny internal gaps < 0.16s (keeps "P S one" and CTA phrase intact!)
        islands: list[tuple[float, float]] = []
        in_seg = False
        s0 = 0
        for i, flag in enumerate(active):
            if flag and not in_seg:
                s0 = i
                in_seg = True
            elif not flag and in_seg:
                t0 = s0 * 0.015
                t1 = i * 0.015
                if islands and (t0 - islands[-1][1]) < 0.22:
                    islands[-1] = (islands[-1][0], t1)
                elif (t1 - t0) >= 0.08:
                    islands.append((t0, t1))
                in_seg = False
        if in_seg:
            t0, t1 = s0 * 0.015, m * 0.015
            if islands and (t0 - islands[-1][1]) < 0.22:
                islands[-1] = (islands[-1][0], t1)
            elif (t1 - t0) >= 0.08:
                islands.append((t0, t1))

        print(f"[VEC3 VO] Silence islands ({len(islands)}): {[(round(a,2), round(b,2)) for a,b in islands]}")

        placed: list[dict[str, Any]] = []
        # Best case: exactly 11 islands (10 styles + 1 CTA)
        if len(islands) == 11:
            slices = [(a, b) for a, b in islands]
        else:
            # Whisper-guided boundary grouping for 10 words + CTA phrase
            targets = [
                "clay", "blueprint", "woodcut", "pixel", "synthwave",
                "voxel", "ps1", "lidar", "ascii", "cinema", "comment",
            ]
            slices = []
            if len(asr) >= 11:
                cursor = 0
                for ti, tgt in enumerate(targets):
                    if ti == 10:
                        # CTA takes remainder through end
                        t_start = asr[cursor][1] if cursor < len(asr) else (len(mono) / SR - 1.5)
                        t_end = asr[-1][2]
                        slices.append((max(0.0, t_start - 0.04), min(len(mono) / SR, t_end + 0.06)))
                        break
                    # Pick best match near cursor
                    found_i = cursor
                    if tgt == "ps1":
                        for k in range(cursor, min(len(asr), cursor + 5)):
                            nw = _norm_w(asr[k][0])
                            if nw in ("p", "ps", "ps1", "psone"):
                                found_i = k
                                break
                        # Extend through "one" / "1"
                        end_i = found_i
                        for k in range(found_i, min(len(asr), found_i + 4)):
                            if _norm_w(asr[k][0]) in ("one", "1", "ps1", "psone"):
                                end_i = k
                                break
                        t_start = asr[found_i][1]
                        t_end = asr[end_i][2]
                        cursor = end_i + 1
                    else:
                        for k in range(cursor, min(len(asr), cursor + 4)):
                            nw = _norm_w(asr[k][0])
                            if tgt[:3] in nw or nw[:3] in tgt:
                                found_i = k
                                break
                        t_start = asr[found_i][1]
                        t_end = asr[found_i][2]
                        cursor = found_i + 1
                    slices.append((max(0.0, t_start - 0.045), min(len(mono) / SR, t_end + 0.075)))
            else:
                # Even fallback across speech span
                total_len = len(mono) / SR
                step = total_len / 11.0
                slices = [(i * step, (i + 1) * step) for i in range(11)]

        # Place 10 style announcements locked to transitions + CTA at 13.22s
        for idx in range(11):
            t0, t1 = slices[idx]
            i0 = max(0, int(round(t0 * SR)))
            i1 = min(len(mono), int(round(t1 * SR)))
            clip = _trim_silence(mono[i0:i1], thr_db=-39.0, pad_s=0.03)
            if len(clip) < 64:
                continue
            # Slight peak normalize per word so every baritone label lands uniformly strong!
            pk = float(np.max(np.abs(clip)))
            if pk > 1e-4:
                clip = clip * (0.86 / pk)
            # Short 12ms fade in/out for zero clicks
            f_n = min(len(clip) // 4, int(0.012 * SR))
            if f_n > 2:
                clip[:f_n] *= np.linspace(0.0, 1.0, f_n, dtype=np.float32)
                clip[-f_n:] *= np.linspace(1.0, 0.0, f_n, dtype=np.float32)

            if idx < 10:
                target_t = idx * STYLE_STEP_S + 0.08
                max_len = int((STYLE_STEP_S - 0.14) * SR)
                if len(clip) > max_len:
                    clip = clip[:max_len]
                label = styles[idx]["spoken"]
            else:
                target_t = 10 * STYLE_STEP_S + 0.22  # 13.22s
                max_len = int((duration - target_t - 0.35) * SR)
                if len(clip) > max_len:
                    clip = clip[:max_len]
                label = cta_spoken

            st = int(round(target_t * SR))
            avail = min(n_total - st, len(clip))
            if avail > 0:
                master_vo[st : st + avail] = clip[:avail]
            placed.append({"label": label, "target_t": round(target_t, 3), "dur_s": round(avail / SR, 3)})

        # Write 48kHz mono PCM WAV
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        pcm16 = (np.clip(master_vo, -1.0, 1.0) * 32767.0).astype(np.int16)
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm16.tobytes())

        # Quick Whisper verify pass on final aligned stem
        try:
            verify_words = _run_whisper_raw(out_wav)
        except Exception:
            verify_words = []

        return {
            "engine": meta["engine"],
            "voice": meta["voice"],
            "placed": placed,
            "verify_whisper": [[w, round(a, 2), round(b, 2)] for w, a, b in verify_words],
        }


def _build_vec3_cues(duration: float) -> list[dict[str, Any]]:
    """Varied real tactile foley on every razor vertical split-wipe + Cinema climax boom."""
    wipe_sounds = [
        ("camera_shutter", -10.5),
        ("whoosh_flip", -9.5),
        ("paper_turn", -10.5),
        ("type_key", -10.5),
        ("boing_pop", -10.8),
        ("wood_thud", -9.5),
        ("click_snap", -10.5),
        ("whoosh_flip", -9.8),
        ("type_key", -10.2),
    ]
    cues: list[dict[str, Any]] = [
        {"type": "sail_flap", "t": 0.14, "gain_db": -12.5, "event": "dhow_open_sail"},
    ]
    for i in range(1, 10):
        t = round(i * STYLE_STEP_S, 3)
        snd, g = wipe_sounds[(i - 1) % len(wipe_sounds)]
        if i == 9:
            # Build tension right into 10 Golden Cinema!
            cues.append({"type": "riser_1s", "t": round(t - 0.55, 3), "gain_db": -12.5, "dur": 0.72, "event": "riser_cinema"})
            cues.append({"type": "impact_boom_drop", "t": t, "gain_db": -7.5, "event": "style_10_cinema_drop"})
        else:
            cues.append({"type": snd, "t": t, "gain_db": g, "pan": -0.18 if i % 2 else 0.18, "event": f"wipe_style_{i+1}"})
    # Subtle end-card reveal expand whoosh + sparkle chime
    cues.append({"type": "whoosh_zoom", "t": round(10 * STYLE_STEP_S, 3), "gain_db": -9.0, "event": "endcard_expand"})
    cues.append({"type": "chime", "t": round(min(duration - 0.5, 13.38), 3), "gain_db": -12.0, "event": "cta_glint"})
    return cues


def _build_vec3_html(spec: dict[str, Any], duration: float) -> str:
    styles = list(DEFAULT_STYLES)
    payload = json.dumps({
        "id": str(spec.get("id") or "vec3_01_zanzibar_dhow_10styles"),
        "headline_top": "10 Shader Styles",
        "headline_italic": "of a Zanzibar Dhow",
        "sub_badge": "Three.js · Live GLSL · Zero Credits",
        "cta_keyword": str(spec.get("cta_keyword") or "DHOW").upper(),
        "cta_sub": "for the Three.js Code",
        "watermark": str(spec.get("watermark") or "@your_handle"),
        "styles": styles,
        "style_step": STYLE_STEP_S,
        "endcard_start": 10 * STYLE_STEP_S,
        "duration": float(duration),
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
<title>10 Shader Styles — Zanzibar Dhow (Three.js WebGL)</title>
<style>
  @font-face {{ font-family: 'ClashDisplayV'; src: url('/assets/fonts/ClashDisplay-Variable.ttf') format('truetype'); font-weight: 400 700; font-display: block; }}
  @font-face {{ font-family: 'InstrumentSerifV'; src: url('/assets/fonts/InstrumentSerif-Italic.ttf') format('truetype'); font-style: italic; font-weight: 400; font-display: block; }}
  @font-face {{ font-family: 'SpaceGroteskV'; src: url('/assets/fonts/SpaceGrotesk.ttf') format('truetype'); font-weight: 400 700; font-display: block; }}
  @font-face {{ font-family: 'JetBrainsMonoV'; src: url('/assets/fonts/JetBrainsMono-Variable.ttf') format('truetype'); font-weight: 400 700; font-display: block; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #08090C; }}
  canvas {{ display: block; width: 1080px; height: 1920px; }}
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script type="module">
import * as THREE from '/assets/three/three.module.js';

const CFG = {payload};
const W = 1080, H = 1920;
const CARD_X = 412, CARD_Y = 398, CARD_W = 612, CARD_H = 1044, CARD_R = 28;
const STEP = CFG.style_step;
const WIPE_DUR = 0.24;

const mainCv = document.getElementById('c');
const ctx = mainCv.getContext('2d', {{ alpha: false }});

// Offscreen buffers for razor split-wipe, pixel art, ASCII sampling & living end-card cache!
const glCv = document.createElement('canvas');
glCv.width = CARD_W; glCv.height = CARD_H;

const prevCv = document.createElement('canvas');
prevCv.width = CARD_W; prevCv.height = CARD_H;
const pctx = prevCv.getContext('2d', {{ alpha: false }});

const curCv = document.createElement('canvas');
curCv.width = CARD_W; curCv.height = CARD_H;
const cctx = curCv.getContext('2d', {{ alpha: false }});

const pixCv = document.createElement('canvas');
pixCv.width = 152; pixCv.height = 260;
const pixCtx = pixCv.getContext('2d', {{ alpha: false }});

const asciiSample = document.createElement('canvas');
asciiSample.width = 90; asciiSample.height = 66;
const asCtx = asciiSample.getContext('2d', {{ willReadFrequently: true }});

const TILE_W = 192, TILE_H = 316;
const liveTiles = Array.from({{ length: 10 }}, () => []); // array of canvas animation snapshots per style

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const inv = (a, b, v) => clamp((v - a) / (b - a));
const smooth = (t) => {{ t = clamp(t); return t * t * (3 - 2 * t); }};
const easeOut = (t) => 1 - Math.pow(1 - clamp(t), 3);
const backOut = (t) => {{ t = clamp(t); const c1 = 1.9, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); }};
function rng(seed) {{ let s = (seed >>> 0) || 1; return () => {{ s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; }}; }}

const STARS = Array.from({{ length: 65 }}, (_, i) => {{
  const r = rng(701 + i * 31);
  return {{ x: r() * W, y: r() * H, s: 0.9 + r() * 2.0, ph: r() * Math.PI * 2, sp: 0.8 + r() * 1.4 }};
}});

// ---------- Three.js WebGL Renderer ----------
const renderer = new THREE.WebGLRenderer({{
  canvas: glCv,
  antialias: true,
  preserveDrawingBuffer: true,
  powerPreference: 'default',
}});
renderer.setPixelRatio(1);
renderer.setSize(CARD_W, CARD_H, false);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
window.__glRenderer = renderer.getContext().getParameter(renderer.getContext().RENDERER) || 'webgl-threejs';

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, CARD_W / CARD_H, 0.1, 140);

// ---------- Sky Dome Shader (swapped smoothly per style!) ----------
const skyGeo = new THREE.SphereGeometry(62, 24, 16);
const skyMat = new THREE.ShaderMaterial({{
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: {{
    uTop: {{ value: new THREE.Color('#2B436E') }},
    uMid: {{ value: new THREE.Color('#E89A68') }},
    uHor: {{ value: new THREE.Color('#FFD29A') }},
    uSunPos: {{ value: new THREE.Vector3(0, 0.18, -1).normalize() }},
    uSunCol: {{ value: new THREE.Color('#FFF1B8') }},
    uSunSize: {{ value: 0.08 }},
    uStripes: {{ value: 0.0 }},
    uTime: {{ value: 0.0 }},
  }},
  vertexShader: `
    varying vec3 vDir;
    void main() {{
      vDir = normalize(position);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }}
  `,
  fragmentShader: `
    uniform vec3 uTop, uMid, uHor, uSunPos, uSunCol;
    uniform float uSunSize, uStripes, uTime;
    varying vec3 vDir;
    void main() {{
      float h = clamp(vDir.y * 1.45 + 0.08, 0.0, 1.0);
      vec3 col = mix(uHor, uMid, smoothstep(0.0, 0.36, h));
      col = mix(col, uTop, smoothstep(0.28, 0.92, h));
      float d = max(dot(normalize(vDir), normalize(uSunPos)), 0.0);
      float disc = smoothstep(1.0 - uSunSize * 0.18, 1.0 - uSunSize * 0.12, d);
      float glow = pow(d, 9.0) * 0.55;
      if (uStripes > 0.5) {{
        float band = step(0.32, fract(vDir.y * 22.0 - uTime * 0.08));
        disc *= mix(1.0, band, smoothstep(0.22, -0.02, vDir.y));
      }}
      col += uSunCol * (disc * 0.92 + glow * 0.72);
      gl_FragColor = vec4(col, 1.0);
    }}
  `,
}});
const skyMesh = new THREE.Mesh(skyGeo, skyMat);
scene.add(skyMesh);

// ---------- Lights ----------
const hemi = new THREE.HemisphereLight('#FFDCC2', '#1B4B6B', 0.95);
const keyLight = new THREE.DirectionalLight('#FFE2B0', 2.4);
keyLight.position.set(-4, 7, -6);
const rimLight = new THREE.DirectionalLight('#60EFFF', 1.15);
rimLight.position.set(5, 3, 5);
const lanternPt = new THREE.PointLight('#FFB347', 4.5, 9.0, 1.4);
scene.add(hemi, keyLight, rimLight);

// ---------- Procedural Sail Canvas Texture (woven cream + stitched seams + stripe) ----------
function makeSailTexture() {{
  const c = document.createElement('canvas'); c.width = 512; c.height = 512;
  const g = c.getContext('2d');
  g.fillStyle = '#F7EEDB'; g.fillRect(0, 0, 512, 512);
  // Subtle woven linen bands & seams
  for (let x = 0; x < 512; x += 64) {{
    g.fillStyle = x % 128 === 0 ? 'rgba(180,150,115,0.11)' : 'rgba(255,250,240,0.08)';
    g.fillRect(x, 0, 64, 512);
    g.strokeStyle = 'rgba(120,88,58,0.28)'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 512); g.stroke();
  }}
  // Terracotta Zanzibar sail accent stripe
  g.fillStyle = '#C94B2B'; g.fillRect(0, 405, 512, 24);
  g.fillStyle = '#D99B29'; g.fillRect(0, 434, 512, 8);
  const tx = new THREE.CanvasTexture(c);
  tx.colorSpace = THREE.SRGBColorSpace;
  return tx;
}}
const sailTex = makeSailTexture();

// ---------- Procedural Mahogany Plank Texture ----------
function makeWoodTexture() {{
  const c = document.createElement('canvas'); c.width = 256; c.height = 256;
  const g = c.getContext('2d');
  g.fillStyle = '#6B3B1E'; g.fillRect(0, 0, 256, 256);
  for (let y = 0; y < 256; y += 32) {{
    g.fillStyle = y % 64 === 0 ? '#784423' : '#5E3219';
    g.fillRect(0, y, 256, 30);
    g.fillStyle = '#331A0B'; g.fillRect(0, y + 30, 256, 2);
  }}
  const tx = new THREE.CanvasTexture(c);
  tx.colorSpace = THREE.SRGBColorSpace;
  tx.wrapS = tx.wrapT = THREE.RepeatWrapping;
  tx.repeat.set(2, 1);
  return tx;
}}
const woodTex = makeWoodTexture();

// ---------- PS1 Shader Patch Helper (from low-poly/template.html!) ----------
function patchPS1(mat) {{
  mat.onBeforeCompile = (sh) => {{
    sh.vertexShader = sh.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
      if (gl_Position.w > 0.0) {{
        vec2 sn = vec2(96.0, 160.0);
        gl_Position.xy = floor(gl_Position.xy / gl_Position.w * sn + 0.5) / sn * gl_Position.w;
      }}`);
    sh.fragmentShader = sh.fragmentShader.replace('#include <dithering_fragment>', `#include <dithering_fragment>
      {{ const float BY[16] = float[16](0.,8.,2.,10.,12.,4.,14.,6.,3.,11.,1.,9.,15.,7.,13.,5.);
         ivec2 q = ivec2(mod(gl_FragCoord.xy, 4.0));
         float th = (BY[q.x + q.y * 4] + 0.5) / 16.0 - 0.5;
         gl_FragColor.rgb = clamp(floor(gl_FragColor.rgb * 23.0 + th + 0.5) / 23.0, 0.0, 1.0); }}`);
  }};
  mat.customProgramCacheKey = () => 'ps1_dhow';
  return mat;
}}

// ---------- Lofted 3D Zanzibar Dhow Construction ----------
function buildHullGeometry() {{
  // Parametric double-ended curved teak hull with high upturned stempost!
  const nx = 22, nv = 12;
  const pos = [], uvs = [], idx = [];
  for (let i = 0; i <= nx; i++) {{
    const u = i / nx; // 0 = stern (-2.2), 1 = prow (+2.6)
    const x = lerp(-2.2, 2.65, u);
    const beamFactor = Math.sin(Math.pow(u, 0.85) * Math.PI);
    const halfBeam = 0.04 + 0.88 * beamFactor;
    const keelY = -0.35 + Math.pow(Math.max(0, u - 0.65) / 0.35, 2.0) * 1.15 + Math.pow(Math.max(0, 0.25 - u) / 0.25, 2.0) * 0.45;
    const sheerY = 0.48 + Math.pow(u, 2.6) * 0.92 + Math.pow(1 - u, 2.4) * 0.42;
    for (let j = 0; j <= nv; j++) {{
      const v = j / nv; // 0..1 port -> keel -> starboard
      const ang = lerp(-Math.PI * 0.5, Math.PI * 0.5, v);
      const z = Math.sin(ang) * halfBeam;
      const depth = Math.cos(ang);
      const y = lerp(sheerY, keelY, Math.pow(depth, 0.72));
      pos.push(x, y, z);
      uvs.push(u * 2.0, v);
    }}
  }}
  const stride = nv + 1;
  for (let i = 0; i < nx; i++) {{
    for (let j = 0; j < nv; j++) {{
      const a = i * stride + j;
      const b = (i + 1) * stride + j;
      const c = (i + 1) * stride + j + 1;
      const d = i * stride + j + 1;
      idx.push(a, b, d, b, c, d);
    }}
  }}
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  return geo;
}}

function buildSailGeometry() {{
  // 22x22 curved billowing triangular lateen sail!
  const N = 22;
  const pos = [], uvs = [], idx = [];
  for (let i = 0; i <= N; i++) {{
    const u = i / N;
    for (let j = 0; j <= N; j++) {{
      const v = j / N;
      // Store rest triangle coords; dynamic wind curve applied in updateDhow(t)!
      pos.push(0, 0, 0);
      uvs.push(u, 1 - v);
    }}
  }}
  const s = N + 1;
  for (let i = 0; i < N; i++) {{
    for (let j = 0; j < N; j++) {{
      const a = i * s + j, b = (i + 1) * s + j, c = (i + 1) * s + j + 1, d = i * s + j + 1;
      idx.push(a, b, d, b, c, d);
    }}
  }}
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex(idx);
  geo.userData.N = N;
  return geo;
}}

const heroGroup = new THREE.Group();
scene.add(heroGroup);

const boatGroup = new THREE.Group();
heroGroup.add(boatGroup);

const hullGeo = buildHullGeometry();
const deckGeo = new THREE.ShapeGeometry(new THREE.Shape([
  new THREE.Vector2(-2.05, 0), new THREE.Vector2(-1.0, 0.72), new THREE.Vector2(0.4, 0.78),
  new THREE.Vector2(2.3, 0), new THREE.Vector2(0.4, -0.78), new THREE.Vector2(-1.0, -0.72)
]));
deckGeo.rotateX(Math.PI * 0.5);

const hullMat = new THREE.MeshStandardMaterial({{ color: '#6E3C1F', map: woodTex, roughness: 0.76, metalness: 0.05, side: THREE.DoubleSide }});
const trimMat = new THREE.MeshStandardMaterial({{ color: '#D49A52', roughness: 0.65, metalness: 0.1 }});
const sailMat = new THREE.MeshStandardMaterial({{ color: '#FFF4DE', map: sailTex, roughness: 0.85, side: THREE.DoubleSide }});
const lanternMat = new THREE.MeshStandardMaterial({{ color: '#FFE8A3', emissive: '#FFAA2B', emissiveIntensity: 2.5, roughness: 0.25 }});

const hullMesh = new THREE.Mesh(hullGeo, hullMat);
boatGroup.add(hullMesh);
// Outline mesh for Ink Woodcut!
const hullOutline = new THREE.Mesh(hullGeo, new THREE.MeshBasicMaterial({{ color: '#11100E', side: THREE.BackSide }}));
hullOutline.scale.set(1.03, 1.045, 1.05);
hullOutline.visible = false;
boatGroup.add(hullOutline);

const deckMesh = new THREE.Mesh(deckGeo, trimMat);
deckMesh.position.y = 0.44;
boatGroup.add(deckMesh);

// Mast & diagonal lateen yard spar aligned EXACTLY to sail corners A -> B!
const mastGeo = new THREE.CylinderGeometry(0.055, 0.095, 4.15, 10);
const mastMesh = new THREE.Mesh(mastGeo, hullMat);
mastMesh.position.set(0.15, 2.25, 0);
mastMesh.rotation.z = -0.08;
boatGroup.add(mastMesh);

// Sail corner constants (authentic broad billowing Zanzibar lateen triangle!)
const SAIL_A = new THREE.Vector3(2.38, 1.44, 0.04);   // low forward tack at bowstem
const SAIL_B = new THREE.Vector3(-1.35, 5.25, 0.04);  // high aft-swept yard peak
const SAIL_C = new THREE.Vector3(-1.95, 1.32, 0.32);  // aft clew near stern

const yardVec = new THREE.Vector3().subVectors(SAIL_B, SAIL_A);
const yardGeo = new THREE.CylinderGeometry(0.042, 0.062, yardVec.length() + 0.55, 8);
const yardMesh = new THREE.Mesh(yardGeo, trimMat);
yardMesh.position.copy(SAIL_A).add(SAIL_B).multiplyScalar(0.5);
yardMesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), yardVec.clone().normalize());
boatGroup.add(yardMesh);

// Lateen billowing sail
const sailGeo = buildSailGeometry();
const sailMesh = new THREE.Mesh(sailGeo, sailMat);
boatGroup.add(sailMesh);
const sailOutline = new THREE.Mesh(sailGeo, new THREE.MeshBasicMaterial({{ color: '#11100E', side: THREE.BackSide }}));
sailOutline.visible = false;
boatGroup.add(sailOutline);

// Fluttering masthead pennant ribbon attached right at high yard peak!
const penGeo = new THREE.PlaneGeometry(1.18, 0.22, 10, 1);
const penMat = new THREE.MeshStandardMaterial({{ color: '#D93829', emissive: '#6E140B', emissiveIntensity: 0.45, side: THREE.DoubleSide }});
const penMesh = new THREE.Mesh(penGeo, penMat);
penMesh.position.set(SAIL_B.x - 0.58, SAIL_B.y + 0.08, 0.06);
boatGroup.add(penMesh);

// Crisp flat sun disc specifically for Woodcut vermilion sun & Cinema warm orb
const sunDisc = new THREE.Mesh(
  new THREE.CircleGeometry(3.4, 32),
  new THREE.MeshBasicMaterial({{ color: '#D63228' }})
);
sunDisc.position.set(-1.5, 4.6, -26);
sunDisc.visible = false;
scene.add(sunDisc);

// Rigging lines
const rigPts = [
  new THREE.Vector3(0.32, 4.22, 0), new THREE.Vector3(2.58, 1.40, 0),
  new THREE.Vector3(0.32, 4.22, 0), new THREE.Vector3(-2.15, 0.90, 0),
  new THREE.Vector3(0.32, 4.22, 0), new THREE.Vector3(-0.35, 0.56, 0.72),
  new THREE.Vector3(0.32, 4.22, 0), new THREE.Vector3(-0.35, 0.56, -0.72),
  new THREE.Vector3(SAIL_C.x, SAIL_C.y, SAIL_C.z), new THREE.Vector3(-2.05, 0.85, 0.35),
];
const rigLine = new THREE.LineSegments(
  new THREE.BufferGeometry().setFromPoints(rigPts),
  new THREE.LineBasicMaterial({{ color: '#D9C5A8', transparent: true, opacity: 0.65 }})
);
boatGroup.add(rigLine);

// Brass prow lantern + glowing point light
const lanternGroup = new THREE.Group();
lanternGroup.position.set(2.58, 1.44, 0);
const lantBulb = new THREE.Mesh(new THREE.OctahedronGeometry(0.14, 1), lanternMat);
lanternGroup.add(lantBulb);
lanternGroup.add(lanternPt);
boatGroup.add(lanternGroup);

// Wireframe edges overlays for Blueprint & Synthwave!
const hullWire = new THREE.LineSegments(new THREE.EdgesGeometry(hullGeo, 14), new THREE.LineBasicMaterial({{ color: '#4BE8FF' }}));
hullWire.visible = false;
boatGroup.add(hullWire);
const sailWire = new THREE.LineSegments(new THREE.WireframeGeometry(sailGeo), new THREE.LineBasicMaterial({{ color: '#4BE8FF', transparent: true, opacity: 0.72 }}));
sailWire.visible = false;
boatGroup.add(sailWire);

// ---------- Displaced Ocean Plane + Trailing V-Wake ----------
const OCEAN_SEG = 44;
const oceanGeo = new THREE.PlaneGeometry(58, 58, OCEAN_SEG, OCEAN_SEG);
oceanGeo.rotateX(-Math.PI * 0.5);
const oceanMat = new THREE.MeshStandardMaterial({{ color: '#0E4E6E', roughness: 0.24, metalness: 0.35, flatShading: false }});
const oceanMesh = new THREE.Mesh(oceanGeo, oceanMat);
heroGroup.add(oceanMesh);

const oceanWire = new THREE.LineSegments(
  new THREE.WireframeGeometry(oceanGeo),
  new THREE.LineBasicMaterial({{ color: '#00F5FF', transparent: true, opacity: 0.45 }})
);
oceanWire.position.y = 0.03;
oceanWire.visible = false;
heroGroup.add(oceanWire);

// V-Wake foam beads behind stern
const WAKE_N = 32;
const wakeGeo = new THREE.BoxGeometry(0.24, 0.05, 0.14);
const wakeMat = new THREE.MeshBasicMaterial({{ color: '#F0FAFF', transparent: true, opacity: 0.62 }});
const wakeInst = new THREE.InstancedMesh(wakeGeo, wakeMat, WAKE_N);
heroGroup.add(wakeInst);

// 3 Flapping Seabirds
const birds = [];
for (let i = 0; i < 3; i++) {{
  const b = new THREE.Group();
  const wingGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(0, 0, 0.12), new THREE.Vector3(0.46, 0, -0.08), new THREE.Vector3(0, 0, -0.14),
  ]);
  wingGeo.computeVertexNormals();
  const wm = new THREE.MeshBasicMaterial({{ color: '#18202B', side: THREE.DoubleSide }});
  const lw = new THREE.Mesh(wingGeo, wm); lw.scale.x = -1;
  const rw = new THREE.Mesh(wingGeo, wm);
  b.add(lw, rw);
  heroGroup.add(b);
  birds.push({{ group: b, lw, rw, mat: wm, rad: 3.4 + i * 1.1, y: 4.5 + i * 0.65, sp: 0.45 + i * 0.12, ph: i * 2.1 }});
}}

// Distant Stone Town low coral-wall domes & swaying palm silhouettes (Swahili horizon!)
const coastMat = new THREE.MeshBasicMaterial({{ color: '#1D293A' }});
const coastGroup = new THREE.Group();
const islandBase = new THREE.Mesh(new THREE.CylinderGeometry(16, 17, 0.55, 24), coastMat);
islandBase.scale.set(1.0, 1.0, 0.18);
islandBase.position.set(0, -0.1, -24);
coastGroup.add(islandBase);
// Subtle low arched domes + mosque minaret tip + coconut palms
for (const dx of [-5.8, -1.6, 4.8]) {{
  const dome = new THREE.Mesh(new THREE.SphereGeometry(0.68, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.5), coastMat);
  dome.position.set(dx, 0.18, -24);
  coastGroup.add(dome);
}}
for (const px of [-8.2, -4.0, 2.4, 6.9, 9.2]) {{
  const tr = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.11, 1.45, 6), coastMat);
  tr.position.set(px, 0.72, -23.6);
  tr.rotation.z = px > 0 ? -0.16 : 0.14;
  coastGroup.add(tr);
  for (let f = 0; f < 5; f++) {{
    const fr = new THREE.Mesh(new THREE.ConeGeometry(0.18, 0.78, 4), coastMat);
    fr.position.set(px + (px > 0 ? 0.12 : -0.1), 1.42, -23.6);
    fr.rotation.z = (f - 2) * 0.72;
    coastGroup.add(fr);
  }}
}}
heroGroup.add(coastGroup);

const cloudMat = new THREE.MeshLambertMaterial({{ color: '#FFF4E6', flatShading: true }});
const clouds = [];
for (let i = 0; i < 4; i++) {{
  const cg = new THREE.Group();
  for (let p = 0; p < 3; p++) {{
    const s = new THREE.Mesh(new THREE.IcosahedronGeometry(1.15 - Math.abs(p - 1) * 0.25, 0), cloudMat);
    s.position.set((p - 1) * 1.15, (p === 1 ? 0.35 : 0), 0);
    s.scale.set(1.2, 0.72, 0.75);
    cg.add(s);
  }}
  cg.position.set(-10 + i * 7.5, 5.6 + (i % 2) * 1.1, -18 - i * 1.5);
  heroGroup.add(cg);
  clouds.push(cg);
}}

// ---------- Style 08: REAL 3D Lidar Point Cloud ----------
const lidarGroup = new THREE.Group();
lidarGroup.visible = false;
scene.add(lidarGroup);
const lidarGeo = new THREE.BufferGeometry();
const LIDAR_MAX = 3800;
const lidarPos = new Float32Array(LIDAR_MAX * 3);
const lidarCol = new Float32Array(LIDAR_MAX * 3);
lidarGeo.setAttribute('position', new THREE.BufferAttribute(lidarPos, 3));
lidarGeo.setAttribute('color', new THREE.BufferAttribute(lidarCol, 3));
const lidarMat = new THREE.PointsMaterial({{ size: 0.105, vertexColors: true, transparent: true, opacity: 0.96, sizeAttenuation: true }});
const lidarPts = new THREE.Points(lidarGeo, lidarMat);
lidarGroup.add(lidarPts);

// ---------- Style 06: REAL 3D InstancedMesh Voxel Zanzibar Dhow! ----------
const voxelGroup = new THREE.Group();
voxelGroup.visible = false;
scene.add(voxelGroup);
const vBox = new THREE.BoxGeometry(0.24, 0.24, 0.24);
const vMat = new THREE.MeshLambertMaterial({{ color: '#FFFFFF' }});

// Build voxel hull + mast + yard coords once
const hullVoxels = [];
for (let ix = -9; ix <= 10; ix++) {{
  const u = (ix + 9) / 19;
  const halfB = Math.round(3.6 * Math.sin(u * Math.PI));
  const keelY = Math.round(-1.2 + Math.pow(Math.max(0, u - 0.68) / 0.32, 2) * 4.5);
  for (let iz = -halfB; iz <= halfB; iz++) {{
    const edge = Math.abs(iz) === halfB || ix === -9 || ix === 10;
    const hTop = edge ? 2 + Math.round(Math.pow(u, 2.2) * 2.5) : 1;
    for (let iy = keelY; iy <= hTop; iy++) {{
      if (iy === keelY || edge || iy === hTop) {{
        hullVoxels.push([ix * 0.24, iy * 0.24, iz * 0.24, edge ? (iy === hTop ? 0xD99A4E : 0x6E3B1D) : 0x8F5630]);
      }}
    }}
  }}
}}
// Mast & diagonal yard matched to broad lateen sail corners
for (let iy = 1; iy <= 16; iy++) hullVoxels.push([0.15 + iy * 0.015, iy * 0.24, 0, 0x5C3418]);
for (let k = 0; k <= 20; k++) {{
  const u = k / 20;
  hullVoxels.push([lerp(SAIL_A.x, SAIL_B.x, u), lerp(SAIL_A.y, SAIL_B.y, u), 0.08, 0xB88248]);
}}
// Prow lantern
hullVoxels.push([2.62, 1.42, 0, 0xFFD04A]);

const sailVoxels = [];
for (let iu = 0; iu <= 14; iu++) {{
  for (let iv = 0; iv <= 14; iv++) {{
    if (iu + iv <= 14) sailVoxels.push([iu / 14, iv / 14]);
  }}
}}
const WX = 26, WZ = 26;
const voxelBoatInst = new THREE.InstancedMesh(vBox, vMat, hullVoxels.length);
const voxelSailInst = new THREE.InstancedMesh(vBox, vMat, sailVoxels.length);
const voxelSeaInst = new THREE.InstancedMesh(vBox, vMat, WX * WZ);
const dummy = new THREE.Object3D();
const tmpCol = new THREE.Color();
hullVoxels.forEach(([x, y, z, col], i) => {{
  dummy.position.set(x, y, z); dummy.scale.set(1, 1, 1); dummy.updateMatrix();
  voxelBoatInst.setMatrixAt(i, dummy.matrix);
  voxelBoatInst.setColorAt(i, tmpCol.setHex(col));
}});
voxelBoatInst.instanceMatrix.needsUpdate = true;
if (voxelBoatInst.instanceColor) voxelBoatInst.instanceColor.needsUpdate = true;
const voxelBoatGroup = new THREE.Group();
voxelBoatGroup.add(voxelBoatInst, voxelSailInst);
voxelGroup.add(voxelBoatGroup, voxelSeaInst);

// Blocky voxel clouds
for (let c = 0; c < 3; c++) {{
  for (let b = 0; b < 5; b++) {{
    const bm = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.45, 0.55), new THREE.MeshLambertMaterial({{ color: '#FFF4E2' }}));
    bm.position.set(-4.5 + c * 4.5 + (b - 2) * 0.45, 5.4 + (c % 2) * 0.8 + (b === 2 ? 0.3 : 0), -11);
    voxelGroup.add(bm);
  }}
}}

// ---------- Dynamic World Simulation (NEVER stops across ALL 10 styles!) ----------
function waveHeight(x, z, t) {{
  return (
    Math.sin(x * 0.46 + t * 1.9) * 0.16 +
    Math.cos(z * 0.52 - t * 1.5) * 0.13 +
    Math.sin((x + z) * 0.28 + t * 2.4) * 0.08
  );
}}

function updateWorld(t) {{
  // Animate broad iconic billowing lateen sail vertex grid!
  const N = sailGeo.userData.N;
  const sp = sailGeo.attributes.position.array;
  let ptr = 0;
  for (let i = 0; i <= N; i++) {{
    const u = i / N;
    for (let j = 0; j <= N; j++) {{
      const v = j / N;
      const wA = (1 - u) * (1 - v);
      const wB = u * (1 - v);
      const wC = v;
      const x = SAIL_A.x * wA + SAIL_B.x * wB + SAIL_C.x * wC;
      const y = SAIL_A.y * wA + SAIL_B.y * wB + SAIL_C.y * wC;
      const belly = Math.sin((1 - v) * Math.PI) * Math.sin(u * Math.PI) * 0.96 + Math.sin(v * Math.PI) * 0.34;
      const flutter = Math.sin(t * 3.4 + u * 5.0 - v * 3.8) * 0.08 * v;
      const z = belly + flutter;
      sp[ptr] = x; sp[ptr + 1] = y; sp[ptr + 2] = z;
      ptr += 3;
    }}
  }}
  sailGeo.attributes.position.needsUpdate = true;
  sailGeo.computeVertexNormals();
  // Mirror sail vertex wave onto wireframe overlay
  if (sailWire.visible) {{
    sailWire.geometry.dispose();
    sailWire.geometry = new THREE.WireframeGeometry(sailGeo);
  }}

  // Pennant flutter
  const pp = penGeo.attributes.position.array;
  for (let k = 0; k < pp.length; k += 3) {{
    const rx = pp[k] - (-0.575);
    pp[k + 2] = Math.sin(t * 7.5 - rx * 4.2) * (0.04 + rx * 0.14);
  }}
  penGeo.attributes.position.needsUpdate = true;

  // Boat gentle ocean pitch/roll/heave
  const heave = Math.sin(t * 1.9) * 0.11;
  boatGroup.position.set(0, 0.08 + heave, 0);
  boatGroup.rotation.set(
    Math.sin(t * 1.5 + 0.6) * 0.045,
    Math.sin(t * 0.45) * 0.08,
    Math.cos(t * 1.9) * 0.032
  );
  lanternGroup.rotation.z = Math.sin(t * 3.2) * 0.16;

  // Ocean vertex wave displacement
  const op = oceanGeo.attributes.position.array;
  for (let k = 0; k < op.length; k += 3) {{
    op[k + 1] = waveHeight(op[k], op[k + 2], t);
  }}
  oceanGeo.attributes.position.needsUpdate = true;
  oceanGeo.computeVertexNormals();
  if (oceanWire.visible) {{
    oceanWire.geometry.dispose();
    oceanWire.geometry = new THREE.WireframeGeometry(oceanGeo);
  }}

  // V-Wake foam drifting behind stern
  for (let i = 0; i < WAKE_N; i++) {{
    const age = ((t * 1.4 + i / WAKE_N * 2.2) % 2.2) / 2.2;
    const side = i % 2 === 0 ? 1 : -1;
    const wx = -2.1 - age * 6.5;
    const wz = side * (0.35 + age * 1.85);
    dummy.position.set(wx, waveHeight(wx, wz, t) + 0.04, wz);
    const sc = (1 - age * 0.72) * (0.7 + 0.4 * Math.sin(age * 10));
    dummy.scale.set(sc * 1.6, 1, sc);
    dummy.rotation.set(0, side * 0.25, 0);
    dummy.updateMatrix();
    wakeInst.setMatrixAt(i, dummy.matrix);
  }}
  wakeInst.instanceMatrix.needsUpdate = true;

  // 3 Flapping Seabirds orbiting overhead
  for (const b of birds) {{
    const a = t * b.sp + b.ph;
    b.group.position.set(Math.cos(a) * b.rad, b.y + Math.sin(a * 2) * 0.22, Math.sin(a) * b.rad * 0.55 - 2.2);
    b.group.rotation.y = -a;
    const flap = Math.sin(t * 8.5 + b.ph) * 0.62;
    b.lw.rotation.z = flap;
    b.rw.rotation.z = -flap;
  }}

  // Clouds drift
  clouds.forEach((cg, idx) => {{
    cg.position.x = -11 + ((idx * 7.5 + t * 0.35) % 28);
  }});

  // Smooth continuous orbital camera pulled back to showcase FULL dhow + lateen sail + birds + wake!
  const az = -0.26 + Math.sin(t * 0.36) * 0.20;
  const dist = 14.8 + Math.cos(t * 0.28) * 0.45;
  const elev = 3.15 + Math.sin(t * 0.42) * 0.25;
  camera.position.set(Math.sin(az) * dist, elev, Math.cos(az) * dist);
  camera.lookAt(0.15, 2.0, 0.0);

  // Sync Voxel Dhow world!
  voxelBoatGroup.position.copy(boatGroup.position);
  voxelBoatGroup.rotation.copy(boatGroup.rotation);
  sailVoxels.forEach(([u, v], i) => {{
    const wA = (1 - u - v), wB = u, wC = v;
    const sx = SAIL_A.x * wA + SAIL_B.x * wB + SAIL_C.x * wC;
    const sy = SAIL_A.y * wA + SAIL_B.y * wB + SAIL_C.y * wC;
    const sz = Math.sin(wA * Math.PI) * 0.65 + Math.sin(t * 3.1 + u * 5) * 0.09;
    dummy.position.set(sx, sy, sz); dummy.scale.set(1.18, 1.18, 1.18); dummy.rotation.set(0, 0, 0); dummy.updateMatrix();
    voxelSailInst.setMatrixAt(i, dummy.matrix);
    voxelSailInst.setColorAt(i, tmpCol.setHex((iv_stripe(v) ? 0xD94E2C : 0xFFF3DC)));
  }});
  voxelSailInst.instanceMatrix.needsUpdate = true;
  if (voxelSailInst.instanceColor) voxelSailInst.instanceColor.needsUpdate = true;
  function iv_stripe(v) {{ return v > 0.72 && v < 0.84; }}

  let si = 0;
  for (let ix = 0; ix < WX; ix++) {{
    for (let iz = 0; iz < WZ; iz++) {{
      const x = (ix - WX * 0.5) * 0.72;
      const z = (iz - WZ * 0.5) * 0.72;
      const y = Math.round(waveHeight(x, z, t) * 4.5) * 0.22 - 0.22;
      dummy.position.set(x, y, z);
      dummy.scale.set(3.04, 1.9, 3.04);
      dummy.updateMatrix();
      voxelSeaInst.setMatrixAt(si, dummy.matrix);
      voxelSeaInst.setColorAt(si, tmpCol.setHex(y > 0.02 ? 0xE6FBFF : (y > -0.22 ? 0x168AAD : 0x0B5272)));
      si++;
    }}
  }}
  voxelSeaInst.instanceMatrix.needsUpdate = true;
  if (voxelSeaInst.instanceColor) voxelSeaInst.instanceColor.needsUpdate = true;
}}

// Update Lidar point cloud straight from animated boat & ocean vertices!
function updateLidarCloud(t, localT) {{
  const sweepX = lerp(-4.5, 4.5, smooth((localT % STEP) / (STEP * 0.92)));
  let p = 0;
  boatGroup.updateMatrixWorld(true);
  const m4 = hullMesh.matrixWorld;
  const tv = new THREE.Vector3();
  // Sample hull points
  const hp = hullGeo.attributes.position.array;
  for (let i = 0; i < hp.length && p < LIDAR_MAX; i += 3) {{
    tv.set(hp[i], hp[i+1], hp[i+2]).applyMatrix4(m4);
    lidarPos[p*3] = tv.x; lidarPos[p*3+1] = tv.y; lidarPos[p*3+2] = tv.z;
    const hit = Math.exp(-Math.pow((tv.x - sweepX) / 0.42, 2));
    lidarCol[p*3] = lerp(0.05, 1.0, hit); lidarCol[p*3+1] = lerp(0.85, 0.96, hit); lidarCol[p*3+2] = lerp(1.0, 0.48, hit);
    p++;
  }}
  // Sample billowing sail points
  const sArr = sailGeo.attributes.position.array;
  for (let i = 0; i < sArr.length && p < LIDAR_MAX; i += 3) {{
    tv.set(sArr[i], sArr[i+1], sArr[i+2]).applyMatrix4(m4);
    lidarPos[p*3] = tv.x; lidarPos[p*3+1] = tv.y; lidarPos[p*3+2] = tv.z;
    const hit = Math.exp(-Math.pow((tv.x - sweepX) / 0.42, 2));
    lidarCol[p*3] = lerp(0.22, 1.0, hit); lidarCol[p*3+1] = lerp(1.0, 0.98, hit); lidarCol[p*3+2] = lerp(0.75, 0.55, hit);
    p++;
  }}
  // Sample animated ocean grid
  const oArr = oceanGeo.attributes.position.array;
  for (let i = 0; i < oArr.length && p < LIDAR_MAX; i += 3) {{
    const ox = oArr[i], oy = oArr[i+1], oz = oArr[i+2];
    if (Math.abs(ox) > 12 || Math.abs(oz) > 12) continue;
    lidarPos[p*3] = ox; lidarPos[p*3+1] = oy; lidarPos[p*3+2] = oz;
    const hit = Math.exp(-Math.pow((ox - sweepX) / 0.38, 2));
    lidarCol[p*3] = lerp(0.04, 1.0, hit); lidarCol[p*3+1] = lerp(0.45, 0.88, hit); lidarCol[p*3+2] = lerp(0.82, 0.35, hit);
    p++;
  }}
  lidarGeo.setDrawRange(0, p);
  lidarGeo.attributes.position.needsUpdate = true;
  lidarGeo.attributes.color.needsUpdate = true;
}}

// ---------- Apply Exact Shader/Look Configuration Per Style ----------
function configureStyle(styleId, t, localT) {{
  // Reset defaults
  heroGroup.visible = true;
  voxelGroup.visible = false;
  lidarGroup.visible = false;
  hullOutline.visible = false;
  sailOutline.visible = false;
  hullWire.visible = false;
  sailWire.visible = false;
  oceanWire.visible = false;
  sunDisc.visible = false;
  wakeInst.visible = true;
  coastGroup.visible = true;
  clouds.forEach(c => c.visible = true);
  skyMat.uniforms.uStripes.value = 0.0;
  skyMat.uniforms.uSunSize.value = 0.08;
  skyMat.uniforms.uTime.value = t;
  renderer.toneMappingExposure = 1.08;
  scene.fog = null;

  hullMesh.material = hullMat;
  sailMesh.material = sailMat;
  oceanMesh.material = oceanMat;
  hullMat.wireframe = false; sailMat.wireframe = false; oceanMat.wireframe = false;
  hullMat.map = woodTex; sailMat.map = sailTex;
  hullMat.color.set('#6E3C1F'); hullMat.roughness = 0.76; hullMat.metalness = 0.05;
  sailMat.color.set('#FFF4DE'); sailMat.roughness = 0.85;
  oceanMat.color.set('#0E4E6E'); oceanMat.roughness = 0.24; oceanMat.metalness = 0.35; oceanMat.flatShading = false;
  lanternPt.intensity = 4.2; lanternMat.emissive.set('#FFAA2B');
  keyLight.color.set('#FFE2B0'); keyLight.intensity = 2.4;
  rimLight.color.set('#60EFFF'); rimLight.intensity = 1.1;
  hemi.color.set('#FFDCC2'); hemi.groundColor.set('#1B4B6B'); hemi.intensity = 0.95;
  coastMat.color.set('#1D293A');
  birds.forEach(b => b.mat.color.set('#1A222E'));
  cloudMat.color.set('#FFF4E6');

  if (styleId === 'clay') {{
    skyMat.uniforms.uTop.value.set('#3A5A8C');
    skyMat.uniforms.uMid.value.set('#F29E74');
    skyMat.uniforms.uHor.value.set('#FFE0B5');
    skyMat.uniforms.uSunCol.value.set('#FFF2C6');
    hullMat.map = null; hullMat.color.set('#C96A42'); hullMat.roughness = 0.95; hullMat.metalness = 0.0;
    sailMat.map = null; sailMat.color.set('#FAF0DC'); sailMat.roughness = 0.96;
    oceanMat.color.set('#288BA8'); oceanMat.roughness = 0.88; oceanMat.metalness = 0.0; oceanMat.flatShading = true;
    trimMat.color.set('#E6AE75');
    cloudMat.color.set('#FFF7EB');
  }} else if (styleId === 'blueprint') {{
    skyMat.uniforms.uTop.value.set('#061936');
    skyMat.uniforms.uMid.value.set('#0A2A54');
    skyMat.uniforms.uHor.value.set('#124178');
    skyMat.uniforms.uSunCol.value.set('#22689E');
    skyMat.uniforms.uSunSize.value = 0.01;
    hullMesh.material = new THREE.MeshBasicMaterial({{ color: '#0B2B52' }});
    sailMesh.material = new THREE.MeshBasicMaterial({{ color: '#0E3866', side: THREE.DoubleSide }});
    oceanMesh.material = new THREE.MeshBasicMaterial({{ color: '#081D3A' }});
    hullWire.visible = true; sailWire.visible = true; oceanWire.visible = true;
    hullWire.material.color.set('#6CF0FF'); sailWire.material.color.set('#80F6FF');
    oceanWire.material.color.set('#2EC7E6');
    wakeInst.visible = false; coastGroup.visible = false; clouds.forEach(c => c.visible = false);
    lanternPt.intensity = 0;
  }} else if (styleId === 'woodcut') {{
    skyMat.uniforms.uTop.value.set('#EDE0C7');
    skyMat.uniforms.uMid.value.set('#F5EBD7');
    skyMat.uniforms.uHor.value.set('#FBF4E5');
    skyMat.uniforms.uSunCol.value.set('#C93A2B');
    skyMat.uniforms.uSunSize.value = 0.0;
    sunDisc.visible = true;
    sunDisc.material.color.set('#D63228');
    hullMesh.material = new THREE.MeshToonMaterial({{ color: '#3B281B', side: THREE.DoubleSide }});
    sailMesh.material = new THREE.MeshToonMaterial({{ color: '#F9F0DD', side: THREE.DoubleSide }});
    oceanMesh.material = new THREE.MeshToonMaterial({{ color: '#1A3650' }});
    hullOutline.visible = true; sailOutline.visible = true;
    coastMat.color.set('#1E1B18'); cloudMat.color.set('#FAF3E3');
    lanternPt.intensity = 0;
    renderer.toneMappingExposure = 0.86;
  }} else if (styleId === 'pixel') {{
    skyMat.uniforms.uTop.value.set('#2B145C');
    skyMat.uniforms.uMid.value.set('#D94B72');
    skyMat.uniforms.uHor.value.set('#FFAE52');
    skyMat.uniforms.uSunCol.value.set('#FFE873');
    skyMat.uniforms.uSunSize.value = 0.13;
    hullMesh.material = patchPS1(new THREE.MeshLambertMaterial({{ color: '#8C4326', flatShading: true, side: THREE.DoubleSide }}));
    sailMesh.material = patchPS1(new THREE.MeshLambertMaterial({{ color: '#FFF2CC', flatShading: true, side: THREE.DoubleSide }}));
    oceanMesh.material = patchPS1(new THREE.MeshLambertMaterial({{ color: '#1484B8', flatShading: true }}));
  }} else if (styleId === 'synthwave') {{
    skyMat.uniforms.uTop.value.set('#0B0324');
    skyMat.uniforms.uMid.value.set('#440D5C');
    skyMat.uniforms.uHor.value.set('#FF2E88');
    skyMat.uniforms.uSunCol.value.set('#FF9A3C');
    skyMat.uniforms.uSunSize.value = 0.24;
    skyMat.uniforms.uStripes.value = 1.0;
    hullMat.map = null; hullMat.color.set('#180D2B'); hullMat.roughness = 0.18; hullMat.metalness = 0.88;
    sailMat.map = null; sailMat.color.set('#2C144A'); sailMat.roughness = 0.22;
    oceanMat.color.set('#0C0626'); oceanMat.roughness = 0.16; oceanMat.metalness = 0.9;
    oceanWire.visible = true; oceanWire.material.color.set('#00F5FF');
    hullWire.visible = true; hullWire.material.color.set('#FF2E88');
    keyLight.color.set('#FF4DA6'); keyLight.intensity = 3.2;
    rimLight.color.set('#00F5FF'); rimLight.intensity = 2.6;
    lanternMat.emissive.set('#00F5FF'); lanternPt.color.set('#00F5FF');
    coastMat.color.set('#140529');
  }} else if (styleId === 'voxel') {{
    heroGroup.visible = false;
    voxelGroup.visible = true;
    skyMat.uniforms.uTop.value.set('#1D5E9E');
    skyMat.uniforms.uMid.value.set('#64B5E6');
    skyMat.uniforms.uHor.value.set('#FFD8A6');
    skyMat.uniforms.uSunCol.value.set('#FFF1A8');
    keyLight.color.set('#FFE6B8'); keyLight.intensity = 2.5;
    hemi.color.set('#CFE9FF'); hemi.groundColor.set('#1B506B');
  }} else if (styleId === 'ps1') {{
    skyMat.uniforms.uTop.value.set('#20304F');
    skyMat.uniforms.uMid.value.set('#6A6E82');
    skyMat.uniforms.uHor.value.set('#D19E7A');
    skyMat.uniforms.uSunCol.value.set('#FFE1A8');
    scene.fog = new THREE.Fog('#5E6475', 11, 34);
    hullMesh.material = patchPS1(new THREE.MeshLambertMaterial({{ map: woodTex, color: '#8A5230', flatShading: true, side: THREE.DoubleSide }}));
    sailMesh.material = patchPS1(new THREE.MeshLambertMaterial({{ map: sailTex, color: '#ECE3CE', flatShading: true, side: THREE.DoubleSide }}));
    oceanMesh.material = patchPS1(new THREE.MeshLambertMaterial({{ color: '#1B5A78', flatShading: true }}));
  }} else if (styleId === 'lidar') {{
    heroGroup.visible = false;
    lidarGroup.visible = true;
    skyMat.uniforms.uTop.value.set('#02070C');
    skyMat.uniforms.uMid.value.set('#030B12');
    skyMat.uniforms.uHor.value.set('#05141E');
    skyMat.uniforms.uSunCol.value.set('#0A3548');
    skyMat.uniforms.uSunSize.value = 0.02;
    updateLidarCloud(t, localT);
  }} else if (styleId === 'ascii') {{
    skyMat.uniforms.uTop.value.set('#020804');
    skyMat.uniforms.uMid.value.set('#061A0D');
    skyMat.uniforms.uHor.value.set('#0C3318');
    skyMat.uniforms.uSunCol.value.set('#C8FFD8');
    skyMat.uniforms.uSunSize.value = 0.14;
    hullMat.map = null; hullMat.color.set('#3A3A3A'); hullMat.roughness = 0.4;
    sailMat.map = null; sailMat.color.set('#FFFFFF'); sailMat.roughness = 0.5;
    oceanMat.color.set('#1C6A36'); oceanMat.roughness = 0.28;
    keyLight.intensity = 3.2; rimLight.intensity = 2.0;
  }} else {{
    // 10 Golden Cinema!
    skyMat.uniforms.uTop.value.set('#182848');
    skyMat.uniforms.uMid.value.set('#C85830');
    skyMat.uniforms.uHor.value.set('#FFB65E');
    skyMat.uniforms.uSunCol.value.set('#FFE69A');
    skyMat.uniforms.uSunSize.value = 0.14;
    sunDisc.visible = true;
    sunDisc.material.color.set('#FFE394');
    hullMat.color.set('#7A3D1C'); hullMat.roughness = 0.55; hullMat.metalness = 0.1;
    sailMat.color.set('#FFF6E3'); sailMat.roughness = 0.72;
    oceanMat.color.set('#0B3F59'); oceanMat.roughness = 0.14; oceanMat.metalness = 0.52;
    keyLight.color.set('#FFCB78'); keyLight.intensity = 3.3;
    rimLight.color.set('#4CD2E0'); rimLight.intensity = 1.4;
    lanternPt.intensity = 6.2; lanternMat.emissiveIntensity = 3.2;
    renderer.toneMappingExposure = 1.18;
  }}
}}

// Render one complete styled viewport frame into target 2D context `outCtx`
function renderStyleToCanvas(outCtx, styleIdx, t, localT) {{
  const styleId = CFG.styles[styleIdx].id;
  configureStyle(styleId, t, localT);
  renderer.render(scene, camera);

  if (styleId === 'pixel') {{
    // True crisp nearest-neighbor 16-bit SNES upscale!
    pixCtx.imageSmoothingEnabled = false;
    pixCtx.drawImage(glCv, 0, 0, pixCv.width, pixCv.height);
    outCtx.save();
    outCtx.imageSmoothingEnabled = false;
    outCtx.drawImage(pixCv, 0, 0, CARD_W, CARD_H);
    outCtx.restore();
    return;
  }}

  if (styleId === 'ascii') {{
    // High-density 90x66 live phosphor ASCII rasterizer driven EVERY frame by 3D luminance!
    asCtx.drawImage(glCv, 0, 0, 90, 66);
    const data = asCtx.getImageData(0, 0, 90, 66).data;
    const ramp = ' .:-=+*#%@W';
    outCtx.fillStyle = '#030A05';
    outCtx.fillRect(0, 0, CARD_W, CARD_H);
    outCtx.font = '700 11.5px JetBrainsMonoV, monospace';
    outCtx.textBaseline = 'top';
    const cw = CARD_W / 90, ch = CARD_H / 66;
    for (let y = 0; y < 66; y++) {{
      for (let x = 0; x < 90; x++) {{
        const idx = (y * 90 + x) * 4;
        const lum = (data[idx] * 0.299 + data[idx+1] * 0.587 + data[idx+2] * 0.114) / 255;
        const chIdx = Math.min(ramp.length - 1, Math.floor(lum * ramp.length));
        if (chIdx === 0) continue;
        const glyph = ramp[chIdx];
        outCtx.fillStyle = lum > 0.72 ? '#D6FFE4' : (lum > 0.42 ? '#39FF88' : '#13964A');
        outCtx.fillText(glyph, x * cw, y * ch);
      }}
    }}
    // Subtle CRT scanline sheen
    outCtx.fillStyle = 'rgba(0,0,0,0.22)';
    for (let sy = 0; sy < CARD_H; sy += 4) outCtx.fillRect(0, sy, CARD_W, 1.5);
    return;
  }}

  outCtx.drawImage(glCv, 0, 0);

  if (styleId === 'blueprint') {{
    // Subtle architectural drafting grid & realistic dhow dims
    outCtx.save();
    outCtx.strokeStyle = 'rgba(108,240,255,0.12)'; outCtx.lineWidth = 1;
    for (let gx = 0; gx < CARD_W; gx += 48) {{ outCtx.beginPath(); outCtx.moveTo(gx, 0); outCtx.lineTo(gx, CARD_H); outCtx.stroke(); }}
    for (let gy = 0; gy < CARD_H; gy += 48) {{ outCtx.beginPath(); outCtx.moveTo(0, gy); outCtx.lineTo(CARD_W, gy); outCtx.stroke(); }}
    outCtx.fillStyle = 'rgba(150,248,255,0.85)'; outCtx.font = '600 18px JetBrainsMonoV, monospace';
    outCtx.fillText('L: 14.5m  ·  BEAM: 4.1m', 28, CARD_H - 36);
    outCtx.fillText('LATEEN RIG · REV 02', 28, 42);
    outCtx.restore();
  }} else if (styleId === 'woodcut') {{
    // Delicate woodcut horizontal carving lines + warm parchment border
    outCtx.save();
    outCtx.strokeStyle = 'rgba(30,22,14,0.09)'; outCtx.lineWidth = 1;
    for (let gy = 4; gy < CARD_H; gy += 7) {{ outCtx.beginPath(); outCtx.moveTo(0, gy); outCtx.lineTo(CARD_W, gy); outCtx.stroke(); }}
    outCtx.strokeStyle = '#2B1F14'; outCtx.lineWidth = 12; outCtx.strokeRect(10, 10, CARD_W - 20, CARD_H - 20);
    outCtx.restore();
  }} else if (styleId === 'ps1') {{
    // Authentic CRT curved phosphor scanlines & subtle RGB chromatic split!
    outCtx.save();
    outCtx.globalCompositeOperation = 'screen';
    outCtx.globalAlpha = 0.12;
    outCtx.drawImage(glCv, 3, 0);
    outCtx.drawImage(glCv, -3, 0);
    outCtx.restore();
    outCtx.fillStyle = 'rgba(0,0,0,0.28)';
    for (let sy = 0; sy < CARD_H; sy += 3) outCtx.fillRect(0, sy, CARD_W, 1.3);
  }} else if (styleId === 'lidar') {{
    // Bright vertical laser scan-beam line sweeping over the hull!
    const sweepU = smooth((localT % STEP) / (STEP * 0.92));
    const bx = lerp(40, CARD_W - 40, sweepU);
    const bg = outCtx.createLinearGradient(bx - 42, 0, bx + 42, 0);
    bg.addColorStop(0, 'rgba(0,255,220,0)');
    bg.addColorStop(0.5, 'rgba(180,255,235,0.42)');
    bg.addColorStop(1, 'rgba(0,255,220,0)');
    outCtx.fillStyle = bg; outCtx.fillRect(bx - 42, 0, 84, CARD_H);
    outCtx.fillStyle = 'rgba(215,255,245,0.75)'; outCtx.font = '600 18px JetBrainsMonoV, monospace';
    outCtx.fillText(`LIDAR SCAN · ${{(sweepU * 100).toFixed(0)}}%`, 26, 40);
  }} else if (styleId === 'cinema') {{
    // Warm golden-hour anamorphic lens flare streak + filmic soft vignette
    outCtx.save();
    outCtx.globalCompositeOperation = 'screen';
    const fg = outCtx.createRadialGradient(CARD_W * 0.5, CARD_H * 0.36, 10, CARD_W * 0.5, CARD_H * 0.36, 360);
    fg.addColorStop(0, 'rgba(255,226,150,0.34)');
    fg.addColorStop(1, 'rgba(255,160,60,0)');
    outCtx.fillStyle = fg; outCtx.fillRect(0, 0, CARD_W, CARD_H);
    outCtx.restore();
  }}
}}

function captureTileIfNeeded(styleIdx, localT) {{
  const bucket = liveTiles[styleIdx];
  const targetSlot = Math.floor(clamp(localT / STEP) * 6);
  if (bucket.length <= targetSlot && bucket.length < 6) {{
    const tc = document.createElement('canvas');
    tc.width = TILE_W; tc.height = TILE_H;
    tc.getContext('2d').drawImage(curCv, 0, 0, TILE_W, TILE_H);
    bucket.push(tc);
  }}
}}

function drawHeaderAndBackground(t) {{
  // Sleek #08090C charcoal stage w/ subtle drifting star/dust specks (exact vec3_felt feel!)
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, '#07080B'); bg.addColorStop(0.55, '#0C0E13'); bg.addColorStop(1, '#06070A');
  ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
  for (const s of STARS) {{
    const a = 0.25 + 0.35 * Math.sin(t * s.sp + s.ph);
    const sx = (s.x + t * 8) % W;
    const sy = (s.y + Math.sin(t * 0.6 + s.ph) * 8 + H) % H;
    ctx.fillStyle = `rgba(230,238,250,${{a}})`;
    ctx.beginPath(); ctx.arc(sx, sy, s.s, 0, Math.PI * 2); ctx.fill();
  }}
}}

function drawShowcaseStage(t) {{
  const idx = Math.min(9, Math.floor(t / STEP));
  const localT = t - idx * STEP;

  // Headline + subtle pill (clean editorial luxury — zero bloated badges!)
  ctx.save();
  ctx.textAlign = 'center';
  ctx.fillStyle = '#F7F8FA';
  ctx.font = '700 66px ClashDisplayV, sans-serif';
  ctx.fillText(CFG.headline_top, W * 0.5, 168);
  ctx.fillStyle = '#FF7A59';
  ctx.font = 'italic 400 72px InstrumentSerifV, serif';
  ctx.fillText(CFG.headline_italic, W * 0.5, 244);

  // Compact translucent badge
  ctx.fillStyle = 'rgba(255,255,255,0.08)';
  ctx.strokeStyle = 'rgba(255,255,255,0.16)'; ctx.lineWidth = 1.4;
  ctx.beginPath(); ctx.roundRect(W * 0.5 - 210, 278, 420, 48, 24); ctx.fill(); ctx.stroke();
  ctx.fillStyle = 'rgba(240,244,250,0.88)';
  ctx.font = '600 22px SpaceGroteskV, sans-serif';
  ctx.fillText(CFG.sub_badge, W * 0.5, 310);
  ctx.restore();

  // Progressive 1-column left rail (EXACT vec3_felt reveal!)
  ctx.save();
  ctx.textAlign = 'left';
  for (let i = 0; i < 10; i++) {{
    const y = 468 + i * 94;
    const isAct = i === idx;
    const revealed = i <= idx;
    const pop = isAct ? backOut(inv(0, 0.22, localT)) : 1;
    ctx.save();
    ctx.translate(64, y);
    if (isAct) ctx.scale(lerp(0.94, 1.04, pop), lerp(0.94, 1.04, pop));
    ctx.fillStyle = isAct ? '#FF6B4A' : (revealed ? 'rgba(240,244,250,0.86)' : 'rgba(255,255,255,0.34)');
    ctx.font = isAct ? '700 32px SpaceGroteskV, sans-serif' : '600 29px SpaceGroteskV, sans-serif';
    const numStr = `${{i + 1}})`;
    ctx.fillText(numStr, 0, 0);
    if (revealed) {{
      ctx.font = isAct ? '700 31px SpaceGroteskV, sans-serif' : '500 27px SpaceGroteskV, sans-serif';
      ctx.fillText(CFG.styles[i].name, 56, 0);
    }}
    ctx.restore();
  }}
  ctx.restore();

  // Update living 3D world continuously!
  updateWorld(t);

  // Render active style + previous style during 0.24s razor vertical split-wipe!
  renderStyleToCanvas(cctx, idx, t, localT);
  captureTileIfNeeded(idx, localT);

  const wiping = idx > 0 && localT < WIPE_DUR;
  if (wiping) {{
    renderStyleToCanvas(pctx, idx - 1, t, STEP + localT);
  }}

  // Micro zoom punch on wipe entry
  const punch = idx > 0 ? Math.exp(-localT * 16) * 0.028 : 0;

  ctx.save();
  ctx.translate(CARD_X + CARD_W * 0.5, CARD_Y + CARD_H * 0.5);
  ctx.scale(1 + punch, 1 + punch);
  ctx.translate(-(CARD_X + CARD_W * 0.5), -(CARD_Y + CARD_H * 0.5));

  // Soft outer rim glow shadow behind card
  ctx.shadowColor = 'rgba(0,0,0,0.65)'; ctx.shadowBlur = 42;
  ctx.fillStyle = '#050608';
  ctx.beginPath(); ctx.roundRect(CARD_X, CARD_Y, CARD_W, CARD_H, CARD_R); ctx.fill();
  ctx.shadowBlur = 0;

  ctx.beginPath(); ctx.roundRect(CARD_X, CARD_Y, CARD_W, CARD_H, CARD_R); ctx.clip();
  if (wiping) {{
    const wu = smooth(localT / WIPE_DUR);
    const bladeX = CARD_X + lerp(CARD_W, 0, wu);
    // Left side: outgoing previous style | Right side: incoming new style!
    ctx.drawImage(prevCv, CARD_X, CARD_Y);
    ctx.save();
    ctx.beginPath(); ctx.rect(bladeX, CARD_Y, CARD_X + CARD_W - bladeX, CARD_H); ctx.clip();
    ctx.drawImage(curCv, CARD_X, CARD_Y);
    ctx.restore();
    // Glowing razor vertical split-wipe blade!
    const bg = ctx.createLinearGradient(bladeX - 18, 0, bladeX + 18, 0);
    bg.addColorStop(0, 'rgba(255,107,74,0)');
    bg.addColorStop(0.5, 'rgba(255,248,240,0.95)');
    bg.addColorStop(1, 'rgba(255,107,74,0)');
    ctx.fillStyle = bg; ctx.fillRect(bladeX - 18, CARD_Y, 36, CARD_H);
    ctx.fillStyle = '#FFFFFF'; ctx.fillRect(bladeX - 2, CARD_Y, 4, CARD_H);
  }} else {{
    ctx.drawImage(curCv, CARD_X, CARD_Y);
  }}

  // Crisp bouncing floating counter pill inside top-right corner of card
  const pillPop = backOut(inv(0, 0.28, localT));
  ctx.save();
  ctx.translate(CARD_X + CARD_W - 86, CARD_Y + 46);
  ctx.scale(lerp(0.65, 1.0, pillPop), lerp(0.65, 1.0, pillPop));
  ctx.fillStyle = 'rgba(8,10,14,0.68)';
  ctx.strokeStyle = 'rgba(255,255,255,0.28)'; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.roundRect(-58, -22, 116, 44, 22); ctx.fill(); ctx.stroke();
  ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'center';
  ctx.font = '700 21px JetBrainsMonoV, monospace';
  ctx.fillText(`${{String(idx + 1).padStart(2, '0')}} / 10`, 0, 7);
  ctx.restore();
  ctx.restore();

  // Crisp outer card stroke
  ctx.strokeStyle = 'rgba(255,255,255,0.16)'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.roundRect(CARD_X, CARD_Y, CARD_W, CARD_H, CARD_R); ctx.stroke();

  // Clean bottom handle
  ctx.save();
  ctx.textAlign = 'center'; ctx.fillStyle = 'rgba(240,244,252,0.36)';
  ctx.font = '600 22px SpaceGroteskV, sans-serif';
  ctx.fillText(`✦ ${{CFG.watermark}}`, W * 0.5, 1690);
  ctx.restore();
}}

// Ensure all 10 live tile sets exist if seeking straight to endcard (e.g. --probe)
function ensureLiveTiles() {{
  for (let i = 0; i < 10; i++) {{
    if (liveTiles[i].length === 0) {{
      const baseT = i * STEP + 0.55;
      updateWorld(baseT);
      renderStyleToCanvas(cctx, i, baseT, 0.55);
      const tc = document.createElement('canvas'); tc.width = TILE_W; tc.height = TILE_H;
      tc.getContext('2d').drawImage(curCv, 0, 0, TILE_W, TILE_H);
      liveTiles[i].push(tc);
    }}
  }}
}}

function drawLivingEndCard(t) {{
  ensureLiveTiles();
  const et = t - CFG.endcard_start;
  const enterU = easeOut(inv(0, 0.55, et));

  // Two opposing continuously gliding tilted gallery strips showing ALL 10 styles ALIVE & uncropped!
  const cardW = 192, cardH = 316, gap = 16;
  const stride = cardW + gap;
  const rowW = stride * 5;

  function drawStrip(yCenter, dir, indices, tiltDeg) {{
    ctx.save();
    ctx.translate(W * 0.5, yCenter);
    ctx.rotate(tiltDeg * Math.PI / 180);
    const scrollX = Math.sin(et * 0.55) * 20 * dir;
    for (let rep = 0; rep < 5; rep++) {{
      const si = indices[rep];
      const frames = liveTiles[si];
      // Cycle smoothly through captured billowing-sail animation frames!
      const ping = Math.floor(et * 6 + si) % Math.max(1, frames.length);
      const x = (rep - 2.5) * stride + gap * 0.5 + scrollX;
      const bob = Math.sin(et * 2.6 + si * 1.1) * 10;
      ctx.save();
      ctx.translate(x + cardW * 0.5, bob);
      ctx.scale(lerp(0.84, 1.0, enterU), lerp(0.84, 1.0, enterU));
      ctx.shadowColor = 'rgba(0,0,0,0.65)'; ctx.shadowBlur = 24;
      ctx.beginPath(); ctx.roundRect(-cardW * 0.5, -cardH * 0.5, cardW, cardH, 20);
      ctx.fillStyle = '#0A0B0F'; ctx.fill();
      ctx.shadowBlur = 0; ctx.clip();
      ctx.drawImage(frames[ping], -cardW * 0.5, -cardH * 0.5, cardW, cardH);
      // Label pill at bottom of each live card
      ctx.fillStyle = 'rgba(8,10,14,0.72)';
      ctx.fillRect(-cardW * 0.5, cardH * 0.5 - 42, cardW, 42);
      ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'center';
      ctx.font = '700 17px SpaceGroteskV, sans-serif';
      ctx.fillText(CFG.styles[si].name, 0, cardH * 0.5 - 15);
      ctx.restore();
      ctx.save();
      ctx.translate(x + cardW * 0.5, bob);
      ctx.scale(lerp(0.84, 1.0, enterU), lerp(0.84, 1.0, enterU));
      ctx.strokeStyle = 'rgba(255,255,255,0.18)'; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.roundRect(-cardW * 0.5, -cardH * 0.5, cardW, cardH, 20); ctx.stroke();
      ctx.restore();
    }}
    ctx.restore();
  }}

  drawStrip(390, 1, [0, 1, 2, 3, 4], -2.5);
  drawStrip(1495, -1, [5, 6, 7, 8, 9], 2.5);

  // Soft center charcoal scrim so editorial CTA pops razor-clean!
  const sg = ctx.createRadialGradient(W * 0.5, 945, 60, W * 0.5, 945, 480);
  sg.addColorStop(0, 'rgba(8,9,12,0.94)');
  sg.addColorStop(0.65, 'rgba(8,9,12,0.72)');
  sg.addColorStop(1, 'rgba(8,9,12,0.0)');
  ctx.fillStyle = sg; ctx.fillRect(0, 620, W, 650);

  // Animated CTA Typography
  const ctaPop = backOut(inv(0.12, 0.55, et));
  ctx.save();
  ctx.translate(W * 0.5, 920);
  ctx.scale(lerp(0.88, 1.0, ctaPop), lerp(0.88, 1.0, ctaPop));
  ctx.globalAlpha = enterU;
  ctx.textAlign = 'center';
  ctx.fillStyle = '#FFFFFF';
  ctx.font = '700 84px ClashDisplayV, sans-serif';
  ctx.fillText(`Comment`, 0, -40);
  ctx.fillStyle = '#FF6B4A';
  ctx.font = 'italic 400 104px InstrumentSerifV, serif';
  ctx.fillText(`"${{CFG.cta_keyword}}"`, 0, 56);
  ctx.fillStyle = 'rgba(245,247,252,0.88)';
  ctx.font = '600 38px SpaceGroteskV, sans-serif';
  ctx.fillText(CFG.cta_sub, 0, 128);
  ctx.restore();

  ctx.save();
  ctx.textAlign = 'center'; ctx.fillStyle = 'rgba(240,244,252,0.40)';
  ctx.font = '600 22px SpaceGroteskV, sans-serif';
  ctx.fillText(`✦ ${{CFG.watermark}}  ·  10 SHADERS · ONE SCRIPT`, W * 0.5, 1795);
  ctx.restore();
}}

function renderAt(t) {{
  drawHeaderAndBackground(t);
  if (t < CFG.endcard_start) {{
    drawShowcaseStage(t);
  }} else {{
    drawLivingEndCard(t);
  }}
  // Subtle screen-space radial vignette
  const vig = ctx.createRadialGradient(W * 0.5, H * 0.5, H * 0.30, W * 0.5, H * 0.5, H * 0.68);
  vig.addColorStop(0, 'rgba(0,0,0,0)'); vig.addColorStop(1, 'rgba(0,0,0,0.48)');
  ctx.fillStyle = vig; ctx.fillRect(0, 0, W, H);
}}

window.__seek = async (t) => {{ renderAt(t); return true; }};
(async () => {{
  try {{
    await document.fonts.ready;
    renderAt(0.0);
    window.__ready = true;
  }} catch (err) {{
    window.__error = String(err);
  }}
}})();
</script>
</body>
</html>
"""


def _load_spec(spec_path: Path | None, queue_path: Path | None, script_id: str | None) -> dict[str, Any]:
    path = spec_path or queue_path
    if path and path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            if script_id:
                for item in data:
                    if item.get("id") == script_id:
                        return item
                raise KeyError(f"Script ID not found in {path}: {script_id}")
            return data[0]
        return data
    return {"id": "vec3_01_zanzibar_dhow_10styles"}


def render_vec3(spec: dict[str, Any], probe: bool = False, out_dir: Path | None = None) -> dict[str, Any]:
    rid = str(spec.get("id") or "vec3_01_zanzibar_dhow_10styles")
    duration = float(TOTAL_DUR_S)
    work_dir = out_dir or (OUT_ROOT / rid)
    work_dir.mkdir(parents=True, exist_ok=True)

    html_path = work_dir / "scene.html"
    html_path.write_text(_build_vec3_html(spec, duration), encoding="utf-8")
    qa_path = work_dir / "qa_strip.jpg"
    cap_path = work_dir / "caption.txt"
    if rid == "vec3_01_zanzibar_dhow_10styles":
        cap_lines = [
            "One Zanzibar wooden dhow rendered in 10 real-time Three.js shader styles with zero paid video credits. Look 07 hits authentic PS1 Retro CRT.",
            "",
            "Clay Studio, Blueprint CAD, Ink Woodcut, 16-Bit Pixel, Synthwave, 3D Voxel, PS1 Retro CRT, Lidar Hologram, Matrix ASCII, and Golden Cinema — all driven by one live GLSL scene.",
            "Comment DHOW and I will send the exact Three.js · Live GLSL code.",
            "#zanzibar #threejs #glsl #creativecoding #generativeart",
        ]
    else:
        cap_lines = spec.get("caption_lines") or [str(spec.get("title") or rid)]
    cap_path.write_text("\n".join(str(x) for x in cap_lines) + "\n", encoding="utf-8")

    node_bin = _resolve_node()
    if probe:
        # Probe ALL remaining distinct styles + wipe + living endcard!
        times = "0.55,3.15,5.75,7.05,8.35,9.65,12.25,14.20"
        cmd = [
            node_bin, str(RENDER_MJS),
            "--html", str(html_path), "--root", str(ROOT),
            "--duration", str(duration), "--fps", "30",
            "--probe", "--times", times,
            "--qa", str(qa_path),
            "--angle", "auto",
        ]
        subprocess.run(cmd, check=True)
        return {"id": rid, "mode": "probe", "html": str(html_path), "qa_strip": str(qa_path)}

    vo_wav = work_dir / "vo_baritone.wav"
    mix_wav = work_dir / "mix_master.wav"
    out_mp4 = work_dir / "final_reel.mp4"
    try:
        vo_meta = _build_baritone_vo_stem(vo_wav, duration, DEFAULT_STYLES, cta_spoken="Comment DHOW for the code.")
        cues = _build_vec3_cues(duration)
        audio_rep = master_reel_audio(
            vo_path=vo_wav,
            cues=cues,
            out_wav=mix_wav,
            duration=duration,
            music_mood="groove_beat",
            ambient_bed="ocean_ambience",
            ambient_gain_db=-26.0,
            vo_duck_db=-14.0,
            music_gain_db=-4.0,
            tail_fade_s=0.80,
        )
        # Drop VO temp wav immediately before rendering to keep disk clean
        vo_wav.unlink(missing_ok=True)
        cmd = [
            node_bin, str(RENDER_MJS),
            "--html", str(html_path), "--root", str(ROOT),
            "--duration", str(duration), "--fps", "30",
            "--audio", str(mix_wav),
            "--out", str(out_mp4),
            "--qa", str(qa_path),
            "--crf", "21",
            "--angle", "auto",
        ]
        subprocess.run(cmd, check=True)
    finally:
        vo_wav.unlink(missing_ok=True)
        mix_wav.unlink(missing_ok=True)

    return {
        "id": rid,
        "mode": "render",
        "mp4": str(out_mp4),
        "qa_strip": str(qa_path),
        "caption": str(cap_path),
        "duration_s": duration,
        "vo": vo_meta,
        "audio": {
            "music_source": audio_rep["music_source"],
            "lufs": audio_rep["lufs"],
            "true_peak_db": audio_rep["true_peak_db"],
            "crest_db": audio_rep["crest_db"],
            "crest_med_db": audio_rep["crest_med_db"],
            "avsync_max_lag_ms": audio_rep["avsync_max_lag_ms"],
            "cues_count": len(cues),
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Render 10-Style 3D Zanzibar Dhow Showcase v2")
    ap.add_argument("--spec", type=Path, default=None)
    ap.add_argument("--queue", type=Path, default=ROOT / "queue" / "scripts_pack_100k_wave2.json")
    ap.add_argument("--id", default="vec3_01_zanzibar_dhow_10styles")
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--probe", action="store_true")
    args = ap.parse_args()

    spec = _load_spec(args.spec, args.queue, args.id)
    res = render_vec3(spec, probe=args.probe, out_dir=args.out_dir)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
