#!/usr/bin/env python3
"""Real-3D WebGL2 Animal & Science "Build-and-Fail" Engine v2 (format: animal_3d_build).

Upgraded to full @tuskanderrore living motion, 20-26 hard cuts, macro anatomy setpieces,
expressive female storytelling VO, and action-synced -14 LUFS foley/score:
  - 18-bone procedural THREE.SkinnedMesh quadruped rig (assets/three/quadruped_rig.js)
  - Live-rigged hero (cheetah / elephant) and stalking predators (lion + lioness)
  - 8 bespoke macro/action 3D setpieces across 22 beats:
      1. Turn-1 pink clay gallop & wipeout with skid marks + dirt clods
      2. Macro 3D paw pad & locking black cleat claws carving dirt grooves
      3. X-Ray coiled golden spring spine + 23 FT ground caliper
      4. Front-to-back clay-to-PBR fur & tear-mark wipe + low 70 MPH tracking sprint
      5. Nostril airflow dive -> expanding 3D lungs & inflating 3x heart (250 BPM)
      6. Macro crimson muscle fibers & sweat-less fur heat-trap bounce slab
      7. Sunlit-to-dusk thermal gallop (visible savanna!) -> overheat stumble (105F)
      8. Tall-grass collapse panting -> moonlit stalking lions -> golden dawn escape
  - Clean @tuskanderrore typography: ZERO dark sci-fi HUD boxes, only crisp 2-3 word
    stroked captions + bold floating yellow callouts (70 MPH, 23 FT, 3x, 250 BPM, 105F)
  - Full backward compatibility for v1 specs & non-quadruped species
    (barn-owl, blue-shark, blue-ringed-octopus, australian-emu).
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
NODE22 = Path(os.environ.get("NODE_BIN", "node"))
RENDER_WEBGL = BASE / "render_webgl.mjs"
ANIMAL_AUDIO_V2 = BASE / "animal_audio_v2.py"
VENV_PY = BASE / ".venv" / "bin" / "python"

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
        "rigged_quadruped": True,
        "hero_length": 2.30,
        "hero_yaw_deg": 90,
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
        "rigged_quadruped": True,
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
        "rigged_quadruped": False,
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
        "rigged_quadruped": False,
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
        "rigged_quadruped": False,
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
        "rigged_quadruped": False,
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
    "version": 2,
    "format": "animal_3d_build",
    "species": "cheetah",
    "title": "Build for 70 MPH, But Zero Grip Wrecks Turn One",
    "on_screen_hook": "70 MPH BUILD",
    "visual_hook": (
        "3D clay predator prototype launches into 70 MPH sprint, skids into dirt on "
        "turn one, then gets cleat claws, spring spine, and 3x heart before overheating at 105F."
    ),
    "loop_back": True,
    "cta_keyword": "CHEETAH",
    "voice": "af_heart",
    "rate": "+10%",
    "caption": (
        "Build an animal for 70 mph, but zero grip wrecks turn one. Here is every "
        "biomechanical trade-off from cleat claws and a spring spine to the 105F "
        "savanna overheat that forces a 20 minute shutdown when lions arrive.\n\n"
        "Built locally with open-source 3D shaders and CC0 foley. Comment CHEETAH for the breakdown.\n\n"
        "#science #wildlife #cheetah #biomechanics #3danimation"
    ),
    "beats": [
        {"id": "b01_hook_build", "mode": "clay_proto", "action": "slip_wipeout", "shot": "wide_hero_low", "callout": "70 MPH", "voiceover": "Build for 70 mph, but zero grip wrecks turn one."},
        {"id": "b02_wipeout_crash", "mode": "clay_proto", "action": "slip_wipeout", "shot": "dutch_skid_close", "callout": None, "voiceover": "Smooth paws slide straight into dirt."},
        {"id": "b03_cleat_claws", "mode": "macro_paw", "action": "cleat_claws_macro", "shot": "macro_paw_ground", "callout": None, "voiceover": "So you lock blunt claws like cleats."},
        {"id": "b04_paw_pads", "mode": "macro_paw", "action": "cleat_claws_macro", "shot": "macro_pad_tread", "callout": None, "voiceover": "Grooved pads bite sand like tire treads."},
        {"id": "b05_spine_spring", "mode": "xray_spine", "action": "spine_spring_caliper", "shot": "xray_side_profile", "callout": "23 FT", "voiceover": "Still slow. Hinge the spine like a spring."},
        {"id": "b06_stride_reach", "mode": "xray_spine", "action": "spine_spring_caliper", "shot": "xray_wide_stride", "callout": "23 FT", "voiceover": "Each coil throws it 23 feet through air."},
        {"id": "b07_fur_tearmarks", "mode": "natural_pbr", "action": "fur_tearmarks_morph", "shot": "orbit_face_pbr", "callout": None, "voiceover": "Add spotted fur and tear marks against glare."},
        {"id": "b08_sprint_launch", "mode": "sprint_track", "action": "sprint_70mph_track", "shot": "chase_low_side", "callout": "3.0 SEC", "voiceover": "Zero to sixty in three seconds. Supercar fast."},
        {"id": "b09_sprint_catch", "mode": "sprint_track", "action": "sprint_70mph_track", "shot": "tracking_orbit_front", "callout": "70 MPH", "voiceover": "It owns the sprint. Until oxygen runs dry."},
        {"id": "b10_nostrils_lungs", "mode": "xray_heart", "action": "nostril_lungs_dive", "shot": "snout_push_xray", "callout": None, "voiceover": "So you flare wide nostrils into massive lungs."},
        {"id": "b11_heart_3x", "mode": "xray_heart", "action": "heart_3x_inflate", "shot": "xray_chest_macro", "callout": "3×", "voiceover": "Then pack a heart three times normal size."},
        {"id": "b12_bpm_250", "mode": "xray_heart", "action": "heart_3x_inflate", "shot": "xray_heart_tight", "callout": "250 BPM", "voiceover": "At full speed it slams 250 beats a minute."},
        {"id": "b13_muscle_heat", "mode": "macro_fur_heat", "action": "muscle_heat_micro", "shot": "macro_shoulder_skin", "callout": None, "voiceover": "Burning fuel that fast cooks every muscle."},
        {"id": "b14_no_sweat_trap", "mode": "macro_fur_heat", "action": "sweatless_fur_trap", "shot": "macro_fur_pores", "callout": None, "voiceover": "Thick fur traps it. Zero sweat glands anywhere."},
        {"id": "b15_thermal_105", "mode": "thermal_ir", "action": "thermal_gallop_105f", "shot": "flir_side_track", "callout": "105°F", "voiceover": "Thirty seconds in, core heat hits 105 degrees."},
        {"id": "b16_stumble_buckle", "mode": "thermal_ir", "action": "stumble_buckle", "shot": "flir_low_front", "callout": None, "voiceover": "One step more fries its brain. Legs buckle."},
        {"id": "b17_collapse_grass", "mode": "collapse_pant", "action": "grass_collapse_pant", "shot": "grass_level_close", "callout": "20 MIN", "voiceover": "So you force a shutdown in tall grass."},
        {"id": "b18_recovery_window", "mode": "collapse_pant", "action": "grass_collapse_pant", "shot": "close_panting_jaw", "callout": "20 MIN", "voiceover": "Twenty minutes panting before it can even eat."},
        {"id": "b19_lions_stalk", "mode": "crisis", "action": "lions_stalk_cut", "shot": "crisis_low_predator", "callout": None, "voiceover": "Until lions smell the kill. Heavy jaws close in."},
        {"id": "b20_ears_pin", "mode": "crisis", "action": "cheetah_ears_pin", "shot": "tight_eye_react", "callout": "0% STAMINA", "voiceover": "Tank empty. Claws built for grip, not fighting."},
        {"id": "b21_abandon_flee", "mode": "crisis", "action": "scramble_abandon_flee", "shot": "whip_chase_flee", "callout": None, "voiceover": "So it leaves dinner behind just to survive."},
        {"id": "b22_dawn_reveal", "mode": "reveal_hero", "action": "dawn_reveal", "shot": "hero_dawn_orbit", "callout": "CHEETAH", "voiceover": "You just built a cheetah. Too bad, someone beat you to it."},
    ],
}


def resolve_spec(spec: dict[str, Any]) -> dict[str, Any]:
    out = json.loads(json.dumps(spec))
    sp_name = out.get("species", "cheetah")
    preset = SPECIES_PRESETS.get(sp_name)
    if not preset:
        raise ValueError(f"Unknown species '{sp_name}'. Available: {sorted(SPECIES_PRESETS)}")
    out["preset"] = preset
    out.setdefault("voice", "af_heart" if out.get("version") == 2 else "am_michael")
    out.setdefault("rate", "+10%" if out.get("version") == 2 else "+9%")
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
        for b in beats:
            vo = str(b["voiceover"]).strip()
            tokens = vo.split()
            dur = max(1.8 if spec.get("version") == 2 else 3.6, len(tokens) / 3.4 + 0.35)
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
    cursor = 0.12 if spec.get("version") == 2 else 0.22
    for i, (b, meta) in enumerate(zip(beats, metas)):
        starts.append(round(cursor, 4))
        gap = 0.14 if spec.get("version") == 2 else (
            0.28 if b.get("mode") in ("xray_cutaway", "thermal_ir", "crisis") else 0.18
        )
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
    starts: list[float] | None = None,
    max_words: int = 3,
) -> list[dict[str, Any]]:
    """Build crisp 2-3 word @tuskanderrore caption chunks from either beat-relative or absolute word lists."""
    chunks: list[dict[str, Any]] = []
    if starts is None:
        starts = [0.0] * len(metas)
    for meta, st in zip(metas, starts):
        words = meta.get("words") or []
        if not words:
            continue
        buf: list[dict[str, Any]] = []
        for idx, w in enumerate(words):
            tok = str(w.get("text") if "text" in w else w.get("word", "")).strip()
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
            if len(buf) >= max_words or (punct_break and len(buf) >= 2) or (next_gap > 0.24 and len(buf) >= 1):
                chunks.append({
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                    "words": buf,
                })
                buf = []
        if buf:
            if len(buf) == 1 and chunks and (buf[0]["start"] - chunks[-1]["end"]) < 0.24 and len(chunks[-1]["words"]) <= 2:
                chunks[-1]["words"].extend(buf)
                chunks[-1]["end"] = buf[-1]["end"]
            else:
                chunks.append({
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                    "words": buf,
                })
    for i in range(len(chunks) - 1):
        if chunks[i + 1]["start"] - chunks[i]["end"] < 0.14:
            chunks[i]["end"] = chunks[i + 1]["start"]
        else:
            chunks[i]["end"] = min(chunks[i + 1]["start"] - 0.02, chunks[i]["end"] + 0.12)
    return chunks


SCENE_HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>__SPEC_ID__</title>
<style>
@font-face { font-family: "Satoshi"; src: url("/assets/fonts/Satoshi-Variable.ttf") format("truetype"); font-weight: 300 900; }
@font-face { font-family: "Clash Display"; src: url("/assets/fonts/ClashDisplay-Variable.ttf") format("truetype"); font-weight: 200 700; }
@font-face { font-family: "JetBrains Mono"; src: url("/assets/fonts/JetBrainsMono-Variable.ttf") format("truetype"); font-weight: 300 800; }

* { margin: 0; padding: 0; box-sizing: border-box; }
html, body {
  width: __VIEW_W__px;
  height: __VIEW_H__px;
  overflow: hidden;
  background: #05080f;
  font-family: "Satoshi", sans-serif;
  -webkit-font-smoothing: antialiased;
}
canvas#gl {
  position: absolute;
  inset: 0;
  width: __VIEW_W__px;
  height: __VIEW_H__px;
  display: block;
}
#hud {
  position: absolute;
  left: 0;
  top: 0;
  width: 1080px;
  height: 1920px;
  transform-origin: top left;
  transform: scale(__HUD_SCALE__);
  pointer-events: none;
  overflow: hidden;
}

/* Subtle cinematic edge vignette only */
#vignette {
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse at 50% 44%, rgba(0,0,0,0) 56%, rgba(2,6,14,0.36) 100%);
  opacity: 0.45;
}

/* Legacy v1 diagnostic UI (permanently hidden when CFG.version >= 2!) */
#flir-frame {
  position: absolute;
  inset: 90px 58px 250px 58px;
  opacity: 0;
}
#flir-frame .c {
  position: absolute;
  width: 44px;
  height: 44px;
  border-color: rgba(255, 166, 61, 0.78);
  border-style: solid;
  border-width: 0;
}
#flir-frame .tl { top: 0; left: 0; border-top-width: 3px; border-left-width: 3px; }
#flir-frame .tr { top: 0; right: 0; border-top-width: 3px; border-right-width: 3px; }
#flir-frame .bl { bottom: 0; left: 0; border-bottom-width: 3px; border-left-width: 3px; }
#flir-frame .br { bottom: 0; right: 0; border-bottom-width: 3px; border-right-width: 3px; }
#mode-tag {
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
}
#mode-tag .dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: #38f2ff;
  box-shadow: 0 0 14px #38f2ff;
}
#badge {
  position: absolute;
  top: 102px;
  right: 60px;
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 14px 24px;
  border-radius: 16px;
  background: rgba(8, 12, 20, 0.72);
  border: 1.5px solid rgba(255,255,255,0.28);
  opacity: 0;
}
#badge .btext { display: flex; flex-direction: column; align-items: flex-end; }
#badge .blabel { font: 700 18px/1 "JetBrains Mono", monospace; color: rgba(235,242,250,0.82); margin-bottom: 6px; }
#badge .bval { font: 800 54px/0.95 "Clash Display", "Satoshi", sans-serif; color: #fff; }
#flir-bar {
  position: absolute;
  right: 62px;
  top: 410px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  opacity: 0;
}
#flir-bar .grad {
  width: 14px;
  height: 220px;
  border-radius: 99px;
  border: 1px solid rgba(255,255,255,0.45);
  background: linear-gradient(to bottom, #fffcd0 0%, #ffd21f 20%, #fa5c0d 45%, #c2146b 72%, #420880 90%, #0a0328 100%);
}
#flir-bar span { font: 700 17px/1 "JetBrains Mono", monospace; color: #ffe9c7; }

/* @tuskanderrore signature v2 floating yellow callout (ZERO boxes!) */
#callout {
  position: absolute;
  left: 50%;
  top: 15.5%;
  transform: translate(-50%, -50%) scale(0.9);
  width: 980px;
  text-align: center;
  font: 700 124px/0.95 "Clash Display", "Satoshi", sans-serif;
  letter-spacing: -0.025em;
  color: #ffd65a;
  -webkit-text-stroke: 16px #090b10;
  paint-order: stroke fill;
  filter: drop-shadow(0 14px 26px rgba(0,0,0,0.68));
  font-variant-numeric: tabular-nums;
  opacity: 0;
}
#callout.compact {
  font-size: 98px;
  -webkit-text-stroke: 14px #090b10;
}
#callout.red {
  color: #ff5964;
}

/* @tuskanderrore signature captions: 2-3 words, white bold, thick black stroke, centered ~72% down */
#caption-wrap {
  position: absolute;
  left: 50%;
  top: 72%;
  transform: translate(-50%, -50%);
  width: 960px;
  text-align: center;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: baseline;
  column-gap: 18px;
  row-gap: 4px;
}
#caption-wrap .w {
  display: inline-block;
  font: 900 68px/1.12 "Satoshi", sans-serif;
  color: #ffffff;
  letter-spacing: -0.015em;
  -webkit-text-stroke: 13px #090b10;
  paint-order: stroke fill;
  filter: drop-shadow(0 8px 16px rgba(0,0,0,0.68));
  transform-origin: center bottom;
}
#caption-wrap .w.active {
  color: #ffd65a;
}

/* Quick subtle cut flash on major shader transitions */
#mode-flash {
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 50% 45%, rgba(255,255,255,0.65), rgba(140,235,255,0.0) 68%);
  opacity: 0;
  mix-blend-mode: screen;
}
</style>
<script type="importmap">
{ "imports": { "three": "/assets/three/three.module.js", "three/addons/": "/assets/three/jsm/" } }
</script>
</head>
<body>
<div id="hud">
  <div id="vignette"></div>
  <div id="flir-frame">
    <div class="c tl"></div><div class="c tr"></div>
    <div class="c bl"></div><div class="c br"></div>
  </div>
  <div id="flir-bar"><span>105°</span><div class="grad"></div><span>78°</span></div>
  <div id="mode-tag"><span class="dot"></span><span id="mode-tag-text"></span></div>
  <div id="badge"><div class="btext"><div class="blabel" id="badge-label"></div><div class="bval" id="badge-val"></div></div></div>
  <div id="callout"></div>
  <div id="caption-wrap"></div>
  <div id="mode-flash"></div>
</div>
<script type="module">
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import {
  rigQuadruped,
  updateQuadrupedPose,
  createSkinnedShaderMaterial,
  applyMaterialToRig,
  getBoneWorldMatrix,
} from '/assets/three/quadruped_rig.js';

const CFG = __CFG_JSON__;
const P = CFG.preset;
const V2 = (CFG.version || 1) >= 2;
const CUES = CFG.cues || {};
const W = __VIEW_W__, H = __VIEW_H__;

// Permanently hide all dark sci-fi HUD boxes in v2!
if (V2) {
  for (const id of ['flir-frame', 'flir-bar', 'mode-tag', 'badge']) {
    const el = document.getElementById(id);
    if (el) el.style.display = 'none';
  }
}

const smoothstep = (e0, e1, x) => {
  const t = Math.max(0, Math.min(1, (x - e0) / (e1 - e0 || 1e-6)));
  return t * t * (3 - 2 * t);
};
const easeInOutCubic = (x) => {
  const t = Math.max(0, Math.min(1, x));
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
};
const easeOutBack = (x) => {
  const t = Math.max(0, Math.min(1, x));
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};
const lerp = (a, b, k) => a + (b - a) * k;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

function mulberry32(seed) {
  let a = seed >>> 0;
  return function() {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

// Savanna terrain (flat hero pad, recessed pond basin, rolling Serengeti hills)
const POND_CX = 4.6, POND_CZ = -8.4, POND_RX = 3.8, POND_RZ = 2.9;
const WATER_Y = -0.18;
function pondDist(x, z) {
  const dx = (x - POND_CX) / POND_RX;
  const dz = (z - POND_CZ) / POND_RZ;
  const warp = 0.05 * Math.sin(x * 0.65 + z * 0.45);
  return Math.sqrt(dx * dx + dz * dz) + warp;
}
function terrainHeight(x, z) {
  const r = Math.hypot(x, z);
  const pd = pondDist(x, z);
  const stageMask = smoothstep(4.5, 13.0, r) * smoothstep(1.15, 2.05, pd);
  const hills = stageMask * (
    0.62 * Math.sin(x * 0.085 + 0.4) * Math.cos(z * 0.075 - 0.3) +
    0.34 * Math.sin(x * 0.17 - z * 0.13) +
    0.16 * Math.cos(x * 0.31 + z * 0.25)
  );
  const rimLift = smoothstep(24, 56, r) * 3.8 * (0.75 + 0.25 * Math.sin(Math.atan2(z, x) * 3.0 + 1.1));
  const pondDip = (1.0 - smoothstep(0.62, 1.32, pd)) * 0.68;
  return hills + rimLift - pondDip;
}

function makeWaterNormalTexture(size = 256) {
  const h = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    const v = (y / size) * Math.PI * 2;
    for (let x = 0; x < size; x++) {
      const u = (x / size) * Math.PI * 2;
      h[y * size + x] =
        0.45 * Math.sin(u * 4 + v * 2) +
        0.30 * Math.cos(u * 3 - v * 5) +
        0.18 * Math.sin(u * 9 + v * 7) +
        0.10 * Math.cos(u * 13 - v * 11);
    }
  }
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const ctx = c.getContext('2d');
  const img = ctx.createImageData(size, size);
  const strength = 2.6;
  for (let y = 0; y < size; y++) {
    const ym = (y - 1 + size) % size, yp = (y + 1) % size;
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size, xp = (x + 1) % size;
      const dx = (h[y * size + xp] - h[y * size + xm]) * strength;
      const dy = (h[yp * size + x] - h[ym * size + x]) * strength;
      const inv = 1.0 / Math.hypot(dx, dy, 1.0);
      const i = (y * size + x) * 4;
      img.data[i] = Math.round((dx * inv * 0.5 + 0.5) * 255);
      img.data[i + 1] = Math.round((dy * inv * 0.5 + 0.5) * 255);
      img.data[i + 2] = Math.round((inv * 0.5 + 0.5) * 255);
      img.data[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3.5, 3.5);
  return tex;
}

function makeSoftDotTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
  g.addColorStop(0, 'rgba(255,255,255,1.0)');
  g.addColorStop(0.35, 'rgba(255,244,210,0.68)');
  g.addColorStop(1, 'rgba(255,244,210,0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

function makeChevronPadTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#1f1c1d';
  ctx.fillRect(0, 0, 256, 256);
  ctx.strokeStyle = '#0e0c0d';
  ctx.lineWidth = 10;
  for (let y = -40; y < 320; y += 34) {
    ctx.beginPath();
    ctx.moveTo(0, y + 32);
    ctx.lineTo(128, y);
    ctx.lineTo(256, y + 32);
    ctx.stroke();
  }
  ctx.strokeStyle = 'rgba(85,78,76,0.45)';
  ctx.lineWidth = 3;
  for (let y = -34; y < 320; y += 34) {
    ctx.beginPath();
    ctx.moveTo(0, y + 32);
    ctx.lineTo(128, y);
    ctx.lineTo(256, y + 32);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  return tex;
}

function makeMuscleTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#8b151e';
  ctx.fillRect(0, 0, 256, 256);
  for (let y = 0; y < 256; y += 8) {
    ctx.fillStyle = y % 16 === 0 ? 'rgba(235,68,52,0.52)' : 'rgba(92,10,16,0.45)';
    ctx.fillRect(0, y, 256, 4);
  }
  for (let x = 0; x < 256; x += 22) {
    ctx.fillStyle = 'rgba(255,215,190,0.12)';
    ctx.fillRect(x, 0, 2, 256);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 2);
  return tex;
}

function normalizeModelToLength(gltfScene, targetLength, baseYawRad = 0) {
  const wrapper = new THREE.Group();
  const inner = gltfScene;
  inner.rotation.y = baseYawRad;
  wrapper.add(inner);
  wrapper.updateMatrixWorld(true);
  const b0 = new THREE.Box3().setFromObject(inner);
  const s0 = b0.getSize(new THREE.Vector3());
  const longest = Math.max(s0.x, s0.y, s0.z) || 1;
  inner.scale.setScalar(targetLength / longest);
  wrapper.updateMatrixWorld(true);
  const b1 = new THREE.Box3().setFromObject(inner);
  const c1 = b1.getCenter(new THREE.Vector3());
  inner.position.set(-c1.x, -b1.min.y, -c1.z);
  wrapper.updateMatrixWorld(true);
  const b2 = new THREE.Box3().setFromObject(wrapper);
  const s2 = b2.getSize(new THREE.Vector3());
  const meshes = [];
  wrapper.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
      meshes.push(o);
    }
  });
  return { group: wrapper, size: s2, box: b2, meshes };
}

try {
  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    preserveDrawingBuffer: true,
    powerPreference: 'high-performance',
  });
  renderer.domElement.id = 'gl';
  renderer.setSize(W, H);
  renderer.setPixelRatio(1);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.04;
  document.body.insertBefore(renderer.domElement, document.body.firstChild);

  const gl = renderer.getContext();
  const dbg = gl.getExtension('WEBGL_debug_renderer_info');
  window.__glRenderer = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(44, W / H, 0.08, 180);

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  const bloomPass = new UnrealBloomPass(new THREE.Vector2(W, H), 0.18, 0.42, 0.92);
  composer.addPass(bloomPass);
  composer.addPass(new OutputPass());

  // HDRIs & PMREM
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

  const xrayBgCol = new THREE.Color(0x041224);
  const macroDarkBgCol = new THREE.Color(0x160a0d);
  const fogDayCol = new THREE.Color(0xb8cadb);
  const fogNightCol = new THREE.Color(0x0b162a);
  const fogDawnCol = new THREE.Color(0xe0a87f);
  const fogDuskCol = new THREE.Color(0x7c4558);
  const fogXrayCol = new THREE.Color(0x061526);
  scene.fog = new THREE.FogExp2(fogDayCol.getHex(), 0.0082);
  scene.background = hdrDay;
  scene.environment = envDay;

  // Starlit moonlit night sky dome for lion stalking crisis
  const nightSkyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms: { uTime: { value: 0.0 } },
    vertexShader: `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform float uTime;
      varying vec3 vDir;
      float hash(vec3 p) {
        p = fract(p * 0.3183099 + 0.1);
        p *= 17.0;
        return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
      }
      void main() {
        float h = clamp(vDir.y, 0.0, 1.0);
        vec3 col = mix(vec3(0.115, 0.165, 0.285), vec3(0.045, 0.090, 0.210), smoothstep(0.0, 0.28, h));
        col = mix(col, vec3(0.015, 0.032, 0.095), smoothstep(0.24, 0.85, h));
        vec3 moonDir = normalize(vec3(-0.30, 0.38, -0.87));
        float md = max(0.0, dot(normalize(vDir), moonDir));
        col += vec3(0.48, 0.62, 0.88) * pow(md, 14.0) * 0.36;
        col += vec3(0.82, 0.90, 1.00) * smoothstep(0.9985, 0.9993, md) * 0.88;
        if (h > 0.06) {
          float s = hash(floor(vDir * 240.0));
          if (s > 0.9965) {
            col += vec3(0.80, 0.88, 1.0) * (0.65 + 0.35 * sin(uTime * 2.5 + s * 200.0)) * smoothstep(0.06, 0.30, h) * 0.72;
          }
        }
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  const nightSkyDome = new THREE.Mesh(new THREE.SphereGeometry(125, 32, 24), nightSkyMat);
  nightSkyDome.visible = false;
  scene.add(nightSkyDome);

  // Lighting rig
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
  const rimLight = new THREE.DirectionalLight(0xffe1b0, 0.92);
  rimLight.position.set(-7.5, 5.2, -9.0);
  scene.add(rimLight);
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
  for (const t of [gDiff, gNor, gRough, mDiff, mNor, mRough]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 4;
  }
  gDiff.colorSpace = THREE.SRGBColorSpace;
  mDiff.colorSpace = THREE.SRGBColorSpace;
  gDiff.repeat.set(22, 22); gNor.repeat.set(22, 22); gRough.repeat.set(22, 22);
  mDiff.repeat.set(16, 16); mNor.repeat.set(16, 16); mRough.repeat.set(16, 16);

  // Terrain mesh with scrolling offset for 70 MPH sprint illusion!
  const TERRAIN_SZ = 128, TERRAIN_SEG = 128;
  const terrainGeo = new THREE.PlaneGeometry(TERRAIN_SZ, TERRAIN_SZ, TERRAIN_SEG, TERRAIN_SEG);
  terrainGeo.rotateX(-Math.PI / 2);
  const posAttr = terrainGeo.attributes.position;
  const mudWeights = new Float32Array(posAttr.count);
  const rngTerrain = mulberry32(4207);
  for (let i = 0; i < posAttr.count; i++) {
    const x = posAttr.getX(i), z = posAttr.getZ(i);
    posAttr.setY(i, terrainHeight(x, z));
    const pd = pondDist(x, z);
    const bankMud = 1.0 - smoothstep(0.82, 1.55, pd);
    const trail = Math.exp(-Math.pow(z * 0.42, 2)) * (1.0 - smoothstep(6.0, 26.0, Math.abs(x)));
    const dryPatch = smoothstep(0.28, 0.72, 0.5 + 0.5 * Math.sin(x * 0.23 + 0.8) * Math.cos(z * 0.19 - 0.5));
    mudWeights[i] = clamp(bankMud * 0.96 + trail * 0.48 + dryPatch * 0.28 + (rngTerrain() - 0.5) * 0.08, 0, 1);
  }
  terrainGeo.setAttribute('aMud', new THREE.BufferAttribute(mudWeights, 1));
  terrainGeo.computeVertexNormals();

  const terrainUniforms = {
    uMudDiff: { value: mDiff },
    uScrollX: { value: 0.0 },
    uThermalTint: { value: 0.0 },
    uXrayTint: { value: 0.0 },
  };
  const terrainMat = new THREE.MeshStandardMaterial({
    map: gDiff,
    normalMap: gNor,
    roughnessMap: gRough,
    roughness: 0.98,
    metalness: 0.0,
    envMapIntensity: 0.25,
    color: new THREE.Color(0xd9cf9d),
  });
  terrainMat.onBeforeCompile = (shader) => {
    shader.uniforms.uMudDiff = terrainUniforms.uMudDiff;
    shader.uniforms.uScrollX = terrainUniforms.uScrollX;
    shader.uniforms.uThermalTint = terrainUniforms.uThermalTint;
    shader.uniforms.uXrayTint = terrainUniforms.uXrayTint;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute float aMud;
        varying float vMud;
        varying vec3 vWorldPosT;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vMud = aMud;
        vWorldPosT = (modelMatrix * vec4(transformed, 1.0)).xyz;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform sampler2D uMudDiff;
        uniform float uScrollX;
        uniform float uThermalTint;
        uniform float uXrayTint;
        varying float vMud;
        varying vec3 vWorldPosT;`)
      .replace('#include <map_fragment>', `#ifdef USE_MAP
        vec2 scrollUv = vMapUv + vec2(uScrollX * 0.16, 0.0);
        vec4 sampledGrass = texture2D( map, scrollUv );
        vec2 mudUv = (vWorldPosT.xz + vec2(uScrollX, 0.0)) * 0.14;
        vec4 sampledMud = texture2D( uMudDiff, mudUv );
        vec3 grassCol = sampledGrass.rgb * vec3(1.12, 1.04, 0.78);
        vec3 mudCol = sampledMud.rgb * vec3(0.84, 0.72, 0.56);
        vec3 blended = mix(grassCol, mudCol, smoothstep(0.18, 0.82, vMud));
        float macroVar = 0.88 + 0.18 * sin((vWorldPosT.x + uScrollX) * 0.10 + vWorldPosT.z * 0.06);
        blended *= macroVar;
        float lumaT = dot(blended, vec3(0.299, 0.587, 0.114));
        vec3 irGround = mix(vec3(0.22, 0.09, 0.28), vec3(0.45, 0.18, 0.42), smoothstep(0.08, 0.58, lumaT));
        blended = mix(blended, irGround, uThermalTint);
        float gx = smoothstep(0.955, 0.99, abs(sin((vWorldPosT.x + uScrollX * 0.4) * 1.57)));
        float gz = smoothstep(0.955, 0.99, abs(sin(vWorldPosT.z * 1.57)));
        float gridLine = max(gx, gz) * (1.0 - smoothstep(4.5, 16.0, length(vWorldPosT.xz)));
        vec3 xrGround = mix(vec3(0.03, 0.08, 0.15), vec3(0.10, 0.65, 0.85), gridLine * 0.55);
        blended = mix(blended, xrGround, uXrayTint);
        diffuseColor *= vec4(blended, 1.0);
      #endif`);
  };
  const terrain = new THREE.Mesh(terrainGeo, terrainMat);
  terrain.receiveShadow = true;
  scene.add(terrain);

  // World group (water, grass, rocks, acacias) hidden cleanly during macro slab dioramas
  const worldPropsGroup = new THREE.Group();
  scene.add(worldPropsGroup);

  const waterNormal = makeWaterNormalTexture(256);
  const waterGeo = new THREE.CircleGeometry(1.0, 52);
  waterGeo.rotateX(-Math.PI / 2);
  waterGeo.scale(POND_RX * 1.06, 1, POND_RZ * 1.06);
  const waterMat = new THREE.MeshPhysicalMaterial({
    color: 0x0d3b4d, roughness: 0.06, metalness: 0.20, clearcoat: 1.0, clearcoatRoughness: 0.05,
    normalMap: waterNormal, normalScale: new THREE.Vector2(0.68, 0.68), envMapIntensity: 1.35,
    transparent: true, opacity: 0.94,
  });
  const water = new THREE.Mesh(waterGeo, waterMat);
  water.position.set(POND_CX, WATER_Y, POND_CZ);
  water.receiveShadow = true;
  worldPropsGroup.add(water);

  // Instanced wind-swaying savanna grass tufts
  const bladeVerts = [], bladeH = [];
  const bladeSpecs = [[0, 0, 0, 0.020, 0.52, 0.08], [-0.03, 0, 0.55, 0.017, 0.42, -0.06], [0.028, 0.01, -0.45, 0.018, 0.46, 0.05]];
  for (const [ox, oz, rotY, bw, bh, bend] of bladeSpecs) {
    const cs = Math.cos(rotY), sn = Math.sin(rotY);
    const pt = (lx, ly, lz) => [ox + lx * cs - lz * sn, ly, oz + lx * sn + lz * cs];
    const p0l = pt(-bw, 0, 0), p0r = pt(bw, 0, 0);
    const p1l = pt(-bw * 0.65, bh * 0.42, bend * 0.28), p1r = pt(bw * 0.65, bh * 0.42, bend * 0.28);
    const p2l = pt(-bw * 0.28, bh * 0.76, bend * 0.68), p2r = pt(bw * 0.28, bh * 0.76, bend * 0.68);
    const p3 = pt(0, bh, bend * 1.15);
    bladeVerts.push(...p0l, ...p0r, ...p1r, ...p0l, ...p1r, ...p1l);
    bladeH.push(0, 0, 0.42, 0, 0.42, 0.42);
    bladeVerts.push(...p1l, ...p1r, ...p2r, ...p1l, ...p2r, ...p2l);
    bladeH.push(0.42, 0.42, 0.76, 0.42, 0.76, 0.76);
    bladeVerts.push(...p2l, ...p2r, ...p3);
    bladeH.push(0.76, 0.76, 1.0);
  }
  const bladeGeo = new THREE.BufferGeometry();
  bladeGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bladeVerts), 3));
  bladeGeo.setAttribute('aTip', new THREE.BufferAttribute(new Float32Array(bladeH), 1));
  bladeGeo.computeVertexNormals();

  const grassUniforms = { uTime: { value: 0.0 }, uThermal: { value: 0.0 }, uXray: { value: 0.0 } };
  const grassMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.80, side: THREE.DoubleSide });
  grassMat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = grassUniforms.uTime;
    shader.uniforms.uThermal = grassUniforms.uThermal;
    shader.uniforms.uXray = grassUniforms.uXray;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute float aTip; uniform float uTime; varying float vTip;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vTip = aTip;
        vec4 instP = vec4(0.0);
        #ifdef USE_INSTANCING
          instP = instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0);
        #endif
        float gust = sin(uTime * 2.1 + instP.x * 0.55 + instP.z * 0.42) * 0.11 + sin(uTime * 3.3 + instP.z * 1.1) * 0.04;
        transformed.x += gust * aTip * aTip;
        transformed.z += gust * 0.55 * aTip * aTip;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform float uThermal; uniform float uXray; varying float vTip;`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        diffuseColor.rgb *= mix(0.45, 1.18, vTip);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.28, 0.12, 0.34) * mix(0.5, 1.2, vTip), uThermal);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.04, 0.16, 0.26) * mix(0.4, 1.1, vTip), uXray);`);
  };

  const GRASS_COUNT = 3400;
  const grassInst = new THREE.InstancedMesh(bladeGeo, grassMat, GRASS_COUNT);
  grassInst.receiveShadow = true;
  const rngG = mulberry32(9137);
  const dummy = new THREE.Object3D();
  const gCol = new THREE.Color();
  let placed = 0, tries = 0;
  while (placed < GRASS_COUNT && tries < 36000) {
    tries++;
    const ang = rngG() * Math.PI * 2;
    const rad = Math.pow(rngG(), 0.94) * 23.0;
    const x = Math.cos(ang) * rad, z = Math.sin(ang) * rad;
    if (rad < 2.25 || pondDist(x, z) < 1.08) continue;
    // Keep narrow front camera sightline clean so grass never slashes across hero's face
    if (z > 0.6 && z < 7.5 && Math.abs(x) < 1.6) continue;
    dummy.position.set(x, terrainHeight(x, z) - 0.03, z);
    dummy.rotation.set((rngG() - 0.5) * 0.16, rngG() * Math.PI * 2, (rngG() - 0.5) * 0.16);
    const scaleH = (rad < 5.0 ? 0.28 : 0.44) + rngG() * 0.56;
    const scaleW = 0.68 + rngG() * 0.36;
    dummy.scale.set(scaleW, scaleH, scaleW);
    dummy.updateMatrix();
    grassInst.setMatrixAt(placed, dummy.matrix);
    const dry = rngG();
    gCol.setRGB(lerp(0.44, 0.80, dry), lerp(0.50, 0.66, dry), lerp(0.18, 0.28, dry));
    grassInst.setColorAt(placed, gCol);
    placed++;
  }
  grassInst.count = placed;
  grassInst.instanceMatrix.needsUpdate = true;
  if (grassInst.instanceColor) grassInst.instanceColor.needsUpdate = true;
  worldPropsGroup.add(grassInst);

  // Tall grass hiding ring framing collapsed cheetah (with clean camera sightline pocket!)
  const TALL_GRASS_COUNT = 220;
  const tallGrassInst = new THREE.InstancedMesh(bladeGeo, grassMat, TALL_GRASS_COUNT);
  const rngTG = mulberry32(6041);
  let tgPlaced = 0, tgTries = 0;
  while (tgPlaced < TALL_GRASS_COUNT && tgTries < 2000) {
    tgTries++;
    const ang = rngTG() * Math.PI * 2;
    const rad = 1.15 + rngTG() * 1.95;
    const x = Math.cos(ang) * rad, z = Math.sin(ang) * rad;
    // Leave clean front-right corridor open toward camera so hero face & chest stay unobscured
    if (z > 0.35 && x > -0.9 && x < 2.2) continue;
    dummy.position.set(x, terrainHeight(x, z) - 0.04, z);
    dummy.rotation.set((rngTG() - 0.5) * 0.20, rngTG() * Math.PI * 2, (rngTG() - 0.5) * 0.20);
    const h = 0.78 + rngTG() * 0.58;
    dummy.scale.set(0.95 + rngTG() * 0.32, h, 0.95 + rngTG() * 0.32);
    dummy.updateMatrix();
    tallGrassInst.setMatrixAt(tgPlaced, dummy.matrix);
    const dry = rngTG();
    gCol.setRGB(lerp(0.48, 0.84, dry), lerp(0.52, 0.68, dry), lerp(0.20, 0.28, dry));
    tallGrassInst.setColorAt(tgPlaced, gCol);
    tgPlaced++;
  }
  tallGrassInst.count = tgPlaced;
  tallGrassInst.instanceMatrix.needsUpdate = true;
  if (tallGrassInst.instanceColor) tallGrassInst.instanceColor.needsUpdate = true;
  tallGrassInst.visible = false;
  worldPropsGroup.add(tallGrassInst);

  // Boulders
  const rockGeo = new THREE.DodecahedronGeometry(0.55, 2);
  const rPos = rockGeo.attributes.position;
  const rngR = mulberry32(301);
  for (let i = 0; i < rPos.count; i++) {
    const vx = rPos.getX(i), vy = rPos.getY(i), vz = rPos.getZ(i);
    const n = 0.82 + 0.28 * Math.sin(vx * 3.4 + vz * 2.9) + 0.12 * Math.cos(vy * 5.0);
    rPos.setXYZ(i, vx * n * 1.15, vy * n * 0.72, vz * n);
  }
  rockGeo.computeVertexNormals();
  const rockMat = new THREE.MeshStandardMaterial({ map: mDiff, normalMap: mNor, roughnessMap: mRough, color: 0x8d8372, roughness: 0.92 });
  for (const [rx, rz, rs] of [
    [2.4, -4.4, 0.55], [7.8, -5.2, 0.85], [6.1, -9.8, 0.72], [1.6, -8.2, 0.64],
    [-4.2, -5.4, 0.78], [-6.8, -9.0, 1.05], [9.4, -10.5, 1.15], [-9.2, -13.0, 1.3],
    [3.2, -12.8, 0.68], [-2.5, -10.4, 0.52], [-5.2, 4.5, 0.6], [6.4, -2.5, 0.45],
  ]) {
    const m = new THREE.Mesh(rockGeo, rockMat);
    m.scale.set(rs * (0.9 + rngR() * 0.4), rs * (0.65 + rngR() * 0.3), rs * (0.85 + rngR() * 0.4));
    m.position.set(rx, terrainHeight(rx, rz) + rs * 0.08, rz);
    m.rotation.set(rngR() * 0.2, rngR() * Math.PI * 2, rngR() * 0.2);
    m.castShadow = m.receiveShadow = true;
    worldPropsGroup.add(m);
  }

  // Scrolling speed-track savanna acacia lane for 70 MPH sprint!
  const gltfLoader = new GLTFLoader();
  const [heroGltf, treeGltf, skelGltf, heartGltf, lionGltf, lionessGltf] = await Promise.all([
    gltfLoader.loadAsync(`/assets/3d_cache/models/${P.model}`),
    gltfLoader.loadAsync('/assets/3d_cache/models/savanna-acacia-tree.glb'),
    P.skeleton ? gltfLoader.loadAsync(`/assets/3d_cache/models/${P.skeleton}`) : Promise.resolve(null),
    gltfLoader.loadAsync(`/assets/3d_cache/models/${P.heart}`),
    P.predators[0] ? gltfLoader.loadAsync(`/assets/3d_cache/models/${P.predators[0]}`) : Promise.resolve(null),
    P.predators[1] ? gltfLoader.loadAsync(`/assets/3d_cache/models/${P.predators[1]}`) : Promise.resolve(null),
  ]);

  const treeBaseBox = new THREE.Box3().setFromObject(treeGltf.scene);
  const treeBaseH = treeBaseBox.getSize(new THREE.Vector3()).y || 1;
  const treeMinY = treeBaseBox.min.y;
  const scrollingTrees = [];
  for (const [tx, tz, th, ry] of [
    [-12.0, -10.2, 8.2, 0.4], [-2.5, -13.8, 9.0, 1.9], [8.5, -11.4, 8.5, 2.7],
    [18.0, -14.8, 9.2, 0.9], [-22.0, -16.5, 9.8, 3.8], [26.0, -19.0, 10.2, 5.1],
    [-8.0, -21.5, 9.4, 1.2], [11.0, -23.0, 9.2, 4.4],
  ]) {
    const clone = treeGltf.scene.clone(true);
    const sc = th / treeBaseH;
    clone.scale.setScalar(sc);
    clone.rotation.y = ry;
    clone.position.set(tx, terrainHeight(tx, tz) - treeMinY * sc - 0.14, tz);
    clone.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } });
    worldPropsGroup.add(clone);
    scrollingTrees.push({ obj: clone, baseX: tx, baseZ: tz, sc });
  }

  // Hero container + 18-bone procedural SkinnedMesh rig!
  const heroRoot = new THREE.Group();
  heroRoot.rotation.y = THREE.MathUtils.degToRad(P.hero_yaw_deg || 90);
  scene.add(heroRoot);

  const heroNorm = normalizeModelToLength(heroGltf.scene, P.hero_length || 2.30, 0);
  const HS = heroNorm.size;
  const HBOX = heroNorm.box;
  let heroRig = null;
  let origHeroMats = [];
  let furMorphMats = [];
  const morphUniform = { value: 0.0 };

  // Store original PBR mats BEFORE rigging
  const rawOrigMats = heroNorm.meshes.map((m) => {
    const mat = m.material;
    if (mat && mat.map) mat.map.colorSpace = THREE.SRGBColorSpace;
    if (mat && 'envMapIntensity' in mat) mat.envMapIntensity = 1.15;
    return mat;
  });

  if (P.rigged_quadruped) {
    heroRig = rigQuadruped(heroNorm.group);
    heroRoot.add(heroRig.root);
    origHeroMats = heroRig.meshes.map((m) => {
      const mat = m.material;
      if (mat && mat.map) mat.map.colorSpace = THREE.SRGBColorSpace;
      if (mat && 'envMapIntensity' in mat) mat.envMapIntensity = 1.15;
      return mat;
    });
    // Cloned PBR materials with front-to-back clay -> spotted fur wipe shader (uMorphZ)!
    furMorphMats = origHeroMats.map((m) => {
      const cm = m.clone();
      cm.onBeforeCompile = (shader) => {
        shader.uniforms.uMorphZ = morphUniform;
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', `#include <common>
            varying float vRestZ;`)
          .replace('#include <begin_vertex>', `#include <begin_vertex>
            vRestZ = position.z;`);
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', `#include <common>
            uniform float uMorphZ;
            varying float vRestZ;`)
          .replace('#include <color_fragment>', `#include <color_fragment>
            float maskF = smoothstep(uMorphZ - 0.16, uMorphZ + 0.16, vRestZ);
            // Linear terracotta clay matching clayMat (avoids sRGB white washout!)
            vec3 clayCol = vec3(0.54, 0.24, 0.19);
            float band = exp(-pow((vRestZ - uMorphZ) * 16.0, 2.0));
            diffuseColor.rgb = mix(clayCol, diffuseColor.rgb, maskF) + vec3(0.95, 0.62, 0.16) * band * 0.42;`);
      };
      return cm;
    });
  } else {
    heroRoot.add(heroNorm.group);
    origHeroMats = rawOrigMats;
    furMorphMats = origHeroMats;
  }

  const heroNormalMap = origHeroMats[0]?.normalMap || null;
  const clayMat = new THREE.MeshPhysicalMaterial({
    color: 0xde9a88, roughness: 0.58, metalness: 0.0,
    sheen: 0.40, sheenRoughness: 0.62, sheenColor: 0xffd0bc,
    clearcoat: 0.08, clearcoatRoughness: 0.45,
    normalMap: heroNormalMap, normalScale: new THREE.Vector2(0.7, 0.7),
    envMapIntensity: 0.58,
  });

  // Skinned X-Ray & Thermal shaders (Three.js r169 verified!)
  const xrayShellMat = P.rigged_quadruped
    ? createSkinnedShaderMaterial({ preset: 'xray' })
    : new THREE.ShaderMaterial({
        uniforms: { uTime: { value: 0 }, uScanY: { value: 0.5 } },
        transparent: true, depthWrite: false, side: THREE.FrontSide,
        vertexShader: `varying vec3 vN, vV; void main() { vec4 wp = modelMatrix * vec4(position,1.0); vN = normalize(mat3(modelMatrix)*normal); vV = normalize(cameraPosition-wp.xyz); gl_Position = projectionMatrix*viewMatrix*wp; }`,
        fragmentShader: `varying vec3 vN, vV; void main() { float f = pow(1.0-abs(dot(normalize(vN),normalize(vV))),2.2); gl_FragColor = vec4(mix(vec3(0.03,0.25,0.46),vec3(0.18,0.92,1.0),f), clamp(0.08+0.72*f,0.0,0.82)); }`,
      });
  const thermalMat = P.rigged_quadruped
    ? createSkinnedShaderMaterial({ preset: 'thermal' })
    : new THREE.ShaderMaterial({
        uniforms: { uTime: { value: 0 }, uHeatLevel: { value: 0.9 } },
        vertexShader: `varying vec3 vP; void main() { vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
        fragmentShader: `varying vec3 vP; void main() { float h = clamp(0.45 + 0.45*vP.y, 0.0, 1.0); gl_FragColor = vec4(mix(vec3(0.3,0.05,0.5), vec3(1.0,0.85,0.15), h), 1.0); }`,
      });

  // Internal X-Ray anatomy group (skeleton, coiled golden spring spine, expanding lungs, 3x heart, O2 stream)
  const xrayGroup = new THREE.Group();
  xrayGroup.visible = false;
  heroRoot.add(xrayGroup);

  const spineSpringGroup = new THREE.Group();
  xrayGroup.add(spineSpringGroup);
  const coilMat = new THREE.MeshStandardMaterial({
    color: 0xffdf6b, emissive: 0xffa81f, emissiveIntensity: 1.35, roughness: 0.25, metalness: 0.55,
  });
  const vertGeo = new THREE.CylinderGeometry(0.045, 0.055, 0.09, 10);
  vertGeo.rotateX(Math.PI / 2);
  const vertebrae = [];
  for (let i = 0; i < 12; i++) {
    const v = new THREE.Mesh(vertGeo, coilMat);
    spineSpringGroup.add(v);
    vertebrae.push(v);
  }
  const springCoilGeo = new THREE.TorusGeometry(0.095, 0.018, 8, 20);
  const springCoils = [];
  for (let i = 0; i < 9; i++) {
    const ring = new THREE.Mesh(springCoilGeo, coilMat);
    ring.material = new THREE.MeshStandardMaterial({
      color: 0xffe46b, emissive: 0xff9a00, emissiveIntensity: 1.65, roughness: 0.2, metalness: 0.65,
    });
    spineSpringGroup.add(ring);
    springCoils.push(ring);
  }

  // Real 3D Skeleton centered on (0,0,0) so it tracks spineMid cleanly INSIDE translucent torso!
  let skelWrap = null;
  if (skelGltf) {
    skelWrap = new THREE.Group();
    const skelInner = skelGltf.scene;
    const sb0 = new THREE.Box3().setFromObject(skelInner);
    const ss0 = sb0.getSize(new THREE.Vector3());
    // Fit skeleton ribcage + spine inside cheetah torso (local +Z forward)
    skelInner.scale.set((HS.x * 0.58) / (ss0.x || 1), (HS.y * 0.52) / (ss0.y || 1), (HS.z * 0.56) / (ss0.z || 1));
    const boneMat = new THREE.MeshStandardMaterial({
      color: 0xdff6ff, emissive: 0x227da0, emissiveIntensity: 0.48, roughness: 0.42, transparent: true, opacity: 0.78,
    });
    skelInner.traverse((o) => { if (o.isMesh) { o.material = boneMat; o.castShadow = o.receiveShadow = false; } });
    skelWrap.add(skelInner);
    skelInner.updateMatrixWorld(true);
    const sb1 = new THREE.Box3().setFromObject(skelInner);
    const sc1 = sb1.getCenter(new THREE.Vector3());
    skelInner.position.set(-sc1.x, -sc1.y, -sc1.z);
    xrayGroup.add(skelWrap);
  }

  // Expanding translucent 3D lungs inside chest
  const lungsGroup = new THREE.Group();
  const lungMat = new THREE.MeshPhysicalMaterial({
    color: 0x4de6ff, emissive: 0x0ca4cc, emissiveIntensity: 0.95,
    transparent: true, opacity: 0.46, roughness: 0.35, depthWrite: false,
  });
  const lungGeo = new THREE.SphereGeometry(0.16, 18, 16);
  const lungL = new THREE.Mesh(lungGeo, lungMat);
  lungL.scale.set(0.68, 0.95, 1.38); lungL.position.set(0.10, 0.02, -0.05);
  const lungR = new THREE.Mesh(lungGeo, lungMat);
  lungR.scale.set(0.68, 0.95, 1.38); lungR.position.set(-0.10, 0.02, -0.05);
  lungsGroup.add(lungL, lungR);
  xrayGroup.add(lungsGroup);

  // Sculpted 3D anatomical heart (inflates 1.0x -> 2.45x on b11_heart_3x!)
  const heartAnchor = new THREE.Group();
  const heartNorm = normalizeModelToLength(heartGltf.scene, HS.y * (P.heart_size_frac || 0.155), 0.3);
  const heartMat = new THREE.MeshPhysicalMaterial({
    color: 0xd9102e, emissive: 0xe60e2d, emissiveIntensity: 1.25,
    roughness: 0.25, metalness: 0.06, clearcoat: 0.8, clearcoatRoughness: 0.2,
  });
  heartNorm.group.traverse((o) => { if (o.isMesh) { o.material = heartMat; o.castShadow = false; } });
  const hb = new THREE.Box3().setFromObject(heartNorm.group);
  const hbc = hb.getCenter(new THREE.Vector3());
  heartNorm.group.position.set(-hbc.x, -hbc.y, -hbc.z);
  heartAnchor.add(heartNorm.group);
  const heartLight = new THREE.PointLight(0xff1e3c, 2.2, 3.2, 1.6);
  heartAnchor.add(heartLight);
  xrayGroup.add(heartAnchor);

  // Glowing cyan airflow spheres plunging nostril -> lungs (b10)
  const airCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, 0.94, 1.32),
    new THREE.Vector3(0, 0.88, 1.02),
    new THREE.Vector3(0, 0.80, 0.72),
    new THREE.Vector3(0, 0.68, 0.45),
    new THREE.Vector3(0, 0.56, 0.20),
  ]);
  const AIR_COUNT = 38;
  const airInst = new THREE.InstancedMesh(
    new THREE.SphereGeometry(0.024, 8, 8),
    new THREE.MeshBasicMaterial({ color: 0x7efaff }),
    AIR_COUNT,
  );
  xrayGroup.add(airInst);

  // Arterial oxygen / blood pulse spheres flowing through chest/spine/head
  const o2Pts = (P.oxygen_loop || []).map((pt) => new THREE.Vector3(pt[0] * HS.x, pt[1] * HS.y, lerp(HBOX.min.z, HBOX.max.z, pt[2])));
  const o2Curve = new THREE.CatmullRomCurve3(o2Pts.length >= 3 ? o2Pts : [
    new THREE.Vector3(0, HS.y * 0.56, 0.3), new THREE.Vector3(0, HS.y * 0.72, 0.5),
    new THREE.Vector3(0, HS.y * 0.65, -0.2), new THREE.Vector3(0, HS.y * 0.45, 0.1),
  ], true);
  const O2_COUNT = 52;
  const o2Inst = new THREE.InstancedMesh(
    new THREE.SphereGeometry(0.020, 8, 8),
    new THREE.MeshBasicMaterial({ color: 0xff3b5c }),
    O2_COUNT,
  );
  const o2Col = new THREE.Color();
  for (let i = 0; i < O2_COUNT; i++) {
    o2Col.setHex(i % 5 === 0 ? 0x7efaff : (i % 3 === 0 ? 0xff758f : 0xff2442));
    o2Inst.setColorAt(i, o2Col);
  }
  o2Inst.instanceColor.needsUpdate = true;
  xrayGroup.add(o2Inst);

  // 23 FT glowing white 3D ground caliper brackets (b06_stride_reach)
  const caliperGroup = new THREE.Group();
  const calMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.92 });
  const calLine = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.035, 0.05), calMat);
  calLine.position.set(0, 0.06, 0.68);
  const calL = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.44, 0.05), calMat);
  calL.position.set(-1.7, 0.24, 0.68);
  const calR = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.44, 0.05), calMat);
  calR.position.set(1.7, 0.24, 0.68);
  const pawRingGeo = new THREE.RingGeometry(0.18, 0.27, 28);
  pawRingGeo.rotateX(-Math.PI / 2);
  const prL = new THREE.Mesh(pawRingGeo, new THREE.MeshBasicMaterial({ color: 0xffd65a, side: THREE.DoubleSide }));
  prL.position.set(-1.7, 0.04, 0.68);
  const prR = new THREE.Mesh(pawRingGeo, new THREE.MeshBasicMaterial({ color: 0xffd65a, side: THREE.DoubleSide }));
  prR.position.set(1.7, 0.04, 0.68);
  caliperGroup.add(calLine, calL, calR, prL, prR);
  caliperGroup.visible = false;
  scene.add(caliperGroup);

  // ------------------------------------------------------------------
  // SETPIECE 2: MACRO 3D PAW & LOCKING CLEAT CLAWS (b03, b04)
  // ------------------------------------------------------------------
  const macroPawGroup = new THREE.Group();
  macroPawGroup.visible = false;
  scene.add(macroPawGroup);

  const soilSlab = new THREE.Mesh(
    new THREE.BoxGeometry(4.4, 0.6, 4.0),
    new THREE.MeshStandardMaterial({ map: mDiff, normalMap: mNor, roughnessMap: mRough, color: 0x9c7b56, roughness: 0.96 }),
  );
  soilSlab.position.set(0, -0.30, 0);
  soilSlab.receiveShadow = true;
  macroPawGroup.add(soilSlab);

  // Flush carved dirt grooves revealed as cleat claws bite soil (never floating bars!)
  const grooveMat = new THREE.MeshStandardMaterial({ color: 0x2a1a0d, roughness: 0.99 });
  const grooves = [];
  for (let i = 0; i < 4; i++) {
    const g = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.014, 0.68), grooveMat);
    g.position.set(-0.39 + i * 0.26, 0.002, 0.42);
    macroPawGroup.add(g);
    grooves.push(g);
  }

  const pawRig = new THREE.Group();
  macroPawGroup.add(pawRig);
  const pawFurMat = new THREE.MeshStandardMaterial({ color: 0xd5a864, roughness: 0.78 });
  const padTex = makeChevronPadTexture();
  const padMat = new THREE.MeshStandardMaterial({
    map: padTex, color: 0x7c6f68, roughness: 0.62, bumpMap: padTex, bumpScale: 0.09,
    emissive: 0x1a1512, emissiveIntensity: 0.25,
  });
  const clawMat = new THREE.MeshStandardMaterial({ color: 0x1a1719, roughness: 0.20, metalness: 0.55 });

  // Lower forearm descending into sculpted metacarpal paw + 4 toes
  const legStump = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.37, 1.55, 20), pawFurMat);
  legStump.position.set(0, 1.02, -0.38);
  legStump.rotation.x = 0.28;
  legStump.castShadow = true;
  pawRig.add(legStump);

  const pawBody = new THREE.Mesh(new THREE.SphereGeometry(0.46, 24, 18), pawFurMat);
  pawBody.scale.set(1.22, 0.56, 1.15);
  pawBody.position.set(0, 0.31, 0.02);
  pawBody.castShadow = true;
  pawRig.add(pawBody);

  // Grooved main chevron metacarpal pad (visible prominently in b04_paw_pads!)
  const mainPad = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.34, 0.14, 22), padMat);
  mainPad.scale.set(1.18, 1.0, 0.92);
  mainPad.position.set(0, 0.09, -0.04);
  pawRig.add(mainPad);

  const cleatClaws = [];
  for (let i = 0; i < 4; i++) {
    const ox = -0.39 + i * 0.26;
    const oz = 0.34 + (i === 1 || i === 2 ? 0.12 : 0.0);
    const toe = new THREE.Mesh(new THREE.SphereGeometry(0.145, 16, 14), pawFurMat);
    toe.scale.set(0.95, 0.85, 1.28);
    toe.position.set(ox, 0.22, oz);
    toe.castShadow = true;
    pawRig.add(toe);

    const toePad = new THREE.Mesh(new THREE.SphereGeometry(0.105, 14, 12), padMat);
    toePad.scale.set(0.95, 0.48, 1.22);
    toePad.position.set(ox, 0.10, oz + 0.02);
    pawRig.add(toePad);

    const clawPivot = new THREE.Group();
    clawPivot.position.set(ox, 0.20, oz + 0.13);
    const clawCone = new THREE.Mesh(new THREE.ConeGeometry(0.052, 0.36, 12), clawMat);
    clawCone.rotation.x = Math.PI * 0.62;
    clawCone.position.set(0, -0.06, 0.14);
    clawCone.castShadow = true;
    clawPivot.add(clawCone);
    pawRig.add(clawPivot);
    cleatClaws.push(clawPivot);
  }

  // Dirt spray granules bursting from paw cleats (fine gravel!)
  const CLOD_COUNT = 85;
  const clodInst = new THREE.InstancedMesh(
    new THREE.DodecahedronGeometry(0.025, 0),
    new THREE.MeshStandardMaterial({ color: 0x6b4c2d, roughness: 0.96 }),
    CLOD_COUNT,
  );
  const rngC = mulberry32(8821);
  const clodSeeds = Array.from({ length: CLOD_COUNT }, () => ({
    vx: (rngC() - 0.5) * 2.8, vy: 0.9 + rngC() * 2.2, vz: 0.4 + rngC() * 2.4,
    sc: 0.5 + rngC() * 1.1, ox: (rngC() - 0.5) * 0.9, oz: 0.35 + (rngC() - 0.5) * 0.3,
  }));
  macroPawGroup.add(clodInst);

  // ------------------------------------------------------------------
  // SETPIECE 6: MACRO MUSCLE FIBERS & SWEAT-LESS FUR HEAT TRAP (b13, b14)
  // ------------------------------------------------------------------
  const macroFurGroup = new THREE.Group();
  macroFurGroup.visible = false;
  scene.add(macroFurGroup);

  const muscleTex = makeMuscleTexture();
  const muscleMat = new THREE.MeshStandardMaterial({
    map: muscleTex, color: 0xc92a2a, emissive: 0xff3c00, emissiveIntensity: 0.45, roughness: 0.42,
  });
  const muscleBundles = [];
  for (let i = 0; i < 10; i++) {
    const cyl = new THREE.Mesh(new THREE.CylinderGeometry(0.115, 0.115, 2.8, 16), muscleMat);
    cyl.rotation.z = Math.PI / 2;
    cyl.position.set(0, -0.34, -0.92 + i * 0.205);
    macroFurGroup.add(cyl);
    muscleBundles.push(cyl);
  }
  const dermisMat = new THREE.MeshStandardMaterial({
    color: 0xe6a88e, emissive: 0x701e0a, emissiveIntensity: 0.15, roughness: 0.65,
  });
  const dermisSlab = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.14, 2.2), dermisMat);
  dermisSlab.position.set(0, 0.02, 0);
  macroFurGroup.add(dermisSlab);

  // Sealed dry pores (clearly ZERO sweat drops!)
  const poreMat = new THREE.MeshStandardMaterial({ color: 0x9b5f4b, roughness: 0.9 });
  for (let i = 0; i < 36; i++) {
    const pr = new THREE.Mesh(new THREE.TorusGeometry(0.032, 0.011, 6, 12), poreMat);
    pr.rotation.x = Math.PI / 2;
    pr.position.set(-1.1 + (i % 6) * 0.44, 0.095, -0.85 + Math.floor(i / 6) * 0.34);
    macroFurGroup.add(pr);
  }

  // 720 instanced spotted golden & black 3D fur hairs laid sleekly as a dense thermal blanket!
  const FUR_COUNT = 720;
  const furGeo = new THREE.ConeGeometry(0.024, 0.46, 5);
  furGeo.translate(0, 0.23, 0);
  const furInst = new THREE.InstancedMesh(
    furGeo,
    new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.72 }),
    FUR_COUNT,
  );
  const rngF = mulberry32(5519);
  const fCol = new THREE.Color();
  for (let i = 0; i < FUR_COUNT; i++) {
    const fx = (rngF() - 0.5) * 2.65;
    const fz = (rngF() - 0.5) * 1.95;
    dummy.position.set(fx, 0.14, fz);
    dummy.rotation.set(0.18 + (rngF() - 0.5) * 0.14, (rngF() - 0.5) * 0.28, 1.06 + (rngF() - 0.5) * 0.12);
    dummy.scale.set(0.95 + rngF() * 0.5, 0.85 + rngF() * 0.45, 0.95 + rngF() * 0.5);
    dummy.updateMatrix();
    furInst.setMatrixAt(i, dummy.matrix);
    // Spotted rosette pattern
    const spot = Math.sin(fx * 4.5 + 0.6) * Math.cos(fz * 4.5 - 0.4) > 0.52;
    fCol.setHex(spot ? 0x1d1712 : (rngF() > 0.4 ? 0xdca556 : 0xc48c3e));
    furInst.setColorAt(i, fCol);
  }
  furInst.instanceMatrix.needsUpdate = true;
  if (furInst.instanceColor) furInst.instanceColor.needsUpdate = true;
  macroFurGroup.add(furInst);

  // Glowing trapped orange thermal orbs bouncing off underside of fur back into muscle!
  const TRAP_COUNT = 54;
  const trapOrbs = new THREE.InstancedMesh(
    new THREE.SphereGeometry(0.055, 10, 10),
    new THREE.MeshBasicMaterial({ color: 0xff8a1f, transparent: true, opacity: 0.92 }),
    TRAP_COUNT,
  );
  const rngTO = mulberry32(3193);
  const trapSeeds = Array.from({ length: TRAP_COUNT }, () => ({
    x: (rngTO() - 0.5) * 2.3, z: (rngTO() - 0.5) * 1.6, ph: rngTO(), spd: 0.85 + rngTO() * 0.7,
  }));
  macroFurGroup.add(trapOrbs);
  const trapGlow = new THREE.PointLight(0xff5e14, 3.0, 5.5, 1.5);
  trapGlow.position.set(0, 0.15, 0.8);
  macroFurGroup.add(trapGlow);

  // ------------------------------------------------------------------
  // FX POOLS: Dust puffs, speed streaks, breath mist, dirt clods, thermal wisps
  // ------------------------------------------------------------------
  const softDot = makeSoftDotTexture();

  // Dynamic paw dust & Turn-1 crash cloud (150 puffs)
  const DUST_COUNT = 150;
  const dustPos = new Float32Array(DUST_COUNT * 3);
  const rngD = mulberry32(7103);
  const dustSeeds = Array.from({ length: DUST_COUNT }, () => ({
    x: (rngD() - 0.5) * 3.6, y: rngD(), z: (rngD() - 0.5) * 2.0, s: 0.6 + rngD() * 0.8,
  }));
  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
  const dustMat = new THREE.PointsMaterial({
    map: softDot, size: 0.42, color: 0xd9be93, transparent: true, opacity: 0.0, depthWrite: false,
  });
  const dustPoints = new THREE.Points(dustGeo, dustMat);
  scene.add(dustPoints);

  // Speed-line wind ribbons during 70 MPH sprint!
  const STREAK_COUNT = 34;
  const streakInst = new THREE.InstancedMesh(
    new THREE.BoxGeometry(1.15, 0.012, 0.012),
    new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.48 }),
    STREAK_COUNT,
  );
  const rngS = mulberry32(4117);
  const streakSeeds = Array.from({ length: STREAK_COUNT }, () => ({
    x: (rngS() - 0.5) * 8.0, y: 0.25 + rngS() * 1.4, z: (rngS() - 0.5) * 2.8, spd: 8.5 + rngS() * 6.0,
  }));
  streakInst.visible = false;
  scene.add(streakInst);

  // Panting breath mist puffs anchored to jaw world position (b17, b18)
  const BREATH_COUNT = 36;
  const breathPos = new Float32Array(BREATH_COUNT * 3);
  const breathGeo = new THREE.BufferGeometry();
  breathGeo.setAttribute('position', new THREE.BufferAttribute(breathPos, 3));
  const breathMat = new THREE.PointsMaterial({
    map: softDot, size: 0.28, color: 0xffe8d0, transparent: true, opacity: 0.0, depthWrite: false,
  });
  const breathPoints = new THREE.Points(breathGeo, breathMat);
  scene.add(breathPoints);

  // Skid marks on ground for Turn-1 wipeout
  const skidMat = new THREE.MeshBasicMaterial({ color: 0x3f2b18, transparent: true, opacity: 0.0, side: THREE.DoubleSide });
  const skidGroup = new THREE.Group();
  for (const dz of [-0.22, 0.22]) {
    const sk = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 0.16), skidMat);
    sk.rotation.x = -Math.PI / 2;
    sk.position.set(-0.9, 0.025, dz);
    skidGroup.add(sk);
  }
  skidGroup.visible = false;
  scene.add(skidGroup);

  // Rising thermal heat embers during thermal_ir
  const HEAT_COUNT = 95;
  const heatPos = new Float32Array(HEAT_COUNT * 3);
  const rngH = mulberry32(1919);
  const heatSeeds = Array.from({ length: HEAT_COUNT }, () => ({
    x: (rngH() - 0.5) * HS.z * 0.85, life: rngH(), z: (rngH() - 0.5) * HS.x * 0.9,
  }));
  const heatGeo = new THREE.BufferGeometry();
  heatGeo.setAttribute('position', new THREE.BufferAttribute(heatPos, 3));
  const heatWisps = new THREE.Points(heatGeo, new THREE.PointsMaterial({
    map: softDot, size: 0.16, color: 0xff8c24, transparent: true, opacity: 0.62,
    blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  heatWisps.visible = false;
  scene.add(heatWisps);

  // Live-rigged predator lions for moonlit stalking crisis!
  const predatorGroup = new THREE.Group();
  predatorGroup.visible = false;
  scene.add(predatorGroup);
  const predators = [];
  if (lionGltf) {
    const ln = normalizeModelToLength(lionGltf.scene, 2.38, 0);
    ln.meshes.forEach((m) => { if (m.material?.map) m.material.map.colorSpace = THREE.SRGBColorSpace; });
    const lRig = P.rigged_quadruped ? rigQuadruped(ln.group) : null;
    predatorGroup.add(lRig ? lRig.root : ln.group);
    predators.push({ obj: lRig ? lRig.root : ln.group, rig: lRig, side: -1, baseX: -0.68, baseZ: -4.6, endX: -0.58, endZ: -2.8 });
  }
  if (lionessGltf) {
    const ls = normalizeModelToLength(lionessGltf.scene, 2.22, 0);
    ls.meshes.forEach((m) => { if (m.material?.map) m.material.map.colorSpace = THREE.SRGBColorSpace; });
    const lsRig = P.rigged_quadruped ? rigQuadruped(ls.group) : null;
    predatorGroup.add(lsRig ? lsRig.root : ls.group);
    predators.push({ obj: lsRig ? lsRig.root : ls.group, rig: lsRig, side: 1, baseX: 0.74, baseZ: -6.0, endX: 0.64, endZ: -3.9 });
  }

  // Subtle ambient savanna pollen/dust
  const PART_COUNT = 160;
  const partPos = new Float32Array(PART_COUNT * 3);
  const rngP = mulberry32(7711);
  const partSeed = Array.from({ length: PART_COUNT }, () => [(rngP() - 0.5) * 14, 0.25 + rngP() * 4.5, (rngP() - 0.5) * 14]);
  const partGeo = new THREE.BufferGeometry();
  partGeo.setAttribute('position', new THREE.BufferAttribute(partPos, 3));
  const partMat = new THREE.PointsMaterial({
    map: softDot, size: 0.13, color: 0xffeec2, transparent: true, opacity: 0.45,
    blending: THREE.AdditiveBlending, depthWrite: false,
  });
  const particles = new THREE.Points(partGeo, partMat);
  scene.add(particles);

  // Camera framing presets for ALL 22 cuts (unique azimuth, elevation, distance, target!)
  // Hero faces +X (hero_yaw_deg = 90 deg) so camera at +Z sees right-profile!
  const SHOTS = {
    // v2 22-beat cinematic cuts calibrated for 9:16 portrait framing + strong cut contrast!
    wide_hero_low:        { p0: [ 2.6, 1.25, 6.2],  p1: [ 0.6, 1.15, 5.5],  l0: [ 0.0, 0.65, 0.0],  l1: [ 0.05, 0.62, 0.0], fov: 48 },
    dutch_skid_close:     { p0: [-2.4, 0.95, 4.1],  p1: [-1.1, 0.78, 3.5],  l0: [ 0.0, 0.42, 0.0],  l1: [ 0.0, 0.36, 0.0],  fov: 48, roll: -0.16 },
    macro_paw_ground:     { p0: [ 2.35, 1.05, 2.85], p1: [ 1.75, 0.78, 2.40], l0: [ 0.0, 0.25, 0.16], l1: [ 0.0, 0.22, 0.24], fov: 44 },
    macro_pad_tread:      { p0: [-1.45, 0.56, 2.25], p1: [ 1.25, 0.48, 2.05], l0: [ 0.0, 0.26, 0.04], l1: [ 0.0, 0.26, 0.04], fov: 44 },
    xray_side_profile:    { p0: [ 0.35, 1.25, 6.10], p1: [-0.95, 1.15, 5.50], l0: [ 0.0, 0.78, 0.0],  l1: [ 0.0, 0.78, 0.0],  fov: 46 },
    xray_wide_stride:     { p0: [-2.80, 1.55, 6.80], p1: [ 2.10, 1.20, 6.10], l0: [ 0.0, 0.68, 0.10], l1: [ 0.0, 0.68, 0.10], fov: 48 },
    orbit_face_pbr:       { p0: [ 4.20, 1.28, 4.20], p1: [ 1.40, 1.18, 5.10], l0: [ 0.08, 0.68, 0.0], l1: [ 0.05, 0.66, 0.0], fov: 46 },
    chase_low_side:       { p0: [ 1.95, 0.92, 6.10], p1: [-1.60, 1.02, 5.70], l0: [ 0.05, 0.66, 0.0], l1: [ 0.08, 0.66, 0.0], fov: 48 },
    tracking_orbit_front: { p0: [ 4.85, 1.02, 3.35], p1: [ 3.25, 0.90, 2.65], l0: [ 0.05, 0.64, 0.0], l1: [ 0.05, 0.62, 0.0], fov: 50 },
    snout_push_xray:      { p0: [ 3.65, 1.22, 3.55], p1: [ 1.85, 1.12, 4.25], l0: [ 0.22, 0.80, 0.0], l1: [ 0.16, 0.76, 0.0], fov: 46 },
    xray_chest_macro:     { p0: [-2.10, 1.18, 4.65], p1: [-0.85, 1.04, 4.10], l0: [ 0.12, 0.74, 0.0], l1: [ 0.14, 0.74, 0.0], fov: 44 },
    xray_heart_tight:     { p0: [ 2.15, 1.12, 4.45], p1: [ 0.95, 1.02, 3.85], l0: [ 0.12, 0.70, 0.0], l1: [ 0.14, 0.70, 0.0], fov: 44 },
    macro_shoulder_skin:  { p0: [-1.45, 0.72, 4.75], p1: [ 1.15, 0.88, 4.15], l0: [ 0.0, 0.12, 0.0],  l1: [ 0.0, 0.14, 0.0],  fov: 44 },
    macro_fur_pores:      { p0: [ 1.35, 0.42, 3.95], p1: [-1.15, 0.60, 3.75], l0: [ 0.0, 0.18, 0.0],  l1: [ 0.0, 0.18, 0.0],  fov: 42 },
    flir_side_track:      { p0: [-1.65, 1.18, 6.50], p1: [ 1.55, 1.08, 5.90], l0: [ 0.0, 0.64, 0.0],  l1: [ 0.05, 0.64, 0.0], fov: 48 },
    flir_low_front:       { p0: [ 4.35, 1.02, 3.75], p1: [ 2.95, 0.88, 3.25], l0: [ 0.0, 0.56, 0.0],  l1: [ 0.0, 0.52, 0.0],  fov: 48 },
    grass_level_close:    { p0: [ 2.65, 1.15, 4.45], p1: [ 1.55, 0.92, 4.05], l0: [ 0.0, 0.36, 0.0],  l1: [ 0.05, 0.34, 0.0], fov: 46 },
    close_panting_jaw:    { p0: [-2.40, 0.88, 2.75], p1: [-1.55, 0.78, 2.42], l0: [ 0.58, 0.40, 0.0], l1: [ 0.60, 0.38, 0.0], fov: 44 },
    crisis_low_predator:  { p0: [ 0.35, 0.96, 2.15], p1: [-0.28, 0.84, 1.40], l0: [ 0.0, 0.68, -4.0], l1: [ 0.0, 0.66, -3.4], fov: 48 },
    tight_eye_react:      { p0: [ 2.85, 0.96, 2.65], p1: [ 1.95, 0.86, 2.25], l0: [ 0.58, 0.46, 0.0], l1: [ 0.58, 0.44, 0.0], fov: 44 },
    whip_chase_flee:      { p0: [-3.25, 1.48, 5.95], p1: [-4.85, 1.18, 4.95], l0: [-0.2, 0.62, -0.6], l1: [-0.6, 0.62, -0.2], fov: 50 },
    hero_dawn_orbit:      { p0: [ 4.25, 1.24, 4.95], p1: [ 1.45, 1.45, 5.85], l0: [ 0.0, 0.68, 0.0],  l1: [ 0.0, 0.68, 0.0],  fov: 46 },
    // Legacy v1 fallbacks
    wide_hero:            { p0: [ 1.8, 1.0, 4.8],    p1: [ 0.4, 0.9, 4.4],    l0: [ 0.0, 0.62, 0.0],  l1: [ 0.0, 0.62, 0.0], fov: 44 },
    orbit_side:           { p0: [ 2.8, 1.0, 3.6],    p1: [-0.8, 1.2, 4.4],    l0: [ 0.0, 0.62, 0.0],  l1: [ 0.0, 0.62, 0.0], fov: 44 },
    macro_chest:          { p0: [ 2.0, 0.8, 3.2],    p1: [ 0.8, 0.9, 3.0],    l0: [ 0.1, 0.62, 0.0],  l1: [ 0.1, 0.62, 0.0], fov: 44 },
    xray_34:              { p0: [ 2.0, 1.0, 4.4],    p1: [ 0.8, 1.1, 4.2],    l0: [ 0.0, 0.62, 0.0],  l1: [ 0.0, 0.62, 0.0], fov: 44 },
    xray_macro:           { p0: [ 1.5, 0.8, 3.4],    p1: [ 0.8, 0.8, 3.1],    l0: [ 0.1, 0.62, 0.0],  l1: [ 0.1, 0.62, 0.0], fov: 44 },
    thermal_wide:         { p0: [ 1.8, 1.1, 4.6],    p1: [ 0.4, 0.95, 4.3],   l0: [ 0.0, 0.62, 0.0],  l1: [ 0.0, 0.62, 0.0], fov: 44 },
    thermal_high:         { p0: [-2.2, 1.5, 3.6],    p1: [-1.4, 1.2, 3.2],    l0: [ 0.0, 0.55, 0.0],  l1: [ 0.0, 0.55, 0.0], fov: 44 },
    crisis_low:           { p0: [ 0.0, 0.9, 4.8],    p1: [ 0.4, 1.0, 4.5],    l0: [ 0.0, 0.60, -1.0], l1: [ 0.0, 0.60, -1.0], fov: 46 },
    reveal_dawn:          { p0: [ 2.4, 0.95, 4.1],   p1: [ 0.8, 1.25, 4.6],   l0: [ 0.0, 0.62, 0.0],  l1: [ 0.0, 0.62, 0.0], fov: 44 },
  };

  function setHeroMaterial(mode, action) {
    if (heroRig) {
      applyMaterialToRig(heroRig, (mesh, idx) => {
        if (mode === 'clay_proto') return clayMat;
        if (action === 'fur_tearmarks_morph') return furMorphMats[idx];
        if (mode === 'xray_spine' || mode === 'xray_heart' || mode === 'xray_cutaway') return xrayShellMat;
        if (mode === 'thermal_ir') return thermalMat;
        return origHeroMats[idx];
      });
      heroRig.meshes.forEach((m) => {
        m.castShadow = !(mode === 'xray_spine' || mode === 'xray_heart' || mode === 'xray_cutaway' || mode === 'thermal_ir');
      });
    } else {
      heroNorm.meshes.forEach((m, idx) => {
        if (mode === 'clay_proto') m.material = clayMat;
        else if (mode === 'xray_spine' || mode === 'xray_heart' || mode === 'xray_cutaway') m.material = xrayShellMat;
        else if (mode === 'thermal_ir') m.material = thermalMat;
        else m.material = origHeroMats[idx];
      });
    }
  }

  // Helper vectors for bone attachment sync
  const _m = new THREE.Matrix4();
  const _invRoot = new THREE.Matrix4();
  const _vA = new THREE.Vector3(), _vB = new THREE.Vector3(), _vC = new THREE.Vector3();
  const _vJaw = new THREE.Vector3();

  // DOM refs
  const elCap = document.getElementById('caption-wrap');
  const elCallout = document.getElementById('callout');
  const elFlash = document.getElementById('mode-flash');
  const elVig = document.getElementById('vignette');
  let lastCapIdx = -999, lastActiveWord = -999, lastMatKey = '';

  function updateCaptions(t) {
    let activeChunk = -1;
    for (let i = 0; i < CFG.captions.length; i++) {
      const c = CFG.captions[i];
      if (t >= c.start && t <= c.end) { activeChunk = i; break; }
    }
    if (activeChunk === -1) {
      if (lastCapIdx !== -1) { elCap.innerHTML = ''; lastCapIdx = -1; lastActiveWord = -1; }
      return;
    }
    const chunk = CFG.captions[activeChunk];
    let activeW = 0;
    for (let j = 0; j < chunk.words.length; j++) {
      if (t >= chunk.words[j].start - 0.02) activeW = j;
    }
    if (activeChunk !== lastCapIdx) {
      elCap.innerHTML = chunk.words.map((w, j) => `<span class="w" data-j="${j}">${w.text}</span>`).join('');
      lastCapIdx = activeChunk;
      lastActiveWord = -1;
    }
    if (activeW !== lastActiveWord) {
      elCap.querySelectorAll('.w').forEach((sp, j) => {
        const isAct = (j === activeW);
        sp.classList.toggle('active', isAct);
        sp.style.transform = isAct ? 'scale(1.08)' : 'scale(1.0)';
      });
      lastActiveWord = activeW;
    }
    const pop = easeOutBack(clamp((t - chunk.start) / 0.14, 0, 1));
    elCap.style.opacity = String(smoothstep(chunk.start - 0.01, chunk.start + 0.06, t));
    elCap.style.transform = `translate(-50%, -50%) scale(${(0.93 + 0.07 * pop).toFixed(4)})`;
  }

  function updateCallout(beat, bt, bdur, t) {
    if (!V2 || !beat.callout) {
      elCallout.style.opacity = '0';
      return;
    }
    let text = String(beat.callout);
    let delay = 0.04;
    let isCompact = text.length > 6;
    let isRed = text.includes('0%');

    // Dynamic animated count-ups matching @tuskanderrore punch!
    if (beat.id === 'b08_sprint_launch') {
      if (bt < bdur * 0.58) {
        const mph = Math.round(lerp(0, 60, smoothstep(0.05, bdur * 0.52, bt)));
        text = `${mph} MPH`;
        isCompact = false;
      } else {
        text = '3.0 SEC';
        isCompact = false;
      }
    } else if (beat.id === 'b15_thermal_105') {
      const deg = Math.round(lerp(98, 105, smoothstep(0.15, bdur * 0.72, bt)));
      text = `${deg}°F`;
      isRed = deg >= 104;
    } else if (beat.id === 'b22_dawn_reveal') {
      const punchT = CUES.punchline_t || (beat.start + bdur * 0.38);
      if (t < punchT - 0.10) {
        elCallout.style.opacity = '0';
        return;
      }
      delay = Math.max(0, punchT - 0.10 - beat.start);
    }

    elCallout.textContent = text;
    elCallout.classList.toggle('compact', isCompact);
    elCallout.classList.toggle('red', isRed);
    const local = Math.max(0, bt - delay);
    const pop = easeOutBack(clamp(local / 0.24, 0, 1));
    const exitFade = (beat.index === CFG.beats.length - 1) ? 1.0 : (1.0 - smoothstep(bdur - 0.14, bdur, bt));
    elCallout.style.opacity = (smoothstep(0.0, 0.08, local) * exitFade).toFixed(3);
    elCallout.style.transform = `translate(-50%, -50%) scale(${(0.76 + 0.24 * pop).toFixed(4)})`;
  }

  window.__seek = async (rawT) => {
    const t = clamp(rawT, 0, CFG.duration);
    const beats = CFG.beats;
    let bi = 0;
    for (let i = 0; i < beats.length; i++) {
      if (t >= beats[i].start) bi = i;
    }
    const beat = beats[bi];
    const bt = Math.max(0, t - beat.start);
    const bdur = Math.max(0.1, beat.end - beat.start);
    const bp = clamp(bt / bdur, 0, 1);
    const mode = beat.mode;
    const action = beat.action || mode;
    const isMacroPaw = (mode === 'macro_paw');
    const isMacroFur = (mode === 'macro_fur_heat');
    const isXray = (mode === 'xray_spine' || mode === 'xray_heart' || mode === 'xray_cutaway');
    const isThermal = (mode === 'thermal_ir');
    const isCrisis = (mode === 'crisis');
    const isCollapse = (mode === 'collapse_pant');
    const isReveal = (mode === 'reveal_hero');

    const matKey = `${mode}:${action}`;
    if (matKey !== lastMatKey) {
      setHeroMaterial(mode, action);
      lastMatKey = matKey;
    }

    // Group visibility toggles (clean hard cuts!)
    heroRoot.visible = !(isMacroPaw || isMacroFur || beat.id === 'b19_lions_stalk');
    worldPropsGroup.visible = !(isMacroPaw || isMacroFur);
    water.visible = !isCrisis;
    terrain.visible = !(isMacroPaw || isMacroFur);
    macroPawGroup.visible = isMacroPaw;
    macroFurGroup.visible = isMacroFur;
    xrayGroup.visible = isXray && !isMacroPaw && !isMacroFur;
    caliperGroup.visible = (beat.id === 'b06_stride_reach');
    tallGrassInst.visible = isCollapse || beat.id === 'b20_ears_pin' || beat.id === 'b19_lions_stalk';
    predatorGroup.visible = (beat.id === 'b19_lions_stalk' || beat.id === 'b21_abandon_flee');
    skidGroup.visible = (beat.id === 'b02_wipeout_crash');
    heatWisps.visible = isThermal;
    streakInst.visible = (mode === 'sprint_track');

    // Subtle flash ONLY on shader mode switch
    const prevMode = bi > 0 ? beats[bi - 1].mode : mode;
    if (mode !== prevMode && bt < 0.14 && t > 0.20) {
      elFlash.style.opacity = ((1.0 - bt / 0.14) * (isXray || isThermal ? 0.34 : 0.14)).toFixed(3);
    } else {
      elFlash.style.opacity = '0';
    }

    // Atmosphere & lighting (NOTICE: thermal_ir keeps sunlit-dusk savanna VISIBLE!)
    nightSkyDome.visible = isCrisis;
    if (isXray) {
      scene.background = xrayBgCol; scene.environment = envNight; scene.environmentIntensity = 0.32;
      scene.fog.color.copy(fogXrayCol); scene.fog.density = 0.022;
      keySun.color.setHex(0x7be4ff); keySun.intensity = 1.1; keySun.position.set(6, 11, 8);
      hemiLight.color.setHex(0x2d78a6); hemiLight.groundColor.setHex(0x06101c); hemiLight.intensity = 0.58;
      rimLight.color.setHex(0x4ef2ff); rimLight.intensity = 1.35;
      fillLight.intensity = 0.28;
      terrainUniforms.uXrayTint.value = 1.0; terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 1.0; grassUniforms.uThermal.value = 0.0;
      bloomPass.strength = 0.24; bloomPass.threshold = 0.90;
      renderer.toneMappingExposure = 1.05;
      partMat.color.setHex(0x70ecff); partMat.opacity = 0.32;
      elVig.style.opacity = '0.72';
    } else if (isThermal) {
      // Sunlit-to-dusk savanna clearly visible behind vivid ironbow cheetah!
      scene.background = hdrDawn; scene.backgroundIntensity = 0.44;
      scene.environment = envDawn; scene.environmentIntensity = 0.42;
      scene.fog.color.copy(fogDuskCol); scene.fog.density = 0.013;
      keySun.color.setHex(0xff9f68); keySun.intensity = 1.65; keySun.position.set(10, 6.5, -5);
      hemiLight.color.setHex(0x885278); hemiLight.groundColor.setHex(0x28122b); hemiLight.intensity = 0.56;
      rimLight.color.setHex(0xff6b2c); rimLight.intensity = 0.90;
      fillLight.color.setHex(0x8b68a0); fillLight.intensity = 0.34;
      terrainUniforms.uXrayTint.value = 0.0; terrainUniforms.uThermalTint.value = 0.44;
      grassUniforms.uXray.value = 0.0; grassUniforms.uThermal.value = 0.44;
      bloomPass.strength = 0.12; bloomPass.threshold = 1.18;
      renderer.toneMappingExposure = 0.84;
      partMat.color.setHex(0xff9a44); partMat.opacity = 0.28;
      elVig.style.opacity = '0.56';
    } else if (isMacroFur) {
      scene.background = macroDarkBgCol; scene.environment = envDawn; scene.environmentIntensity = 0.45;
      scene.fog.color.copy(macroDarkBgCol); scene.fog.density = 0.05;
      keySun.color.setHex(0xffe2be); keySun.intensity = 2.4; keySun.position.set(4, 7, 6);
      hemiLight.color.setHex(0xffb894); hemiLight.groundColor.setHex(0x3a0f0a); hemiLight.intensity = 0.72;
      rimLight.color.setHex(0xff7733); rimLight.intensity = 1.4;
      fillLight.color.setHex(0xffc9a3); fillLight.intensity = 0.42;
      bloomPass.strength = 0.22; bloomPass.threshold = 0.92;
      renderer.toneMappingExposure = 1.02;
      elVig.style.opacity = '0.55';
    } else if (isCrisis) {
      nightSkyMat.uniforms.uTime.value = t;
      scene.background = fogNightCol; scene.environment = envNight; scene.environmentIntensity = 0.42;
      scene.fog.color.copy(fogNightCol); scene.fog.density = 0.015;
      keySun.color.setHex(0xa8cdff); keySun.intensity = 2.25; keySun.position.set(-7.5, 11.5, 8.5);
      hemiLight.color.setHex(0x5580c8); hemiLight.groundColor.setHex(0x162238); hemiLight.intensity = 0.85;
      rimLight.color.setHex(0xa8dcff); rimLight.intensity = 2.15; rimLight.position.set(-4.5, 8.2, -7.8);
      fillLight.color.setHex(0x7ca9f2); fillLight.intensity = 0.62;
      terrainUniforms.uXrayTint.value = 0.0; terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 0.0; grassUniforms.uThermal.value = 0.0;
      bloomPass.strength = 0.14; bloomPass.threshold = 1.38;
      renderer.toneMappingExposure = 1.10;
      partMat.color.setHex(0xcbe0ff); partMat.opacity = 0.30;
      elVig.style.opacity = '0.58';
    } else if (isReveal || isCollapse) {
      scene.background = hdrDawn; scene.backgroundIntensity = 0.82;
      scene.environment = envDawn; scene.environmentIntensity = 0.78;
      scene.fog.color.copy(fogDawnCol); scene.fog.density = 0.0080;
      keySun.color.setHex(0xffc67d); keySun.intensity = 2.95; keySun.position.set(12, 7.2, -4.5);
      hemiLight.color.setHex(0xf4c0aa); hemiLight.groundColor.setHex(0x4d3c2b); hemiLight.intensity = 0.56;
      rimLight.color.setHex(0xffe0a8); rimLight.intensity = 1.18;
      fillLight.color.setHex(0xa8bddb); fillLight.intensity = 0.38;
      terrainUniforms.uXrayTint.value = 0.0; terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 0.0; grassUniforms.uThermal.value = 0.0;
      bloomPass.strength = 0.12; bloomPass.threshold = 1.25;
      renderer.toneMappingExposure = 0.96;
      partMat.color.setHex(0xffd79e); partMat.opacity = 0.48;
      elVig.style.opacity = '0.40';
    } else {
      scene.background = hdrDay; scene.backgroundIntensity = 0.72;
      scene.environment = envDay; scene.environmentIntensity = 0.72;
      scene.fog.color.copy(fogDayCol); scene.fog.density = 0.0075;
      keySun.color.setHex(0xfff0d0); keySun.intensity = 2.85; keySun.position.set(9.5, 13.5, 8.2);
      hemiLight.color.setHex(0xaecff2); hemiLight.groundColor.setHex(0x634d30); hemiLight.intensity = 0.54;
      rimLight.color.setHex(0xffddaa); rimLight.intensity = 0.85; rimLight.position.set(-7.5, 5.2, -9.0);
      fillLight.color.setHex(0x9bc2ee); fillLight.intensity = 0.34;
      terrainUniforms.uXrayTint.value = 0.0; terrainUniforms.uThermalTint.value = 0.0;
      grassUniforms.uXray.value = 0.0; grassUniforms.uThermal.value = 0.0;
      bloomPass.strength = 0.09; bloomPass.threshold = 1.28;
      renderer.toneMappingExposure = 0.96;
      partMat.color.setHex(0xfff0c7); partMat.opacity = 0.38;
      elVig.style.opacity = '0.36';
    }

    // World scrolling speed for sprint/gallop illusion!
    const scrollSpeed = mode === 'sprint_track' ? 22.0 : (
      beat.id === 'b01_hook_build' ? 16.0 : (beat.id === 'b15_thermal_105' ? 18.0 : (
        beat.id === 'b16_stumble_buckle' ? lerp(12.0, 2.0, bp) : (isXray ? 11.0 : 0.0)
      ))
    );
    const scrollDist = scrollSpeed * t;
    terrainUniforms.uScrollX.value = scrollDist;
    grassUniforms.uTime.value = t;
    waterNormal.offset.set(t * 0.045, t * 0.031);
    scrollingTrees.forEach((tr) => {
      if (scrollSpeed > 0.1) {
        const span = 54.0;
        const wrapped = ((tr.baseX - scrollDist * 0.65) % span + span) % span - span * 0.5;
        tr.obj.position.x = wrapped;
        tr.obj.position.z = tr.baseZ;
      } else {
        tr.obj.position.x = tr.baseX;
        tr.obj.position.z = tr.baseZ;
      }
    });

    // Rigged Hero Animation!
    const baseYaw = THREE.MathUtils.degToRad(P.hero_yaw_deg || 90);
    heroRoot.rotation.set(0, baseYaw, 0);
    heroRoot.position.set(0, terrainHeight(0, 0), 0);
    heroRoot.scale.setScalar(1.0);

    let jawOpen = 0, pawStrike = false;
    if (heroRig) {
      let rigMode = 'idle_alert';
      let rigT = t;
      let rigOpts = {};
      if (beat.id === 'b01_hook_build') {
        rigMode = 'gallop'; rigOpts = { strideHz: 3.1, intensity: 1.0 };
      } else if (beat.id === 'b02_wipeout_crash') {
        rigMode = 'slip_fall'; rigT = bt; rigOpts = { duration: bdur, fallT: 0.44 };
      } else if (mode === 'xray_spine') {
        rigMode = 'spine_flex_slowmo'; rigOpts = { freq: 0.72 };
      } else if (beat.id === 'b07_fur_tearmarks') {
        rigMode = 'idle_alert';
        // Sweep FRONT-TO-BACK from ALL pink clay (+0.95) -> ALL spotted PBR fur (-0.85)!
        morphUniform.value = lerp(0.95, -0.85, smoothstep(0.06, 0.86, bp));
      } else if (mode === 'sprint_track') {
        rigMode = 'gallop'; rigOpts = { strideHz: 3.55, intensity: 1.08 };
      } else if (beat.id === 'b10_nostrils_lungs') {
        rigMode = 'idle_alert';
      } else if (mode === 'xray_heart') {
        rigMode = 'spine_flex_slowmo'; rigOpts = { freq: 0.55 };
      } else if (beat.id === 'b15_thermal_105') {
        rigMode = 'gallop'; rigOpts = { strideHz: 3.0, intensity: 1.0 };
      } else if (beat.id === 'b16_stumble_buckle') {
        rigMode = 'stumble_overheat'; rigT = bt; rigOpts = { duration: bdur };
      } else if (beat.id === 'b17_collapse_grass') {
        rigMode = 'collapse_pant'; rigT = bt; rigOpts = { duration: bdur, immediate: false };
      } else if (beat.id === 'b18_recovery_window' || beat.id === 'b20_ears_pin') {
        rigMode = 'collapse_pant'; rigOpts = { immediate: true };
      } else if (beat.id === 'b21_abandon_flee') {
        rigMode = 'scramble_flee'; rigT = bt; rigOpts = { duration: bdur };
      } else if (isReveal) {
        rigMode = 'idle_alert';
        heroRoot.rotation.y = baseYaw - 0.35 + Math.sin(t * 0.55) * 0.08;
      }
      const tele = updateQuadrupedPose(heroRig, rigMode, rigT, rigOpts);
      jawOpen = tele.jawOpen || 0;
      pawStrike = Boolean(tele.pawStrike);
      heroRoot.updateMatrixWorld(true);
    }

    // Setpiece 2: Macro 3D Paw & Locking Cleat Claws animation (b03, b04)
    if (isMacroPaw) {
      if (beat.id === 'b03_cleat_claws') {
        const slam = smoothstep(0.0, 0.32, bp);
        const bounce = Math.exp(-Math.max(0, bp - 0.32) * 14.0) * Math.sin(Math.max(0, bp - 0.32) * 32.0) * 0.04;
        pawRig.position.set(0, lerp(0.55, 0.0, slam) + bounce, lerp(-0.14, 0.04, slam));
        pawRig.rotation.set(lerp(-0.18, 0.04, slam), 0, 0);
        const clawExtend = easeOutBack(clamp((bp - 0.28) / 0.26, 0, 1));
        cleatClaws.forEach((cp, idx) => { cp.rotation.x = lerp(-0.55, 0.48, clawExtend) + Math.sin(idx) * 0.03; });
        grooves.forEach((g) => { g.scale.z = lerp(0.01, 1.0, clamp((bp - 0.32) / 0.4, 0, 1)); });
        const sprayT = Math.max(0, bp - 0.30);
        clodSeeds.forEach((cs, i) => {
          const lt = sprayT * 1.45;
          dummy.position.set(cs.ox + cs.vx * lt * 0.40, Math.max(0.02, 0.06 + cs.vy * lt - 3.6 * lt * lt), cs.oz + cs.vz * lt * 0.34);
          dummy.rotation.set(lt * 7 + i, lt * 5, i);
          dummy.scale.setScalar(sprayT > 0.01 ? cs.sc * (1.0 - clamp(sprayT * 1.1, 0, 0.85)) : 0.001);
          dummy.updateMatrix();
          clodInst.setMatrixAt(i, dummy.matrix);
        });
        clodInst.instanceMatrix.needsUpdate = true;
      } else {
        // b04_paw_pads: paw tilted up cleanly facing camera (-Z/+X side!) to showcase bright chevron tread pads!
        pawRig.position.set(0, 0.42 + Math.sin(bp * Math.PI) * 0.04, 0.0);
        pawRig.rotation.set(-0.82 - Math.sin(bp * Math.PI * 1.4) * 0.08, Math.sin(bp * Math.PI) * 0.25, 0.0);
        cleatClaws.forEach((cp) => { cp.rotation.x = 0.42; });
        grooves.forEach((g) => { g.scale.z = 1.0; });
        for (let i = 0; i < CLOD_COUNT; i++) {
          dummy.scale.setScalar(0.001); dummy.updateMatrix(); clodInst.setMatrixAt(i, dummy.matrix);
        }
        clodInst.instanceMatrix.needsUpdate = true;
      }
    }

    // Setpiece 3 & 5: X-Ray spine spring, skeleton, lungs, 3x heart & airflow!
    if (isXray) {
      if (xrayShellMat.uniforms?.uTime) xrayShellMat.uniforms.uTime.value = t;
      if (heroRig) {
        _invRoot.copy(heroRoot.matrixWorld).invert();
        getBoneWorldMatrix(heroRig, 'pelvis', _m); _vA.setFromMatrixPosition(_m.premultiply(_invRoot));
        getBoneWorldMatrix(heroRig, 'spineMid', _m); _vB.setFromMatrixPosition(_m.premultiply(_invRoot));
        getBoneWorldMatrix(heroRig, 'chest', _m); _vC.setFromMatrixPosition(_m.premultiply(_invRoot));
        // Golden articulated vertebrae + spring coils flex visibly between pelvis -> spineMid -> chest!
        spineSpringGroup.visible = (mode === 'xray_spine');
        lungsGroup.visible = (mode !== 'xray_spine');
        if (skelWrap) {
          skelWrap.visible = true;
          // Anchor centered skeleton directly INSIDE the animated cheetah torso!
          skelWrap.position.copy(_vB).add(new THREE.Vector3(0, -0.14, 0.04));
        }
        const spineCurve = new THREE.QuadraticBezierCurve3(_vA, _vB.clone().add(new THREE.Vector3(0, 0.10, 0)), _vC);
        vertebrae.forEach((v, i) => {
          const u = i / (vertebrae.length - 1);
          v.position.copy(spineCurve.getPointAt(u));
          v.position.y += 0.08;
          v.lookAt(spineCurve.getPointAt(Math.min(1, u + 0.05)).add(new THREE.Vector3(0, 0.08, 0)));
        });
        springCoils.forEach((c, i) => {
          const u = 0.08 + (i / (springCoils.length - 1)) * 0.84;
          c.position.copy(spineCurve.getPointAt(u));
          c.position.y += 0.08;
          c.lookAt(spineCurve.getPointAt(Math.min(1, u + 0.06)).add(new THREE.Vector3(0, 0.08, 0)));
        });
        // Seat heart & expanding lungs cleanly inside the ribcage!
        heartAnchor.position.copy(_vC).add(new THREE.Vector3(0, -0.22, -0.10));
        lungsGroup.position.copy(_vC).add(new THREE.Vector3(0, -0.06, -0.14));
      }
      const bpmHz = beat.id === 'b12_bpm_250' ? 4.16 : 2.2;
      const hp = (t * bpmHz) % 1.0;
      const lub = Math.exp(-Math.pow((hp - 0.14) / 0.06, 2));
      const dub = 0.68 * Math.exp(-Math.pow((hp - 0.34) / 0.055, 2));
      const pulse = lub + dub;
      const baseHeartScale = beat.id === 'b11_heart_3x'
        ? lerp(1.0, 2.45, easeOutBack(clamp((bp - 0.10) / 0.55, 0, 1)))
        : (beat.id === 'b12_bpm_250' ? 2.45 : 1.15);
      heartAnchor.scale.setScalar(baseHeartScale * (1.0 + 0.24 * pulse));
      heartMat.emissiveIntensity = 1.05 + 1.55 * pulse;
      heartLight.intensity = 1.8 + 2.8 * pulse;
      const breathL = 1.0 + (beat.id === 'b10_nostrils_lungs' ? 0.34 : 0.16) * (0.5 + 0.5 * Math.sin(t * 4.5));
      lungsGroup.scale.set(breathL, breathL * 1.05, breathL);

      airInst.visible = (beat.id === 'b10_nostrils_lungs');
      if (airInst.visible) {
        for (let i = 0; i < AIR_COUNT; i++) {
          const u = ((i / AIR_COUNT) + t * 0.92) % 1.0;
          dummy.position.copy(airCurve.getPointAt(u));
          dummy.position.x += Math.sin(u * 12 + i) * 0.035;
          dummy.scale.setScalar(0.65 + 0.65 * Math.sin(u * Math.PI));
          dummy.updateMatrix();
          airInst.setMatrixAt(i, dummy.matrix);
        }
        airInst.instanceMatrix.needsUpdate = true;
      }

      for (let i = 0; i < O2_COUNT; i++) {
        const u = ((i / O2_COUNT) + t * (beat.id === 'b12_bpm_250' ? 0.62 : 0.30)) % 1.0;
        const p = o2Curve.getPointAt(u);
        dummy.position.set(p.x + 0.03 * Math.sin(i * 4.7 + t * 4.0), p.y + 0.02 * Math.cos(i * 3.1 + t * 3.2), p.z);
        dummy.scale.setScalar(0.75 + 0.55 * (0.5 + 0.5 * Math.sin(t * 6.5 + i)));
        dummy.updateMatrix();
        o2Inst.setMatrixAt(i, dummy.matrix);
      }
      o2Inst.instanceMatrix.needsUpdate = true;
    }

    // Setpiece 6: Macro Muscle Fibers & Sweat-Less Fur Heat Trap (b13, b14)
    if (isMacroFur) {
      const heatRamp = beat.id === 'b13_muscle_heat' ? smoothstep(0.0, 0.9, bp) : 1.0;
      muscleMat.emissiveIntensity = lerp(0.4, 1.85, heatRamp) + 0.32 * Math.sin(t * 14.0);
      muscleTex.offset.x = t * 0.14;
      muscleBundles.forEach((cyl, i) => {
        const twitch = Math.sin(t * 18.0 + i * 0.9) * 0.03;
        cyl.scale.set(1.0, 1.0 + twitch, 1.0 - twitch);
      });
      // Thermal orbs rise from hot muscle, hit underside of thick fur, and BOUNCE back down trapped!
      trapSeeds.forEach((ts, i) => {
        const u = ((ts.ph + t * ts.spd * 0.78) % 1.0);
        // Triangle bounce between y=-0.18 (muscle) and y=+0.34 (trapped under fur blanket!)
        const bounceY = u < 0.5 ? lerp(-0.18, 0.34, u * 2.0) : lerp(0.34, -0.18, (u - 0.5) * 2.0);
        dummy.position.set(ts.x + Math.sin(t * 3.2 + i) * 0.08, bounceY, ts.z + Math.cos(t * 2.7 + i) * 0.06);
        dummy.scale.setScalar(0.55 + 0.65 * Math.sin(u * Math.PI));
        dummy.updateMatrix();
        trapOrbs.setMatrixAt(i, dummy.matrix);
      });
      trapOrbs.instanceMatrix.needsUpdate = true;
      trapGlow.intensity = 2.4 + 1.4 * Math.sin(t * 7.0);
    }

    // Thermal IR wisps
    if (isThermal) {
      if (thermalMat.uniforms?.uTime) thermalMat.uniforms.uTime.value = t;
      if (thermalMat.uniforms?.uHeatLevel) thermalMat.uniforms.uHeatLevel.value = beat.id === 'b16_stumble_buckle' ? 1.0 : lerp(0.82, 0.98, bp);
      const hp = heatGeo.attributes.position;
      heatSeeds.forEach((hs, i) => {
        const life = (hs.life + t * 0.68) % 1.0;
        hp.setXYZ(i, hs.x + Math.sin(t * 3.0 + i) * 0.14 * life, 0.55 + life * 1.45, hs.z + Math.cos(t * 2.4 + i) * 0.10 * life);
      });
      hp.needsUpdate = true;
    }

    // Dust bursts on sprint, Turn-1 crash & escape scramble!
    const dustIntensity = beat.id === 'b02_wipeout_crash' ? smoothstep(0.28, 0.45, bp) * 0.85 : (
      mode === 'sprint_track' ? 0.52 : (beat.id === 'b01_hook_build' ? 0.36 : (beat.id === 'b21_abandon_flee' ? 0.55 : 0.0))
    );
    dustMat.opacity = dustIntensity;
    if (dustIntensity > 0.01) {
      const dp = dustGeo.attributes.position;
      dustSeeds.forEach((ds, i) => {
        const cyc = (ds.y + t * (beat.id === 'b02_wipeout_crash' ? 0.9 : 1.8)) % 1.0;
        const driftX = beat.id === 'b02_wipeout_crash' ? ds.x * (0.4 + cyc * 0.9) : ds.x * 0.4 - cyc * 2.8;
        dp.setXYZ(i, driftX, 0.08 + cyc * (beat.id === 'b02_wipeout_crash' ? 1.15 : 0.72), ds.z * 0.65);
      });
      dp.needsUpdate = true;
    }

    // Speed wind streaks during 70 MPH chase
    if (streakInst.visible) {
      streakSeeds.forEach((ss, i) => {
        const sx = ((ss.x - t * ss.spd) % 9.0 + 9.0) % 9.0 - 4.5;
        dummy.position.set(sx, ss.y, ss.z);
        dummy.rotation.set(0, 0, 0);
        dummy.scale.set(1.0 + (i % 3) * 0.35, 1.0, 1.0);
        dummy.updateMatrix();
        streakInst.setMatrixAt(i, dummy.matrix);
      });
      streakInst.instanceMatrix.needsUpdate = true;
    }

    // Panting breath mist puffs exiting cheetah jaw!
    const showBreath = isCollapse && heroRig;
    breathMat.opacity = showBreath ? (0.42 + 0.34 * jawOpen) : 0.0;
    if (showBreath) {
      getBoneWorldMatrix(heroRig, 'jaw', _m);
      _vJaw.setFromMatrixPosition(_m);
      const bpAttr = breathGeo.attributes.position;
      for (let i = 0; i < BREATH_COUNT; i++) {
        const life = ((i / BREATH_COUNT) + t * 1.45) % 1.0;
        bpAttr.setXYZ(
          i,
          _vJaw.x + 0.14 + life * 0.58 + Math.sin(t * 5 + i) * 0.04,
          _vJaw.y + life * 0.24 + Math.cos(t * 4 + i) * 0.03,
          _vJaw.z + Math.sin(i * 2.1) * 0.06 * life,
        );
      }
      bpAttr.needsUpdate = true;
    }

    // Turn-1 skid marks reveal
    if (skidGroup.visible) {
      skidMat.opacity = smoothstep(0.05, 0.38, bp) * 0.72;
    }

    // Live-rigged stalking lions in moonlit night!
    if (predatorGroup.visible) {
      const appr = easeInOutCubic(bp);
      predators.forEach((pr) => {
        const px = lerp(pr.baseX, pr.endX, appr);
        const pz = lerp(pr.baseZ, pr.endZ, appr);
        pr.obj.position.set(px, terrainHeight(px, pz), pz);
        pr.obj.rotation.y = Math.atan2(-px, -pz);
        if (pr.rig) {
          updateQuadrupedPose(pr.rig, 'lion_stalk', t + pr.side * 0.35, { walkHz: 0.92 });
        }
      });
    }

    // Ambient pollen particles
    const pp = partGeo.attributes.position;
    partSeed.forEach((s, i) => {
      pp.setXYZ(i, s[0] + Math.sin(t * 0.42 + i) * 0.65, s[1] + Math.sin(t * 0.31 + i * 1.3) * 0.25, s[2] + Math.cos(t * 0.38 + i * 0.9) * 0.55);
    });
    pp.needsUpdate = true;

    // Camera choreography + handheld micro-drift + action impact shake!
    const sh = SHOTS[beat.shot] || SHOTS.wide_hero_low;
    const sp = easeInOutCubic(bp);
    camera.fov = sh.fov || 44;
    if (beat.id === 'b09_sprint_catch') camera.fov = lerp(46, 54, sp);
    camera.updateProjectionMatrix();

    let shakeAmp = 0.0;
    if (beat.id === 'b02_wipeout_crash' && bp > 0.38) shakeAmp = Math.exp(-(bp - 0.38) * 11.0) * 0.18;
    else if (beat.id === 'b12_bpm_250') shakeAmp = Math.exp(-((t * 4.16) % 1.0) * 13.0) * 0.075;
    else if (beat.id === 'b16_stumble_buckle') shakeAmp = 0.045;
    else if (beat.id === 'b19_lions_stalk') shakeAmp = 0.025 + 0.03 * Math.exp(-bt * 1.8);
    else if (mode === 'sprint_track') shakeAmp = 0.028;

    const sx = (Math.sin(t * 47.0) * 0.6 + Math.cos(t * 31.0) * 0.4) * shakeAmp;
    const sy = (Math.cos(t * 53.0) * 0.6 + Math.sin(t * 29.0) * 0.4) * shakeAmp;
    const driftX = Math.sin(t * 1.7 + bi) * 0.035;
    const driftY = Math.cos(t * 1.3 + bi) * 0.022;

    camera.position.set(
      lerp(sh.p0[0], sh.p1[0], sp) + driftX + sx,
      lerp(sh.p0[1], sh.p1[1], sp) + driftY + sy,
      lerp(sh.p0[2], sh.p1[2], sp),
    );
    if (!isMacroPaw && !isMacroFur) {
      const camFloor = terrainHeight(camera.position.x, camera.position.z) + 0.22;
      if (camera.position.y < camFloor) camera.position.y = camFloor;
    }
    camera.lookAt(
      lerp(sh.l0[0], sh.l1[0], sp),
      lerp(sh.l0[1], sh.l1[1], sp),
      lerp(sh.l0[2], sh.l1[2], sp),
    );
    if (sh.roll) camera.rotateZ(sh.roll * smoothstep(0.0, 0.35, bp));

    updateCallout(beat, bt, bdur, t);
    updateCaptions(t);
    composer.render();
  };

  await window.__seek(0.25);
  window.__ready = true;
} catch (e) {
  window.__error = String(e && e.stack || e);
}
</script>
</body>
</html>
"""


def build_scene_html(
    spec: dict[str, Any],
    starts: list[float],
    ends: list[float],
    total_dur: float,
    caption_chunks: list[dict[str, Any]],
    cues: dict[str, float] | None = None,
    width: int = 1080,
    height: int = 1920,
) -> str:
    preset = spec["preset"]
    timeline_beats = []
    for i, (b, st, en) in enumerate(zip(spec["beats"], starts, ends)):
        timeline_beats.append({
            "index": i,
            "id": b.get("id", f"b{i}"),
            "mode": b.get("mode", "natural_pbr"),
            "action": b.get("action", b.get("mode", "natural_pbr")),
            "shot": b.get("shot", "wide_hero_low"),
            "callout": b.get("callout"),
            "start": st,
            "end": en,
            "badge": b.get("badge"),
            "tag": b.get("tag", ""),
            "heartbeat": bool(b.get("heartbeat", False)),
        })

    cfg = {
        "id": spec["id"],
        "version": int(spec.get("version", 1)),
        "species": spec["species"],
        "preset": preset,
        "duration": total_dur,
        "cues": cues or {},
        "beats": timeline_beats,
        "captions": caption_chunks,
    }
    hud_scale = width / 1080.0
    html = (
        SCENE_HTML_TEMPLATE
        .replace("__SPEC_ID__", str(spec["id"]))
        .replace("__VIEW_W__", str(int(width)))
        .replace("__VIEW_H__", str(int(height)))
        .replace("__HUD_SCALE__", f"{hud_scale:.6f}")
        .replace("__CFG_JSON__", json.dumps(cfg))
    )
    return html


def run_webgl(
    html_path: Path,
    duration: float,
    probe: bool = False,
    audio_path: Path | None = None,
    out_mp4: Path | None = None,
    qa_jpg: Path | None = None,
    fps: int = 30,
    probe_frames: int = 8,
    width: int = 1080,
    height: int = 1920,
    crf: int = 23,
) -> None:
    node_bin = str(NODE22) if NODE22.exists() else "node"
    cmd = [
        "flock",
        "/tmp/webgl_gpu.lock",
        node_bin,
        str(RENDER_WEBGL),
        "--html", str(html_path),
        "--root", str(BASE),
        "--width", str(int(width)),
        "--height", str(int(height)),
        "--crf", str(int(crf)),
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
    width: int = 1080,
    height: int = 1920,
    crf: int = 23,
    audio_path: Path | None = None,
    timeline_path: Path | None = None,
    out_mp4: Path | None = None,
    qa_jpg: Path | None = None,
) -> Path:
    spec = resolve_spec(spec_raw)
    if out_dir is None:
        out_dir = BASE / "out" / spec["id"]
    out_dir = out_dir.resolve()
    if not str(out_dir).startswith(str(BASE.resolve())):
        raise ValueError(f"Output dir must live inside {BASE} for local WebGL serving: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    is_v2 = int(spec.get("version", 1)) >= 2
    cues: dict[str, float] | None = None
    mix_wav: Path | None = audio_path

    if is_v2:
        tl_path = timeline_path or (out_dir / "timeline_v2.json")
        def_mix = audio_path or (out_dir / "audio" / "mix_v2.wav")
        if not (tl_path.exists() and def_mix.exists()) and not skip_tts:
            tmp_spec = out_dir / "spec_v2.json"
            if not tmp_spec.exists():
                tmp_spec.write_text(json.dumps(spec_raw, indent=2), encoding="utf-8")
            py_bin = str(VENV_PY) if VENV_PY.exists() else sys.executable
            print(f"[AUDIO-V2] Generating timeline & mix via {ANIMAL_AUDIO_V2}...")
            subprocess.run(
                [py_bin, str(ANIMAL_AUDIO_V2), "--spec", str(tmp_spec), "--engine", "auto", "--voice", str(spec.get("voice", "af_heart"))],
                check=True,
            )
        if tl_path.exists():
            tl = json.loads(tl_path.read_text(encoding="utf-8"))
            starts = [float(x) for x in tl["starts"]]
            ends = [float(x) for x in tl["ends"]]
            total_dur = float(tl["total_duration"])
            cues = {k: float(v) for k, v in (tl.get("cues") or {}).items()}
            caption_chunks = build_caption_chunks([{"words": tl.get("words", [])}], [0.0], max_words=3)
            mix_wav = def_mix if def_mix.exists() else None
        else:
            metas, starts, ends, total_dur = synthesize_or_estimate_audio(spec, out_dir, skip_tts=skip_tts)
            caption_chunks = build_caption_chunks(metas, starts, max_words=3)
    else:
        metas, starts, ends, total_dur = synthesize_or_estimate_audio(spec, out_dir, skip_tts=skip_tts)
        caption_chunks = build_caption_chunks(metas, starts, max_words=3)

    html_path = out_dir / "index.html"
    html_path.write_text(
        build_scene_html(
            spec, starts, ends, total_dur, caption_chunks,
            cues=cues, width=width, height=height,
        ),
        encoding="utf-8",
    )
    if not out_mp4:
        (out_dir / "spec.json").write_text(json.dumps(spec_raw, indent=2), encoding="utf-8")
        (out_dir / "caption.txt").write_text(spec.get("caption", "").strip() + "\n", encoding="utf-8")
        (out_dir / "meta.json").write_text(
            json.dumps(
                {
                    "id": spec["id"],
                    "version": int(spec.get("version", 1)),
                    "title": spec.get("title", spec["id"]),
                    "format": spec.get("format", "animal_3d_build"),
                    "species": spec["species"],
                    "duration": total_dur,
                    "fps": fps,
                    "width": width,
                    "height": height,
                    "beats": len(spec["beats"]),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    qa_out = qa_jpg or (out_dir / "qa_strip.jpg")
    if probe:
        run_webgl(
            html_path, total_dur, probe=True, qa_jpg=qa_out,
            fps=fps, probe_frames=8, width=width, height=height, crf=crf,
        )
        return qa_out

    if mix_wav is None or not mix_wav.exists():
        mix_wav = out_dir / "audio" / "mix.wav"
        print(f"[AUDIO] Building two-pass -14 LUFS mix -> {mix_wav} ({total_dur:.2f}s)")
        build_two_pass_audio_mix(spec, metas, starts, ends, total_dur, mix_wav)
    stats = measure_lufs(mix_wav)
    print(f"[AUDIO] Measured LUFS ({mix_wav.name}): I={stats.get('input_i')} TP={stats.get('input_tp')} LRA={stats.get('input_lra')}")

    target_mp4 = out_mp4 or (out_dir / "final_reel.mp4")
    run_webgl(
        html_path, total_dur, probe=False, audio_path=mix_wav, out_mp4=target_mp4,
        qa_jpg=qa_out, fps=fps, width=width, height=height, crf=crf,
    )
    return target_mp4


def main() -> None:
    ap = argparse.ArgumentParser(description="Real-3D WebGL2 Animal Build-and-Fail Engine v2")
    ap.add_argument("--script", type=Path, default=None, help="JSON spec file path")
    ap.add_argument("--flagship", action="store_true", help="Render built-in animal_01_cheetah_overheat v2")
    ap.add_argument("--out", type=Path, default=None, help="Output dir inside BASE/out/")
    ap.add_argument("--probe", action="store_true", help="Fast 8-frame GPU contact sheet probe")
    ap.add_argument("--render", action="store_true", help="Full render + audio mix")
    ap.add_argument("--no-tts", action="store_true", help="Skip TTS (probe timing estimate only)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--crf", type=int, default=23)
    ap.add_argument("--audio", type=Path, default=None, help="Explicit master WAV path")
    ap.add_argument("--timeline", type=Path, default=None, help="Explicit timeline_v2.json path")
    ap.add_argument("--out-mp4", type=Path, default=None, help="Explicit output MP4 path")
    ap.add_argument("--qa-jpg", type=Path, default=None, help="Explicit QA contact sheet path")
    args = ap.parse_args()

    if args.script:
        spec = json.loads(args.script.read_text(encoding="utf-8"))
    else:
        spec = FLAGSHIP_SPEC

    do_probe = args.probe or not args.render
    res = render_animal_3d_build(
        spec,
        out_dir=args.out,
        probe=do_probe,
        skip_tts=args.no_tts and do_probe,
        fps=args.fps,
        width=args.width,
        height=args.height,
        crf=args.crf,
        audio_path=args.audio,
        timeline_path=args.timeline,
        out_mp4=args.out_mp4,
        qa_jpg=args.qa_jpg,
    )
    print(f"[DONE] Output -> {res}")


if __name__ == "__main__":
    main()
