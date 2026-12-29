#!/usr/bin/env python3
"""Standalone Xeno-Style Void Metaphor Loop Engine (v2 — Forensic Rebuild).

Rebuilt directly from micro-forensic inspection of `xeno_perfectionist.mp4` (6.4M views):
  - Rich dark architectural atrium stage (#0B0D12 -> #151A24) with subtle pillars,
    starry upper depth, rising sunlit dust motes, and a glossy mirrored dark stone-wood
    floor reflecting both lanes, dust billows, splinters & warm golden portal light.
  - True 2-bone inverse kinematics (`stick-figure/chars.js` `ik()`) with two-pass
    crisp white rim-stroked pure-black silhouettes (#06070B body + 2.8px #F5F7FA rim).
  - Full physical comedy & emotional escalation (zero SaaS progress bars, zero holds > 0.4s):
      * Action Taker: plank toolbelt, swinging claw hammer, sparks, wood splinters,
        3 hard falls/catch moments, glowing golden reinforced rungs left behind!
      * Perfectionist: subtle wireframe glasses, blueprint scroll + pencil, yellow tape
        measure, gleaming twin brushed-chrome rails, TWO stacked red/green spirit levels,
        comedic slip & dropped steel bar stare-up payoff!
      * Climax: blinding white-gold overhead trapdoor hatch + volumetric amber god-rays
        blooming with `emotional_piano.mp3` after a 250ms silence vacuum!
      * Seamless 0.58s match-cut crossfade to frame 0 (ZERO backwards rewind!).
  - Broadcast studio audio (`sfx_engine.py` v2): 26+ millisecond-synced REAL foley cues
    with stereo panning, pitch variation, climax bloom & silence vacuum (-14.0 LUFS).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
NODE_BIN = Path("$HOME/.nvm/versions/node/v22.18.0/bin/node")
RENDER_MJS = ROOT / "render_webgl.mjs"
FONTS_SRC = ROOT / "assets" / "fonts"
OUT_ROOT = ROOT / "out"

from sfx_engine import master_reel_audio

DEFAULT_SPEC: dict[str, Any] = {
    "id": "xeno_01_ship_vs_perfect",
    "left_label": "PERFECTION",
    "right_label": "SHIPPING",
    "punchline": "Done beats perfect.",
    "watermark": "✦ @your_handle",
    "music_mood": "emotional_piano",
    "target_duration_s": 15.0,
}


def _resolve_node() -> str:
    return str(NODE_BIN) if NODE_BIN.exists() else (shutil.which("node") or "node")


def _build_xeno_cues(duration: float) -> list[dict[str, Any]]:
    """36 real millisecond-synced studio & CC0 Freesound foley cues (stereo-panned, true-peak safe)."""
    raw: list[dict[str, Any]] = [
        # Act 1: Blueprint vs first nail
        {"type": "wood_thud", "t": 0.65, "pan": 0.42, "gain_db": -12.5, "event": "grab_plank_1"},
        {"type": "paper_flip", "t": 0.85, "pan": -0.48, "gain_db": -13.0, "event": "blueprint_open"},
        {"type": "hammer_wood", "t": 1.28, "pan": 0.42, "gain_db": -9.5, "event": "nail_rung_1"},
        {"type": "footstep_wood", "t": 1.62, "pan": 0.42, "gain_db": -12.5, "event": "step_rung_1"},
        {"type": "pencil_scratch", "t": 1.78, "pan": -0.48, "gain_db": -13.5, "event": "blueprint_arc"},
        {"type": "hammer_wood", "t": 2.05, "pan": 0.44, "gain_db": -9.5, "event": "nail_rung_2"},
        {"type": "wood_creak", "t": 2.32, "pan": 0.44, "gain_db": -12.0, "event": "rung_2_crack"},
        {"type": "paper_slide", "t": 2.45, "pan": -0.48, "gain_db": -13.5, "event": "blueprint_discard"},
        # Fall #1 slam
        {"type": "wood_thud", "t": 2.78, "pan": 0.35, "gain_db": -8.2, "event": "fall_1_slam"},
        # Act 2: Golden rung #2 + climb
        {"type": "hammer_wood", "t": 3.65, "pan": 0.44, "gain_db": -9.2, "event": "nail_rung_2_gold"},
        {"type": "chime", "t": 3.74, "pan": 0.44, "gain_db": -14.5, "event": "gold_rung_spark_1"},
        {"type": "click_snap", "t": 3.80, "pan": -0.48, "gain_db": -13.5, "event": "tape_measure_click"},
        {"type": "footstep_wood", "t": 3.95, "pan": 0.44, "gain_db": -12.5, "event": "step_rung_2"},
        {"type": "pencil_scratch", "t": 4.20, "pan": -0.48, "gain_db": -13.8, "event": "chalk_mark"},
        {"type": "hammer_wood", "t": 4.38, "pan": 0.44, "gain_db": -9.5, "event": "nail_rung_3"},
        {"type": "footstep_wood", "t": 4.95, "pan": 0.44, "gain_db": -12.5, "event": "step_rung_5"},
        {"type": "hammer_wood", "t": 5.22, "pan": 0.45, "gain_db": -9.5, "event": "nail_rung_5"},
        {"type": "wood_creak", "t": 5.45, "pan": 0.45, "gain_db": -11.5, "event": "rail_groan_2"},
        {"type": "metal_clank", "t": 5.60, "pan": -0.50, "gain_db": -12.5, "event": "chrome_rung_clamp"},
        # Fall #2 knees slam
        {"type": "wood_thud", "t": 5.90, "pan": 0.36, "gain_db": -8.4, "event": "fall_2_slam"},
        # Act 3: Rapid ascent + splinter explosion + catch
        {"type": "hammer_wood", "t": 6.60, "pan": 0.42, "gain_db": -9.2, "event": "nail_rung_4_gold"},
        {"type": "hammer_wood", "t": 7.00, "pan": 0.42, "gain_db": -9.2, "event": "nail_rung_6"},
        {"type": "hammer_wood", "t": 7.38, "pan": 0.42, "gain_db": -9.2, "event": "nail_rung_7"},
        {"type": "wood_creak", "t": 7.58, "pan": 0.35, "gain_db": -10.5, "event": "splinter_explosion"},
        {"type": "slam", "t": 7.92, "pan": 0.30, "gain_db": -7.8, "event": "midair_catch_slam"},
        {"type": "footstep_wood", "t": 8.28, "pan": 0.35, "gain_db": -12.5, "event": "scramble_up"},
        {"type": "hammer_wood", "t": 8.62, "pan": 0.36, "gain_db": -9.0, "event": "nail_rung_9_gold"},
        {"type": "footstep_wood", "t": 8.95, "pan": 0.34, "gain_db": -12.5, "event": "step_top"},
        # Climax build -> 250ms silence vacuum (9.15-9.40) -> Triumph!
        {"type": "riser_1s", "t": 8.70, "pan": 0.0, "gain_db": -13.5, "event": "portal_riser", "dur": 0.72},
        {"type": "bell_triumph", "t": 9.42, "pan": 0.12, "gain_db": -9.5, "event": "portal_open_bell"},
        {"type": "chime", "t": 9.58, "pan": -0.10, "gain_db": -12.5, "event": "portal_sparkle"},
        # Whip pan L-down comedy payoff (pulled earlier so viewer savors stare-up!)
        {"type": "whoosh_zoom", "t": 12.20, "pan": -0.15, "gain_db": -10.5, "event": "whip_pan_left_down"},
        {"type": "click_snap", "t": 12.78, "pan": -0.25, "gain_db": -12.5, "event": "spirit_level_1"},
        {"type": "click_latch", "t": 13.18, "pan": -0.25, "gain_db": -12.0, "event": "spirit_level_2"},
        {"type": "wood_creak", "t": 13.58, "pan": -0.22, "gain_db": -13.5, "event": "perf_slip"},
        {"type": "metal_clank", "t": 13.86, "pan": -0.20, "gain_db": -8.8, "event": "steel_bar_drop"},
        {"type": "sub_drop", "t": 13.88, "pan": 0.0, "gain_db": -9.0, "event": "punchline_sub_drop"},
    ]
    return [c for c in raw if 0.0 <= c["t"] < duration - 0.08]


def _build_xeno_html(spec: dict[str, Any], duration: float) -> str:
    rid = str(spec.get("id") or "xeno_01_ship_vs_perfect")
    if rid == "xeno_01_ship_vs_perfect":
        left_label = "PERFECTION"
        right_label = "SHIPPING"
        punchline = "Done beats perfect."
    else:
        left_label = str(spec.get("left_label") or "PERFECTION").upper()
        right_label = str(spec.get("right_label") or "SHIPPING").upper()
        punchline = str(spec.get("punchline") or "Done beats perfect.")

    payload_json = json.dumps({
        "id": rid,
        "left_label": left_label,
        "right_label": right_label,
        "punchline": punchline,
        "watermark": str(spec.get("watermark") or "✦ @your_handle"),
        "duration": float(duration),
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
<title>Xeno v2 — Done Beats Perfect</title>
<style>
  @font-face {{
    font-family: 'ClashDisplayX';
    src: url('./fonts/ClashDisplay-Variable.ttf') format('truetype');
    font-weight: 400 700;
    font-display: block;
  }}
  @font-face {{
    font-family: 'SatoshiX';
    src: url('./fonts/Satoshi-Variable.ttf') format('truetype');
    font-weight: 400 800;
    font-display: block;
  }}
  @font-face {{
    font-family: 'SpaceGroteskX';
    src: url('./fonts/SpaceGrotesk.ttf') format('truetype');
    font-weight: 400 700;
    font-display: block;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: #0B0D12;
  }}
  canvas {{ display: block; width: 1080px; height: 1920px; }}
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
const CFG = {payload_json};
const W = 1080, H = 1920;
const FLOOR_Y = 1360;
const PORTAL_X = 760, PORTAL_Y = 140;
const LEFT_X = 290;
const RIGHT_X = 760;
const RAIL_DX = 82;
const RUNG_SPACING = 110;
const RUNG_Y = Array.from({{ length: 10 }}, (_, i) => FLOOR_Y - 115 - i * RUNG_SPACING); // 1245 .. 255

const cv = document.getElementById('c');
const ctx = cv.getContext('2d', {{ alpha: false }});

// Offscreen stage & reflection buffer for mirror floor & motion blur whip-pan
const worldCv = document.createElement('canvas');
worldCv.width = W; worldCv.height = H;
const wctx = worldCv.getContext('2d', {{ alpha: false }});

const reflectCv = document.createElement('canvas');
reflectCv.width = 1600; reflectCv.height = 460;
const rctx = reflectCv.getContext('2d');

const blurCv = document.createElement('canvas');
blurCv.width = W; blurCv.height = H;
const bctx = blurCv.getContext('2d', {{ alpha: false }});

const loopCv = document.createElement('canvas');
loopCv.width = W; loopCv.height = H;
const lctx = loopCv.getContext('2d', {{ alpha: false }});

// ---------- Core math & stick-figure helpers (from chars.js & lib.js) ----------
const TAU = Math.PI * 2;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const inv = (a, b, v) => clamp((v - a) / (b - a));
const smooth = (t) => {{ t = clamp(t); return t * t * (3 - 2 * t); }};
const easeOut = (t) => 1 - Math.pow(1 - clamp(t), 3);
const easeIn = (t) => Math.pow(clamp(t), 3);
const easeInOut = (t) => {{ t = clamp(t); return t < 0.5 ? 4*t*t*t : 1 - Math.pow(-2*t+2, 3)/2; }};
const backOut = (t) => {{ t = clamp(t); const c1 = 1.75, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); }};
function rng(seed) {{
  let s = (seed >>> 0) || 1;
  return () => {{ s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; }};
}}
function kf(t, keys, fn = easeInOut) {{
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 0; i < keys.length - 1; i++) {{
    const [t0, v0] = keys[i], [t1, v1] = keys[i + 1];
    if (t <= t1) {{
      const e = (keys[i + 1][2] || fn)(inv(t0, t1, t));
      return Array.isArray(v0) ? v0.map((x, j) => lerp(x, v1[j], e)) : lerp(v0, v1, e);
    }}
  }}
  return keys[keys.length - 1][1];
}}
function shakeVec(t, amp, freq = 1, seed = 0) {{
  return [
    amp * (Math.sin(t * 53.1 * freq + seed) * 0.6 + Math.sin(t * 31.7 * freq + 1.3 + seed) * 0.4),
    amp * (Math.sin(t * 47.3 * freq + 2.1 + seed) * 0.6 + Math.sin(t * 27.9 * freq + 0.4 + seed) * 0.4),
  ];
}}
// Exact 2-bone world-space IK solver adapted from vendor_skills/stick-figure/chars.js
function solveIK(sx, sy, tx, ty, l1, l2, bend = 1) {{
  let vx = tx - sx, vy = ty - sy;
  let d = Math.hypot(vx, vy);
  const maxD = (l1 + l2) * 0.996;
  const minD = Math.abs(l1 - l2) + 0.01;
  if (d > maxD) d = maxD;
  if (d < minD) d = minD;
  const base = Math.atan2(vy, vx);
  const cosA = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1);
  const ang = base + bend * Math.acos(cosA);
  const jx = sx + Math.cos(ang) * l1;
  const jy = sy + Math.sin(ang) * l1;
  const ux = tx - jx, uy = ty - jy;
  const ud = Math.hypot(ux, uy) || 1;
  const ex = jx + (ux / ud) * l2;
  const ey = jy + (uy / ud) * l2;
  return [jx, jy, ex, ey];
}}

// ---------- Procedural grain tile (12fps film texture) ----------
const grainCv = document.createElement('canvas');
grainCv.width = 256; grainCv.height = 256;
const gctx = grainCv.getContext('2d');
const gImg = gctx.createImageData(256, 256);
const grng = rng(4049);
for (let i = 0; i < gImg.data.length; i += 4) {{
  const v = 128 + (grng() - 0.5) * 90;
  gImg.data[i] = v; gImg.data[i+1] = v; gImg.data[i+2] = v; gImg.data[i+3] = 20;
}}
gctx.putImageData(gImg, 0, 0);

// Pre-seeded stars & dust motes
const STARS = Array.from({{ length: 75 }}, (_, i) => {{
  const r = rng(100 + i * 17);
  return {{ x: r() * 1600 - 260, y: r() * 1150 - 150, s: 1 + r() * 2.2, ph: r() * TAU, a: 0.22 + r() * 0.5 }};
}});
const DUST = Array.from({{ length: 68 }}, (_, i) => {{
  const r = rng(900 + i * 29);
  return {{ x: r() * 1180 - 50, y: r() * 1340 + 40, s: 1.4 + r() * 3.2, vx: (r() - 0.5) * 18, vy: -8 - r() * 22, ph: r() * TAU }};
}});

// ---------- Wooden rung timeline & state ----------
const RUNGS = [
  {{ idx: 0, builtAt: 1.28, goldAt: 99,   tilt: -0.06, crackAt: 99,   splinterAt: 99   }},
  {{ idx: 1, builtAt: 2.05, goldAt: 3.65, tilt:  0.09, crackAt: 2.32, splinterAt: 99   }},
  {{ idx: 2, builtAt: 4.38, goldAt: 99,   tilt: -0.07, crackAt: 99,   splinterAt: 99   }},
  {{ idx: 3, builtAt: 6.60, goldAt: 6.60, tilt:  0.03, crackAt: 99,   splinterAt: 99   }},
  {{ idx: 4, builtAt: 5.22, goldAt: 99,   tilt:  0.08, crackAt: 5.45, splinterAt: 7.58 }},
  {{ idx: 5, builtAt: 7.00, goldAt: 7.00, tilt: -0.04, crackAt: 99,   splinterAt: 99   }},
  {{ idx: 6, builtAt: 7.38, goldAt: 99,   tilt:  0.07, crackAt: 7.58, splinterAt: 7.58 }},
  {{ idx: 7, builtAt: 8.15, goldAt: 8.15, tilt: -0.02, crackAt: 99,   splinterAt: 99   }},
  {{ idx: 8, builtAt: 8.62, goldAt: 8.62, tilt:  0.02, crackAt: 99,   splinterAt: 99   }},
  {{ idx: 9, builtAt: 8.95, goldAt: 9.42, tilt: -0.01, crackAt: 99,   splinterAt: 99   }},
];
const HAMMER_HITS = [1.28, 2.05, 3.65, 4.38, 5.22, 6.60, 7.00, 7.38, 8.62];

// ---------- Impact / camera shake & particles ----------
function getImpactShake(t) {{
  let sx = 0, sy = 0;
  const pulses = [
    [1.28, 4.5, 0.16, 1],
    [2.05, 4.5, 0.16, 2],
    [2.78, 10.5, 0.34, 3], // Fall #1 slam
    [3.65, 5.0, 0.18, 4],
    [4.38, 4.5, 0.16, 5],
    [5.22, 4.8, 0.16, 6],
    [5.90, 9.5, 0.32, 7],  // Fall #2 slam
    [6.60, 4.2, 0.15, 8],
    [7.00, 4.5, 0.15, 9],
    [7.38, 4.5, 0.15, 10],
    [7.58, 12.5, 0.36, 11], // Splinter explosion!
    [7.92, 9.0, 0.25, 12],  // Catch slam!
    [8.62, 5.0, 0.18, 13],
    [9.42, 6.0, 0.35, 14],  // Portal boom
    [13.86, 9.8, 0.34, 15], // Steel bar drop slam!
  ];
  for (const [pt, amp, dur, seed] of pulses) {{
    const dt = t - pt;
    if (dt >= 0 && dt < dur) {{
      const env = Math.exp(-dt * 11.5);
      const [ox, oy] = shakeVec(t, amp * env, 1.35, seed * 7);
      sx += ox; sy += oy;
    }}
  }}
  return [sx, sy];
}}

function drawDustPuff(g, x, y, dt, maxDt, spread, seed, warm = 0) {{
  if (dt < 0 || dt > maxDt) return;
  const u = dt / maxDt;
  const alpha = Math.pow(1 - u, 1.65) * 0.72;
  const R = rng(seed);
  g.save();
  for (let i = 0; i < 11; i++) {{
    const side = (i % 2 === 0 ? 1 : -1);
    const vx = (0.3 + R() * 0.9) * spread * side;
    const vy = -(18 + R() * 68);
    const px = x + vx * easeOut(u) + (R() - 0.5) * 18;
    const py = y + vy * Math.sin(u * Math.PI * 0.65) - u * 16;
    const rad = (16 + R() * 34) * (0.45 + 0.85 * easeOut(u));
    const grad = g.createRadialGradient(px, py, 0, px, py, rad);
    const col = warm > 0.3 ? '255,232,185' : '226,232,240';
    grad.addColorStop(0, `rgba(${{col}},${{alpha}})`);
    grad.addColorStop(1, `rgba(${{col}},0)`);
    g.fillStyle = grad;
    g.beginPath(); g.arc(px, py, rad, 0, TAU); g.fill();
  }}
  g.restore();
}}

function drawWoodSplinters(g, x, y, dt, maxDt, count, speed, seed, gold = false) {{
  if (dt < 0 || dt > maxDt) return;
  const R = rng(seed);
  const u = dt / maxDt;
  g.save();
  g.globalAlpha = Math.pow(1 - u, 1.3);
  for (let i = 0; i < count; i++) {{
    const ang = -Math.PI * 0.95 + R() * Math.PI * 0.9 + (R() - 0.5) * 1.4;
    const spd = speed * (0.45 + R() * 0.95);
    const px = x + Math.cos(ang) * spd * dt;
    const py = y + Math.sin(ang) * spd * dt + 680 * dt * dt;
    const rot = R() * TAU + (R() > 0.5 ? 1 : -1) * dt * (8 + R() * 14);
    const len = 10 + R() * (gold ? 18 : 26);
    const wid = 3.5 + R() * 6;
    g.save();
    g.translate(px, py); g.rotate(rot);
    g.fillStyle = gold ? '#FFD36B' : (R() > 0.45 ? '#C48A54' : '#8A562E');
    g.strokeStyle = gold ? '#FFF3C4' : '#3E2513';
    g.lineWidth = 1.2;
    g.beginPath();
    g.moveTo(-len * 0.5, -wid * 0.4);
    g.lineTo(len * 0.5, -wid * 0.25);
    g.lineTo(len * 0.35, wid * 0.5);
    g.lineTo(-len * 0.45, wid * 0.35);
    g.closePath(); g.fill(); g.stroke();
    g.restore();
  }}
  g.restore();
}}

function drawSparks(g, x, y, dt, maxDt, count, seed, col = '#FFE28A') {{
  if (dt < 0 || dt > maxDt) return;
  const R = rng(seed);
  const u = dt / maxDt;
  g.save();
  g.globalAlpha = 1 - u;
  g.lineCap = 'round';
  for (let i = 0; i < count; i++) {{
    const a = R() * TAU;
    const spd = 110 + R() * 260;
    const d0 = spd * dt * 0.72;
    const d1 = spd * dt;
    g.strokeStyle = i % 3 === 0 ? '#FFFFFF' : col;
    g.lineWidth = 2.6 * (1 - u * 0.5);
    g.beginPath();
    g.moveTo(x + Math.cos(a) * d0, y + Math.sin(a) * d0 + 180 * dt * dt);
    g.lineTo(x + Math.cos(a) * d1, y + Math.sin(a) * d1 + 180 * dt * dt);
    g.stroke();
  }}
  g.restore();
}}

function drawSparkleStar(g, x, y, r, alpha) {{
  if (alpha <= 0.01 || r <= 0.5) return;
  g.save();
  g.globalAlpha = alpha;
  g.translate(x, y);
  g.fillStyle = 'rgba(255,204,82,0.35)';
  g.beginPath(); g.arc(0, 0, r * 0.72, 0, TAU); g.fill();
  g.fillStyle = '#FFF9E2';
  g.beginPath();
  g.moveTo(0, -r);
  g.quadraticCurveTo(0, 0, r, 0);
  g.quadraticCurveTo(0, 0, 0, r);
  g.quadraticCurveTo(0, 0, -r, 0);
  g.quadraticCurveTo(0, 0, 0, -r);
  g.fill();
  g.restore();
}}

// ---------- Iconic Xeno two-pass rim-lit black silhouette ----------
function drawXenoFigure(g, p) {{
  // p: hip [x,y], sh [x,y], head [x,y], headR, lKnee,lFoot, rKnee,rFoot, lElb,lHand, rElb,rHand, rimCol
  const rim = p.rimCol || '#F5F7FA';
  const rimW = p.rimW || 3.6;
  const body = '#06070B';
  const limbW = 22;
  const torsoW = 34;
  const headR = p.headR || 29;

  function seg(ax, ay, bx, by, w, col) {{
    g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by);
    g.lineWidth = w; g.strokeStyle = col; g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke();
  }}
  function foot(kx, ky, fx, fy, w, col, dir = 1) {{
    const len = 18 * (w / limbW);
    seg(fx, fy, fx + dir * len, fy + 1, w * 0.85, col);
  }}
  const fDir = p.facing || 1;

  // PASS 1: Crisp outer rim silhouette
  g.save();
  g.lineCap = 'round'; g.lineJoin = 'round';
  seg(p.hip[0], p.hip[1], p.sh[0], p.sh[1], torsoW + rimW * 2, rim);
  seg(p.hip[0], p.hip[1], p.lKnee[0], p.lKnee[1], limbW + rimW * 2, rim);
  seg(p.lKnee[0], p.lKnee[1], p.lFoot[0], p.lFoot[1], limbW * 0.9 + rimW * 2, rim);
  foot(p.lKnee[0], p.lKnee[1], p.lFoot[0], p.lFoot[1], limbW + rimW * 2, rim, p.lFootDir ?? fDir);
  seg(p.hip[0], p.hip[1], p.rKnee[0], p.rKnee[1], limbW + rimW * 2, rim);
  seg(p.rKnee[0], p.rKnee[1], p.rFoot[0], p.rFoot[1], limbW * 0.9 + rimW * 2, rim);
  foot(p.rKnee[0], p.rKnee[1], p.rFoot[0], p.rFoot[1], limbW + rimW * 2, rim, p.rFootDir ?? fDir);
  seg(p.sh[0], p.sh[1], p.lElb[0], p.lElb[1], limbW * 0.86 + rimW * 2, rim);
  seg(p.lElb[0], p.lElb[1], p.lHand[0], p.lHand[1], limbW * 0.78 + rimW * 2, rim);
  seg(p.sh[0], p.sh[1], p.rElb[0], p.rElb[1], limbW * 0.86 + rimW * 2, rim);
  seg(p.rElb[0], p.rElb[1], p.rHand[0], p.rHand[1], limbW * 0.78 + rimW * 2, rim);
  g.fillStyle = rim;
  g.beginPath(); g.arc(p.head[0], p.head[1], headR + rimW, 0, TAU); g.fill();
  // Head/neck bridge
  seg(p.sh[0], p.sh[1], p.head[0], p.head[1], 14 + rimW * 2, rim);

  // PASS 2: Solid obsidian interior
  seg(p.hip[0], p.hip[1], p.sh[0], p.sh[1], torsoW, body);
  seg(p.sh[0], p.sh[1], p.head[0], p.head[1], 14, body);
  seg(p.hip[0], p.hip[1], p.lKnee[0], p.lKnee[1], limbW, body);
  seg(p.lKnee[0], p.lKnee[1], p.lFoot[0], p.lFoot[1], limbW * 0.9, body);
  foot(p.lKnee[0], p.lKnee[1], p.lFoot[0], p.lFoot[1], limbW, body, p.lFootDir ?? fDir);
  seg(p.hip[0], p.hip[1], p.rKnee[0], p.rKnee[1], limbW, body);
  seg(p.rKnee[0], p.rKnee[1], p.rFoot[0], p.rFoot[1], limbW * 0.9, body);
  foot(p.rKnee[0], p.rKnee[1], p.rFoot[0], p.rFoot[1], limbW, body, p.rFootDir ?? fDir);
  seg(p.sh[0], p.sh[1], p.lElb[0], p.lElb[1], limbW * 0.86, body);
  seg(p.lElb[0], p.lElb[1], p.lHand[0], p.lHand[1], limbW * 0.78, body);
  seg(p.sh[0], p.sh[1], p.rElb[0], p.rElb[1], limbW * 0.86, body);
  seg(p.rElb[0], p.rElb[1], p.rHand[0], p.rHand[1], limbW * 0.78, body);
  g.fillStyle = body;
  g.beginPath(); g.arc(p.head[0], p.head[1], headR, 0, TAU); g.fill();

  // PASS 3: Subtle inner joint separation contour (gives Xeno's crisp articulated polish!)
  const sepCol = p.sepCol || 'rgba(245,247,250,0.48)';
  seg(p.hip[0], p.hip[1], p.rKnee[0], p.rKnee[1], limbW + 2.2, sepCol);
  seg(p.hip[0], p.hip[1], p.rKnee[0], p.rKnee[1], limbW - 0.5, body);
  seg(p.rKnee[0], p.rKnee[1], p.rFoot[0], p.rFoot[1], limbW * 0.9 + 2.2, sepCol);
  seg(p.rKnee[0], p.rKnee[1], p.rFoot[0], p.rFoot[1], limbW * 0.9 - 0.5, body);
  seg(p.sh[0], p.sh[1], p.rElb[0], p.rElb[1], limbW * 0.86 + 2.2, sepCol);
  seg(p.sh[0], p.sh[1], p.rElb[0], p.rElb[1], limbW * 0.86 - 0.5, body);
  seg(p.rElb[0], p.rElb[1], p.rHand[0], p.rHand[1], limbW * 0.78 + 2.2, sepCol);
  seg(p.rElb[0], p.rElb[1], p.rHand[0], p.rHand[1], limbW * 0.78 - 0.5, body);

  // Subtle head ring highlight so neck overlaps cleanly
  g.strokeStyle = sepCol; g.lineWidth = 1.6;
  g.beginPath(); g.arc(p.head[0], p.head[1], headR, 0, TAU); g.stroke();

  // Optional props attached straight to pose joints!
  if (p.toolbelt) {{
    const mx = lerp(p.hip[0], p.sh[0], 0.56);
    const my = lerp(p.hip[1], p.sh[1], 0.56);
    const ang = Math.atan2(p.sh[1] - p.hip[1], p.sh[0] - p.hip[0]) + 0.95;
    g.save();
    g.translate(mx, my); g.rotate(ang);
    // Leather diagonal strap
    g.fillStyle = '#3B2818'; g.strokeStyle = '#9E7B56'; g.lineWidth = 1.2;
    g.fillRect(-38, -7, 76, 14); g.strokeRect(-38, -7, 76, 14);
    // 3 rough wood planks bundled on back/chest!
    for (let k = -1; k <= 1; k++) {{
      g.fillStyle = k === 0 ? '#D49E66' : '#B87E49';
      g.strokeStyle = '#422813'; g.lineWidth = 1.4;
      g.save(); g.rotate(k * 0.08 + 1.42);
      g.beginPath(); g.roundRect(-24, -5 + k * 9, 48, 8.5, 2); g.fill(); g.stroke();
      g.fillStyle = '#E6E9EF';
      g.beginPath(); g.arc(-18, -0.5 + k * 9, 1.4, 0, TAU); g.arc(18, -0.5 + k * 9, 1.4, 0, TAU); g.fill();
      g.restore();
    }}
    g.restore();
  }}
  if (p.glasses) {{
    g.save();
    const gx = p.head[0] + fDir * 8, gy = p.head[1] - 2;
    g.strokeStyle = '#D9ECFF'; g.lineWidth = 2.0;
    g.beginPath(); g.roundRect(gx - 6, gy - 6, 14, 11, 3); g.stroke();
    g.beginPath(); g.moveTo(gx - 6, gy - 1); g.lineTo(gx - 18, gy - 3); g.stroke();
    g.restore();
  }}
  if (p.surprisedEyes) {{
    g.save();
    const ex = p.head[0] + fDir * 7, ey = p.head[1] - 6;
    g.fillStyle = '#FFFFFF';
    g.beginPath(); g.ellipse(ex - 4, ey, 5.5, 7.2, 0, 0, TAU); g.fill();
    g.beginPath(); g.ellipse(ex + 9, ey - 1, 5.0, 6.8, 0, 0, TAU); g.fill();
    g.fillStyle = '#06070B';
    g.beginPath(); g.arc(ex - 3 + fDir * 1.2, ey - 3.0, 2.2, 0, TAU); g.fill();
    g.beginPath(); g.arc(ex + 10 + fDir * 1.0, ey - 3.8, 2.0, 0, TAU); g.fill();
    g.restore();
  }}
  if (p.hammer) {{
    drawHammer(g, p.rHand[0], p.rHand[1], p.hammerAngle || -0.7, p.hammerGlow || 0);
  }}
  g.restore();
}}

function drawHammer(g, x, y, ang, glow) {{
  g.save();
  g.translate(x, y); g.rotate(ang);
  // Hickory handle
  g.fillStyle = '#A86E3E'; g.strokeStyle = '#2F1B0B'; g.lineWidth = 1.6;
  g.beginPath(); g.roundRect(-4, -38, 8, 46, 3); g.fill(); g.stroke();
  // Brushed steel claw head
  const hg = g.createLinearGradient(-15, -48, 18, -32);
  hg.addColorStop(0, '#E8EEF5'); hg.addColorStop(0.5, '#96A3B3'); hg.addColorStop(1, '#586370');
  g.fillStyle = hg; g.strokeStyle = glow > 0.2 ? '#FFE7A1' : '#1E242D'; g.lineWidth = 1.8;
  g.beginPath();
  g.moveTo(-16, -46); g.lineTo(14, -46); g.lineTo(18, -40); g.lineTo(18, -33);
  g.lineTo(6, -35); g.lineTo(-10, -35);
  g.quadraticCurveTo(-18, -32, -23, -24); // claw curve
  g.quadraticCurveTo(-20, -36, -16, -46);
  g.closePath(); g.fill(); g.stroke();
  // Highlight edge
  g.strokeStyle = 'rgba(255,255,255,0.65)'; g.lineWidth = 1.4;
  g.beginPath(); g.moveTo(-14, -44); g.lineTo(13, -44); g.stroke();
  g.restore();
}}

function drawSpiritLevel(g, x, y, rot, bubbleOff, scale = 1.0) {{
  g.save();
  g.translate(x, y); g.rotate(rot); g.scale(scale, scale);
  const w = 132, h = 24;
  // Anodized crimson body
  const bg = g.createLinearGradient(0, -h/2, 0, h/2);
  bg.addColorStop(0, '#FF5C4D'); bg.addColorStop(0.45, '#DC2F25'); bg.addColorStop(1, '#8C1712');
  g.fillStyle = bg; g.strokeStyle = '#330A08'; g.lineWidth = 2;
  g.beginPath(); g.roundRect(-w/2, -h/2, w, h, 4); g.fill(); g.stroke();
  // White rubber end caps
  g.fillStyle = '#EAECEF';
  g.fillRect(-w/2 + 2, -h/2 + 2, 11, h - 4);
  g.fillRect(w/2 - 13, -h/2 + 2, 11, h - 4);
  // Recessed neon green fluid vial
  g.fillStyle = '#153820'; g.fillRect(-26, -7, 52, 14);
  const vg = g.createLinearGradient(0, -6, 0, 6);
  vg.addColorStop(0, '#9AFFA0'); vg.addColorStop(0.5, '#3DF05F'); vg.addColorStop(1, '#1A9634');
  g.fillStyle = vg; g.fillRect(-24, -5.5, 48, 11);
  // Bubble
  const bx = clamp(bubbleOff, -14, 14);
  g.fillStyle = 'rgba(245,255,245,0.92)';
  g.beginPath(); g.ellipse(bx, 0, 7.5, 4.2, 0, 0, TAU); g.fill();
  // Vial measurement lines
  g.strokeStyle = '#0D2614'; g.lineWidth = 1.6;
  g.beginPath(); g.moveTo(-9, -6); g.lineTo(-9, 6); g.moveTo(9, -6); g.lineTo(9, 6); g.stroke();
  // Top specular streak
  g.fillStyle = 'rgba(255,255,255,0.35)';
  g.fillRect(-w/2 + 16, -h/2 + 3, w - 32, 3);
  g.restore();
}}

function drawTapeMeasure(g, x, y, rot = 0) {{
  g.save();
  g.translate(x, y); g.rotate(rot);
  g.fillStyle = '#F5B82E'; g.strokeStyle = '#2B1F06'; g.lineWidth = 2;
  g.beginPath(); g.roundRect(-18, -18, 36, 36, 9); g.fill(); g.stroke();
  g.fillStyle = '#22262E';
  g.beginPath(); g.arc(0, 0, 9.5, 0, TAU); g.fill();
  g.fillStyle = '#E8EEF5';
  g.beginPath(); g.arc(0, 0, 4, 0, TAU); g.fill();
  g.restore();
}}

function drawBlueprintScroll(g, x, y, unroll, drawU) {{
  if (unroll <= 0.02) return;
  g.save();
  g.translate(x, y);
  const w = 96 * unroll, h = 62;
  g.fillStyle = '#0E3158'; g.strokeStyle = '#7CE8FF'; g.lineWidth = 2;
  g.beginPath(); g.roundRect(-w/2, -h/2, w, h, 4); g.fill(); g.stroke();
  // Grid
  g.strokeStyle = 'rgba(124,232,255,0.22)'; g.lineWidth = 1;
  for (let gx = -w/2 + 12; gx < w/2; gx += 12) {{
    g.beginPath(); g.moveTo(gx, -h/2); g.lineTo(gx, h/2); g.stroke();
  }}
  // Animated schematic arcs
  g.strokeStyle = '#D9FAFF'; g.lineWidth = 2;
  g.beginPath();
  g.arc(0, 6, 20, Math.PI, Math.PI + Math.PI * clamp(drawU));
  g.stroke();
  if (drawU > 0.35) {{
    g.beginPath();
    g.moveTo(-26, 18); g.lineTo(lerp(-26, 26, inv(0.35, 1, drawU)), 18);
    g.stroke();
  }}
  // Scroll tube edge
  g.fillStyle = '#B8E8F8';
  g.beginPath(); g.roundRect(-w/2 - 5, -h/2 - 2, 8, h + 4, 4); g.fill();
  g.beginPath(); g.roundRect(w/2 - 3, -h/2 - 2, 8, h + 4, 4); g.fill();
  g.restore();
}}

// ---------- Left Brushed-Chrome Ladder ----------
function drawLeftSteelLadder(g, t) {{
  const lx1 = LEFT_X - 78, lx2 = LEFT_X + 78;
  const topY = 980;
  for (const rx of [lx1, lx2]) {{
    const grad = g.createLinearGradient(rx - 12, 0, rx + 12, 0);
    grad.addColorStop(0, '#4B5563'); grad.addColorStop(0.28, '#E5EAF0');
    grad.addColorStop(0.55, '#9CA7B5'); grad.addColorStop(0.85, '#CFD8E3'); grad.addColorStop(1, '#374151');
    g.fillStyle = grad; g.strokeStyle = '#1E242D'; g.lineWidth = 1.6;
    g.fillRect(rx - 11, topY, 22, FLOOR_Y - topY);
    g.strokeRect(rx - 11, topY, 22, FLOOR_Y - topY);
    // Machined bolt holes
    g.fillStyle = '#11161E';
    for (let y = topY + 28; y < FLOOR_Y - 18; y += 54) {{
      g.beginPath(); g.arc(rx, y, 3.2, 0, TAU); g.fill();
    }}
    // Floor foot flange
    g.fillStyle = '#6B7785';
    g.fillRect(rx - 20, FLOOR_Y - 10, 40, 10);
  }}
  // Single gleaming horizontal chrome rung (clamped at 5.60s, slips & drops at 13.86s!)
  const clampIn = smooth(inv(5.2, 5.65, t));
  let rungY = lerp(1245, 1140, clampIn);
  let rungRot = 0;
  if (t >= 13.64) {{
    const drop = smooth(inv(13.64, 13.86, t));
    rungY = lerp(1140, FLOOR_Y - 16, easeIn(drop));
    rungRot = lerp(0, -0.14, drop);
  }}
  if (t >= 13.86 && t < 14.04) {{
    const b = Math.sin((t - 13.86) / 0.18 * Math.PI);
    rungY -= b * 14;
    rungRot = -0.14 + b * 0.08;
  }}
  g.save();
  g.translate(LEFT_X, rungY); g.rotate(rungRot);
  const barG = g.createLinearGradient(0, -10, 0, 10);
  barG.addColorStop(0, '#F3F6FA'); barG.addColorStop(0.5, '#8F9AA8'); barG.addColorStop(1, '#3B4452');
  g.fillStyle = barG; g.strokeStyle = '#181E27'; g.lineWidth = 1.6;
  g.beginPath(); g.roundRect(-84, -9, 168, 18, 4); g.fill(); g.stroke();
  g.restore();

  // Spirit Level #1 (12.78s) & Spirit Level #2 (13.18s) stacked atop the gleaming bar!
  if (t >= 12.56) {{
    const l1In = easeOut(inv(12.56, 12.78, t));
    let l1y = lerp(rungY - 68, rungY - 22, l1In);
    let l1r = 0.008 * Math.sin(t * 2.2) * (t < 13.58 ? 1 : 0);
    if (t >= 13.64) {{
      const d = inv(13.64, 13.86, t);
      l1y = lerp(rungY - 22, FLOOR_Y - 24, easeIn(d));
      l1r = lerp(0, 0.22, d);
    }}
    drawSpiritLevel(g, LEFT_X + (t >= 13.64 ? -12 * inv(13.64, 13.86, t) : 0), l1y, l1r, Math.sin(t * 3.1) * 5, 0.94);
  }}
  if (t >= 12.96) {{
    const l2In = easeOut(inv(12.96, 13.18, t));
    let l2y = lerp(rungY - 102, rungY - 46, l2In);
    let l2r = -0.01 * Math.cos(t * 2.7) * (t < 13.58 ? 1 : 0);
    let l2x = LEFT_X + 3;
    if (t >= 13.64) {{
      const d = inv(13.64, 13.86, t);
      l2y = lerp(rungY - 46, FLOOR_Y - 44, easeIn(d));
      l2x = lerp(LEFT_X + 3, LEFT_X + 28, d);
      l2r = lerp(0, -0.34, d);
    }}
    drawSpiritLevel(g, l2x, l2y, l2r, -Math.cos(t * 2.6) * 4, 0.94);
  }}
  // Yellow tape measure resting beside right foot of left steel frame
  drawTapeMeasure(g, lx2 + 46, FLOOR_Y - 18, -0.15);
  // Subtle floor blueprint sheet discarded cleanly far left (no foot clutter!)
  if (t >= 2.45) {{
    const bpD = easeOut(inv(2.45, 2.95, t));
    g.save();
    g.globalAlpha = 0.78;
    g.translate(lerp(LEFT_X - 80, LEFT_X - 220, bpD), lerp(1180, FLOOR_Y - 12, bpD));
    g.rotate(lerp(-0.2, 0.08, bpD));
    drawBlueprintScroll(g, 0, 0, 0.78, 0.9);
    g.restore();
  }}
}}

// ---------- Right Wooden Crooked Ladder & Glowing Golden Rungs ----------
function drawRightWoodenLadder(g, t, portalOpen) {{
  const rx1 = RIGHT_X - RAIL_DX, rx2 = RIGHT_X + RAIL_DX;
  // Slightly organic crooked wooden rails with knots & subtle wood grain
  function drawRail(xBase, seed) {{
    const pts = [];
    for (let y = FLOOR_Y; y >= PORTAL_Y; y -= 80) {{
      const wob = Math.sin(y * 0.011 + seed) * 6 + Math.cos(y * 0.024 + seed * 2) * 3;
      pts.push([xBase + wob, y]);
    }}
    pts.push([xBase, PORTAL_Y]);
    g.save();
    // Timber drop glow from golden portal
    const rg = g.createLinearGradient(0, PORTAL_Y, 0, FLOOR_Y);
    rg.addColorStop(0, portalOpen > 0.1 ? '#F2C174' : '#B58052');
    rg.addColorStop(0.55, '#8F5E36');
    rg.addColorStop(1, '#5C3920');
    g.strokeStyle = '#2B180A'; g.lineWidth = 21; g.lineCap = 'round'; g.lineJoin = 'round';
    g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.stroke();
    g.strokeStyle = rg; g.lineWidth = 16;
    g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.stroke();
    // Subtle grain line
    g.strokeStyle = 'rgba(255,215,165,0.20)'; g.lineWidth = 2.5;
    g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(p[0] - 3, p[1]) : g.moveTo(p[0] - 3, p[1])); g.stroke();
    g.restore();
  }}
  drawRail(rx1, 1.3);
  drawRail(rx2, 4.1);

  // Horizontal planks
  for (const r of RUNGS) {{
    if (t < r.builtAt - 0.04) continue;
    const pop = easeOut(inv(r.builtAt - 0.04, r.builtAt + 0.12, t));
    const y = RUNG_Y[r.idx];
    const isGold = t >= r.goldAt;
    const goldBlend = isGold ? smooth(inv(r.goldAt, r.goldAt + 0.35, t)) : 0;
    const splintered = t >= r.splinterAt;
    const cracked = t >= r.crackAt && !splintered;
    const vib = (cracked ? Math.sin(t * 72) * 3.5 : 0);
    const tilt = r.tilt * (1 - goldBlend * 0.65) + (splintered ? -0.14 : 0);

    g.save();
    g.translate(RIGHT_X, y + vib);
    g.rotate(tilt);
    g.scale(lerp(0.65, 1.0, pop), 1.0);

    // Golden radiant halo on reinforced rungs!
    if (goldBlend > 0.05) {{
      const glowPulse = 0.72 + 0.28 * Math.sin(t * 3.4 - r.idx * 0.7);
      const gl = g.createRadialGradient(0, 0, 12, 0, 0, 128);
      gl.addColorStop(0, `rgba(255,204,72,${{0.42 * goldBlend * glowPulse}})`);
      gl.addColorStop(1, 'rgba(255,180,40,0)');
      g.fillStyle = gl;
      g.fillRect(-130, -48, 260, 96);
    }}

    const pw = splintered ? 128 : 228;
    const ph = isGold ? 20 : 18;
    if (goldBlend > 0.1) {{
      const gg = g.createLinearGradient(0, -ph/2, 0, ph/2);
      gg.addColorStop(0, '#FFF2B2'); gg.addColorStop(0.45, '#FFC53D'); gg.addColorStop(1, '#B36F12');
      g.fillStyle = gg; g.strokeStyle = '#FFF7D6'; g.lineWidth = 2.0;
    }} else {{
      const wg = g.createLinearGradient(0, -ph/2, 0, ph/2);
      wg.addColorStop(0, '#CE955F'); wg.addColorStop(0.5, '#9A6335'); wg.addColorStop(1, '#5F3B1F');
      g.fillStyle = wg; g.strokeStyle = '#2E1A0B'; g.lineWidth = 1.8;
    }}
    g.beginPath(); g.roundRect(-pw/2, -ph/2, pw, ph, 3.5); g.fill(); g.stroke();
    // Side brass braces / bolts on gold rungs
    if (goldBlend > 0.1) {{
      g.fillStyle = '#FFE49E';
      g.fillRect(-72, -ph/2 - 1, 14, ph + 2);
      g.fillRect(58, -ph/2 - 1, 14, ph + 2);
    }}
    // Nails at rail intersections
    g.fillStyle = isGold ? '#FFF8DB' : '#D5DCE6';
    for (const nx of [-RAIL_DX, RAIL_DX]) {{
      if (Math.abs(nx) < pw/2 - 4) {{
        g.beginPath(); g.arc(nx, 0, 3.3, 0, TAU); g.fill();
      }}
    }}
    if (cracked) {{
      g.strokeStyle = '#1E1108'; g.lineWidth = 2.6;
      g.beginPath(); g.moveTo(-6, -ph/2); g.lineTo(4, 0); g.lineTo(-3, ph/2); g.stroke();
    }}
    g.restore();
  }}
  // Small stack of spare raw timber planks beside floor base
  for (let i = 0; i < 3; i++) {{
    g.save();
    g.translate(RIGHT_X + 125 + i * 2, FLOOR_Y - 8 - i * 11);
    g.rotate((i - 1) * 0.04);
    g.fillStyle = i % 2 ? '#B57B48' : '#965F32'; g.strokeStyle = '#2B180A'; g.lineWidth = 1.6;
    g.beginPath(); g.roundRect(-38, -5.5, 76, 11, 2); g.fill(); g.stroke();
    g.restore();
  }}
}}

// ---------- Overhead Golden Crown Portal & Volumetric God-Rays ----------
function drawPortal(g, t, portalOpen, bloomPower) {{
  g.save();
  // Volumetric amber god-ray cone fanning straight down the ladder (subtle before 9.15s, HUGE bloom at climax!)
  const rayAlpha = 0.045 + portalOpen * 0.34 + bloomPower * 0.16;
  const coneTopW = 104, coneBotW = 340 + portalOpen * 220;
  const gr = g.createLinearGradient(0, PORTAL_Y, 0, FLOOR_Y + 40);
  gr.addColorStop(0, `rgba(255,244,200,${{Math.min(0.85, rayAlpha * 1.9)}})`);
  gr.addColorStop(0.25, `rgba(255,196,86,${{rayAlpha * 1.25}})`);
  gr.addColorStop(0.75, `rgba(255,168,54,${{rayAlpha * 0.42}})`);
  gr.addColorStop(1, 'rgba(255,160,48,0)');
  g.fillStyle = gr;
  g.beginPath();
  g.moveTo(PORTAL_X - coneTopW, PORTAL_Y);
  g.lineTo(PORTAL_X + coneTopW, PORTAL_Y);
  g.lineTo(PORTAL_X + coneBotW, FLOOR_Y + 30);
  g.lineTo(PORTAL_X - coneBotW, FLOOR_Y + 30);
  g.closePath();
  g.fill();

  // Sharp volumetric shaft streaks inside cone
  g.save();
  g.globalCompositeOperation = 'screen';
  for (let i = 0; i < 4; i++) {{
    const sOff = (i - 1.5) * 44 + Math.sin(t * 0.7 + i * 2) * 14;
    const sg = g.createLinearGradient(0, PORTAL_Y, 0, FLOOR_Y * 0.85);
    sg.addColorStop(0, `rgba(255,248,220,${{0.08 + portalOpen * 0.16}})`);
    sg.addColorStop(1, 'rgba(255,200,100,0)');
    g.fillStyle = sg;
    g.beginPath();
    g.moveTo(PORTAL_X + sOff - 12, PORTAL_Y);
    g.lineTo(PORTAL_X + sOff + 12, PORTAL_Y);
    g.lineTo(PORTAL_X + sOff * 2.5 + 48, FLOOR_Y * 0.88);
    g.lineTo(PORTAL_X + sOff * 2.5 - 48, FLOOR_Y * 0.88);
    g.closePath(); g.fill();
  }}
  g.restore();

  // Glowing hatch bloom
  const rad = 180 + portalOpen * 230 + bloomPower * 120;
  const halo = g.createRadialGradient(PORTAL_X, PORTAL_Y, 10, PORTAL_X, PORTAL_Y, rad);
  halo.addColorStop(0, `rgba(255,253,240,${{0.78 + portalOpen * 0.22}})`);
  halo.addColorStop(0.32, `rgba(255,212,110,${{0.35 + portalOpen * 0.35}})`);
  halo.addColorStop(1, 'rgba(255,175,40,0)');
  g.fillStyle = halo;
  g.fillRect(PORTAL_X - rad, PORTAL_Y - rad * 0.7, rad * 2, rad * 1.9);

  // Beveled trapdoor portal frame
  const pw = 112 + portalOpen * 16;
  g.fillStyle = portalOpen > 0.15 ? '#FFFDF5' : '#FFEAB5';
  g.strokeStyle = '#FFC64A'; g.lineWidth = 4;
  g.beginPath();
  g.moveTo(PORTAL_X - pw, PORTAL_Y);
  g.lineTo(PORTAL_X + pw, PORTAL_Y);
  g.lineTo(PORTAL_X + pw * 0.84, PORTAL_Y - 28 - portalOpen * 12);
  g.lineTo(PORTAL_X - pw * 0.84, PORTAL_Y - 28 - portalOpen * 12);
  g.closePath();
  g.fill(); g.stroke();
  g.restore();
}}

// ---------- Character Choreography (FULL 2-bone IK acting!) ----------
function buildActionTakerPose(t) {{
  const breath = Math.sin(t * 2.8) * 3;
  // Base helper to convert simple joint offsets into full IK
  function standClimb(cx, footY, leanX, crouch, lFootPt, rFootPt, lHandPt, rHandPt, hAng, hGlow, extra = {{}}) {{
    const hip = [cx + leanX * 0.35, footY - 82 + crouch + breath * 0.5];
    const sh = [cx + leanX, hip[1] - 78 + crouch * 0.3 + breath];
    const head = [sh[0] + leanX * 0.25, sh[1] - 38];
    const lLeg = solveIK(hip[0] - 8, hip[1], lFootPt[0], lFootPt[1], 46, 46, -1);
    const rLeg = solveIK(hip[0] + 8, hip[1], rFootPt[0], rFootPt[1], 46, 46, 1);
    const lArm = solveIK(sh[0] - 10, sh[1], lHandPt[0], lHandPt[1], 42, 40, -1);
    const rArm = solveIK(sh[0] + 10, sh[1], rHandPt[0], rHandPt[1], 42, 40, -1);
    return {{
      hip, sh, head, headR: 25,
      lKnee: [lLeg[0], lLeg[1]], lFoot: [lLeg[2], lLeg[3]],
      rKnee: [rLeg[0], rLeg[1]], rFoot: [rLeg[2], rLeg[3]],
      lElb: [lArm[0], lArm[1]], lHand: [lArm[2], lArm[3]],
      rElb: [rArm[0], rArm[1]], rHand: [rArm[2], rArm[3]],
      toolbelt: true, hammer: true, hammerAngle: hAng, hammerGlow: hGlow,
      facing: extra.facing ?? -1, ...extra,
    }};
  }}
  function hammerArc(hitT, curT) {{
    const dt = curT - hitT;
    if (dt >= -0.34 && dt < -0.10) {{
      // Anticipation overhead wind-up!
      const u = smooth(inv(-0.34, -0.10, dt));
      return {{ off: [lerp(18, 42, u), lerp(-18, -68, u)], ang: lerp(-0.5, -2.05, u), glow: u * 0.4 }};
    }}
    if (dt >= -0.10 && dt < 0.04) {{
      // Snap swing into nail!
      const u = easeIn(inv(-0.10, 0.04, dt));
      return {{ off: [lerp(42, -26, u), lerp(-68, -6, u)], ang: lerp(-2.05, 0.55, u), glow: 1.0 }};
    }}
    if (dt >= 0.04 && dt < 0.22) {{
      // Recoil settle
      const u = easeOut(inv(0.04, 0.22, dt));
      return {{ off: [lerp(-26, 22, u), lerp(-6, -24, u)], ang: lerp(0.55, -0.65, u), glow: 1 - u }};
    }}
    return null;
  }}
  function activeHammer(cx, ry) {{
    for (const ht of HAMMER_HITS) {{
      const arc = hammerArc(ht, t);
      if (arc) return {{ hand: [cx + 28 + arc.off[0], ry - 12 + arc.off[1]], ang: arc.ang, glow: arc.glow }};
    }}
    return null;
  }}

  // 0.00-0.90: Look up -> crouch grab plank off floor stack
  if (t < 0.90) {{
    const cr = smooth(inv(0.18, 0.62, t)) * (1 - smooth(inv(0.66, 0.90, t)));
    const rh = activeHammer(RIGHT_X, RUNG_Y[0]);
    return standClimb(
      RIGHT_X + lerp(0, 42, cr), FLOOR_Y, lerp(6, 36, cr), cr * 34,
      [RIGHT_X - 24, FLOOR_Y], [RIGHT_X + 34, FLOOR_Y],
      [RIGHT_X - 28, FLOOR_Y - 125 + cr * 48],
      rh ? rh.hand : [RIGHT_X + 46 + cr * 52, FLOOR_Y - 110 + cr * 78],
      rh ? rh.ang : -0.7 + cr * 0.4, 0, {{ facing: 1 }}
    );
  }}
  // 0.90-1.50: Hammer Rung #1
  if (t < 1.50) {{
    const hm = activeHammer(RIGHT_X, RUNG_Y[0]);
    return standClimb(
      RIGHT_X, FLOOR_Y, -6, 6,
      [RIGHT_X - 36, FLOOR_Y], [RIGHT_X + 32, FLOOR_Y],
      [RIGHT_X - 58, RUNG_Y[0]],
      hm ? hm.hand : [RIGHT_X + 36, RUNG_Y[0] - 42],
      hm ? hm.ang : -1.2, hm ? hm.glow : 0
    );
  }}
  // 1.50-2.32: Step onto Rung #1 & hammer Rung #2
  if (t < 2.32) {{
    const u = smooth(inv(1.50, 1.78, t));
    const fy = lerp(FLOOR_Y, RUNG_Y[0], u);
    const hm = activeHammer(RIGHT_X, RUNG_Y[1]);
    return standClimb(
      RIGHT_X, fy, 4, (1 - u) * 18,
      [RIGHT_X - 42, fy], [RIGHT_X + 34, lerp(FLOOR_Y, RUNG_Y[0], u)],
      [RIGHT_X - 60, RUNG_Y[1]],
      hm ? hm.hand : [RIGHT_X + 40, RUNG_Y[1] - 32],
      hm ? hm.ang : -0.8, hm ? hm.glow : 0
    );
  }}
  // 2.32-3.28: FALL #1 flat slam onto glossy mirror floor + quick bounce recovery!
  if (t < 3.28) {{
    if (t < 2.78) {{
      const u = easeIn(inv(2.32, 2.78, t));
      const hip = [lerp(RIGHT_X, RIGHT_X - 18, u), lerp(RUNG_Y[0] - 80, FLOOR_Y - 18, u)];
      const ang = lerp(-0.2, -1.52, u);
      const sh = [hip[0] + Math.sin(ang) * 76, hip[1] - Math.cos(ang) * 76];
      const head = [sh[0] + Math.sin(ang) * 34, sh[1] - Math.cos(ang) * 34];
      return {{
        hip, sh, head, headR: 25,
        lKnee: [hip[0] + 42, hip[1] - 18 * (1 - u)], lFoot: [hip[0] + 82, hip[1] - 8],
        rKnee: [hip[0] + 38, hip[1] - 34 * (1 - u)], rFoot: [hip[0] + 74, hip[1] - 4],
        lElb: [sh[0] - 18, sh[1] - 42 * (1 - u)], lHand: [sh[0] - 48, sh[1] - 66 * (1 - u)],
        rElb: [sh[0] + 22, sh[1] - 36], rHand: [sh[0] + 54, sh[1] - 58],
        toolbelt: true, hammer: true, hammerAngle: -1.8 + u * 0.9, facing: 1, lFootDir: 1, rFootDir: 1,
      }};
    }}
    if (t < 3.04) {{
      // Impact sprawl bounce on back!
      const b = Math.sin(inv(2.78, 3.04, t) * Math.PI) * 14;
      const hip = [RIGHT_X - 18, FLOOR_Y - 16 - b * 0.4];
      const sh = [hip[0] - 74, FLOOR_Y - 18 - b];
      const head = [sh[0] - 34, FLOOR_Y - 26 - b * 1.1];
      return {{
        hip, sh, head, headR: 25,
        lKnee: [hip[0] + 42, FLOOR_Y - 26 - b * 0.5], lFoot: [hip[0] + 84, FLOOR_Y - 12],
        rKnee: [hip[0] + 48, FLOOR_Y - 16], rFoot: [hip[0] + 86, FLOOR_Y - 12],
        lElb: [sh[0] - 18, FLOOR_Y - 40 - b], lHand: [sh[0] - 52, FLOOR_Y - 16],
        rElb: [sh[0] + 18, FLOOR_Y - 44], rHand: [sh[0] + 56, FLOOR_Y - 16],
        toolbelt: true, hammer: true, hammerAngle: -0.4, facing: 1, lFootDir: 1, rFootDir: 1,
      }};
    }}
    // Spring hop back upright!
    const u = backOut(inv(3.04, 3.28, t));
    return standClimb(
      RIGHT_X, FLOOR_Y, lerp(-45, 0, u), lerp(42, 0, u),
      [RIGHT_X - 38, FLOOR_Y], [RIGHT_X + 36, FLOOR_Y],
      [RIGHT_X - 58, lerp(FLOOR_Y - 10, RUNG_Y[0], u)],
      [RIGHT_X + 42, lerp(FLOOR_Y - 12, RUNG_Y[1], u)],
      -0.65, 0
    );
  }}
  // 3.28-5.45: Climb & reinforce Rung #2 GOLD + nail Rung #3 & #5
  if (t < 5.45) {{
    const footY = kf(t, [
      [3.28, FLOOR_Y], [3.55, RUNG_Y[0]], [4.00, RUNG_Y[1]], [4.65, RUNG_Y[2]], [5.05, RUNG_Y[3]],
    ]);
    const targetRy = t < 3.95 ? RUNG_Y[1] : (t < 4.75 ? RUNG_Y[2] : RUNG_Y[4]);
    const hm = activeHammer(RIGHT_X, targetRy);
    return standClimb(
      RIGHT_X, footY, Math.sin(t * 7) * 5, 4,
      [RIGHT_X - 44, footY], [RIGHT_X + 42, Math.max(footY - 26, RUNG_Y[Math.min(9, Math.round((FLOOR_Y - footY)/RUNG_SPACING))])],
      [RIGHT_X - 62, targetRy],
      hm ? hm.hand : [RIGHT_X + 44, targetRy - 26],
      hm ? hm.ang : -0.75, hm ? hm.glow : 0
    );
  }}
  // 5.45-6.25: FALL #2 hard onto hands & knees (rigid IK limbs — ZERO rubber stilts!)
  if (t < 6.25) {{
    if (t < 5.90) {{
      const u = easeIn(inv(5.45, 5.90, t));
      const hip = [RIGHT_X + lerp(0, 34, u), lerp(RUNG_Y[3] - 78, FLOOR_Y - 62, u)];
      const sh = [hip[0] + lerp(-8, -58, u), lerp(RUNG_Y[3] - 150, FLOOR_Y - 58, u)];
      const head = [sh[0] - 28, sh[1] - 26];
      const lFootT = [hip[0] + 44, Math.min(FLOOR_Y - 8, hip[1] + lerp(76, 54, u))];
      const rFootT = [hip[0] + 56, Math.min(FLOOR_Y - 8, hip[1] + lerp(68, 56, u))];
      const lHandT = [sh[0] - 32, Math.min(FLOOR_Y - 8, sh[1] + lerp(-48, 52, u))];
      const rHandT = [sh[0] + 22, Math.min(FLOOR_Y - 8, sh[1] + lerp(-56, 50, u))];
      const lLeg = solveIK(hip[0], hip[1], lFootT[0], lFootT[1], 48, 48, 1);
      const rLeg = solveIK(hip[0], hip[1], rFootT[0], rFootT[1], 48, 48, 1);
      const lArm = solveIK(sh[0], sh[1], lHandT[0], lHandT[1], 44, 42, -1);
      const rArm = solveIK(sh[0], sh[1], rHandT[0], rHandT[1], 44, 42, -1);
      return {{
        hip, sh, head, headR: 28,
        lKnee: [lLeg[0], lLeg[1]], lFoot: [lLeg[2], lLeg[3]],
        rKnee: [rLeg[0], rLeg[1]], rFoot: [rLeg[2], rLeg[3]],
        lElb: [lArm[0], lArm[1]], lHand: [lArm[2], lArm[3]],
        rElb: [rArm[0], rArm[1]], rHand: [rArm[2], rArm[3]],
        toolbelt: true, hammer: true, hammerAngle: 0.4 - (1 - u) * 1.4, facing: -1,
      }};
    }}
    const u = smooth(inv(5.90, 6.25, t));
    const b = Math.sin(u * Math.PI) * 10;
    const hip = [RIGHT_X + 34, FLOOR_Y - 66 + b * 0.6];
    const sh = [RIGHT_X - 24, FLOOR_Y - 58 - b * 0.2];
    const head = [sh[0] - 24, sh[1] - 28];
    return {{
      hip, sh, head, headR: 25,
      lKnee: [RIGHT_X + 26, FLOOR_Y - 12], lFoot: [RIGHT_X + 76, FLOOR_Y - 10],
      rKnee: [RIGHT_X + 42, FLOOR_Y - 12], rFoot: [RIGHT_X + 88, FLOOR_Y - 10],
      lElb: [sh[0] - 18, sh[1] + 30], lHand: [sh[0] - 26, FLOOR_Y - 8],
      rElb: [sh[0] + 16, sh[1] + 28], rHand: [sh[0] + 12, FLOOR_Y - 8],
      toolbelt: true, hammer: true, hammerAngle: 0.7, facing: -1,
    }};
  }}
  // 6.25-7.58: Rapid ascent hammering golden rungs!
  if (t < 7.58) {{
    const footY = kf(t, [
      [6.25, FLOOR_Y], [6.55, RUNG_Y[2]], [6.95, RUNG_Y[4]], [7.30, RUNG_Y[5]], [7.58, RUNG_Y[6]],
    ]);
    const targetRy = t < 6.80 ? RUNG_Y[3] : (t < 7.20 ? RUNG_Y[5] : RUNG_Y[6]);
    const hm = activeHammer(RIGHT_X, targetRy);
    return standClimb(
      RIGHT_X, footY, Math.sin(t * 10) * 6, 4,
      [RIGHT_X - 44, footY], [RIGHT_X + 44, footY],
      [RIGHT_X - 62, targetRy],
      hm ? hm.hand : [RIGHT_X + 44, targetRy - 26],
      hm ? hm.ang : -0.8, hm ? hm.glow : 0.2
    );
  }}
  // 7.58-8.18: SPLINTER EXPLOSION & FALL #3 MID-AIR CATCH (both hands locked to golden Rung #6!)
  if (t < 8.18) {{
    const grabY = RUNG_Y[5];
    const dropU = t < 7.92 ? easeIn(inv(7.58, 7.92, t)) : 1.0 - smooth(inv(7.92, 8.18, t)) * 0.45;
    const swing = t >= 7.88 ? Math.sin((t - 7.88) * 14) * Math.exp(-(t - 7.88) * 3.2) * 28 : 0;
    const sh = [RIGHT_X + swing * 0.4, grabY + 62 + dropU * 14];
    const hip = [RIGHT_X + swing, sh[1] + 78];
    const head = [sh[0] + swing * 0.15, sh[1] - 32];
    const lArm = solveIK(sh[0] - 10, sh[1], RIGHT_X - 48, grabY, 44, 42, -1);
    const rArm = solveIK(sh[0] + 10, sh[1], RIGHT_X + 48, grabY, 44, 42, 1);
    return {{
      hip, sh, head, headR: 25,
      lKnee: [hip[0] - 26, hip[1] + 44], lFoot: [hip[0] - 42 + swing * 0.5, hip[1] + 84],
      rKnee: [hip[0] + 28, hip[1] + 38], rFoot: [hip[0] + 48 + swing * 0.5, hip[1] + 78],
      lElb: [lArm[0], lArm[1]], lHand: [lArm[2], lArm[3]],
      rElb: [rArm[0], rArm[1]], rHand: [rArm[2], rArm[3]],
      toolbelt: true, hammer: true, hammerAngle: -1.1, facing: -1,
    }};
  }}
  // 8.18-9.40: Scramble up top rungs & final golden hammer
  if (t < 9.40) {{
    const footY = kf(t, [[8.18, RUNG_Y[4]], [8.55, RUNG_Y[7]], [8.95, RUNG_Y[8]], [9.40, RUNG_Y[9]]]);
    const hm = activeHammer(RIGHT_X, RUNG_Y[8]);
    return standClimb(
      RIGHT_X, footY, Math.sin(t * 9) * 4, 4,
      [RIGHT_X - 40, footY], [RIGHT_X + 40, footY - 12 * (t > 8.8 ? 1 : 0)],
      [RIGHT_X - 56, footY - 185],
      hm ? hm.hand : [RIGHT_X + 54, footY - 195],
      hm ? hm.ang : -0.7, hm ? hm.glow : 0.4
    );
  }}
  // 9.40-10.95: Pulls gracefully UP INTO the blazing white-gold overhead portal (boots dangling!)
  const pullU = easeInOut(inv(9.40, 10.95, t));
  if (pullU < 1.0) {{
    const yRise = lerp(RUNG_Y[9] + 20, PORTAL_Y + 95, pullU);
    return standClimb(
      RIGHT_X, yRise, Math.sin(pullU * Math.PI) * -5, 0,
      [RIGHT_X - 28, yRise + Math.sin(pullU * 9) * 12],
      [RIGHT_X + 28, yRise - Math.sin(pullU * 9) * 12],
      [RIGHT_X - 56, PORTAL_Y - 6],
      [RIGHT_X + 56, PORTAL_Y - 6],
      -0.9, 1.0, {{ clipPortal: true }}
    );
  }}
  return null; // Ascended cleanly inside the golden portal!
}}

function buildPerfectionistPose(t) {{
  const breath = Math.sin(t * 2.2 + 0.8) * 2.5;
  // Base kneeling/standing helper (clean elbows bent forward toward chrome rails!)
  function makeP(hipX, hipY, leanX, lFoot, rFoot, lHand, rHand, extra = {{}}) {{
    const hip = [hipX, hipY];
    const sh = [hipX + leanX, hipY - 76 + breath * 0.5];
    const head = [sh[0] + leanX * 0.28, sh[1] - 40];
    const lLeg = solveIK(hip[0] - 8, hip[1], lFoot[0], lFoot[1], 49, 49, 1);
    const rLeg = solveIK(hip[0] + 8, hip[1], rFoot[0], rFoot[1], 49, 49, 1);
    const lArm = solveIK(sh[0] - 6, sh[1], lHand[0], lHand[1], 44, 42, -1);
    const rArm = solveIK(sh[0] + 6, sh[1], rHand[0], rHand[1], 44, 42, -1);
    return {{
      hip, sh, head, headR: 28,
      lKnee: [lLeg[0], lLeg[1]], lFoot: [lLeg[2], lLeg[3]],
      rKnee: [rLeg[0], rLeg[1]], rFoot: [rLeg[2], rLeg[3]],
      lElb: [lArm[0], lArm[1]], lHand: [lArm[2], lArm[3]],
      rElb: [rArm[0], rArm[1]], rHand: [rArm[2], rArm[3]],
      glasses: true, facing: 1, ...extra,
    }};
  }}

  // 0.00-2.60: Looking up -> snaps open blueprint scroll -> sketches -> shakes head & discards
  if (t < 2.60) {{
    const crouch = smooth(inv(0.65, 1.0, t)) * 16;
    const sketchX = Math.sin(t * 14) * (t > 1.45 && t < 2.25 ? 14 : 0);
    const sketchY = Math.cos(t * 11) * (t > 1.45 && t < 2.25 ? 6 : 0);
    const flick = smooth(inv(2.25, 2.55, t));
    return makeP(
      LEFT_X - 132, FLOOR_Y - 82 + crouch, 22 + Math.sin(t * 3) * 4,
      [LEFT_X - 154, FLOOR_Y], [LEFT_X - 102, FLOOR_Y],
      [LEFT_X - 58, FLOOR_Y - 118 + crouch],
      [LEFT_X - 48 + sketchX - flick * 34, FLOOR_Y - 120 + crouch + sketchY + flick * 18]
    );
  }}
  // 2.60-5.85: Kneels beside chrome rails measuring & polishing single bar (hands cleanly on bar!)
  if (t < 5.85) {{
    const pol = Math.sin(t * 6.5) * 18;
    const liftBar = smooth(inv(5.2, 5.65, t));
    return makeP(
      LEFT_X - 142, FLOOR_Y - 68, 34,
      [LEFT_X - 170, FLOOR_Y], [LEFT_X - 100, FLOOR_Y],
      [LEFT_X - 78, lerp(1235, 1142, liftBar)],
      [LEFT_X - 24 + pol * (1 - liftBar * 0.6), lerp(1222, 1138, liftBar)]
    );
  }}
  // 5.85-13.38: Painstakingly kneels aligning Spirit Level #1 (12.78s) & #2 (13.18s)
  if (t < 13.38) {{
    const nudge = Math.sin(t * 5.2) * 8;
    const stackLift = smooth(inv(12.56, 12.78, t)) * 12 + smooth(inv(12.96, 13.18, t)) * 18;
    return makeP(
      LEFT_X - 148, FLOOR_Y - 70, 32,
      [LEFT_X - 176, FLOOR_Y], [LEFT_X - 104, FLOOR_Y],
      [LEFT_X - 78, 1142],
      [LEFT_X - 42 + nudge * 0.4, 1126 - stackLift * 0.5]
    );
  }}
  // 13.38-13.64: Steps back admiring tiny masterpiece
  if (t < 13.64) {{
    const u = smooth(inv(13.38, 13.62, t));
    return makeP(
      lerp(LEFT_X - 148, LEFT_X - 168, u), lerp(FLOOR_Y - 70, FLOOR_Y - 82, u), lerp(32, -8, u),
      [LEFT_X - 190, FLOOR_Y], [LEFT_X - 140, FLOOR_Y],
      [LEFT_X - 160, FLOOR_Y - 102], [LEFT_X - 144, FLOOR_Y - 114]
    );
  }}
  // 13.64-13.86: SLIP! Mid-air flail!
  if (t < 13.86) {{
    const u = inv(13.64, 13.86, t);
    const hip = [lerp(LEFT_X - 168, LEFT_X - 176, u), lerp(FLOOR_Y - 82, FLOOR_Y - 46, u)];
    const sh = [hip[0] - 48 * u, hip[1] - 66 + u * 26];
    const head = [sh[0] - 18 * u, sh[1] - 32];
    return {{
      hip, sh, head, headR: 28,
      lKnee: [hip[0] + 38, hip[1] - 28 * u], lFoot: [hip[0] + 74, hip[1] - 44 * u],
      rKnee: [hip[0] + 24, hip[1] + 24], rFoot: [hip[0] + 58, FLOOR_Y - 8],
      lElb: [sh[0] - 26, sh[1] - 34], lHand: [sh[0] - 58, sh[1] - 56],
      rElb: [sh[0] + 34, sh[1] - 26], rHand: [sh[0] + 64, sh[1] - 48],
      glasses: true, surprisedEyes: true, facing: 1, lFootDir: 1, rFootDir: 1,
    }};
  }}
  // 13.86-15.0: Lands flat on rump staring straight UP in wide-eyed comedic stillness! (full 0.92s payoff!)
  const b = Math.exp(-(t - 13.86) * 10) * Math.sin((t - 13.86) * 28) * 9;
  const hip = [LEFT_X - 166, FLOOR_Y - 22 + b * 0.4];
  const sh = [LEFT_X - 184, FLOOR_Y - 90 + b];
  const head = [LEFT_X - 178, FLOOR_Y - 128 + b];
  return {{
    hip, sh, head, headR: 25,
    lKnee: [LEFT_X - 124, FLOOR_Y - 36], lFoot: [LEFT_X - 88, FLOOR_Y - 8],
    rKnee: [LEFT_X - 116, FLOOR_Y - 16], rFoot: [LEFT_X - 78, FLOOR_Y - 8],
    lElb: [LEFT_X - 216, FLOOR_Y - 56], lHand: [LEFT_X - 236, FLOOR_Y - 8],
    rElb: [LEFT_X - 148, FLOOR_Y - 70], rHand: [LEFT_X - 120, FLOOR_Y - 8],
    glasses: true, surprisedEyes: true, facing: 1, lFootDir: 1, rFootDir: 1,
  }};
}}

// ---------- Camera Choreography ----------
function getCamera(t) {{
  const camX = kf(t, [
    [0.0,  530],
    [2.6,  540],
    [6.1,  560],
    [7.4,  680],
    [9.4,  700],
    [12.10, 675],
    [12.58, 330],
    [15.0,  325],
  ], easeInOut);
  const camY = kf(t, [
    [0.0,  890],
    [2.3,  890],
    [2.78, 960],
    [3.5,  895],
    [5.4,  810],
    [5.90, 945],
    [6.4,  780],
    [7.4,  540],
    [7.92, 620],
    [8.9,  475],
    [9.40, 445],
    [12.10, 495],
    [12.58, 1110],
    [15.0,  1100],
  ], easeInOut);
  const zoom = kf(t, [
    [0.0,  0.96],
    [2.3,  0.98],
    [2.78, 1.07],
    [3.5,  0.98],
    [5.4,  1.05],
    [5.90, 1.04],
    [7.4,  1.12],
    [7.92, 1.18],
    [9.15, 1.14],
    [9.40, 1.17], // subtle breathless zoom-in during 250ms silence!
    [10.2, 1.04],
    [12.10, 1.04],
    [12.58, 1.30],
    [15.0,  1.28],
  ], easeInOut);
  return {{ camX, camY, zoom }};
}}

function drawBackground(g, t, portalOpen) {{
  // Rich dark architectural atrium gradient (warm amber lift inside climax)
  const bg = g.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, '#090B10');
  bg.addColorStop(0.55, portalOpen > 0.2 ? '#151419' : '#0F131B');
  bg.addColorStop(0.80, '#181A22');
  bg.addColorStop(1, '#080A0E');
  g.fillStyle = bg; g.fillRect(0, 0, W, H);

  // Distant monumental atrium columns for grounded depth
  g.save();
  for (let i = 0; i < 6; i++) {{
    const cx = i * 220 - 40;
    const cg = g.createLinearGradient(cx, 0, cx + 64, 0);
    cg.addColorStop(0, 'rgba(255,236,205,0.0)');
    cg.addColorStop(0.5, 'rgba(255,236,205,0.028)');
    cg.addColorStop(1, 'rgba(255,236,205,0.0)');
    g.fillStyle = cg;
    g.fillRect(cx, 0, 64, H);
  }}
  // Twinkling deep sky dust stars
  for (const s of STARS) {{
    const a = s.a * (0.65 + 0.35 * Math.sin(t * 2.1 + s.ph));
    g.fillStyle = `rgba(225,236,255,${{a}})`;
    g.beginPath(); g.arc(s.x, s.y, s.s, 0, TAU); g.fill();
  }}
  g.restore();
}}

function renderSceneWorld(g, t) {{
  const portalOpen = smooth(inv(9.15, 9.65, t));
  const bloomPower = Math.exp(-Math.pow((t - 9.55) / 1.15, 2));
  const {{ camX, camY, zoom }} = getCamera(t);
  const [shx, shy] = getImpactShake(t);

  drawBackground(g, t, portalOpen);

  function drawWorldEntities(tg, isReflection = false) {{
    // Volumetric portal + god-rays behind ladders
    if (!isReflection) drawPortal(tg, t, portalOpen, bloomPower);

    // Floating sunlit dust motes (skip in reflection for speed)
    if (!isReflection) {{
      tg.save();
      for (const d of DUST) {{
        const px = ((d.x + d.vx * t) % 1180 + 1180) % 1180 - 50;
        const py = ((d.y + d.vy * t) % 1300 + 1300) % 1300 + 40;
        const inCone = Math.abs(px - PORTAL_X) < 160 + (py - PORTAL_Y) * 0.25;
        const a = (inCone ? 0.36 + portalOpen * 0.42 : 0.14) * (0.55 + 0.45 * Math.sin(t * 1.9 + d.ph));
        tg.fillStyle = inCone ? `rgba(255,228,150,${{a}})` : `rgba(210,220,235,${{a}})`;
        tg.beginPath(); tg.arc(px, py, d.s * (inCone ? 1.25 : 0.9), 0, TAU); tg.fill();
      }}
      tg.restore();
    }}

    // Ladders
    drawLeftSteelLadder(tg, t);
    drawRightWoodenLadder(tg, t, portalOpen);

    // Perfectionist blueprint scroll (0.85..2.45s)
    if (t >= 0.72 && t < 2.45) {{
      const un = smooth(inv(0.72, 1.05, t));
      drawBlueprintScroll(tg, LEFT_X - 52, FLOOR_Y - 124, un, inv(1.3, 2.25, t));
    }}

    // Characters (rim color warms near portal!)
    const rimGold = portalOpen > 0.25 ? '#FFF3CF' : '#F5F7FA';
    const perfPose = buildPerfectionistPose(t);
    drawXenoFigure(tg, {{ ...perfPose, rimCol: '#F3F6FA' }});

    const actPose = buildActionTakerPose(t);
    if (actPose) {{
      const nearTop = actPose.head[1] < 480 ? 1 : 0;
      tg.save();
      if (actPose.clipPortal) {{
        tg.beginPath();
        tg.rect(PORTAL_X - 240, PORTAL_Y - 4, 480, 900);
        tg.clip();
      }}
      drawXenoFigure(tg, {{ ...actPose, rimCol: nearTop ? '#FFEAB8' : rimGold }});
      tg.restore();
    }}

    // Physical FX (skip sparkles/tiny sparks in reflection for speed)
    if (!isReflection) {{
      for (let i = 0; i < HAMMER_HITS.length; i++) {{
        const ht = HAMMER_HITS[i];
        const dt = t - ht;
        if (dt >= 0 && dt < 0.45) {{
          const rIdx = [0, 1, 1, 2, 4, 3, 5, 6, 8][i] || 0;
          const ry = RUNG_Y[rIdx];
          drawSparks(tg, RIGHT_X + 18, ry, dt, 0.34, 10, 500 + i * 31, '#FFE694');
          drawWoodSplinters(tg, RIGHT_X + 22, ry, dt, 0.55, 5, 190, 600 + i * 19, rIdx === 3 || rIdx === 5 || rIdx === 8);
        }}
      }}
      drawWoodSplinters(tg, RIGHT_X, RUNG_Y[1], t - 2.32, 0.85, 8, 220, 812);
      drawWoodSplinters(tg, RIGHT_X - 88, RUNG_Y[4], t - 7.58, 1.35, 16, 420, 833);
      drawWoodSplinters(tg, RIGHT_X + 88, RUNG_Y[6], t - 7.58, 1.35, 16, 420, 834);
      drawSparks(tg, RIGHT_X, RUNG_Y[5], t - 7.92, 0.45, 14, 835, '#FFD36B');
      if (t >= 9.40 && t < 11.9) {{
        const dt = t - 9.40;
        const R = rng(991);
        for (let i = 0; i < 16; i++) {{
          const px = PORTAL_X + (R() - 0.5) * 340 + Math.sin(dt * 1.8 + i) * 18;
          const py = PORTAL_Y + 30 + R() * 290 + dt * (18 + R() * 32);
          const rad = (10 + R() * 18) * Math.sin(clamp(dt / 2.2) * Math.PI);
          drawSparkleStar(tg, px, py, rad, 0.85 * Math.pow(1 - dt / 2.5, 0.9));
        }}
      }}
    }}
    // Billowing floor dust clouds (DO reflect!)
    drawDustPuff(tg, RIGHT_X - 18, FLOOR_Y - 6, t - 2.78, 0.85, 165, 811);
    drawDustPuff(tg, RIGHT_X + 8, FLOOR_Y - 6, t - 5.90, 0.82, 155, 822);
    // Perfectionist final slip-slam dust!
    drawDustPuff(tg, LEFT_X - 18, FLOOR_Y - 6, t - 13.86, 0.95, 138, 888);

    // Head-tracked crisp editorial labels — ONLY in foreground, NEVER reflected!
    if (!isReflection) {{
      tg.save();
      tg.textAlign = 'center';
      tg.font = '700 22px SpaceGroteskX, sans-serif';
      if (perfPose) {{
        const lx = Math.min(LEFT_X - 150, perfPose.head[0] - 22);
        const ly = perfPose.head[1] - 66;
        tg.fillStyle = 'rgba(0,0,0,0.65)';
        tg.fillText(CFG.left_label, lx + 1.5, ly + 2);
        tg.fillStyle = 'rgba(232,238,248,0.92)';
        tg.fillText(CFG.left_label, lx, ly);
      }}
      if (actPose && !actPose.clipPortal) {{
        const rx = actPose.head[0];
        const ry = actPose.head[1] - 60;
        tg.fillStyle = 'rgba(0,0,0,0.65)';
        tg.fillText(CFG.right_label, rx + 1.5, ry + 2);
        tg.fillStyle = portalOpen > 0.25 ? '#FFE5A0' : 'rgba(248,250,252,0.95)';
        tg.fillText(CFG.right_label, rx, ry);
      }}
      tg.restore();
    }}
  }}

  // Apply virtual camera transform
  g.save();
  g.translate(W * 0.5 + shx, H * 0.5 + shy);
  g.scale(zoom, zoom);
  g.translate(-camX, -camY);

  // Dark glossy stone-wood floor surface + subtle horizontal seam lines
  const fg = g.createLinearGradient(0, FLOOR_Y, 0, FLOOR_Y + 520);
  fg.addColorStop(0, '#1C2029');
  fg.addColorStop(0.18, '#10131A');
  fg.addColorStop(1, '#050608');
  g.fillStyle = fg;
  g.fillRect(-900, FLOOR_Y, 3000, 900);
  // Subtle floor amber light pool under right ladder
  const poolG = g.createRadialGradient(RIGHT_X, FLOOR_Y + 12, 16, RIGHT_X, FLOOR_Y + 12, 340 + portalOpen * 160);
  poolG.addColorStop(0, `rgba(255,198,86,${{0.18 + portalOpen * 0.24}})`);
  poolG.addColorStop(1, 'rgba(255,180,48,0)');
  g.fillStyle = poolG;
  g.fillRect(RIGHT_X - 520, FLOOR_Y, 1040, 260);

  // Render crisp SEAMLESS wide mirror reflection (1600px wide -> zero cutoff seam!)
  rctx.clearRect(0, 0, reflectCv.width, reflectCv.height);
  rctx.save();
  rctx.translate(reflectCv.width * 0.5, 0);
  rctx.scale(1, -0.58);
  rctx.translate(-camX, -FLOOR_Y);
  drawWorldEntities(rctx, true);
  rctx.restore();
  // Alpha mask fade down reflection
  rctx.save();
  rctx.globalCompositeOperation = 'destination-in';
  const mg = rctx.createLinearGradient(0, 0, 0, 320);
  mg.addColorStop(0, 'rgba(255,255,255,0.34)');
  mg.addColorStop(0.55, 'rgba(255,255,255,0.12)');
  mg.addColorStop(1, 'rgba(255,255,255,0)');
  rctx.fillStyle = mg; rctx.fillRect(0, 0, reflectCv.width, reflectCv.height);
  rctx.restore();

  // Floor seam horizon line
  g.strokeStyle = 'rgba(255,244,220,0.16)'; g.lineWidth = 2;
  g.beginPath(); g.moveTo(-900, FLOOR_Y); g.lineTo(2100, FLOOR_Y); g.stroke();
  for (let i = 1; i <= 4; i++) {{
    g.strokeStyle = `rgba(255,255,255,${{0.055 / i}})`; g.lineWidth = 1.2;
    g.beginPath(); g.moveTo(-900, FLOOR_Y + i * 44); g.lineTo(2100, FLOOR_Y + i * 44); g.stroke();
  }}

  // Stamp mirror reflection seamlessly centered on camera
  g.drawImage(reflectCv, camX - reflectCv.width * 0.5, FLOOR_Y);

  // Draw crisp foreground world entities above floor
  drawWorldEntities(g, false);
  g.restore();

  // Screen-space vignette + crisp climax headline ("Done beats perfect.")
  const vig = g.createRadialGradient(W * 0.5, H * 0.48, H * 0.24, W * 0.5, H * 0.5, H * 0.66);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(1, 'rgba(4,5,8,0.62)');
  g.fillStyle = vig; g.fillRect(0, 0, W, H);

  if (t >= 9.55 && t < 14.75) {{
    const inU = easeOut(inv(9.55, 10.15, t));
    const outU = 1 - smooth(inv(14.25, 14.75, t));
    const a = inU * outU;
    g.save();
    g.globalAlpha = a;
    g.textAlign = 'center';
    const yPos = 228 + (1 - inU) * 26;
    g.font = '700 72px ClashDisplayX, SpaceGroteskX, sans-serif';
    g.fillStyle = 'rgba(0,0,0,0.72)';
    g.fillText(CFG.punchline, W * 0.5 + 3, yPos + 4);
    g.fillStyle = '#FFF9EA';
    g.fillText(CFG.punchline, W * 0.5, yPos);
    g.restore();
  }}

  // Subtle watermark
  g.save();
  g.textAlign = 'center';
  g.fillStyle = 'rgba(240,244,252,0.34)';
  g.font = '600 20px SpaceGroteskX, sans-serif';
  g.fillText(CFG.watermark, W * 0.5, 1815);
  g.restore();
}}

function renderAt(t) {{
  // Fast crisp whip-pan on 12.18..12.40s (ZERO sloppy ghost double-exposure!)
  renderSceneWorld(wctx, t);
  if (t >= 12.18 && t <= 12.40) {{
    const m = Math.sin(inv(12.18, 12.40, t) * Math.PI);
    ctx.drawImage(worldCv, 0, 0);
    ctx.save();
    ctx.globalAlpha = 0.22 * m;
    ctx.drawImage(worldCv, 18 * m, -12 * m);
    ctx.drawImage(worldCv, -18 * m, 12 * m);
    ctx.restore();
  }} else {{
    ctx.drawImage(worldCv, 0, 0);
  }}

  // Clean brief 0.22s match-cut crossfade to frame 0 AFTER full comedic stare-up!
  const loopStart = CFG.duration - 0.22;
  if (t >= loopStart) {{
    const fadeU = smooth(inv(loopStart, CFG.duration - 0.01, t));
    renderSceneWorld(lctx, 0.0);
    ctx.save();
    ctx.globalAlpha = fadeU;
    ctx.drawImage(lctx, 0, 0);
    ctx.restore();
  }}

  // Ultra-fast 12fps analog film grain specks (no slow CPU overlay pattern blend!)
  const gf = Math.floor(t * 12);
  ctx.fillStyle = 'rgba(255,255,255,0.032)';
  for (let i = 0; i < 95; i++) {{
    ctx.fillRect((i * 197 + gf * 73) % W, (i * 353 + gf * 139) % H, 2, 2);
  }}
}}

window.__seek = async (t) => {{ renderAt(t); return true; }};
window.__glRenderer = 'canvas2d-xeno-v2-ik-mirror';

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
    return dict(DEFAULT_SPEC)


def render_xeno(spec: dict[str, Any], probe: bool = False, out_dir: Path | None = None) -> dict[str, Any]:
    rid = str(spec.get("id") or "xeno_01_ship_vs_perfect")
    duration = float(spec.get("target_duration_s") or 15.0)
    work_dir = out_dir or (OUT_ROOT / rid)
    work_dir.mkdir(parents=True, exist_ok=True)

    fonts_dst = work_dir / "fonts"
    fonts_dst.mkdir(exist_ok=True)
    for fn in ("ClashDisplay-Variable.ttf", "Satoshi-Variable.ttf", "SpaceGrotesk.ttf"):
        src = FONTS_SRC / fn
        if src.exists() and not (fonts_dst / fn).exists():
            shutil.copy2(src, fonts_dst / fn)

    html_path = work_dir / "scene.html"
    html_path.write_text(_build_xeno_html(spec, duration), encoding="utf-8")
    qa_path = work_dir / "qa_strip.jpg"
    cap_path = work_dir / "caption.txt"
    cap_lines = spec.get("caption_lines") or [str(spec.get("title") or rid)]
    cap_path.write_text("\n".join(str(x) for x in cap_lines) + "\n", encoding="utf-8")

    node_bin = _resolve_node()
    if probe:
        cmd = [
            node_bin, str(RENDER_MJS),
            "--html", str(html_path), "--root", str(work_dir),
            "--duration", str(duration), "--fps", "30",
            "--probe", "--times", "0.2,1.28,2.80,5.92,7.62,9.80,13.25,14.12",
            "--qa", str(qa_path),
            "--angle", "auto",
        ]
        subprocess.run(cmd, check=True)
        return {"id": rid, "mode": "probe", "html": str(html_path), "qa_strip": str(qa_path)}

    wav_path = work_dir / "mix_master.wav"
    cues = _build_xeno_cues(duration)
    audio_rep = master_reel_audio(
        vo_path=None,
        cues=cues,
        out_wav=wav_path,
        duration=duration,
        music_mood="emotional_piano",
        music_offset_s=14.0,
        silent_mode=True,
        climax_at=9.8,
        silence_windows=[(9.15, 9.40, -30.0)],
        tail_fade_s=0.65,
        vo_duck_db=0.0,
    )
    out_mp4 = work_dir / "final_reel.mp4"
    try:
        cmd = [
            node_bin, str(RENDER_MJS),
            "--html", str(html_path), "--root", str(work_dir),
            "--duration", str(duration), "--fps", "30",
            "--audio", str(wav_path),
            "--out", str(out_mp4),
            "--qa", str(qa_path),
            "--crf", "21",
            "--angle", "auto",
        ]
        subprocess.run(cmd, check=True)
    finally:
        # Keep disk lean: remove intermediate WAV after muxing
        wav_path.unlink(missing_ok=True)

    return {
        "id": rid,
        "mode": "render",
        "mp4": str(out_mp4),
        "qa_strip": str(qa_path),
        "caption": str(cap_path),
        "duration_s": duration,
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
    ap = argparse.ArgumentParser(description="Render @xeno.explained void metaphor loop v2")
    ap.add_argument("--spec", type=Path, default=None)
    ap.add_argument("--queue", type=Path, default=ROOT / "queue" / "scripts_pack_100k_wave2.json")
    ap.add_argument("--id", default="xeno_01_ship_vs_perfect")
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--probe", action="store_true")
    args = ap.parse_args()

    spec = _load_spec(args.spec, args.queue, args.id)
    res = render_xeno(spec, probe=args.probe, out_dir=args.out_dir)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
