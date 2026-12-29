#!/usr/bin/env python3
"""Real-3D WebGL2 Animal & Science "Build-and-Fail" Engine (format: animal_3d_build).

Replicates the @tuskanderrore diagnostic 3D reel format:
  - Rolling savanna world with Poly Haven PBR leafy_grass + brown_mud_dry splat blend
  - 2,800 instanced 3D wind-swaying grass blades + acacia trees + rocks + reflective pond
  - 5 beat-driven shader modes on hero CC0 sculpted GLB:
      clay_proto | natural_pbr | xray_cutaway | thermal_ir | crisis (+ reveal_hero)
  - Real 3D bear/bird skeleton + glowing pulsing anatomical heart + arterial oxygen stream
  - Custom GLSL Fresnel Cyan X-Ray & FLIR Ironbow Thermal Heatmap shaders
  - Moonlit predator crisis with approaching lions + expanding 3D seismic rings
  - Minimal @tuskanderrore lower-middle stroked captions (2-4w, #ffd65a active word)
  - Kokoro-ONNX am_michael narration + ambient wind/heartbeat bed + SFX -> -14 LUFS

Reusable across cheetah, african-elephant, barn-owl, blue-shark, blue-ringed-octopus,
and australian-emu via JSON spec input.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "assets"
CACHE_3D = ASSETS / "3d_cache"
MODELS_DIR = CACHE_3D / "models"
NODE22 = Path(os.environ.get("NODE_BIN") or __import__("shutil").which("node") or "node")
RENDER_WEBGL = BASE / "render_webgl.mjs"

if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import tts  # noqa: E402


SPECIES_PRESETS: dict[str, dict[str, Any]] = {
    "cheetah": {
        "display_name": "Cheetah",
        "model": "cheetah.glb",
        "skeleton": "bear-skeleton.glb",
        "heart": "anatomical-human-heart.glb",
        "brain": "anatomical-human-brain.glb",
        "predators": ["african-lion.glb", "african-lioness.glb"],
        "biome": "savanna",
        "hero_length": 2.30,
        "hero_yaw_deg": 42,
        # Relative to hero normalized bounding box dimensions (W, H, L)
        "skeleton_scale_frac": [0.44, 0.84, 0.70],
        "skeleton_offset_frac": [0.0, 0.02, 0.16],
        "skeleton_pitch_rad": -0.24,
        "heart_size_frac": 0.155,
        "heart_offset_frac": [0.0, 0.48, 0.62],
        "heat_chest_frac": [0.0, 0.56, 0.66],
        "heat_head_frac": [0.0, 0.86, 0.86],
        "heat_spine_frac": [0.0, 0.68, 0.44],
        "oxygen_loop": [
            [0.0, 0.56, 0.68],
            [0.0, 0.72, 0.74],
            [0.0, 0.84, 0.84],
            [0.0, 0.70, 0.62],
            [0.0, 0.68, 0.44],
            [0.0, 0.66, 0.26],
            [0.0, 0.50, 0.24],
            [0.0, 0.44, 0.48],
            [0.0, 0.54, 0.64],
        ],
    },
    "african-elephant": {
        "display_name": "African Elephant",
        "model": "african-elephant.glb",
        "skeleton": "bear-skeleton.glb",
        "heart": "anatomical-human-heart.glb",
        "brain": "anatomical-human-brain.glb",
        "predators": ["african-lion.glb", "african-lioness.glb"],
        "biome": "savanna",
        "hero_length": 3.00,
        "hero_yaw_deg": 38,
        "skeleton_scale_frac": [0.66, 0.76, 0.78],
        "skeleton_offset_frac": [0.0, 0.06, -0.02],
        "heart_size_frac": 0.20,
        "heart_offset_frac": [0.0, 0.54, 0.62],
        "heat_chest_frac": [0.0, 0.54, 0.62],
        "heat_head_frac": [0.0, 0.72, 0.78],
        "heat_spine_frac": [0.0, 0.68, 0.45],
        "oxygen_loop": [
            [0.0, 0.54, 0.62],
            [0.0, 0.70, 0.72],
            [0.0, 0.68, 0.45],
            [0.0, 0.62, 0.26],
            [0.0, 0.48, 0.34],
            [0.0, 0.52, 0.58],
        ],
    },
    "barn-owl": {
        "display_name": "Barn Owl",
        "model": "barn-owl.glb",
        "skeleton": "bird-skeleton.glb",
        "heart": "anatomical-human-heart.glb",
        "brain": "anatomical-human-brain.glb",
        "predators": [],
        "biome": "night_savanna",
        "hero_length": 1.85,
        "hero_yaw_deg": 34,
        "skeleton_scale_frac": [0.70, 0.84, 0.76],
        "skeleton_offset_frac": [0.0, 0.04, 0.0],
        "heart_size_frac": 0.16,
        "heart_offset_frac": [0.0, 0.52, 0.56],
        "heat_chest_frac": [0.0, 0.52, 0.56],
        "heat_head_frac": [0.0, 0.82, 0.64],
        "heat_spine_frac": [0.0, 0.60, 0.46],
        "oxygen_loop": [
            [0.0, 0.52, 0.56],
            [0.0, 0.76, 0.62],
            [0.0, 0.66, 0.46],
            [0.0, 0.46, 0.44],
            [0.0, 0.52, 0.56],
        ],
    },
    "blue-shark": {
        "display_name": "Blue Shark",
        "model": "blue-shark.glb",
        "skeleton": "",
        "heart": "anatomical-human-heart.glb",
        "brain": "anatomical-human-brain.glb",
        "predators": [],
        "biome": "ocean",
        "hero_length": 2.90,
        "hero_yaw_deg": 52,
        "skeleton_scale_frac": [0.55, 0.55, 0.65],
        "skeleton_offset_frac": [0.0, 0.12, 0.0],
        "heart_size_frac": 0.20,
        "heart_offset_frac": [0.0, 0.44, 0.68],
        "heat_chest_frac": [0.0, 0.46, 0.68],
        "heat_head_frac": [0.0, 0.48, 0.84],
        "heat_spine_frac": [0.0, 0.52, 0.45],
        "oxygen_loop": [
            [0.0, 0.44, 0.68],
            [0.0, 0.50, 0.82],
            [0.0, 0.52, 0.45],
            [0.0, 0.46, 0.18],
            [0.0, 0.40, 0.50],
        ],
    },
    "blue-ringed-octopus": {
        "display_name": "Blue-Ringed Octopus",
        "model": "blue-ringed-octopus.glb",
        "skeleton": "",
        "heart": "anatomical-human-heart.glb",
        "brain": "anatomical-human-brain.glb",
        "predators": [],
        "biome": "ocean",
        "hero_length": 2.20,
        "hero_yaw_deg": 35,
        "skeleton_scale_frac": [0.5, 0.5, 0.5],
        "skeleton_offset_frac": [0.0, 0.0, 0.0],
        "heart_size_frac": 0.20,
        "heart_offset_frac": [0.0, 0.58, 0.50],
        "heat_chest_frac": [0.0, 0.58, 0.50],
        "heat_head_frac": [0.0, 0.72, 0.52],
        "heat_spine_frac": [0.0, 0.45, 0.48],
        "oxygen_loop": [
            [0.0, 0.58, 0.50],
            [0.14, 0.50, 0.48],
            [0.0, 0.70, 0.52],
            [-0.14, 0.50, 0.48],
        ],
    },
    "australian-emu": {
        "display_name": "Australian Emu",
        "model": "australian-emu.glb",
        "skeleton": "bird-skeleton.glb",
        "heart": "anatomical-human-heart.glb",
        "brain": "anatomical-human-brain.glb",
        "predators": ["african-lioness.glb"],
        "biome": "savanna",
        "hero_length": 2.25,
        "hero_yaw_deg": 40,
        "skeleton_scale_frac": [0.68, 0.80, 0.76],
        "skeleton_offset_frac": [0.0, 0.04, 0.0],
        "heart_size_frac": 0.16,
        "heart_offset_frac": [0.0, 0.52, 0.54],
        "heat_chest_frac": [0.0, 0.52, 0.54],
        "heat_head_frac": [0.0, 0.88, 0.74],
        "heat_spine_frac": [0.0, 0.58, 0.42],
        "oxygen_loop": [
            [0.0, 0.52, 0.54],
            [0.0, 0.82, 0.70],
            [0.0, 0.60, 0.42],
            [0.0, 0.42, 0.36],
        ],
    },
}


FLAGSHIP_SPEC: dict[str, Any] = {
    "id": "animal_01_cheetah_overheat",
    "format": "animal_3d_build",
    "species": "cheetah",
    "title": "Why the Fastest Animal on Earth Almost Cooks Its Own Brain",
    "voice": "am_michael",
    "rate": "+9%",
    "caption": (
        "Build an animal for 70 mph and it almost cooks its own brain. "
        "Here is every biological trade-off inside a cheetah, from cleat claws "
        "to an oversized heart to the 105 degree shutdown that leaves it helpless "
        "when lions arrive.\n\n"
        "#science #wildlife #cheetah #natureengineering #3danimation #biology"
    ),
    "beats": [
        {
            "id": "b1_clay",
            "mode": "clay_proto",
            "shot": "wide_hero",
            "voiceover": "Build an animal for 70 miles per hour, but it breaks on turn one.",
            "badge": {"label": "TOP SPEED", "value": "70 MPH", "accent": "#f6c177", "kind": "stat"},
            "sfx": [("whoosh-impact.mp3", 0.04, 0.24), ("select_002.ogg", 0.55, 0.14)],
        },
        {
            "id": "b2_pbr",
            "mode": "natural_pbr",
            "shot": "orbit_side",
            "voiceover": "So you lock its claws like cleats, stretch its spine like a coiled spring, and wrap it in spotted fur.",
            "badge": {"label": "STRIDE LENGTH", "value": "23 FT", "accent": "#ffd65a", "kind": "stat"},
            "sfx": [("whoosh-fast-transition.mp3", 0.0, 0.18), ("click_002.ogg", 0.40, 0.12)],
        },
        {
            "id": "b3_speed",
            "mode": "natural_pbr",
            "shot": "macro_chest",
            "voiceover": "Now it hits highway speed in three seconds flat. Faster than a supercar. But there is one brutal catch.",
            "badge": {"label": "0 TO 60 MPH", "value": "3.0s", "accent": "#38bdf8", "kind": "stat"},
            "sfx": [("light-pop-whoosh.mp3", 0.0, 0.18), ("tick_001.ogg", 0.35, 0.14)],
        },
        {
            "id": "b4_xray",
            "mode": "xray_cutaway",
            "shot": "xray_34",
            "voiceover": "Sprinting drains oxygen fast. So you pack an oversized heart inside its ribcage to flood every muscle nonstop.",
            "badge": {"label": "HEART VOLUME", "value": "3x HEART", "accent": "#38f2ff", "kind": "stat"},
            "tag": "SCAN // CARDIO-SKELETAL",
            "sfx": [("whoosh-fast-transition.mp3", 0.0, 0.22), ("select_002.ogg", 0.50, 0.14)],
        },
        {
            "id": "b5_heart",
            "mode": "xray_cutaway",
            "shot": "xray_macro",
            "voiceover": "At full sprint that heart slams past 250 beats a minute. Still, it cannot sweat to dump the heat.",
            "badge": {"label": "PEAK PULSE", "value": "250 BPM", "accent": "#ff4d6d", "kind": "stat"},
            "tag": "SCAN // O2 FLOW",
            "heartbeat": True,
            "sfx": [("light-pop-whoosh.mp3", 0.0, 0.16)],
        },
        {
            "id": "b6_thermal",
            "mode": "thermal_ir",
            "shot": "thermal_wide",
            "voiceover": "After 30 seconds the engine overheats. Body temperature spikes past 105 degrees, right below brain damage.",
            "badge": {"label": "CORE TEMP", "value": "105°F", "accent": "#ff7a18", "kind": "thermo", "fill": 0.92},
            "tag": "FLIR // IRONBOW IR",
            "sfx": [("whoosh-impact.mp3", 0.0, 0.22), ("tick_001.ogg", 0.45, 0.15)],
        },
        {
            "id": "b7_shutdown",
            "mode": "thermal_ir",
            "shot": "thermal_high",
            "voiceover": "So you force a cooldown shutdown. It collapses in the grass for 20 minutes before it can even swallow a bite.",
            "badge": {"label": "RECOVERY", "value": "20 MIN", "accent": "#ffb703", "kind": "thermo", "fill": 0.72},
            "tag": "FLIR // OVERHEAT",
            "sfx": [("light-pop-whoosh.mp3", 0.0, 0.16)],
        },
        {
            "id": "b8_crisis",
            "mode": "crisis",
            "shot": "crisis_low",
            "voiceover": "Until lions smell the kill. Zero strength left to fight. Its only weapon is speed, and the tank is empty.",
            "badge": {"label": "STAMINA", "value": "0%", "accent": "#ff3b5c", "kind": "crisis"},
            "tag": "THREAT // PREDATOR TEST",
            "sfx": [("whoosh-impact.mp3", 0.0, 0.28), ("select_002.ogg", 0.55, 0.16)],
        },
        {
            "id": "b9_reveal",
            "mode": "reveal_hero",
            "shot": "reveal_dawn",
            "voiceover": "So it runs before they close in, leaving dinner behind to live. You just built a cheetah. Too bad, someone beat you to it.",
            "badge": {"label": "BUILD COMPLETE", "value": "CHEETAH", "accent": "#ffd65a", "kind": "reveal"},
            "sfx": [("whoosh-fast-transition.mp3", 0.0, 0.18), ("confirmation_001.ogg", 1.8, 0.22)],
        },
    ],
}


def resolve_spec(spec: dict[str, Any]) -> dict[str, Any]:
    out = json.loads(json.dumps(spec))
    sp_name = out.get("species", "cheetah")
    preset = SPECIES_PRESETS.get(sp_name)
    if not preset:
        raise ValueError(f"Unknown species '{sp_name}'. Available: {sorted(SPECIES_PRESETS)}")
    out["preset"] = preset
    out.setdefault("voice", "am_michael")
    out.setdefault("rate", "+9%")
    out.setdefault("format", "animal_3d_build")
    return out


def synthesize_or_estimate_audio(
    spec: dict[str, Any],
    out_dir: Path,
    skip_tts: bool = False,
) -> tuple[list[dict[str, Any]], list[float], list[float], float]:
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    beats = spec["beats"]
    metas: list[dict[str, Any]] = []

    if skip_tts:
        for i, b in enumerate(beats):
            vo = str(b["voiceover"]).strip()
            tokens = vo.split()
            dur = max(3.6, len(tokens) / 3.0 + 0.55)
            step = dur / max(1, len(tokens))
            words = [
                {"text": tok, "start": round(j * step, 4), "end": round((j + 1) * step, 4)}
                for j, tok in enumerate(tokens)
            ]
            metas.append({"wav": "", "duration": round(dur, 4), "words": words, "text": vo})
    else:
        for i, b in enumerate(beats):
            vo = str(b["voiceover"]).strip()
            wav_p = audio_dir / f"beat_{i:02d}.wav"
            tim_p = audio_dir / f"beat_{i:02d}.json"
            if wav_p.exists() and tim_p.exists():
                cached = json.loads(tim_p.read_text(encoding="utf-8"))
                if cached.get("text") == vo and wav_p.stat().st_size > 2000:
                    metas.append(cached)
                    continue
            print(f"[TTS] Synthesizing beat {i+1}/{len(beats)}: {b['id']} ({spec['voice']})...")
            meta = tts.synthesize_beat(
                vo,
                wav_p,
                voice=spec["voice"],
                rate=spec["rate"],
                engine="kokoro",
            )
            tim_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            metas.append(meta)

    starts: list[float] = []
    ends: list[float] = []
    cursor = 0.22
    for i, (b, meta) in enumerate(zip(beats, metas)):
        starts.append(round(cursor, 4))
        gap = 0.28 if b.get("mode") in ("xray_cutaway", "thermal_ir", "crisis") else 0.18
        if i == len(beats) - 1:
            gap = 0.85
        end_t = cursor + float(meta["duration"]) + gap
        ends.append(round(end_t, 4))
        cursor = end_t

    total_dur = round(cursor, 4)
    return metas, starts, ends, total_dur


def build_two_pass_audio_mix(
    spec: dict[str, Any],
    metas: list[dict[str, Any]],
    starts: list[float],
    ends: list[float],
    total_dur: float,
    out_wav: Path,
) -> None:
    """Mix Kokoro narration + ambient savanna wind bed + heartbeat thumps + SFX -> -14 LUFS."""
    inputs: list[str] = []
    filters: list[str] = []
    labels: list[str] = []
    idx = 0

    # Ambient savanna wind bed (filtered pink noise with slow breeze LFO)
    inputs += [
        "-f", "lavfi", "-t", f"{total_dur:.3f}",
        "-i", "anoisesrc=color=pink:amplitude=0.06:sample_rate=48000",
    ]
    filters.append(
        f"[{idx}]bandpass=f=320:width_type=h:w=240,lowpass=f=720,"
        f"tremolo=f=0.19:d=0.45,"
        f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0, total_dur - 1.1):.3f}:d=1.1,"
        f"volume=0.42[wind]"
    )
    labels.append("[wind]")
    idx += 1

    # Subtle cinematic sub-bass documentary bed (warm low fifth, slightly darker on crisis)
    bed_expr = "0.015*sin(2*PI*55*t)+0.010*sin(2*PI*82.41*t)+0.005*sin(2*PI*110*t)"
    inputs += [
        "-f", "lavfi", "-t", f"{total_dur:.3f}",
        "-i", f"aevalsrc='{bed_expr}':s=48000:c=mono",
    ]
    filters.append(
        f"[{idx}]lowpass=f=185,afade=t=in:st=0:d=0.5,"
        f"afade=t=out:st={max(0, total_dur - 1.0):.3f}:d=1.0,volume=0.65[drone]"
    )
    labels.append("[drone]")
    idx += 1

    # Synthesize subtle lub-dub heartbeat pulses during heartbeat beats
    for bi, (beat, st, en) in enumerate(zip(spec["beats"], starts, ends)):
        if beat.get("heartbeat"):
            dur_hb = max(1.0, en - st)
            hb_expr = (
                "0.32*sin(2*PI*52*t)*exp(-24*mod(t,0.48))*(lt(mod(t,0.48),0.16))"
                "+0.20*sin(2*PI*42*t)*exp(-28*mod(t-0.16,0.48))*(lt(mod(t-0.16,0.48),0.14))"
            )
            inputs += [
                "-f", "lavfi", "-t", f"{dur_hb:.3f}",
                "-i", f"aevalsrc='{hb_expr}':s=48000:c=mono",
            ]
            d_ms = int(st * 1000)
            filters.append(
                f"[{idx}]lowpass=f=160,afade=t=in:st=0:d=0.25,"
                f"afade=t=out:st={max(0, dur_hb - 0.3):.3f}:d=0.3,"
                f"volume=0.45,adelay={d_ms}|{d_ms}[hb{bi}]"
            )
            labels.append(f"[hb{bi}]")
            idx += 1

    # Narration beats
    for bi, (meta, st) in enumerate(zip(metas, starts)):
        if not meta.get("wav") or not Path(meta["wav"]).exists():
            continue
        inputs += ["-i", meta["wav"]]
        d_ms = int(st * 1000)
        filters.append(
            f"[{idx}]aresample=48000,aformat=sample_fmts=fltp,highpass=f=75,"
            f"equalizer=f=6800:t=q:w=1.4:g=-1.8,volume=1.08,adelay={d_ms}|{d_ms}[vo{bi}]"
        )
        labels.append(f"[vo{bi}]")
        idx += 1

    # Beat-synced SFX cues
    sfx_idx = 0
    for beat, st in zip(spec["beats"], starts):
        for fname, offset_s, vol in beat.get("sfx", []):
            sp = ASSETS / "sfx" / fname
            if not sp.exists():
                continue
            inputs += ["-i", str(sp)]
            ts = max(0.0, st + float(offset_s))
            d_ms = int(ts * 1000)
            filters.append(
                f"[{idx}]aresample=48000,aformat=sample_fmts=fltp,"
                f"volume={float(vol):.3f},adelay={d_ms}|{d_ms}[sx{sfx_idx}]"
            )
            labels.append(f"[sx{sfx_idx}]")
            idx += 1
            sfx_idx += 1

    mix_raw = out_wav.with_suffix(".raw.wav")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0[mixout]")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", *inputs,
            "-filter_complex", ";".join(filters),
            "-map", "[mixout]", "-ac", "2", "-ar", "48000", str(mix_raw),
        ],
        check=True,
    )

    p1 = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(mix_raw),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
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
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(mix_raw),
            "-af", ln, "-ar", "48000", "-ac", "2", str(out_wav),
        ],
        check=True,
    )
    mix_raw.unlink(missing_ok=True)


def measure_lufs(audio_path: Path) -> dict[str, Any]:
    r = subprocess.run(
        [
            "ffmpeg", "-i", str(audio_path),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=False,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


def build_caption_chunks(
    metas: list[dict[str, Any]],
    starts: list[float],
    max_words: int = 3,
) -> list[dict[str, Any]]:
    """Build crisp 2-4 word @tuskanderrore caption chunks with exact word timestamps."""
    chunks: list[dict[str, Any]] = []
    for meta, st in zip(metas, starts):
        words = meta.get("words") or []
        if not words:
            continue
        buf: list[dict[str, Any]] = []
        for idx, w in enumerate(words):
            tok = str(w["text"]).strip()
            if not tok:
                continue
            item = {
                "text": tok,
                "start": round(st + float(w["start"]), 4),
                "end": round(st + float(w["end"]), 4),
            }
            buf.append(item)
            punct_break = tok.endswith((".", "!", "?", ","))
            next_gap = 0.0
            if idx + 1 < len(words):
                next_gap = float(words[idx + 1]["start"]) - float(w["end"])
            if len(buf) >= max_words or (punct_break and len(buf) >= 2) or (next_gap > 0.25 and len(buf) >= 1):
                chunks.append({
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                    "words": buf,
                })
                buf = []
        if buf:
            if len(buf) == 1 and chunks and (buf[0]["start"] - chunks[-1]["end"]) < 0.25 and len(chunks[-1]["words"]) <= 3:
                chunks[-1]["words"].extend(buf)
                chunks[-1]["end"] = buf[-1]["end"]
            else:
                chunks.append({
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                    "words": buf,
                })
    # Prevent flicker between adjacent chunks inside a sentence
    for i in range(len(chunks) - 1):
        if chunks[i + 1]["start"] - chunks[i]["end"] < 0.14:
            chunks[i]["end"] = chunks[i + 1]["start"]
        else:
            chunks[i]["end"] = min(chunks[i + 1]["start"] - 0.02, chunks[i]["end"] + 0.12)
    return chunks


def build_scene_html(
    spec: dict[str, Any],
    starts: list[float],
    ends: list[float],
    total_dur: float,
    caption_chunks: list[dict[str, Any]],
) -> str:
    preset = spec["preset"]
    timeline_beats = []
    for i, (b, st, en) in enumerate(zip(spec["beats"], starts, ends)):
        timeline_beats.append({
            "index": i,
            "id": b.get("id", f"b{i}"),
            "mode": b.get("mode", "natural_pbr"),
            "shot": b.get("shot", "wide_hero"),
            "start": st,
            "end": en,
            "badge": b.get("badge"),
            "tag": b.get("tag", ""),
            "heartbeat": bool(b.get("heartbeat", False)),
        })

    cfg = {
        "id": spec["id"],
        "species": spec["species"],
        "preset": preset,
        "duration": total_dur,
        "beats": timeline_beats,
        "captions": caption_chunks,
    }
    cfg_json = json.dumps(cfg)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{spec["id"]}</title>
<style>
@font-face {{ font-family: "Satoshi"; src: url("/assets/fonts/Satoshi-Variable.ttf") format("truetype"); font-weight: 300 900; }}
@font-face {{ font-family: "Clash Display"; src: url("/assets/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }}
@font-face {{ font-family: "JetBrains Mono"; src: url("/assets/fonts/JetBrainsMono-Variable.ttf") format("truetype"); font-weight: 300 800; }}

* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  background: #05080f;
  font-family: "Satoshi", sans-serif;
  -webkit-font-smoothing: antialiased;
}}
canvas#gl {{
  position: absolute;
  inset: 0;
  width: 1080px;
  height: 1920px;
  display: block;
}}
#hud {{
  position: absolute;
  inset: 0;
  pointer-events: none;
  overflow: hidden;
}}

/* Subtle cinematic edge vignette only (zero bulky frames) */
#vignette {{
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse at 50% 44%, rgba(0,0,0,0) 54%, rgba(2,6,14,0.42) 100%);
  opacity: 0.72;
  transition: none;
}}

/* Delicate FLIR corner brackets ONLY during thermal_ir */
#flir-frame {{
  position: absolute;
  inset: 90px 58px 250px 58px;
  opacity: 0;
}}
#flir-frame .c {{
  position: absolute;
  width: 44px;
  height: 44px;
  border-color: rgba(255, 166, 61, 0.78);
  border-style: solid;
  border-width: 0;
}}
#flir-frame .tl {{ top: 0; left: 0; border-top-width: 3px; border-left-width: 3px; }}
#flir-frame .tr {{ top: 0; right: 0; border-top-width: 3px; border-right-width: 3px; }}
#flir-frame .bl {{ bottom: 0; left: 0; border-bottom-width: 3px; border-left-width: 3px; }}
#flir-frame .br {{ bottom: 0; right: 0; border-bottom-width: 3px; border-right-width: 3px; }}

/* Minimal diagnostic micro-label top-left (only xray/thermal/crisis) */
#mode-tag {{
  position: absolute;
  top: 108px;
  left: 62px;
  display: flex;
  align-items: center;
  gap: 12px;
  font: 700 21px/1 "JetBrains Mono", monospace;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #e8f4ff;
  text-shadow: 0 2px 10px rgba(0,0,0,0.75);
  opacity: 0;
}}
#mode-tag .dot {{
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: #38f2ff;
  box-shadow: 0 0 14px #38f2ff;
}}

/* Slim floating metric badge upper-right (ZERO bulky modal card!) */
#badge {{
  position: absolute;
  top: 102px;
  right: 60px;
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 14px 24px;
  border-radius: 16px;
  background: rgba(8, 12, 20, 0.72);
  backdrop-filter: blur(10px);
  border: 1.5px solid rgba(255,255,255,0.28);
  box-shadow: 0 12px 30px rgba(0,0,0,0.40);
  opacity: 0;
  transform-origin: right center;
}}
#badge .btext {{
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}}
#badge .blabel {{
  font: 700 18px/1 "JetBrains Mono", monospace;
  letter-spacing: 0.16em;
  color: rgba(235,242,250,0.82);
  margin-bottom: 6px;
  text-transform: uppercase;
}}
#badge .bval {{
  font: 800 54px/0.95 "Clash Display", "Satoshi", sans-serif;
  letter-spacing: -0.02em;
  color: #ffffff;
  font-variant-numeric: tabular-nums;
  text-shadow: 0 4px 16px rgba(0,0,0,0.45);
}}
#thermo-svg {{
  width: 30px;
  height: 76px;
  display: none;
  flex-shrink: 0;
}}

/* FLIR vertical colorbar legend (slim, unobtrusive right edge in thermal_ir) */
#flir-bar {{
  position: absolute;
  right: 62px;
  top: 410px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  opacity: 0;
}}
#flir-bar .grad {{
  width: 14px;
  height: 220px;
  border-radius: 99px;
  border: 1px solid rgba(255,255,255,0.45);
  background: linear-gradient(to bottom, #fffcd0 0%, #ffd21f 20%, #fa5c0d 45%, #c2146b 72%, #420880 90%, #0a0328 100%);
  box-shadow: 0 0 18px rgba(255,122,24,0.35);
}}
#flir-bar span {{
  font: 700 17px/1 "JetBrains Mono", monospace;
  color: #ffe9c7;
  text-shadow: 0 2px 6px rgba(0,0,0,0.85);
}}

/* @tuskanderrore signature captions: 2-4 words, white bold, black stroke, centered ~68.5% down */
#caption-wrap {{
  position: absolute;
  left: 50%;
  top: 69%;
  transform: translate(-50%, -50%);
  width: 960px;
  text-align: center;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: baseline;
  column-gap: 18px;
  row-gap: 4px;
}}
#caption-wrap .w {{
  display: inline-block;
  font: 900 66px/1.12 "Satoshi", sans-serif;
  color: #ffffff;
  letter-spacing: -0.015em;
  -webkit-text-stroke: 12px #090b10;
  paint-order: stroke fill;
  filter: drop-shadow(0 6px 14px rgba(0,0,0,0.62));
  transform-origin: center bottom;
}}
#caption-wrap .w.active {{
  color: #ffd65a;
}}

/* Clean final subtle brand reveal line */
#mode-flash {{
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 50% 45%, rgba(255,255,255,0.65), rgba(140,235,255,0.0) 68%);
  opacity: 0;
  mix-blend-mode: screen;
}}
</style>
<script type="importmap">
{{ "imports": {{ "three": "/assets/three/three.module.js", "three/addons/": "/assets/three/jsm/" }} }}
</script>
</head>
<body>
<div id="hud">
  <div id="vignette"></div>
  <div id="flir-frame">
    <div class="c tl"></div><div class="c tr"></div>
    <div class="c bl"></div><div class="c br"></div>
  </div>
  <div id="flir-bar">
    <span>105°</span>
    <div class="grad"></div>
    <span>78°</span>
  </div>
  <div id="mode-tag"><span class="dot"></span><span id="mode-tag-text"></span></div>
  <div id="badge">
    <div class="btext">
      <div class="blabel" id="badge-label"></div>
      <div class="bval" id="badge-val"></div>
    </div>
    <svg id="thermo-svg" viewBox="0 0 32 80" fill="none">
      <rect x="11" y="4" width="10" height="54" rx="5" fill="rgba(12,6,28,0.85)" stroke="rgba(255,255,255,0.75)" stroke-width="2"/>
      <circle cx="16" cy="64" r="11" fill="#ff3b1f" stroke="rgba(255,255,255,0.82)" stroke-width="2"/>
      <rect id="thermo-fill" x="13" y="12" width="6" height="48" rx="3" fill="url(#tgrad)"/>
      <defs>
        <linearGradient id="tgrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#fff8c4"/>
          <stop offset="45%" stop-color="#ff8c1a"/>
          <stop offset="100%" stop-color="#ff2e4c"/>
        </linearGradient>
      </defs>
    </svg>
  </div>
  <div id="caption-wrap"></div>
  <div id="mode-flash"></div>
</div>
<script type="module">
import * as THREE from 'three';
import {{ GLTFLoader }} from 'three/addons/loaders/GLTFLoader.js';
import {{ RGBELoader }} from 'three/addons/loaders/RGBELoader.js';
import {{ EffectComposer }} from 'three/addons/postprocessing/EffectComposer.js';
import {{ RenderPass }} from 'three/addons/postprocessing/RenderPass.js';
import {{ UnrealBloomPass }} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {{ OutputPass }} from 'three/addons/postprocessing/OutputPass.js';

const CFG = {cfg_json};
const P = CFG.preset;
const W = 1080, H = 1920;

const smoothstep = (e0, e1, x) => {{
  const t = Math.max(0, Math.min(1, (x - e0) / (e1 - e0 || 1e-6)));
  return t * t * (3 - 2 * t);
}};
const easeInOutCubic = (x) => {{
  const t = Math.max(0, Math.min(1, x));
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}};
const easeOutBack = (x) => {{
  const t = Math.max(0, Math.min(1, x));
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}};
const lerp = (a, b, k) => a + (b - a) * k;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

// Deterministic PRNG for savanna placement
function mulberry32(seed) {{
  let a = seed >>> 0;
  return function() {{
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  }};
}}

// Continuous analytical savanna terrain (flat hero pad, clean recessed pond basin, rolling hills)
const POND_CX = 4.2, POND_CZ = -7.6, POND_RX = 3.8, POND_RZ = 2.9;
const WATER_Y = -0.18;
function pondDist(x, z) {{
  const dx = (x - POND_CX) / POND_RX;
  const dz = (z - POND_CZ) / POND_RZ;
  const warp = 0.05 * Math.sin(x * 0.65 + z * 0.45);
  return Math.sqrt(dx * dx + dz * dz) + warp;
}}
function terrainHeight(x, z) {{
  const r = Math.hypot(x, z);
  const pd = pondDist(x, z);
  // Keep hills zero near hero stage AND around the pond so water never slices through a ridge!
  const stageMask = smoothstep(3.6, 12.0, r) * smoothstep(1.15, 2.05, pd);
  const hills = stageMask * (
    0.62 * Math.sin(x * 0.085 + 0.4) * Math.cos(z * 0.075 - 0.3) +
    0.34 * Math.sin(x * 0.17 - z * 0.13) +
    0.16 * Math.cos(x * 0.31 + z * 0.25)
  );
  // Gentle horizon bowl lift beyond r=22m so world feels lush & enclosed
  const rimLift = smoothstep(22, 54, r) * 3.6 * (0.75 + 0.25 * Math.sin(Math.atan2(z, x) * 3.0 + 1.1));
  // Smooth recessed oasis basin cleanly below WATER_Y = -0.18
  const pondDip = (1.0 - smoothstep(0.62, 1.32, pd)) * 0.68;
  return hills + rimLift - pondDip;
}}

// Procedural tileable water ripple normal map
function makeWaterNormalTexture(size = 256) {{
  const h = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {{
    const v = (y / size) * Math.PI * 2;
    for (let x = 0; x < size; x++) {{
      const u = (x / size) * Math.PI * 2;
      h[y * size + x] =
        0.45 * Math.sin(u * 4 + v * 2) +
        0.30 * Math.cos(u * 3 - v * 5) +
        0.18 * Math.sin(u * 9 + v * 7) +
        0.10 * Math.cos(u * 13 - v * 11);
    }}
  }}
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  const img = ctx.createImageData(size, size);
  const strength = 2.6;
  for (let y = 0; y < size; y++) {{
    const ym = (y - 1 + size) % size;
    const yp = (y + 1) % size;
    for (let x = 0; x < size; x++) {{
      const xm = (x - 1 + size) % size;
      const xp = (x + 1) % size;
      const dx = (h[y * size + xp] - h[y * size + xm]) * strength;
      const dy = (h[yp * size + x] - h[ym * size + x]) * strength;
      const dz = 1.0;
      const inv = 1.0 / Math.hypot(dx, dy, dz);
      const i = (y * size + x) * 4;
      img.data[i + 0] = Math.round((dx * inv * 0.5 + 0.5) * 255);
      img.data[i + 1] = Math.round((dy * inv * 0.5 + 0.5) * 255);
      img.data[i + 2] = Math.round((dz * inv * 0.5 + 0.5) * 255);
      img.data[i + 3] = 255;
    }}
  }}
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3.5, 3.5);
  return tex;
}}

function makeSoftDotTexture() {{
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
  g.addColorStop(0, 'rgba(255,255,255,1.0)');
  g.addColorStop(0.35, 'rgba(255,244,210,0.65)');
  g.addColorStop(1, 'rgba(255,244,210,0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}}

function makePawHeatTexture() {{
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, 256, 256);
  const drawSpot = (cx, cy, rx, ry, a) => {{
    const g = ctx.createRadialGradient(cx, cy, 4, cx, cy, Math.max(rx, ry));
    g.addColorStop(0, `rgba(255, 226, 120, ${{a}})`);
    g.addColorStop(0.42, `rgba(255, 92, 18, ${{a * 0.78}})`);
    g.addColorStop(0.76, `rgba(176, 18, 102, ${{a * 0.35}})`);
    g.addColorStop(1, 'rgba(60, 8, 120, 0)');
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(rx / Math.max(rx, ry), ry / Math.max(rx, ry));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(0, 0, Math.max(rx, ry), 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }};
  // Soft radiating thermal footprint under cheetah
  drawSpot(128, 145, 76, 105, 0.78);
  drawSpot(128, 92, 52, 52, 0.55);
  return new THREE.CanvasTexture(c);
}}

// Normalized GLB loader helper: returns {{ group, size, box, meshes }}
function normalizeModelToLength(gltfScene, targetLength, baseYawRad = 0) {{
  const wrapper = new THREE.Group();
  const inner = gltfScene;
  inner.rotation.y = baseYawRad;
  wrapper.add(inner);
  wrapper.updateMatrixWorld(true);
  const b0 = new THREE.Box3().setFromObject(inner);
  const s0 = b0.getSize(new THREE.Vector3());
  const longest = Math.max(s0.x, s0.y, s0.z) || 1;
  const sc = targetLength / longest;
  inner.scale.setScalar(sc);
  wrapper.updateMatrixWorld(true);
  const b1 = new THREE.Box3().setFromObject(inner);
  const c1 = b1.getCenter(new THREE.Vector3());
  inner.position.set(-c1.x, -b1.min.y, -c1.z);
  wrapper.updateMatrixWorld(true);
  const b2 = new THREE.Box3().setFromObject(wrapper);
  const s2 = b2.getSize(new THREE.Vector3());
  const meshes = [];
  wrapper.traverse((o) => {{
    if (o.isMesh) {{
      o.castShadow = true;
      o.receiveShadow = true;
      meshes.push(o);
    }}
  }});
  return {{ group: wrapper, size: s2, box: b2, meshes }};
}}

try {{
  const renderer = new THREE.WebGLRenderer({{
    antialias: true,
    preserveDrawingBuffer: true,
    powerPreference: 'high-performance',
  }});
  renderer.domElement.id = 'gl';
  renderer.setSize(W, H);
  renderer.setPixelRatio(1);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;
  document.body.insertBefore(renderer.domElement, document.body.firstChild);

  const gl = renderer.getContext();
  const dbg = gl.getExtension('WEBGL_debug_renderer_info');
  window.__glRenderer = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(44, W / H, 0.1, 180);

  // Post-processing: RenderPass -> subtle UnrealBloomPass -> OutputPass (ACES + sRGB)
  const composer = new EffectComposer(renderer);
  const renderPass = new RenderPass(scene, camera);
  composer.addPass(renderPass);
  const bloomPass = new UnrealBloomPass(new THREE.Vector2(W, H), 0.24, 0.42, 0.85);
  composer.addPass(bloomPass);
  const outputPass = new OutputPass();
  composer.addPass(outputPass);

  // Preload HDRIs & generate PMREM env maps
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const rgbeLoader = new RGBELoader();
  const [hdrDay, hdrNight, hdrDawn] = await Promise.all([
    rgbeLoader.loadAsync('/assets/3d_cache/hdri/kloofendal_48d_partly_cloudy_puresky_2k.hdr'),
    rgbeLoader.loadAsync('/assets/3d_cache/hdri/moonless_golf_2k.hdr'),
    rgbeLoader.loadAsync('/assets/3d_cache/hdri/kiara_1_dawn_2k.hdr'),
  ]);
  for (const h of [hdrDay, hdrNight, hdrDawn]) h.mapping = THREE.EquirectangularReflectionMapping;
  const envDay = pmrem.fromEquirectangular(hdrDay).texture;
  const envNight = pmrem.fromEquirectangular(hdrNight).texture;
  const envDawn = pmrem.fromEquirectangular(hdrDawn).texture;

  const xrayBgCol = new THREE.Color(0x051122);
  const thermalBgCol = new THREE.Color(0x0a041d);
  const fogDayCol = new THREE.Color(0xb8cadb);
  const fogNightCol = new THREE.Color(0x0c172b);
  const fogDawnCol = new THREE.Color(0xd9a88a);
  const fogXrayCol = new THREE.Color(0x061526);
  const fogThermalCol = new THREE.Color(0x0e0524);
  scene.fog = new THREE.FogExp2(fogDayCol.getHex(), 0.0085);
  scene.background = hdrDay;
  scene.environment = envDay;

  // Custom starlit deep-indigo night sky dome for crisis mode (zero HDR lamp blow-out!)
  const nightSkyMat = new THREE.ShaderMaterial({{
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms: {{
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
      uniform float uTime;
      varying vec3 vDir;
      float hash(vec3 p) {{
        p = fract(p * 0.3183099 + 0.1);
        p *= 17.0;
        return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
      }}
      void main() {{
        float h = clamp(vDir.y, 0.0, 1.0);
        vec3 zenith = vec3(0.015, 0.032, 0.095);
        vec3 midSky = vec3(0.045, 0.090, 0.210);
        vec3 horizon = vec3(0.115, 0.165, 0.285);
        vec3 col = mix(horizon, midSky, smoothstep(0.0, 0.28, h));
        col = mix(col, zenith, smoothstep(0.24, 0.85, h));
        // Subtle moon disc & soft atmospheric halo in upper-left background (well below bloom blast)
        vec3 moonDir = normalize(vec3(-0.32, 0.36, -0.88));
        float md = max(0.0, dot(normalize(vDir), moonDir));
        col += vec3(0.45, 0.58, 0.82) * pow(md, 14.0) * 0.32;
        col += vec3(0.75, 0.85, 1.00) * smoothstep(0.9985, 0.9993, md) * 0.85;
        // Crisp stars in upper dome
        if (h > 0.06) {{
          vec3 grid = floor(vDir * 240.0);
          float s = hash(grid);
          if (s > 0.9965) {{
            float tw = 0.65 + 0.35 * sin(uTime * 2.5 + s * 200.0);
            col += vec3(0.78, 0.86, 1.0) * tw * smoothstep(0.06, 0.30, h) * 0.72;
          }}
        }}
        // Subtle drifting horizon cloud wisps
        float cloud = sin(vDir.x * 9.0 + vDir.z * 5.0 + uTime * 0.05) * 0.5 + 0.5;
        col += vec3(0.04, 0.07, 0.14) * cloud * smoothstep(0.32, 0.05, h) * 0.55;
        gl_FragColor = vec4(col, 1.0);
      }}
    `,
  }});
  const nightSkyDome = new THREE.Mesh(new THREE.SphereGeometry(125, 32, 24), nightSkyMat);
  nightSkyDome.visible = false;
  scene.add(nightSkyDome);

  // Lighting rig (dynamically transitioned per mode)
  const keySun = new THREE.DirectionalLight(0xfff0d2, 2.85);
  keySun.position.set(9.5, 13.5, 8.0);
  keySun.castShadow = true;
  keySun.shadow.mapSize.set(2048, 2048);
  keySun.shadow.camera.near = 1;
  keySun.shadow.camera.far = 42;
  keySun.shadow.camera.left = -12;
  keySun.shadow.camera.right = 12;
  keySun.shadow.camera.top = 12;
  keySun.shadow.camera.bottom = -12;
  keySun.shadow.bias = -0.0005;
  keySun.shadow.normalBias = 0.03;
  scene.add(keySun);

  const hemiLight = new THREE.HemisphereLight(0xb2d2f2, 0x6f5737, 0.72);
  scene.add(hemiLight);

  const rimLight = new THREE.DirectionalLight(0xffe1b0, 0.85);
  rimLight.position.set(-7.5, 5.2, -9.0);
  scene.add(rimLight);

  // Subtle fill light opposite sun so shadows are never crushed pitch black
  const fillLight = new THREE.DirectionalLight(0x9bc4f2, 0.42);
  fillLight.position.set(-8, 4, 7);
  scene.add(fillLight);

  // Load Poly Haven PBR terrain sets
  const texLoader = new THREE.TextureLoader();
  const [gDiff, gNor, gRough, mDiff, mNor, mRough] = await Promise.all([
    texLoader.loadAsync('/assets/3d_cache/tex/leafy_grass_diff.jpg'),
    texLoader.loadAsync('/assets/3d_cache/tex/leafy_grass_nor.jpg'),
    texLoader.loadAsync('/assets/3d_cache/tex/leafy_grass_rough.jpg'),
    texLoader.loadAsync('/assets/3d_cache/tex/brown_mud_dry_diff.jpg'),
    texLoader.loadAsync('/assets/3d_cache/tex/brown_mud_dry_nor.jpg'),
    texLoader.loadAsync('/assets/3d_cache/tex/brown_mud_dry_rough.jpg'),
  ]);
  for (const t of [gDiff, gNor, gRough, mDiff, mNor, mRough]) {{
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 4;
  }}
  gDiff.colorSpace = THREE.SRGBColorSpace;
  mDiff.colorSpace = THREE.SRGBColorSpace;
  gDiff.repeat.set(22, 22);
  gNor.repeat.set(22, 22);
  gRough.repeat.set(22, 22);
  mDiff.repeat.set(16, 16);
  mNor.repeat.set(16, 16);
  mRough.repeat.set(16, 16);

  // Rolling savanna terrain mesh with vertex mud-blend attribute (aMud)
  const TERRAIN_SZ = 128, TERRAIN_SEG = 136;
  const terrainGeo = new THREE.PlaneGeometry(TERRAIN_SZ, TERRAIN_SZ, TERRAIN_SEG, TERRAIN_SEG);
  terrainGeo.rotateX(-Math.PI / 2);
  const posAttr = terrainGeo.attributes.position;
  const mudWeights = new Float32Array(posAttr.count);
  const rngTerrain = mulberry32(4207);
  for (let i = 0; i < posAttr.count; i++) {{
    const x = posAttr.getX(i);
    const z = posAttr.getZ(i);
    posAttr.setY(i, terrainHeight(x, z));
    const pd = pondDist(x, z);
    // Mud bank around water pond + sun-baked game trail curving under hero
    const bankMud = 1.0 - smoothstep(0.82, 1.55, pd);
    const trail = Math.exp(-Math.pow((x + 0.35 * Math.sin(z * 0.45)) * 0.38, 2)) * (1.0 - smoothstep(4.0, 22.0, Math.abs(z)));
    const dryPatch = smoothstep(0.28, 0.72, 0.5 + 0.5 * Math.sin(x * 0.23 + 0.8) * Math.cos(z * 0.19 - 0.5));
    mudWeights[i] = clamp(bankMud * 0.96 + trail * 0.42 + dryPatch * 0.28 + (rngTerrain() - 0.5) * 0.08, 0, 1);
  }}
  terrainGeo.setAttribute('aMud', new THREE.BufferAttribute(mudWeights, 1));
  terrainGeo.computeVertexNormals();

  const terrainUniforms = {{
    uMudDiff: {{ value: mDiff }},
    uMudRough: {{ value: mRough }},
    uThermalTint: {{ value: 0.0 }},
    uXrayTint: {{ value: 0.0 }},
  }};
  const terrainMat = new THREE.MeshStandardMaterial({{
    map: gDiff,
    normalMap: gNor,
    roughnessMap: gRough,
    roughness: 0.98,
    metalness: 0.0,
    envMapIntensity: 0.25,
    color: new THREE.Color(0xd9cf9d), // sun-baked Serengeti olive-gold tint
  }});
  terrainMat.onBeforeCompile = (shader) => {{
    shader.uniforms.uMudDiff = terrainUniforms.uMudDiff;
    shader.uniforms.uMudRough = terrainUniforms.uMudRough;
    shader.uniforms.uThermalTint = terrainUniforms.uThermalTint;
    shader.uniforms.uXrayTint = terrainUniforms.uXrayTint;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute float aMud;
        varying float vMud;
        varying vec3 vWorldPosT;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vMud = aMud;
        vec4 wpT = modelMatrix * vec4(transformed, 1.0);
        vWorldPosT = wpT.xyz;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform sampler2D uMudDiff;
        uniform sampler2D uMudRough;
        uniform float uThermalTint;
        uniform float uXrayTint;
        varying float vMud;
        varying vec3 vWorldPosT;`)
      .replace('#include <map_fragment>', `#ifdef USE_MAP
        vec4 sampledGrass = texture2D( map, vMapUv );
        vec2 mudUv = vWorldPosT.xz * 0.14;
        vec4 sampledMud = texture2D( uMudDiff, mudUv );
        vec3 grassCol = sampledGrass.rgb * vec3(1.12, 1.04, 0.78);
        vec3 mudCol = sampledMud.rgb * vec3(0.84, 0.72, 0.56);
        vec3 blended = mix(grassCol, mudCol, smoothstep(0.18, 0.82, vMud));
        // Subtle distant warmth variation so hills never look flat tiled
        float macroVar = 0.88 + 0.18 * sin(vWorldPosT.x * 0.08 + vWorldPosT.z * 0.06);
        blended *= macroVar;
        // Cool FLIR ground shift during thermal_ir
        float lumaT = dot(blended, vec3(0.299, 0.587, 0.114));
        vec3 irGround = mix(vec3(0.05, 0.02, 0.18), vec3(0.22, 0.05, 0.44), smoothstep(0.08, 0.58, lumaT + (1.0 - vMud) * 0.08));
        blended = mix(blended, irGround, uThermalTint);
        // Subtle sci-fi dark slate grid tint during xray_cutaway
        float gx = smoothstep(0.955, 0.99, abs(sin(vWorldPosT.x * 1.57)));
        float gz = smoothstep(0.955, 0.99, abs(sin(vWorldPosT.z * 1.57)));
        float gridLine = max(gx, gz) * (1.0 - smoothstep(4.5, 16.0, length(vWorldPosT.xz)));
        vec3 xrGround = mix(vec3(0.03, 0.08, 0.15), vec3(0.10, 0.65, 0.85), gridLine * 0.55);
        blended = mix(blended, xrGround, uXrayTint);
        diffuseColor *= vec4(blended, 1.0);
      #endif`);
  }};
  const terrain = new THREE.Mesh(terrainGeo, terrainMat);
  terrain.receiveShadow = true;
  scene.add(terrain);

  // Reflective savanna water pond sitting cleanly inside recessed basin
  const waterNormal = makeWaterNormalTexture(256);
  const waterGeo = new THREE.CircleGeometry(1.0, 56);
  waterGeo.rotateX(-Math.PI / 2);
  waterGeo.scale(POND_RX * 1.06, 1, POND_RZ * 1.06);
  const waterMat = new THREE.MeshPhysicalMaterial({{
    color: new THREE.Color(0x0d3b4d),
    roughness: 0.06,
    metalness: 0.20,
    clearcoat: 1.0,
    clearcoatRoughness: 0.05,
    normalMap: waterNormal,
    normalScale: new THREE.Vector2(0.68, 0.68),
    envMapIntensity: 1.45,
    transparent: true,
    opacity: 0.94,
  }});
  const water = new THREE.Mesh(waterGeo, waterMat);
  water.position.set(POND_CX, WATER_Y, POND_CZ);
  water.receiveShadow = true;
  scene.add(water);

  // 2,800 instanced slender 3D wind-swaying savanna grass tufts (3-blade tapered cluster!)
  const bladeVerts = [];
  const bladeH = [];
  const bladeSpecs = [
    [0.0, 0.0, 0.0, 0.018, 0.48, 0.07],
    [-0.028, 0.0, 0.55, 0.015, 0.38, -0.06],
    [0.026, 0.01, -0.45, 0.016, 0.42, 0.05],
  ];
  for (const [ox, oz, rotY, bw, bh, bend] of bladeSpecs) {{
    const cs = Math.cos(rotY), sn = Math.sin(rotY);
    const pt = (lx, ly, lz) => [ox + lx * cs - lz * sn, ly, oz + lx * sn + lz * cs];
    const p0l = pt(-bw, 0, 0), p0r = pt(bw, 0, 0);
    const p1l = pt(-bw * 0.65, bh * 0.42, bend * 0.28), p1r = pt(bw * 0.65, bh * 0.42, bend * 0.28);
    const p2l = pt(-bw * 0.28, bh * 0.76, bend * 0.68), p2r = pt(bw * 0.28, bh * 0.76, bend * 0.68);
    const p3  = pt(0, bh, bend * 1.15);
    bladeVerts.push(...p0l, ...p0r, ...p1r, ...p0l, ...p1r, ...p1l);
    bladeH.push(0, 0, 0.42, 0, 0.42, 0.42);
    bladeVerts.push(...p1l, ...p1r, ...p2r, ...p1l, ...p2r, ...p2l);
    bladeH.push(0.42, 0.42, 0.76, 0.42, 0.76, 0.76);
    bladeVerts.push(...p2l, ...p2r, ...p3);
    bladeH.push(0.76, 0.76, 1.0);
  }}
  const bladeGeo = new THREE.BufferGeometry();
  bladeGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bladeVerts), 3));
  bladeGeo.setAttribute('aTip', new THREE.BufferAttribute(new Float32Array(bladeH), 1));
  bladeGeo.computeVertexNormals();

  const grassUniforms = {{ uTime: {{ value: 0.0 }}, uThermal: {{ value: 0.0 }}, uXray: {{ value: 0.0 }} }};
  const grassMat = new THREE.MeshStandardMaterial({{
    color: 0xffffff,
    roughness: 0.80,
    metalness: 0.0,
    side: THREE.DoubleSide,
  }});
  grassMat.onBeforeCompile = (shader) => {{
    shader.uniforms.uTime = grassUniforms.uTime;
    shader.uniforms.uThermal = grassUniforms.uThermal;
    shader.uniforms.uXray = grassUniforms.uXray;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute float aTip;
        uniform float uTime;
        varying float vTip;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vTip = aTip;
        vec4 instP = vec4(0.0, 0.0, 0.0, 1.0);
        #ifdef USE_INSTANCING
          instP = instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0);
        #endif
        float gust = sin(uTime * 1.9 + instP.x * 0.55 + instP.z * 0.42) * 0.11
                   + sin(uTime * 3.1 + instP.z * 1.1) * 0.04;
        transformed.x += gust * aTip * aTip;
        transformed.z += gust * 0.55 * aTip * aTip;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform float uThermal;
        uniform float uXray;
        varying float vTip;`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        diffuseColor.rgb *= mix(0.45, 1.18, vTip);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.08, 0.03, 0.25) * mix(0.5, 1.2, vTip), uThermal);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.04, 0.15, 0.24) * mix(0.4, 1.1, vTip), uXray);`);
  }};

  const GRASS_COUNT = 4600;
  const grassInst = new THREE.InstancedMesh(bladeGeo, grassMat, GRASS_COUNT);
  grassInst.receiveShadow = true;
  const rngG = mulberry32(9137);
  const dummy = new THREE.Object3D();
  const gCol = new THREE.Color();
  let placed = 0, tries = 0;
  while (placed < GRASS_COUNT && tries < 40000) {{
    tries++;
    const ang = rngG() * Math.PI * 2;
    const rad = Math.pow(rngG(), 0.96) * 24.0;
    const x = Math.cos(ang) * rad;
    const z = Math.sin(ang) * rad;
    // Keep immediate paw circle clear; fuller lush tufts across foreground savanna floor
    if (rad < 1.18) continue;
    // Do not spawn blades inside the water pond
    if (pondDist(x, z) < 1.08) continue;
    const y = terrainHeight(x, z);
    const scaleH = (rad < 2.4 ? 0.34 : 0.56) + rngG() * 0.78;
    const scaleW = 1.05 + rngG() * 0.65;
    dummy.position.set(x, y - 0.03, z);
    dummy.rotation.set((rngG() - 0.5) * 0.18, rngG() * Math.PI * 2, (rngG() - 0.5) * 0.18);
    dummy.scale.set(scaleW, scaleH, scaleW);
    dummy.updateMatrix();
    grassInst.setMatrixAt(placed, dummy.matrix);
    // Natural East African golden-olive savanna palette
    const dry = rngG();
    gCol.setRGB(
      lerp(0.42, 0.78, dry),
      lerp(0.50, 0.66, dry),
      lerp(0.18, 0.28, dry),
    );
    grassInst.setColorAt(placed, gCol);
    placed++;
  }}
  grassInst.count = placed;
  grassInst.instanceMatrix.needsUpdate = true;
  if (grassInst.instanceColor) grassInst.instanceColor.needsUpdate = true;
  scene.add(grassInst);

  // Savanna boulders near pond & flanks for scale and depth
  const rockGeo = new THREE.DodecahedronGeometry(0.55, 2);
  const rPos = rockGeo.attributes.position;
  const rngR = mulberry32(301);
  for (let i = 0; i < rPos.count; i++) {{
    const vx = rPos.getX(i), vy = rPos.getY(i), vz = rPos.getZ(i);
    const n = 0.82 + 0.28 * Math.sin(vx * 3.4 + vz * 2.9) + 0.12 * Math.cos(vy * 5.0);
    rPos.setXYZ(i, vx * n * 1.15, vy * n * 0.72, vz * n);
  }}
  rockGeo.computeVertexNormals();
  const rockMat = new THREE.MeshStandardMaterial({{
    map: mDiff, normalMap: mNor, roughnessMap: mRough,
    color: new THREE.Color(0x8d8372), roughness: 0.92,
  }});
  const rockSpots = [
    [2.2, -3.9, 0.55], [7.8, -5.2, 0.85], [6.1, -9.8, 0.72], [1.6, -8.2, 0.64],
    [-4.2, -5.4, 0.78], [-6.8, -9.0, 1.05], [9.4, -10.5, 1.15], [-9.2, -13.0, 1.3],
    [3.2, -12.8, 0.68], [-2.5, -10.4, 0.52], [-5.2, 4.5, 0.6], [6.4, -2.5, 0.45],
  ];
  for (const [rx, rz, rs] of rockSpots) {{
    const m = new THREE.Mesh(rockGeo, rockMat);
    m.scale.set(rs * (0.9 + rngR() * 0.4), rs * (0.65 + rngR() * 0.3), rs * (0.85 + rngR() * 0.4));
    m.position.set(rx, terrainHeight(rx, rz) + rs * 0.08, rz);
    m.rotation.set(rngR() * 0.2, rngR() * Math.PI * 2, rngR() * 0.2);
    m.castShadow = true;
    m.receiveShadow = true;
    scene.add(m);
  }}

  // Load CC0 GLB models in parallel
  const gltfLoader = new GLTFLoader();
  const [heroGltf, treeGltf, skelGltf, heartGltf, lionGltf, lionessGltf] = await Promise.all([
    gltfLoader.loadAsync(`/assets/3d_cache/models/${{P.model}}`),
    gltfLoader.loadAsync('/assets/3d_cache/models/savanna-acacia-tree.glb'),
    P.skeleton ? gltfLoader.loadAsync(`/assets/3d_cache/models/${{P.skeleton}}`) : Promise.resolve(null),
    gltfLoader.loadAsync(`/assets/3d_cache/models/${{P.heart}}`),
    P.predators[0] ? gltfLoader.loadAsync(`/assets/3d_cache/models/${{P.predators[0]}}`) : Promise.resolve(null),
    P.predators[1] ? gltfLoader.loadAsync(`/assets/3d_cache/models/${{P.predators[1]}}`) : Promise.resolve(null),
  ]);

  // Scatter savanna acacia trees carefully behind/beside camera arc (NEVER blocking camera!)
  const acaciaSpots = [
    [-6.6, -12.8, 7.6, 0.4],
    [10.2, -14.5, 8.8, 1.9],
    [-12.8, -5.8, 7.2, 2.7],
    [13.4, -7.2, 7.8, 0.9],
    [-2.8, -21.5, 9.4, 3.8],
    [5.8, -24.5, 8.6, 5.1],
    [-16.5, -18.0, 9.8, 1.2],
    [18.2, -20.0, 9.2, 4.4],
    [0.8, -32.0, 11.2, 2.1],
  ];
  const treeBaseBox = new THREE.Box3().setFromObject(treeGltf.scene);
  const treeBaseH = treeBaseBox.getSize(new THREE.Vector3()).y || 1;
  const treeMinY = treeBaseBox.min.y;
  const treeMeshes = [];
  for (const [tx, tz, th, ry] of acaciaSpots) {{
    const clone = treeGltf.scene.clone(true);
    const sc = th / treeBaseH;
    clone.scale.setScalar(sc);
    clone.rotation.y = ry;
    clone.position.set(tx, terrainHeight(tx, tz) - treeMinY * sc - 0.14, tz);
    clone.traverse((o) => {{
      if (o.isMesh) {{
        o.castShadow = true;
        o.receiveShadow = true;
        treeMeshes.push(o);
      }}
    }});
    scene.add(clone);
  }}

  // Hero animal container (allows clean breathing/pitch/exhaustion motion without touching ground pad)
  const heroRoot = new THREE.Group();
  heroRoot.rotation.y = THREE.MathUtils.degToRad(P.hero_yaw_deg || 40);
  scene.add(heroRoot);

  const heroNorm = normalizeModelToLength(heroGltf.scene, P.hero_length || 2.30, 0);
  const heroMeshGroup = heroNorm.group;
  heroRoot.add(heroMeshGroup);
  const HS = heroNorm.size; // (width, height, length)
  const HBOX = heroNorm.box;

  // Store original embedded PBR materials for natural_pbr mode
  const origHeroMats = heroNorm.meshes.map((m) => {{
    const mat = m.material;
    if (mat && mat.map) mat.map.colorSpace = THREE.SRGBColorSpace;
    if (mat && 'envMapIntensity' in mat) mat.envMapIntensity = 1.15;
    return mat;
  }});

  // Pick hero normalMap (if embedded) to enrich clay_proto sculpted detail
  const heroNormalMap = origHeroMats[0]?.normalMap || null;

  // MODE 1 MATERIAL: warm organic pink-terracotta sculpted clay prototype (@tuskanderrore signature!)
  const clayMat = new THREE.MeshPhysicalMaterial({{
    color: new THREE.Color(0xde9a88),
    roughness: 0.60,
    metalness: 0.0,
    sheen: 0.36,
    sheenRoughness: 0.65,
    sheenColor: new THREE.Color(0xffcbb8),
    clearcoat: 0.06,
    clearcoatRoughness: 0.45,
    normalMap: heroNormalMap,
    normalScale: new THREE.Vector2(0.75, 0.75),
    envMapIntensity: 0.55,
  }});

  // MODE 3 MATERIAL: Custom GLSL Fresnel Cyan X-Ray Ghost Shell (clean anatomical silhouette, never washed out!)
  const xrayUniforms = {{
    uTime: {{ value: 0.0 }},
    uScanY: {{ value: 0.5 }},
  }};
  const xrayShellMat = new THREE.ShaderMaterial({{
    uniforms: xrayUniforms,
    transparent: true,
    depthWrite: false,
    side: THREE.FrontSide,
    blending: THREE.NormalBlending,
    vertexShader: `
      varying vec3 vNormalW;
      varying vec3 vViewDir;
      varying vec3 vLocalPos;
      void main() {{
        vLocalPos = position;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vNormalW = normalize(mat3(modelMatrix) * normal);
        vViewDir = normalize(cameraPosition - wp.xyz);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }}
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uScanY;
      varying vec3 vNormalW;
      varying vec3 vViewDir;
      varying vec3 vLocalPos;
      void main() {{
        vec3 N = normalize(vNormalW);
        vec3 V = normalize(vViewDir);
        float ndotv = abs(dot(N, V));
        float fresnel = pow(1.0 - ndotv, 2.35);
        float scan = exp(-pow((vLocalPos.z - sin(uTime * 1.35) * 0.78) * 6.0, 2.0));
        vec3 baseCol = vec3(0.03, 0.25, 0.46);
        vec3 rimCol = vec3(0.16, 0.92, 1.00);
        vec3 col = mix(baseCol, rimCol, fresnel) * (0.45 + 0.95 * fresnel + 0.35 * scan);
        float alpha = clamp(0.07 + 0.68 * fresnel + 0.14 * scan, 0.0, 0.78);
        gl_FragColor = vec4(col, alpha);
      }}
    `,
  }});

  // MODE 4 MATERIAL: Custom GLSL FLIR Ironbow Thermal Heatmap Shader
  const thermalUniforms = {{
    uTime: {{ value: 0.0 }},
    uHeatLevel: {{ value: 0.85 }},
    uChest: {{ value: new THREE.Vector3(0, (P.heat_chest_frac[1] - 0.0) * HS.y, lerp(HBOX.min.z, HBOX.max.z, P.heat_chest_frac[2])) }},
    uHead:  {{ value: new THREE.Vector3(0, (P.heat_head_frac[1] - 0.0) * HS.y, lerp(HBOX.min.z, HBOX.max.z, P.heat_head_frac[2])) }},
    uSpine: {{ value: new THREE.Vector3(0, (P.heat_spine_frac[1] - 0.0) * HS.y, lerp(HBOX.min.z, HBOX.max.z, P.heat_spine_frac[2])) }},
    uHeroSize: {{ value: HS.clone() }},
  }};
  const thermalMat = new THREE.ShaderMaterial({{
    uniforms: thermalUniforms,
    vertexShader: `
      varying vec3 vObjPos;
      varying vec3 vNormalW;
      varying vec3 vViewDir;
      void main() {{
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vObjPos = position;
        vNormalW = normalize(mat3(modelMatrix) * normal);
        vViewDir = normalize(cameraPosition - wp.xyz);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }}
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uHeatLevel;
      uniform vec3 uChest;
      uniform vec3 uHead;
      uniform vec3 uSpine;
      uniform vec3 uHeroSize;
      varying vec3 vObjPos;
      varying vec3 vNormalW;
      varying vec3 vViewDir;

      vec3 ironbow(float t) {{
        t = clamp(t, 0.0, 1.0);
        vec3 c0 = vec3(0.05, 0.01, 0.19); // deep indigo
        vec3 c1 = vec3(0.28, 0.03, 0.52); // royal violet
        vec3 c2 = vec3(0.78, 0.08, 0.43); // magenta
        vec3 c3 = vec3(0.99, 0.37, 0.04); // fiery orange
        vec3 c4 = vec3(1.00, 0.84, 0.12); // glowing gold
        vec3 c5 = vec3(1.00, 0.99, 0.84); // incandescent white-yellow
        if (t < 0.22) return mix(c0, c1, t / 0.22);
        if (t < 0.44) return mix(c1, c2, (t - 0.22) / 0.22);
        if (t < 0.68) return mix(c2, c3, (t - 0.44) / 0.24);
        if (t < 0.86) return mix(c3, c4, (t - 0.68) / 0.18);
        return mix(c4, c5, (t - 0.86) / 0.14);
      }}

      void main() {{
        // Rich volumetric core + neck + chest + head thermal hotspots (centered on torso/head axis with generous X radius so BOTH flanks blaze equally!)
        float dChest = length((vObjPos - vec3(0.09, 0.14, 0.38)) / vec3(0.46, 0.36, 0.42));
        float dNeck  = length((vObjPos - vec3(0.11, 0.44, 0.58)) / vec3(0.42, 0.34, 0.34));
        float dHead  = length((vObjPos - vec3(0.12, 0.70, 0.72)) / vec3(0.42, 0.28, 0.34));
        float dSpine = length((vObjPos - vec3(0.04, 0.22, -0.04)) / vec3(0.44, 0.28, 0.50));

        float hotChest = exp(-dChest * dChest * 1.25);
        float hotNeck  = exp(-dNeck  * dNeck  * 1.35);
        float hotHead  = exp(-dHead  * dHead  * 1.35);
        float hotSpine = exp(-dSpine * dSpine * 1.25);

        float heightHeat = smoothstep(-0.88, 0.30, vObjPos.y);
        float mottle = 0.055 * sin(vObjPos.x * 16.0 + vObjPos.z * 11.0 + uTime * 2.2)
                     + 0.035 * cos(vObjPos.y * 19.0 - uTime * 3.0);
        float pulse = 0.04 * sin(uTime * 5.2);

        float heat = 0.10 + 0.26 * heightHeat + 0.62 * hotChest + 0.52 * hotNeck + 0.54 * hotHead + 0.38 * hotSpine + mottle + pulse;
        heat *= uHeatLevel;

        // Grazing IR emissivity falloff for crisp 3D sculptural contours
        vec3 N = normalize(vNormalW);
        vec3 V = normalize(vViewDir);
        float rimCool = pow(1.0 - abs(dot(N, V)), 2.0) * 0.28;
        heat = clamp(heat - rimCool, 0.04, 1.0);

        vec3 col = ironbow(heat);
        col *= mix(0.84, 1.04, smoothstep(0.76, 1.0, heat));
        gl_FragColor = vec4(col, 1.0);
      }}
    `,
  }});

  // Internal X-Ray Group (real 3D skeleton + pulsing glowing heart + inner light + O2 spline stream)
  const xrayGroup = new THREE.Group();
  xrayGroup.visible = false;
  heroRoot.add(xrayGroup);

  // Real 3D Skeleton nestled cleanly inside cheetah torso
  if (skelGltf) {{
    const skelWrap = new THREE.Group();
    const skelInner = skelGltf.scene;
    const sb0 = new THREE.Box3().setFromObject(skelInner);
    const ss0 = sb0.getSize(new THREE.Vector3());
    const sc0 = sb0.getCenter(new THREE.Vector3());
    const sf = P.skeleton_scale_frac || [0.64, 0.80, 0.84];
    skelInner.scale.set(
      (HS.x * sf[0]) / (ss0.x || 1),
      (HS.y * sf[1]) / (ss0.y || 1),
      (HS.z * sf[2]) / (ss0.z || 1),
    );
    const boneMat = new THREE.MeshStandardMaterial({{
      color: new THREE.Color(0xf2f8ff),
      emissive: new THREE.Color(0x3a8ea8),
      emissiveIntensity: 0.48,
      roughness: 0.42,
      metalness: 0.05,
    }});
    skelInner.traverse((o) => {{
      if (o.isMesh) {{
        o.material = boneMat;
        o.castShadow = false;
        o.receiveShadow = false;
      }}
    }});
    skelWrap.add(skelInner);
    skelWrap.rotation.x = P.skeleton_pitch_rad || 0.0;
    skelWrap.updateMatrixWorld(true);
    const sb1 = new THREE.Box3().setFromObject(skelWrap);
    const sc1 = sb1.getCenter(new THREE.Vector3());
    const of = P.skeleton_offset_frac || [0, 0.05, 0.01];
    skelWrap.position.set(
      -sc1.x + HS.x * of[0],
      -sb1.min.y + HS.y * of[1],
      -sc1.z + HS.z * of[2],
    );
    xrayGroup.add(skelWrap);
  }}

  // Real 3D Anatomical Heart glowing crimson inside chest cavity
  const heartAnchor = new THREE.Group();
  const hf = P.heart_offset_frac || [0.0, 0.56, 0.66];
  const heartPos = new THREE.Vector3(
    hf[0] * HS.x,
    hf[1] * HS.y,
    lerp(HBOX.min.z, HBOX.max.z, hf[2]),
  );
  heartAnchor.position.copy(heartPos);
  const heartNorm = normalizeModelToLength(heartGltf.scene, HS.y * (P.heart_size_frac || 0.165), 0.3);
  const heartMat = new THREE.MeshPhysicalMaterial({{
    color: new THREE.Color(0xd9102e),
    emissive: new THREE.Color(0xe60e2d),
    emissiveIntensity: 1.15,
    roughness: 0.28,
    metalness: 0.05,
    clearcoat: 0.78,
    clearcoatRoughness: 0.22,
  }});
  heartNorm.group.traverse((o) => {{
    if (o.isMesh) {{
      o.material = heartMat;
      o.castShadow = false;
    }}
  }});
  // Center heart mesh on its anchor
  const hb = new THREE.Box3().setFromObject(heartNorm.group);
  const hbc = hb.getCenter(new THREE.Vector3());
  heartNorm.group.position.set(-hbc.x, -hbc.y, -hbc.z);
  heartAnchor.add(heartNorm.group);

  const heartLight = new THREE.PointLight(0xff1e3c, 1.8, 3.0, 1.8);
  heartLight.position.set(0, 0, 0.12);
  heartAnchor.add(heartLight);
  xrayGroup.add(heartAnchor);

  // Glowing arterial oxygen spheres flowing along spline through spine, head & chest
  const o2Pts = (P.oxygen_loop || []).map((pt) => new THREE.Vector3(
    pt[0] * HS.x,
    pt[1] * HS.y,
    lerp(HBOX.min.z, HBOX.max.z, pt[2]),
  ));
  const o2Curve = new THREE.CatmullRomCurve3(o2Pts.length >= 3 ? o2Pts : [
    new THREE.Vector3(0, HS.y * 0.56, 0.3),
    new THREE.Vector3(0, HS.y * 0.72, 0.5),
    new THREE.Vector3(0, HS.y * 0.65, -0.2),
    new THREE.Vector3(0, HS.y * 0.45, 0.1),
  ], true);
  const O2_COUNT = 44;
  const o2Geo = new THREE.SphereGeometry(0.032, 10, 10);
  const o2Mat = new THREE.MeshBasicMaterial({{ color: 0xff3b5c }});
  const o2Inst = new THREE.InstancedMesh(o2Geo, o2Mat, O2_COUNT);
  const o2Col = new THREE.Color();
  for (let i = 0; i < O2_COUNT; i++) {{
    // Alternate vivid arterial crimson-orange & bright oxygenated cyan-white highlights
    if (i % 5 === 0) o2Col.setHex(0x7efaff);
    else if (i % 3 === 0) o2Col.setHex(0xff758f);
    else o2Col.setHex(0xff2442);
    o2Inst.setColorAt(i, o2Col);
  }}
  o2Inst.instanceColor.needsUpdate = true;
  xrayGroup.add(o2Inst);

  // Thermal ground pawprint heat trail decal (visible only during thermal_ir)
  const heatTrail = new THREE.Mesh(
    new THREE.PlaneGeometry(HS.x * 2.2, HS.z * 1.45),
    new THREE.MeshBasicMaterial({{
      map: makePawHeatTexture(),
      transparent: true,
      opacity: 0.72,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    }}),
  );
  heatTrail.rotation.x = -Math.PI / 2;
  heatTrail.position.set(0, 0.03, -0.05);
  heatTrail.visible = false;
  heroRoot.add(heatTrail);

  // Predator group for crisis mode (african-lion + african-lioness)
  const predatorGroup = new THREE.Group();
  predatorGroup.visible = false;
  scene.add(predatorGroup);
  const predators = [];
  if (lionGltf) {{
    const ln = normalizeModelToLength(lionGltf.scene, 2.35, 0);
    ln.meshes.forEach((m) => {{ if (m.material?.map) m.material.map.colorSpace = THREE.SRGBColorSpace; }});
    predatorGroup.add(ln.group);
    predators.push({{ obj: ln.group, side: -1, baseZ: -4.4, endZ: -3.1, baseX: -1.95, endX: -1.55 }});
  }}
  if (lionessGltf) {{
    const ls = normalizeModelToLength(lionessGltf.scene, 2.20, 0);
    ls.meshes.forEach((m) => {{ if (m.material?.map) m.material.map.colorSpace = THREE.SRGBColorSpace; }});
    predatorGroup.add(ls.group);
    predators.push({{ obj: ls.group, side: 1, baseZ: -4.8, endZ: -3.5, baseX: 2.55, endX: 2.15 }});
  }}

  // Expanding glowing 3D seismic / threat wave rings on ground during crisis
  const seismicRings = [];
  const ringGeo = new THREE.RingGeometry(0.86, 1.0, 72);
  ringGeo.rotateX(-Math.PI / 2);
  for (let i = 0; i < 4; i++) {{
    const rm = new THREE.MeshBasicMaterial({{
      color: i % 2 === 0 ? 0xff4d6d : 0x56d8ff,
      transparent: true,
      opacity: 0.0,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    }});
    const ring = new THREE.Mesh(ringGeo, rm);
    ring.position.set(0, 0.05 + i * 0.004, 0);
    ring.visible = false;
    scene.add(ring);
    seismicRings.push({{ mesh: ring, mat: rm, phase: i * 0.25 }});
  }}

  // Atmospheric floating dust / pollen / thermal vapor / night mist particles
  const PART_COUNT = 220;
  const partPos = new Float32Array(PART_COUNT * 3);
  const partSeed = new Float32Array(PART_COUNT * 3);
  const rngP = mulberry32(7711);
  for (let i = 0; i < PART_COUNT; i++) {{
    partSeed[i * 3 + 0] = (rngP() - 0.5) * 14;
    partSeed[i * 3 + 1] = 0.25 + rngP() * 4.5;
    partSeed[i * 3 + 2] = (rngP() - 0.5) * 14;
    partPos[i * 3 + 0] = partSeed[i * 3 + 0];
    partPos[i * 3 + 1] = partSeed[i * 3 + 1];
    partPos[i * 3 + 2] = partSeed[i * 3 + 2];
  }}
  const partGeo = new THREE.BufferGeometry();
  partGeo.setAttribute('position', new THREE.BufferAttribute(partPos, 3));
  const partMat = new THREE.PointsMaterial({{
    map: makeSoftDotTexture(),
    size: 0.14,
    color: 0xffeec2,
    transparent: true,
    opacity: 0.55,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }});
  const particles = new THREE.Points(partGeo, partMat);
  scene.add(particles);

  // Rising thermal heat embers drifting directly off cheetah back in thermal_ir
  const HEAT_COUNT = 85;
  const heatPos = new Float32Array(HEAT_COUNT * 3);
  const heatSeed = new Float32Array(HEAT_COUNT * 3);
  const rngH = mulberry32(1919);
  for (let i = 0; i < HEAT_COUNT; i++) {{
    heatSeed[i * 3 + 0] = (rngH() - 0.5) * HS.x * 0.9;
    heatSeed[i * 3 + 1] = rngH(); // lifecycle phase 0..1
    heatSeed[i * 3 + 2] = (rngH() - 0.42) * HS.z * 0.72;
  }}
  const heatGeo = new THREE.BufferGeometry();
  heatGeo.setAttribute('position', new THREE.BufferAttribute(heatPos, 3));
  const heatMat = new THREE.PointsMaterial({{
    map: makeSoftDotTexture(),
    size: 0.13,
    color: 0xff8c30,
    transparent: true,
    opacity: 0.52,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }});
  const heatWisps = new THREE.Points(heatGeo, heatMat);
  heatWisps.visible = false;
  heroRoot.add(heatWisps);

  // Compute safe portrait framing distance mathematically from hero bounding box
  // In 9:16 portrait (aspect=0.5625), horizontal FOV is narrow (~25.5 deg at vFOV=44 deg!)
  const vFovRad = THREE.MathUtils.degToRad(camera.fov);
  const hFovTan = Math.tan(vFovRad * 0.5) * (W / H);
  const vFovTan = Math.tan(vFovRad * 0.5);
  const heroDiagonal = Math.hypot(HS.x, HS.z) * 0.72;
  const WIDE_DIST = Math.max(5.5, (heroDiagonal * 0.5) / (hFovTan * 0.66), (HS.y * 0.5) / (vFovTan * 0.40));
  const MED_DIST  = Math.max(4.7, WIDE_DIST * 0.84);
  const MACRO_DIST = Math.max(3.6, WIDE_DIST * 0.64);
  // Look slightly below hero midpoint so hero sits cleanly in upper-middle ~42% leaving ~69% clear for captions!
  const HERO_MID_Y = HS.y * 0.50;

  // Shot camera keyframes (spherical coords around hero look target)
  // Remember hero yaw = +42 deg (+0.73 rad); so world az around -0.45..+0.05 gives classic 3/4 side profile!
  const SHOTS = {{
    wide_hero:    {{ az0: -0.48, az1: -0.08, el0: 0.14, el1: 0.10, d0: WIDE_DIST * 1.04, d1: WIDE_DIST * 0.96, ty: HERO_MID_Y - 0.16, tx: 0.0, tz: 0.0 }},
    orbit_side:   {{ az0: -0.78, az1: -0.18, el0: 0.12, el1: 0.16, d0: WIDE_DIST * 1.02, d1: WIDE_DIST * 0.96, ty: HERO_MID_Y - 0.14, tx: 0.0, tz: 0.0 }},
    macro_chest:  {{ az0: -0.25, az1: 0.18,  el0: 0.11, el1: 0.15, d0: WIDE_DIST * 0.90, d1: WIDE_DIST * 0.84, ty: HERO_MID_Y + 0.02, tx: 0.05, tz: 0.06 }},
    xray_34:      {{ az0: -0.68, az1: -0.32, el0: 0.14, el1: 0.17, d0: WIDE_DIST * 1.06, d1: WIDE_DIST * 1.00, ty: HERO_MID_Y - 0.08, tx: -0.04, tz: 0.0 }},
    xray_macro:   {{ az0: -0.64, az1: -0.32, el0: 0.12, el1: 0.09, d0: WIDE_DIST * 1.16, d1: WIDE_DIST * 1.08, ty: HERO_MID_Y - 0.04, tx: -0.08, tz: -0.06 }},
    thermal_wide: {{ az0: -0.58, az1: -0.18, el0: 0.16, el1: 0.13, d0: WIDE_DIST * 1.04, d1: WIDE_DIST * 0.96, ty: HERO_MID_Y - 0.14, tx: 0.0, tz: 0.0 }},
    thermal_high: {{ az0: 1.72,  az1: 2.04,  el0: 0.24, el1: 0.14, d0: MED_DIST * 0.92,  d1: MED_DIST * 0.84,  ty: HERO_MID_Y + 0.16, tx: 0.08, tz: 0.24 }},
    crisis_low:   {{ az0: -0.08, az1: 0.08,  el0: 0.08, el1: 0.12, d0: WIDE_DIST * 1.32, d1: WIDE_DIST * 1.24, ty: HERO_MID_Y - 0.02, tx: 0.05, tz: -1.05 }},
    reveal_dawn:  {{ az0: -0.42, az1: 0.14,  el0: 0.11, el1: 0.16, d0: WIDE_DIST * 1.04, d1: WIDE_DIST * 1.14, ty: HERO_MID_Y - 0.08, tx: 0.08, tz: -0.25 }},
  }};

  function applyHeroModeMaterials(mode) {{
    heroNorm.meshes.forEach((m, i) => {{
      if (mode === 'clay_proto') m.material = clayMat;
      else if (mode === 'xray_cutaway') m.material = xrayShellMat;
      else if (mode === 'thermal_ir') m.material = thermalMat;
      else m.material = origHeroMats[i];
      m.castShadow = (mode !== 'xray_cutaway' && mode !== 'thermal_ir');
    }});
    xrayGroup.visible = (mode === 'xray_cutaway');
    heatTrail.visible = (mode === 'thermal_ir');
    heatWisps.visible = (mode === 'thermal_ir');
    predatorGroup.visible = (mode === 'crisis');
    seismicRings.forEach((r) => {{ r.mesh.visible = (mode === 'crisis'); }});
  }}

  // Cache DOM refs
  const elCap = document.getElementById('caption-wrap');
  const elBadge = document.getElementById('badge');
  const elBLabel = document.getElementById('badge-label');
  const elBVal = document.getElementById('badge-val');
  const elThermoSvg = document.getElementById('thermo-svg');
  const elThermoFill = document.getElementById('thermo-fill');
  const elTag = document.getElementById('mode-tag');
  const elTagText = document.getElementById('mode-tag-text');
  const elTagDot = elTag.querySelector('.dot');
  const elFlirFrame = document.getElementById('flir-frame');
  const elFlirBar = document.getElementById('flir-bar');
  const elFlash = document.getElementById('mode-flash');
  const elVig = document.getElementById('vignette');

  let lastCapIdx = -999;
  let lastCapHtml = '';
  let lastActiveWord = -999;
  let lastMode = '';

  function updateCaptions(t) {{
    let activeChunk = -1;
    for (let i = 0; i < CFG.captions.length; i++) {{
      const c = CFG.captions[i];
      if (t >= c.start && t <= c.end) {{ activeChunk = i; break; }}
    }}
    if (activeChunk === -1) {{
      if (lastCapIdx !== -1) {{
        elCap.innerHTML = '';
        lastCapIdx = -1;
        lastActiveWord = -1;
      }}
      return;
    }}
    const chunk = CFG.captions[activeChunk];
    let activeW = 0;
    for (let j = 0; j < chunk.words.length; j++) {{
      if (t >= chunk.words[j].start - 0.02) activeW = j;
    }}
    if (activeChunk !== lastCapIdx) {{
      elCap.innerHTML = chunk.words.map((w, j) => `<span class="w" data-j="${{j}}">${{w.text}}</span>`).join('');
      lastCapIdx = activeChunk;
      lastActiveWord = -1;
    }}
    if (activeW !== lastActiveWord) {{
      const spans = elCap.querySelectorAll('.w');
      spans.forEach((sp, j) => {{
        const isAct = (j === activeW);
        sp.classList.toggle('active', isAct);
        sp.style.transform = isAct ? 'scale(1.07)' : 'scale(1.0)';
      }});
      lastActiveWord = activeW;
    }}
    const pop = easeOutBack(clamp((t - chunk.start) / 0.16, 0, 1));
    elCap.style.opacity = String(smoothstep(chunk.start - 0.01, chunk.start + 0.08, t));
    elCap.style.transform = `translate(-50%, -50%) scale(${{(0.93 + 0.07 * pop).toFixed(4)}})`;
  }}

  // Main deterministic frame seek
  window.__seek = async (rawT) => {{
    const t = clamp(rawT, 0, CFG.duration);
    const beats = CFG.beats;
    let bi = 0;
    for (let i = 0; i < beats.length; i++) {{
      if (t >= beats[i].start) bi = i;
    }}
    const beat = beats[bi];
    const bt = Math.max(0, t - beat.start);
    const bdur = Math.max(0.1, beat.end - beat.start);
    const bp = clamp(bt / bdur, 0, 1);
    const mode = beat.mode;

    if (mode !== lastMode) {{
      applyHeroModeMaterials(mode);
      lastMode = mode;
    }}

    // Subtle crisp flash ONLY on diagnostic shader cut (never stuck on frame 0!)
    const prevMode = bi > 0 ? beats[bi - 1].mode : mode;
    if (mode !== prevMode && bt < 0.22 && t > 0.25) {{
      const flashAlpha = (1.0 - bt / 0.22) * (mode === 'xray_cutaway' || mode === 'thermal_ir' ? 0.38 : 0.20);
      elFlash.style.opacity = flashAlpha.toFixed(3);
    }} else {{
      elFlash.style.opacity = '0';
    }}

    // World atmosphere, HDRI, fog, lights & bloom per mode
    nightSkyDome.visible = (mode === 'crisis');
    if (mode === 'xray_cutaway') {{
      scene.background = xrayBgCol;
      scene.backgroundIntensity = 1.0;
      scene.environment = envNight;
      scene.environmentIntensity = 0.35;
      scene.fog.color.copy(fogXrayCol);
      scene.fog.density = 0.024;
      keySun.color.setHex(0x7be4ff);
      keySun.intensity = 1.05;
      keySun.position.set(6, 11, 8);
      hemiLight.color.setHex(0x2d78a6);
      hemiLight.groundColor.setHex(0x06101c);
      hemiLight.intensity = 0.55;
      rimLight.color.setHex(0x4ef2ff);
      rimLight.intensity = 1.25;
      fillLight.intensity = 0.28;
      terrainUniforms.uXrayTint.value = 1.0;
      terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 1.0;
      grassUniforms.uThermal.value = 0.0;
      waterMat.envMapIntensity = 0.5;
      bloomPass.strength = 0.30;
      bloomPass.threshold = 0.90;
      renderer.toneMappingExposure = 1.06;
      partMat.color.setHex(0x70ecff);
      partMat.opacity = 0.34;
      elVig.style.opacity = '0.84';
    }} else if (mode === 'thermal_ir') {{
      scene.background = thermalBgCol;
      scene.backgroundIntensity = 1.0;
      scene.environment = envNight;
      scene.environmentIntensity = 0.25;
      scene.fog.color.copy(fogThermalCol);
      scene.fog.density = 0.026;
      keySun.color.setHex(0x6a2ca8);
      keySun.intensity = 0.65;
      keySun.position.set(6, 12, 7);
      hemiLight.color.setHex(0x3a1469);
      hemiLight.groundColor.setHex(0x0a041a);
      hemiLight.intensity = 0.45;
      rimLight.color.setHex(0xff5e1a);
      rimLight.intensity = 0.45;
      fillLight.intensity = 0.14;
      terrainUniforms.uXrayTint.value = 0.0;
      terrainUniforms.uThermalTint.value = 1.0;
      grassUniforms.uXray.value = 0.0;
      grassUniforms.uThermal.value = 1.0;
      waterMat.envMapIntensity = 0.20;
      bloomPass.strength = 0.22;
      bloomPass.threshold = 0.96;
      renderer.toneMappingExposure = 0.96;
      partMat.color.setHex(0xff8c42);
      partMat.opacity = 0.20;
      elVig.style.opacity = '0.88';
    }} else if (mode === 'crisis') {{
      nightSkyMat.uniforms.uTime.value = t;
      scene.background = fogNightCol;
      scene.backgroundIntensity = 1.0;
      scene.environment = envNight;
      scene.environmentIntensity = 0.36;
      scene.fog.color.copy(fogNightCol);
      scene.fog.density = 0.017;
      // Crisp cool-blue moonlight + strong cool-silver rim separating cheetah back from dark trees
      keySun.color.setHex(0x9bc4ff);
      keySun.intensity = 2.05;
      keySun.position.set(-7.5, 11.5, 8.5);
      hemiLight.color.setHex(0x4b74ba);
      hemiLight.groundColor.setHex(0x141f33);
      hemiLight.intensity = 0.78;
      rimLight.color.setHex(0x9ed4ff);
      rimLight.intensity = 1.95;
      rimLight.position.set(-4.5, 8.2, -7.8);
      fillLight.color.setHex(0x7ca9f2);
      fillLight.intensity = 0.56;
      terrainUniforms.uXrayTint.value = 0.0;
      terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 0.0;
      grassUniforms.uThermal.value = 0.0;
      waterMat.envMapIntensity = 0.45;
      bloomPass.strength = 0.18;
      bloomPass.threshold = 1.38;
      renderer.toneMappingExposure = 1.06;
      partMat.color.setHex(0xcbe0ff);
      partMat.opacity = 0.32;
      elVig.style.opacity = '0.72';
    }} else if (mode === 'reveal_hero') {{
      scene.background = hdrDawn;
      scene.backgroundIntensity = 0.78;
      scene.environment = envDawn;
      scene.environmentIntensity = 0.72;
      scene.fog.color.copy(fogDawnCol);
      scene.fog.density = 0.0085;
      keySun.color.setHex(0xffbe73);
      keySun.intensity = 2.85;
      keySun.position.set(12, 6.8, -5.5);
      hemiLight.color.setHex(0xf2baa6);
      hemiLight.groundColor.setHex(0x4d3c2b);
      hemiLight.intensity = 0.52;
      rimLight.color.setHex(0xffdca0);
      rimLight.intensity = 1.10;
      fillLight.color.setHex(0xa8bddb);
      fillLight.intensity = 0.36;
      terrainUniforms.uXrayTint.value = 0.0;
      terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 0.0;
      grassUniforms.uThermal.value = 0.0;
      waterMat.envMapIntensity = 1.35;
      bloomPass.strength = 0.14;
      bloomPass.threshold = 1.25;
      renderer.toneMappingExposure = 0.94;
      partMat.color.setHex(0xffd79e);
      partMat.opacity = 0.52;
      elVig.style.opacity = '0.50';
    }} else {{
      // clay_proto & natural_pbr: crisp saturated sunlit savanna HDRI
      scene.background = hdrDay;
      scene.backgroundIntensity = 0.68;
      scene.environment = envDay;
      scene.environmentIntensity = 0.68;
      scene.fog.color.copy(fogDayCol);
      scene.fog.density = 0.0080;
      keySun.color.setHex(0xfff0d0);
      keySun.intensity = 2.75;
      keySun.position.set(9.5, 13.5, 8.2);
      hemiLight.color.setHex(0xaecff2);
      hemiLight.groundColor.setHex(0x634d30);
      hemiLight.intensity = 0.48;
      rimLight.color.setHex(0xffddaa);
      rimLight.intensity = 0.78;
      rimLight.position.set(-7.5, 5.2, -9.0);
      fillLight.color.setHex(0x9bc2ee);
      fillLight.intensity = 0.30;
      terrainUniforms.uXrayTint.value = 0.0;
      terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 0.0;
      grassUniforms.uThermal.value = 0.0;
      waterMat.envMapIntensity = 1.30;
      bloomPass.strength = 0.10;
      bloomPass.threshold = 1.28;
      renderer.toneMappingExposure = 0.94;
      partMat.color.setHex(0xfff0c7);
      partMat.opacity = 0.42;
      elVig.style.opacity = '0.48';
    }}

    // Animate wind grass, water ripples & particles
    grassUniforms.uTime.value = t;
    waterNormal.offset.set(t * 0.045, t * 0.031);

    // Subtle organic hero motion (breathing, sprint pitch, overheat exhaustion heave, alert pose)
    const breatheSpeed = beat.heartbeat ? 5.6 : (mode === 'thermal_ir' ? 3.2 : 1.7);
    const breatheAmp = mode === 'thermal_ir' ? 0.022 : 0.012;
    heroRoot.scale.set(
      1.0 + Math.sin(t * breatheSpeed) * breatheAmp * 0.65,
      1.0 + Math.sin(t * breatheSpeed) * breatheAmp,
      1.0,
    );
    const crouchY = mode === 'thermal_ir' && beat.shot === 'thermal_high' ? -0.055 : 0.0;
    const baseYaw = THREE.MathUtils.degToRad(P.hero_yaw_deg || 40);
    const swayYaw = mode === 'crisis' ? Math.sin(t * 1.4) * 0.06 : Math.sin(t * 0.45) * 0.03;
    heroRoot.position.y = terrainHeight(0, 0) + crouchY;
    heroRoot.rotation.y = baseYaw + swayYaw;
    heroRoot.rotation.x = beat.shot === 'macro_chest' ? 0.035 * Math.sin(bp * Math.PI) : 0.0;

    // X-Ray shader & pulsing heart + flowing oxygen spheres
    if (mode === 'xray_cutaway') {{
      xrayUniforms.uTime.value = t;
      const bpm = beat.heartbeat ? 3.8 : 1.9; // rapid lub-dub visual cadence
      const phase = (t * bpm) % 1.0;
      const lub = Math.exp(-Math.pow((phase - 0.14) / 0.06, 2));
      const dub = 0.65 * Math.exp(-Math.pow((phase - 0.34) / 0.055, 2));
      const beatPulse = lub + dub;
      heartAnchor.scale.setScalar(1.0 + 0.22 * beatPulse);
      heartMat.emissiveIntensity = 1.05 + 1.15 * beatPulse;
      heartLight.intensity = 1.6 + 1.8 * beatPulse;

      for (let i = 0; i < O2_COUNT; i++) {{
        const u = ((i / O2_COUNT) + t * (beat.heartbeat ? 0.48 : 0.26)) % 1.0;
        const p = o2Curve.getPointAt(u);
        const radJitter = 0.03 * Math.sin(i * 4.7 + t * 4.0);
        dummy.position.set(p.x + radJitter, p.y + 0.02 * Math.cos(i * 3.1 + t * 3.2), p.z);
        const sc = 0.72 + 0.55 * (0.5 + 0.5 * Math.sin(t * 6.0 + i * 0.8));
        dummy.scale.setScalar(sc);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        o2Inst.setMatrixAt(i, dummy.matrix);
      }}
      o2Inst.instanceMatrix.needsUpdate = true;
    }}

    // Thermal IR shader & rising heat wisps
    if (mode === 'thermal_ir') {{
      thermalUniforms.uTime.value = t;
      thermalUniforms.uHeatLevel.value = beat.shot === 'thermal_high' ? 0.88 : lerp(0.80, 0.90, bp);
      heatTrail.material.opacity = 0.48 + 0.22 * Math.sin(t * 4.0);
      const hp = heatGeo.attributes.position;
      for (let i = 0; i < HEAT_COUNT; i++) {{
        const sx = heatSeed[i * 3 + 0];
        const life = (heatSeed[i * 3 + 1] + t * 0.55) % 1.0;
        const sz = heatSeed[i * 3 + 2];
        hp.setXYZ(
          i,
          sx + Math.sin(t * 2.8 + i) * 0.14 * life,
          HS.y * 0.52 + life * 1.45,
          sz + Math.cos(t * 2.2 + i * 0.7) * 0.10 * life,
        );
      }}
      hp.needsUpdate = true;
    }}

    // Crisis mode: approaching lions + expanding 3D seismic/threat rings
    if (mode === 'crisis') {{
      const approach = easeInOutCubic(bp);
      for (const pr of predators) {{
        const px = lerp(pr.baseX, pr.endX, approach);
        const pz = lerp(pr.baseZ, pr.endZ, approach);
        const strideBob = Math.abs(Math.sin(t * 4.2 + pr.side)) * 0.045;
        pr.obj.position.set(px, terrainHeight(px, pz) + strideBob, pz);
        // Face hero at origin
        pr.obj.rotation.y = Math.atan2(-px, -pz);
      }}
      for (const sr of seismicRings) {{
        const u = (t * 0.58 + sr.phase) % 1.0;
        const sc = 0.7 + u * 5.2;
        sr.mesh.scale.set(sc, 1, sc);
        sr.mat.opacity = Math.pow(1.0 - u, 1.5) * 0.72;
      }}
    }}

    // Atmospheric drifting particles
    const pp = partGeo.attributes.position;
    for (let i = 0; i < PART_COUNT; i++) {{
      const bx = partSeed[i * 3 + 0], by = partSeed[i * 3 + 1], bz = partSeed[i * 3 + 2];
      pp.setXYZ(
        i,
        bx + Math.sin(t * 0.42 + i) * 0.65,
        by + Math.sin(t * 0.31 + i * 1.3) * 0.25,
        bz + Math.cos(t * 0.38 + i * 0.9) * 0.55,
      );
    }}
    pp.needsUpdate = true;

    // Camera choreography (smooth cubic sweep + subtle alive drift + heartbeat punch)
    const sh = SHOTS[beat.shot] || SHOTS.wide_hero;
    const sp = easeInOutCubic(bp);
    const az = lerp(sh.az0, sh.az1, sp) + Math.sin(t * 0.45) * 0.015;
    const el = lerp(sh.el0, sh.el1, sp) + Math.cos(t * 0.38) * 0.008;
    const hbShake = beat.heartbeat ? Math.exp(-((t * 3.8) % 1.0) * 14.0) * 0.06 : 0.0;
    const dist = lerp(sh.d0, sh.d1, sp) - hbShake;
    const target = new THREE.Vector3(sh.tx, sh.ty, sh.tz);
    camera.position.set(
      target.x + Math.sin(az) * Math.cos(el) * dist,
      target.y + Math.sin(el) * dist,
      target.z + Math.cos(az) * Math.cos(el) * dist,
    );
    // Keep camera safely above terrain
    const camGround = terrainHeight(camera.position.x, camera.position.z) + 0.35;
    if (camera.position.y < camGround) camera.position.y = camGround;
    camera.lookAt(target);

    // HUD updates: FLIR reticle, diagnostic micro-label, slim metric badge, captions
    elFlirFrame.style.opacity = mode === 'thermal_ir' ? '0.92' : '0';
    elFlirBar.style.opacity = mode === 'thermal_ir' ? '0.92' : '0';

    if (beat.tag) {{
      elTagText.textContent = beat.tag;
      const dotCol = mode === 'xray_cutaway' ? '#38f2ff' : (mode === 'thermal_ir' ? '#ff8b2e' : '#ff3b5c');
      elTagDot.style.background = dotCol;
      elTagDot.style.boxShadow = `0 0 14px ${{dotCol}}`;
      elTag.style.opacity = String(smoothstep(0.05, 0.25, bt));
    }} else {{
      elTag.style.opacity = '0';
    }}

    if (beat.badge) {{
      const b = beat.badge;
      elBLabel.textContent = b.label || '';
      elBVal.textContent = b.value || '';
      elBVal.style.color = b.accent || '#ffffff';
      elBadge.style.borderColor = `${{b.accent || '#ffffff'}}66`;
      const showThermo = b.kind === 'thermo';
      elThermoSvg.style.display = showThermo ? 'block' : 'none';
      if (showThermo) {{
        const fill = clamp((b.fill ?? 0.9) * (0.65 + 0.35 * smoothstep(0.0, 0.7, bt)), 0.15, 0.96);
        const hPx = Math.round(fill * 50);
        elThermoFill.setAttribute('y', String(60 - hPx));
        elThermoFill.setAttribute('height', String(hPx));
      }}
      const enter = easeOutBack(clamp(bt / 0.32, 0, 1));
      const exitFade = (bi === beats.length - 1) ? 1.0 : (1.0 - smoothstep(bdur - 0.18, bdur, bt));
      const isRevealLate = b.kind === 'reveal' ? smoothstep(bdur * 0.56, bdur * 0.68, bt) : 1.0;
      elBadge.style.opacity = (smoothstep(0.02, 0.18, bt) * exitFade * isRevealLate).toFixed(3);
      elBadge.style.transform = `scale(${{(0.84 + 0.16 * enter).toFixed(4)}})`;
    }} else {{
      elBadge.style.opacity = '0';
    }}

    updateCaptions(t);
    composer.render();
  }};

  await window.__seek(0.25);
  window.__ready = true;
}} catch (e) {{
  window.__error = String(e && e.stack || e);
}}
</script>
</body>
</html>
"""


def run_webgl(
    html_path: Path,
    duration: float,
    probe: bool = False,
    audio_path: Path | None = None,
    out_mp4: Path | None = None,
    qa_jpg: Path | None = None,
    fps: int = 30,
    probe_frames: int = 8,
) -> None:
    node_bin = str(NODE22) if NODE22.exists() else "node"
    cmd = [
        "flock",
        "/tmp/webgl_gpu.lock",
        node_bin,
        str(RENDER_WEBGL),
        "--html", str(html_path),
        "--root", str(BASE),
        "--duration", f"{duration:.3f}",
        "--fps", str(fps),
    ]
    if probe:
        cmd += ["--probe", "--probe-frames", str(probe_frames)]
    else:
        if not out_mp4:
            raise ValueError("out_mp4 required when probe=False")
        cmd += ["--out", str(out_mp4)]
        if audio_path and audio_path.exists():
            cmd += ["--audio", str(audio_path)]
    if qa_jpg:
        cmd += ["--qa", str(qa_jpg)]

    env = os.environ.copy()
    if NODE22.exists():
        env["PATH"] = f"{NODE22.parent}:{env.get('PATH', '')}"
    print("[RUN]", " ".join(cmd))
    subprocess.run(cmd, env=env, check=True)


def render_animal_3d_build(
    spec_raw: dict[str, Any],
    out_dir: Path | None = None,
    probe: bool = False,
    skip_tts: bool = False,
    fps: int = 30,
) -> Path:
    spec = resolve_spec(spec_raw)
    if out_dir is None:
        out_dir = BASE / "out" / spec["id"]
    out_dir = out_dir.resolve()
    # render_webgl.mjs serves from BASE and rejects paths outside BASE with 403
    if not str(out_dir).startswith(str(BASE.resolve())):
        raise ValueError(f"Output dir must live inside {BASE} for local WebGL serving: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    metas, starts, ends, total_dur = synthesize_or_estimate_audio(spec, out_dir, skip_tts=skip_tts)
    caption_chunks = build_caption_chunks(metas, starts, max_words=3)

    html_path = out_dir / "index.html"
    html_path.write_text(
        build_scene_html(spec, starts, ends, total_dur, caption_chunks),
        encoding="utf-8",
    )
    (out_dir / "spec.json").write_text(json.dumps(spec_raw, indent=2), encoding="utf-8")
    (out_dir / "caption.txt").write_text(spec.get("caption", "").strip() + "\n", encoding="utf-8")
    (out_dir / "meta.json").write_text(
        json.dumps(
            {
                "id": spec["id"],
                "title": spec.get("title", spec["id"]),
                "format": spec.get("format", "animal_3d_build"),
                "species": spec["species"],
                "duration": total_dur,
                "fps": fps,
                "beats": len(spec["beats"]),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    qa_jpg = out_dir / "qa_strip.jpg"
    if probe:
        # Spread 8 probe timestamps to guarantee EVERY shader mode appears in the contact strip
        run_webgl(html_path, total_dur, probe=True, qa_jpg=qa_jpg, fps=fps, probe_frames=8)
        return qa_jpg

    mix_wav = out_dir / "audio" / "mix.wav"
    print(f"[AUDIO] Building two-pass -14 LUFS mix -> {mix_wav} ({total_dur:.2f}s)")
    build_two_pass_audio_mix(spec, metas, starts, ends, total_dur, mix_wav)
    stats = measure_lufs(mix_wav)
    print(f"[AUDIO] Measured LUFS: I={stats.get('input_i')} TP={stats.get('input_tp')} LRA={stats.get('input_lra')}")

    out_mp4 = out_dir / "final_reel.mp4"
    run_webgl(html_path, total_dur, probe=False, audio_path=mix_wav, out_mp4=out_mp4, qa_jpg=qa_jpg, fps=fps)
    return out_mp4


def main() -> None:
    ap = argparse.ArgumentParser(description="Real-3D WebGL2 Animal Build-and-Fail Engine")
    ap.add_argument("--script", type=Path, default=None, help="JSON spec file path")
    ap.add_argument("--flagship", action="store_true", help="Render built-in animal_01_cheetah_overheat")
    ap.add_argument("--out", type=Path, default=None, help="Output dir inside BASE/out/")
    ap.add_argument("--probe", action="store_true", help="Fast 8-frame GPU contact sheet probe")
    ap.add_argument("--render", action="store_true", help="Full 1080x1920 @ 30fps render + audio mix")
    ap.add_argument("--no-tts", action="store_true", help="Skip Kokoro TTS (probe timing estimate only)")
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args()

    if args.script:
        spec = json.loads(args.script.read_text(encoding="utf-8"))
    elif args.flagship or True:
        spec = FLAGSHIP_SPEC

    do_probe = args.probe or not args.render
    res = render_animal_3d_build(
        spec,
        out_dir=args.out,
        probe=do_probe,
        skip_tts=args.no_tts and do_probe,
        fps=args.fps,
    )
    print(f"[DONE] Output -> {res}")


if __name__ == "__main__":
    main()
