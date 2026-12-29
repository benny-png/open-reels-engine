#!/usr/bin/env python3
"""Broadcast-grade 3-layer $0 SFX, CC0 Music & Mastering Engine (v2).

Replaces robotic NumPy sine-drones/MIDI marimbas with:
  - Curated real CC0 music library in `assets/music_cc0/` (crossfade looping,
    climax bloom envelope, surgical silence vacuums, clean tail fade-out).
  - Real studio SFX & recorded CC0 Freesound foley in priority order:
      1. `assets/ready_packs/sfx/` (20 studio MP3s) + `assets/sfx/` (7 files)
      2. `assets/sfx_cache/foley/` (13 verified CC0 Freesound foley recordings)
      3. Live/cached Openverse CC0 Freesound lookup (strict `source=freesound&license=cc0`)
         with graceful fallback to closest local real pack clip (minimal synth only if
         completely offline and local assets are absent).
  - Pitch micro-variation (±3–5%) on repeated cues, ambient bed layering,
    dynamic RMS sidechain ducking (12.5–16 dB), optional 30fps RMS+FFT envelope JSON,
    post-tightening-safe timing (`tighten_dead_air=False` default), avsync QA (<=20ms),
    and two-pass linear FFmpeg loudnorm (-14.0 LUFS / -1.8 dBTP) preserving crest >= 9 dB.

100% backwards-compatible public API:
  master_reel_audio(vo_path, cues, out_wav, duration, music_mood="editorial_pulse", silent_mode=False, **kwargs)
  synth_music_bed(duration, mood="editorial_pulse", seed=7, ...)
  load_sfx_clip(kind, use_openverse=False, seed=42, dur_override=None, ...)
  tighten_dead_air(audio, max_gap_s=0.12, threshold_db=-38.0, hold_silence=False)
  tighten_dead_air_with_map(audio, max_gap_s=0.12, threshold_db=-38.0, hold_silence=False)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent
LOCAL_SFX_DIR = ROOT / "assets" / "sfx"
READY_SFX_DIR = ROOT / "assets" / "ready_packs" / "sfx"
FOLEY_DIR = ROOT / "assets" / "sfx_cache" / "foley"
OPENVERSE_CACHE_DIR = ROOT / "assets" / "sfx_cache"
MUSIC_DIR = ROOT / "assets" / "music_cc0"
SFXWRIGHT_PATH = ROOT / "vendor_skills" / "sfxwright"
SR = 48000

# Mood alias map -> curated real CC0 music track filename in assets/music_cc0/
MUSIC_MOOD_MAP: dict[str, str] = {
    "emotional_piano": "emotional_piano.mp3",
    "minimal_piano": "emotional_piano.mp3",
    "warm_ambient": "emotional_piano.mp3",
    "piano": "emotional_piano.mp3",
    "story": "emotional_piano.mp3",
    "groove_beat": "groove_beat.mp3",
    "groove": "groove_beat.mp3",
    "synth_pulse": "groove_beat.mp3",
    "lofi": "groove_beat.mp3",
    "warm_lofi": "groove_beat.mp3",
    "upbeat_grid": "groove_beat.mp3",
    "soul_beat": "groove_beat.mp3",
    "chillhop": "groove_beat.mp3",
    "editorial_pulse": "editorial_pulse.mp3",
    "dark_pulse": "editorial_pulse.mp3",
    "editorial": "editorial_pulse.mp3",
    "tech": "editorial_pulse.mp3",
    "pulse": "editorial_pulse.mp3",
    "explainer": "editorial_pulse.mp3",
    "cinematic_tension": "cinematic_tension.mp3",
    "tension": "cinematic_tension.mp3",
    "cinematic": "cinematic_tension.mp3",
    "dark": "cinematic_tension.mp3",
    "dramatic": "cinematic_tension.mp3",
    "suspense": "cinematic_tension.mp3",
    "phonk": "cinematic_tension.mp3",
    "phonk_drive": "cinematic_tension.mp3",
    "electro_snap": "groove_beat.mp3",
    "tech_pulse": "editorial_pulse.mp3",
    "march_drama": "cinematic_tension.mp3",
    "liminal_3am": "cinematic_tension.mp3",
}

AMBIENT_MAP: dict[str, tuple[str, str]] = {
    "ocean": ("foley", "ocean_ambience.mp3"),
    "ocean_ambience": ("foley", "ocean_ambience.mp3"),
    "waves": ("foley", "ocean_ambience.mp3"),
    "rain": ("ready", "ambient/ambient_rain_loop.mp3"),
    "rain_ambience": ("ready", "ambient/ambient_rain_loop.mp3"),
    "spaceship": ("ready", "ambient/ambient_spaceship_engine_loop.mp3"),
    "spaceship_engine": ("ready", "ambient/ambient_spaceship_engine_loop.mp3"),
    "engine": ("ready", "ambient/ambient_spaceship_engine_loop.mp3"),
}

# Real studio & CC0 Freesound cue registry.
# Priority: ("ready", relpath in assets/ready_packs/sfx) | ("local", relpath in assets/sfx)
#           | ("foley", relpath in assets/sfx_cache/foley)
# Every cue has at least one real audio file; `ov_query` enables optional Openverse CC0 lookup.
CUE_DEFAULTS: dict[str, dict[str, Any]] = {
    # --- Whooshes & transitions ---
    "whoosh": {"gain_db": -10.5, "max_dur": 0.70, "sources": [("ready", "whooshes/whoosh_appear_flip_quick.mp3"), ("local", "whoosh-fast-transition.mp3")], "ov_query": "rising whoosh"},
    "whoosh_flip": {"gain_db": -10.5, "max_dur": 0.65, "sources": [("ready", "whooshes/whoosh_appear_flip_quick.mp3"), ("local", "whoosh-fast-transition.mp3")], "ov_query": "quick flip whoosh"},
    "whoosh_burst": {"gain_db": -10.0, "max_dur": 0.75, "sources": [("ready", "whooshes/whoosh_appear_burst.mp3"), ("local", "whoosh-fast-transition.mp3")], "ov_query": "whoosh burst"},
    "whoosh_zoom": {"gain_db": -10.5, "max_dur": 0.75, "sources": [("ready", "whooshes/whoosh_move_zoom_in.mp3"), ("local", "whoosh-fast-transition.mp3")], "ov_query": "zoom whoosh"},
    "whoosh_reverse": {"gain_db": -11.0, "max_dur": 0.85, "sources": [("ready", "whooshes/whoosh_reverse_medium_strong.mp3"), ("local", "whoosh-fast-transition.mp3")], "ov_query": "reverse whoosh"},
    "swish": {"gain_db": -13.0, "max_dur": 0.38, "sources": [("local", "light-pop-whoosh.mp3"), ("ready", "whooshes/whoosh_appear_flip_quick.mp3")], "ov_query": "soft swish"},
    "wipe": {"gain_db": -12.0, "max_dur": 0.42, "sources": [("local", "light-pop-whoosh.mp3"), ("ready", "whooshes/whoosh_appear_flip_quick.mp3")], "ov_query": "air wipe swoosh"},
    # --- Impacts & hits ---
    "impact": {"gain_db": -7.0, "max_dur": 0.85, "sources": [("ready", "impacts/impact_boom_hit_strong.mp3"), ("local", "whoosh-impact.mp3")], "ov_query": "sub bass impact hit"},
    "impact_boom_drop": {"gain_db": -6.5, "max_dur": 1.15, "sources": [("ready", "impacts/impact_boom_drop_strong.mp3"), ("ready", "impacts/impact_bass_sub_drop_medium.mp3")], "ov_query": "boom sub drop"},
    "impact_boom_hit": {"gain_db": -6.5, "max_dur": 0.85, "sources": [("ready", "impacts/impact_boom_hit_strong.mp3"), ("local", "whoosh-impact.mp3")], "ov_query": "cinematic boom hit"},
    "impact_808": {"gain_db": -7.5, "max_dur": 0.90, "sources": [("ready", "impacts/impact_bass_808_medium.mp3"), ("ready", "impacts/impact_bass_sub_drop_medium.mp3")], "ov_query": "808 bass hit"},
    "sub_drop": {"gain_db": -7.5, "max_dur": 1.10, "sources": [("ready", "impacts/impact_bass_sub_drop_medium.mp3"), ("ready", "impacts/impact_boom_drop_strong.mp3")], "ov_query": "sub drop"},
    "boom": {"gain_db": -6.5, "max_dur": 1.00, "sources": [("ready", "impacts/impact_boom_drop_strong.mp3"), ("ready", "impacts/impact_boom_hit_strong.mp3")], "ov_query": "deep boom"},
    "slam": {"gain_db": -7.0, "max_dur": 0.70, "sources": [("foley", "wood_thud.mp3"), ("ready", "impacts/impact_boom_hit_strong.mp3")], "ov_query": "heavy slam thud"},
    "stamp": {"gain_db": -8.0, "max_dur": 0.55, "sources": [("foley", "wood_thud.mp3"), ("ready", "ui_clicks/ui_click_latch_firm.mp3")], "ov_query": "rubber stamp thud"},
    # --- Risers & fallers ---
    "riser": {"gain_db": -12.5, "max_dur": 1.30, "sources": [("ready", "risers/riser_1s_strong.mp3"), ("ready", "risers/riser_2s_strong.mp3")], "ov_query": "cinematic riser"},
    "riser_1s": {"gain_db": -12.0, "max_dur": 1.30, "sources": [("ready", "risers/riser_1s_strong.mp3")], "ov_query": "short riser"},
    "riser_2s": {"gain_db": -12.5, "max_dur": 2.30, "sources": [("ready", "risers/riser_2s_strong.mp3")], "ov_query": "two second riser"},
    "riser_dramatic": {"gain_db": -12.5, "max_dur": 2.60, "sources": [("ready", "risers/riser_dramatic_film.mp3"), ("ready", "risers/riser_2s_strong.mp3")], "ov_query": "dramatic film riser"},
    "faller": {"gain_db": -12.0, "max_dur": 1.25, "sources": [("ready", "risers/faller_1s_strong.mp3"), ("ready", "impacts/impact_bass_sub_drop_medium.mp3")], "ov_query": "downer faller sfx"},
    # --- UI, clicks, ticks & typing ---
    "click": {"gain_db": -12.5, "max_dur": 0.25, "sources": [("ready", "ui_clicks/ui_click_mouse_firm.mp3"), ("local", "click_002.ogg")], "ov_query": "mouse click"},
    "click_mouse": {"gain_db": -12.5, "max_dur": 0.25, "sources": [("ready", "ui_clicks/ui_click_mouse_firm.mp3"), ("local", "click_002.ogg")], "ov_query": "mouse click"},
    "click_latch": {"gain_db": -12.0, "max_dur": 0.30, "sources": [("ready", "ui_clicks/ui_click_latch_firm.mp3"), ("local", "click_002.ogg")], "ov_query": "latch click"},
    "click_snap": {"gain_db": -12.0, "max_dur": 0.28, "sources": [("ready", "ui_clicks/ui_click_snap_firm.mp3"), ("local", "select_002.ogg")], "ov_query": "ui snap click"},
    "tick": {"gain_db": -14.5, "max_dur": 0.14, "sources": [("local", "tick_001.ogg"), ("foley", "type_key.mp3")], "ov_query": "soft tick"},
    "pop": {"gain_db": -11.5, "max_dur": 0.35, "sources": [("foley", "boing_pop.mp3"), ("local", "select_002.ogg")], "ov_query": "ui pop"},
    "boing_pop": {"gain_db": -11.0, "max_dur": 0.45, "sources": [("foley", "boing_pop.mp3"), ("local", "select_002.ogg")], "ov_query": "pop bubble ui"},
    "boing": {"gain_db": -11.0, "max_dur": 0.45, "sources": [("foley", "boing_pop.mp3"), ("local", "select_002.ogg")], "ov_query": "boing pop"},
    "type_key": {"gain_db": -13.0, "max_dur": 0.22, "sources": [("foley", "type_key.mp3"), ("local", "click_002.ogg")], "ov_query": "mechanical keyboard key"},
    "key": {"gain_db": -13.0, "max_dur": 0.22, "sources": [("foley", "type_key.mp3"), ("local", "click_002.ogg")], "ov_query": "keyboard key click"},
    "camera_shutter": {"gain_db": -11.0, "max_dur": 0.50, "sources": [("foley", "camera_shutter.mp3"), ("ready", "ui_clicks/ui_click_snap_firm.mp3")], "ov_query": "camera shutter click"},
    "shutter": {"gain_db": -11.0, "max_dur": 0.50, "sources": [("foley", "camera_shutter.mp3"), ("ready", "ui_clicks/ui_click_snap_firm.mp3")], "ov_query": "camera shutter"},
    # --- Paper & physical CC0 foley ---
    "paper_flip": {"gain_db": -11.5, "max_dur": 0.90, "sources": [("ready", "paper/paper_book_pages_flip.mp3"), ("ready", "paper/paper_page_turn.mp3")], "ov_query": "book page flip"},
    "paper_slide": {"gain_db": -12.0, "max_dur": 0.70, "sources": [("ready", "paper/paper_foley_slide.mp3"), ("ready", "paper/paper_page_turn.mp3")], "ov_query": "paper slide"},
    "paper_turn": {"gain_db": -12.0, "max_dur": 0.70, "sources": [("ready", "paper/paper_page_turn.mp3"), ("ready", "paper/paper_foley_slide.mp3")], "ov_query": "page turn"},
    "hammer_wood": {"gain_db": -8.0, "max_dur": 0.95, "sources": [("foley", "hammer_wood.mp3"), ("foley", "wood_thud.mp3")], "ov_query": "hammer nail wood"},
    "hammer": {"gain_db": -8.0, "max_dur": 0.95, "sources": [("foley", "hammer_wood.mp3"), ("foley", "wood_thud.mp3")], "ov_query": "hammer wood"},
    "wood_thud": {"gain_db": -7.5, "max_dur": 0.75, "sources": [("foley", "wood_thud.mp3"), ("ready", "impacts/impact_boom_hit_strong.mp3")], "ov_query": "heavy wood thud"},
    "wood_creak": {"gain_db": -11.0, "max_dur": 0.85, "sources": [("foley", "wood_creak.mp3")], "ov_query": "wood creak"},
    "footstep_wood": {"gain_db": -11.0, "max_dur": 0.45, "sources": [("foley", "footstep_wood.mp3")], "ov_query": "footstep wood"},
    "footstep": {"gain_db": -11.0, "max_dur": 0.45, "sources": [("foley", "footstep_wood.mp3")], "ov_query": "footstep"},
    "pencil_scratch": {"gain_db": -11.5, "max_dur": 0.65, "sources": [("foley", "pencil_scratch.mp3"), ("ready", "paper/paper_foley_slide.mp3")], "ov_query": "pencil scratch paper"},
    "pencil": {"gain_db": -11.5, "max_dur": 0.65, "sources": [("foley", "pencil_scratch.mp3")], "ov_query": "pencil writing"},
    "metal_clank": {"gain_db": -9.5, "max_dur": 0.70, "sources": [("foley", "metal_clank.mp3")], "ov_query": "metal clank"},
    "clank": {"gain_db": -9.5, "max_dur": 0.70, "sources": [("foley", "metal_clank.mp3")], "ov_query": "metal clank drop"},
    "sail_flap": {"gain_db": -11.5, "max_dur": 0.75, "sources": [("foley", "sail_flap.mp3")], "ov_query": "cloth flap wind"},
    "error_buzz": {"gain_db": -11.5, "max_dur": 0.50, "sources": [("foley", "error_buzz.mp3")], "ov_query": "error buzzer ui"},
    "cash_buzz": {"gain_db": -11.5, "max_dur": 0.50, "sources": [("foley", "error_buzz.mp3")], "ov_query": "error buzz"},
    "buzz": {"gain_db": -11.5, "max_dur": 0.50, "sources": [("foley", "error_buzz.mp3")], "ov_query": "short buzzer"},
    # --- Tonal chimes & payoffs (NO cheesy Mario coin beeps!) ---
    "bell_triumph": {"gain_db": -10.5, "max_dur": 1.85, "sources": [("foley", "bell_triumph.mp3"), ("local", "confirmation_001.ogg")], "ov_query": "bright chime bell"},
    "bell": {"gain_db": -10.5, "max_dur": 1.85, "sources": [("foley", "bell_triumph.mp3"), ("local", "confirmation_001.ogg")], "ov_query": "bell ding"},
    "confetti_sparkle": {"gain_db": -10.5, "max_dur": 1.85, "sources": [("foley", "bell_triumph.mp3"), ("local", "confirmation_001.ogg")], "ov_query": "sparkle chime"},
    "chime": {"gain_db": -11.5, "max_dur": 1.25, "sources": [("foley", "bell_triumph.mp3"), ("local", "confirmation_001.ogg")], "ov_query": "soft chime ding"},
    "coin": {"gain_db": -11.5, "max_dur": 0.85, "sources": [("foley", "bell_triumph.mp3"), ("local", "confirmation_001.ogg")], "ov_query": "metallic coin chime"},
    "confirm": {"gain_db": -12.0, "max_dur": 0.55, "sources": [("local", "confirmation_001.ogg"), ("foley", "bell_triumph.mp3")], "ov_query": "ui confirmation"},
    # --- Ambience (also usable via cues or ambient_bed) ---
    "ocean_ambience": {"gain_db": -22.0, "max_dur": 18.0, "sources": [("foley", "ocean_ambience.mp3")], "ov_query": "ocean waves"},
    "rain_ambience": {"gain_db": -22.0, "max_dur": 18.0, "sources": [("ready", "ambient/ambient_rain_loop.mp3")], "ov_query": "rain ambience"},
    "spaceship_ambience": {"gain_db": -22.0, "max_dur": 18.0, "sources": [("ready", "ambient/ambient_spaceship_engine_loop.mp3")], "ov_query": "spaceship hum"},
    # --- Cross-pipeline micro-foley aliases (real studio/CC0 sources first!) ---
    "keycap_click": {"gain_db": -12.5, "max_dur": 0.20, "sources": [("foley", "type_key.mp3"), ("local", "click_002.ogg")]},
    "cmd_chord": {"gain_db": -10.5, "max_dur": 0.35, "sources": [("ready", "ui_clicks/ui_click_latch_firm.mp3"), ("local", "select_002.ogg")]},
    "cash_stamp": {"gain_db": -7.5, "max_dur": 0.55, "sources": [("foley", "wood_thud.mp3"), ("ready", "ui_clicks/ui_click_latch_firm.mp3")]},
    "notif_pop": {"gain_db": -11.0, "max_dur": 0.35, "sources": [("foley", "boing_pop.mp3"), ("local", "select_002.ogg")]},
    "fix_ding": {"gain_db": -10.5, "max_dur": 0.85, "sources": [("local", "confirmation_001.ogg"), ("foley", "bell_triumph.mp3")]},
    "star_tick": {"gain_db": -13.0, "max_dur": 0.16, "sources": [("local", "tick_001.ogg"), ("foley", "type_key.mp3")]},
    "follow_chime": {"gain_db": -10.5, "max_dur": 0.70, "sources": [("local", "confirmation_001.ogg"), ("foley", "bell_triumph.mp3")]},
    "dm_whoosh": {"gain_db": -10.5, "max_dur": 0.55, "sources": [("ready", "whooshes/whoosh_appear_flip_quick.mp3"), ("local", "light-pop-whoosh.mp3")]},
    "wipe_snap": {"gain_db": -10.0, "max_dur": 0.38, "sources": [("ready", "ui_clicks/ui_click_snap_firm.mp3"), ("local", "light-pop-whoosh.mp3")]},
    "hammer_hit": {"gain_db": -7.5, "max_dur": 0.80, "sources": [("foley", "hammer_wood.mp3"), ("foley", "wood_thud.mp3")]},
    "wood_crack": {"gain_db": -8.0, "max_dur": 0.75, "sources": [("foley", "wood_creak.mp3"), ("foley", "wood_thud.mp3")]},
    "body_thud": {"gain_db": -6.8, "max_dur": 0.70, "sources": [("foley", "wood_thud.mp3"), ("ready", "impacts/impact_boom_hit_strong.mp3")]},
    "hatch_triumph": {"gain_db": -9.5, "max_dur": 1.85, "sources": [("foley", "bell_triumph.mp3"), ("local", "confirmation_001.ogg")]},
    "boot_stomp": {"gain_db": -9.5, "max_dur": 0.42, "sources": [("foley", "footstep_wood.mp3"), ("foley", "wood_thud.mp3")]},
    "iron_groan": {"gain_db": -10.0, "max_dur": 1.00, "sources": [("foley", "wood_creak.mp3"), ("foley", "metal_clank.mp3")]},
    "bolt_snap": {"gain_db": -6.5, "max_dur": 0.55, "sources": [("foley", "metal_clank.mp3"), ("ready", "ui_clicks/ui_click_snap_firm.mp3")]},
    "bridge_crash": {"gain_db": -6.0, "max_dur": 1.40, "sources": [("ready", "impacts/impact_boom_drop_strong.mp3"), ("foley", "wood_thud.mp3")]},
    "water_splash": {"gain_db": -8.5, "max_dur": 1.15, "sources": [("foley", "ocean_ambience.mp3"), ("ready", "whooshes/whoosh_appear_burst.mp3")]},
    "sodium_hum": {"gain_db": -19.0, "max_dur": 8.0, "sources": [("ready", "ambient/ambient_spaceship_engine_loop.mp3")]},
    "car_idle": {"gain_db": -18.0, "max_dur": 8.0, "sources": [("ready", "ambient/ambient_spaceship_engine_loop.mp3")]},
    "ps2_chime": {"gain_db": -11.0, "max_dur": 1.10, "sources": [("local", "confirmation_001.ogg"), ("foley", "bell_triumph.mp3")]},
    "crt_static": {"gain_db": -11.0, "max_dur": 0.65, "sources": [("foley", "error_buzz.mp3"), ("ready", "ambient/ambient_rain_loop.mp3")]},
    "crt_power_off": {"gain_db": -8.0, "max_dur": 0.65, "sources": [("ready", "risers/faller_1s_strong.mp3"), ("ready", "ui_clicks/ui_click_snap_firm.mp3")]},
    "head_snap_glitch": {"gain_db": -8.5, "max_dur": 0.42, "sources": [("foley", "error_buzz.mp3"), ("ready", "ui_clicks/ui_click_snap_firm.mp3")]},
}

_AUDIO_CACHE: dict[str, np.ndarray] = {}


# ---------------------------------------------------------------------------
# Basic WAV / DSP helpers (pure NumPy + stdlib + FFmpeg)
# ---------------------------------------------------------------------------

def _db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def _lin_to_db(lin: float, floor_db: float = -96.0) -> float:
    return float(max(floor_db, 20.0 * math.log10(max(lin, 1e-12))))


def _soft_clip(x: np.ndarray, drive: float = 1.0) -> np.ndarray:
    if drive == 1.0:
        return np.tanh(x * 1.05) / np.tanh(1.05)
    return np.tanh(x * drive) / np.tanh(drive)


def _fft_bandpass(x: np.ndarray, sr: int, lo_hz: float, hi_hz: float, order: float = 2.0) -> np.ndarray:
    n = len(x)
    if n == 0:
        return x
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(x)
    hp = 1.0 / (1.0 + (lo_hz / np.maximum(freqs, 1.0)) ** (2.0 * order)) if lo_hz > 0 else 1.0
    lp = 1.0 / (1.0 + (freqs / max(hi_hz, 10.0)) ** (2.0 * order)) if hi_hz > 0 else 1.0
    out = np.fft.irfft(spec * hp * lp, n=n)
    return out.astype(np.float32)


def _write_wav_stereo(path: Path, data: np.ndarray, sr: int = SR) -> None:
    """Write float32 [N, 2] or [N] array in [-1, 1] as 48kHz 16-bit PCM WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)
    pcm = np.clip(arr, -1.0, 1.0)
    pcm_i16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_i16.tobytes())


def _read_audio_ffmpeg(path: Path, sr: int = SR, channels: int = 2) -> np.ndarray:
    """Decode any audio/video file to float32 [N, channels] via FFmpeg."""
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-i", str(path),
        "-vn", "-ar", str(sr), "-ac", str(channels),
        "-f", "f32le", "pipe:1",
    ]
    r = subprocess.run(cmd, capture_output=True, check=True)
    arr = np.frombuffer(r.stdout, dtype=np.float32)
    if channels == 1:
        return arr.copy()
    usable = (len(arr) // channels) * channels
    return arr[:usable].reshape(-1, channels).copy()


def _read_audio_cached(path: Path, sr: int = SR) -> np.ndarray:
    key = f"{path.resolve()}@{sr}"
    if key not in _AUDIO_CACHE:
        _AUDIO_CACHE[key] = _read_audio_ffmpeg(path, sr=sr, channels=2)
    return _AUDIO_CACHE[key].copy()


def _normalize_peak(x: np.ndarray, target_peak: float = 0.85) -> np.ndarray:
    pk = float(np.max(np.abs(x))) if len(x) else 0.0
    if pk < 1e-6:
        return x
    return (x * (target_peak / pk)).astype(np.float32)


def _to_stereo(x: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """Convert mono float32 to stereo using constant-power pan in [-1, 1]."""
    if x.ndim == 2:
        if abs(pan) < 1e-4:
            return x.astype(np.float32)
        p = max(-1.0, min(1.0, pan))
        l_g = math.cos((p + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
        r_g = math.sin((p + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
        return np.stack([x[:, 0] * l_g, x[:, 1] * r_g], axis=1).astype(np.float32)
    p = max(-1.0, min(1.0, pan))
    ang = (p + 1.0) * math.pi * 0.25
    return np.stack([x * math.cos(ang), x * math.sin(ang)], axis=1).astype(np.float32)


def _resample_pitch(x: np.ndarray, semitones: float) -> np.ndarray:
    """Resample audio slightly for organic pitch variation (±3–5%)."""
    if abs(semitones) < 1e-3 or len(x) < 32:
        return x
    ratio = 2.0 ** (semitones / 12.0)
    new_len = max(16, int(round(len(x) / ratio)))
    idx = np.linspace(0.0, len(x) - 1, new_len, dtype=np.float32)
    idx0 = np.floor(idx).astype(np.int64)
    idx1 = np.minimum(len(x) - 1, idx0 + 1)
    frac = (idx - idx0).astype(np.float32)
    if x.ndim == 2:
        out = x[idx0] * (1.0 - frac[:, None]) + x[idx1] * frac[:, None]
    else:
        out = x[idx0] * (1.0 - frac) + x[idx1] * frac
    return out.astype(np.float32)


def _peak_sample_index(x: np.ndarray) -> int:
    """Locate the strongest 4ms transient peak (matches verify_avsync detector)."""
    mono = np.mean(np.abs(x), axis=1) if x.ndim == 2 else np.abs(x)
    diff_env = np.abs(np.diff(mono, prepend=0.0))
    win = max(1, int(0.004 * SR))
    if len(diff_env) <= win:
        return int(np.argmax(diff_env)) if len(diff_env) else 0
    kernel = np.ones(win, dtype=np.float32) / win
    env = np.convolve(diff_env, kernel, mode="same")
    return int(np.argmax(env))


def _loop_with_crossfade(src: np.ndarray, n_target: int, xfade_s: float = 1.6) -> np.ndarray:
    """Seamlessly loop stereo audio to exact length n_target using equal-power crossfades."""
    if len(src) == 0:
        return np.zeros((n_target, 2), dtype=np.float32)
    if len(src) >= n_target:
        return src[:n_target].copy()
    xf = min(int(xfade_s * SR), max(1, len(src) // 5))
    out = src.copy()
    t = np.linspace(0.0, math.pi * 0.5, xf, dtype=np.float32)
    fade_out = np.cos(t)[:, None]
    fade_in = np.sin(t)[:, None]
    while len(out) < n_target:
        head = src[:xf] * fade_in
        tail = out[-xf:] * fade_out
        out = np.concatenate([out[:-xf], tail + head, src[xf:]], axis=0)
    return out[:n_target].astype(np.float32)


# ---------------------------------------------------------------------------
# Minimal last-resort offline synth (ONLY if real asset packs are missing)
# ---------------------------------------------------------------------------

def synth_sfx(kind: str, seed: int = 42, dur_override: float | None = None) -> np.ndarray:
    """Last-resort minimal procedural fallback (tick/click/sub-thump/air swish only)."""
    rng = np.random.default_rng(seed)
    k = kind.lower().strip()
    if k in ("impact", "impact_boom_drop", "impact_boom_hit", "boom", "slam", "sub_drop"):
        dur = dur_override or 0.36
        n = int(dur * SR)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        ph = 2.0 * np.pi * np.cumsum(38.0 + 90.0 * np.exp(-t * 28.0)) / SR
        y = np.sin(ph) * np.exp(-t * 9.5) * np.minimum(1.0, t / 0.002)
        return _normalize_peak(_to_stereo(_soft_clip(y, 1.3)), 0.85)
    if k in ("whoosh", "swish", "wipe", "whoosh_flip", "whoosh_zoom", "dm_whoosh", "wipe_snap"):
        dur = dur_override or 0.34
        n = int(dur * SR)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        nz = _fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 350, 2600)
        y = nz * (np.sin(np.pi * t / dur) ** 2.0)
        return _normalize_peak(_to_stereo(y), 0.78)
    if k in ("crt_power_off",):
        dur = dur_override or 0.55
        n = int(dur * SR)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        ph = 2.0 * np.pi * np.cumsum(14000.0 * np.exp(-t * 9.0) + 60.0) / SR
        snap = _fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 2000, 9000) * np.exp(-t * 45.0)
        y = 0.55 * np.sin(ph) * np.exp(-t * 6.5) + 0.65 * snap
        return _normalize_peak(_to_stereo(_soft_clip(y, 1.4)), 0.85)
    if k in ("head_snap_glitch", "crt_static"):
        dur = dur_override or 0.36
        n = int(dur * SR)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        nz = _fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 1200, 8200)
        gate = (np.sin(2.0 * np.pi * 24.0 * t) > 0.0).astype(np.float32) if k == "head_snap_glitch" else np.ones(n, dtype=np.float32)
        y = nz * gate * np.exp(-t * 4.0)
        return _normalize_peak(_to_stereo(y), 0.80)
    if k in ("bolt_snap",):
        dur = dur_override or 0.28
        n = int(dur * SR)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        crack = _fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 900, 8500) * np.exp(-t * 55.0)
        ping = (np.sin(2.0 * np.pi * 1680 * t) + 0.5 * np.sin(2.0 * np.pi * 2940 * t)) * np.exp(-t * 22.0)
        return _normalize_peak(_to_stereo(_soft_clip(crack + 0.45 * ping, 1.8)), 0.90)
    if k in ("water_splash",):
        dur = dur_override or 0.85
        n = int(dur * SR)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        nz = _fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 300, 5200)
        env = np.minimum(1.0, t / 0.025) * np.exp(-t * 3.4)
        return _normalize_peak(_to_stereo(nz * env), 0.82)
    # Minimal dry crisp click/tick (no cheesy tonal coin beeps!)
    dur = dur_override or 0.045
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = _fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 1800, 6800) * np.exp(-t * 180.0)
    return _normalize_peak(_to_stereo(nz), 0.72)


# ---------------------------------------------------------------------------
# Real CC0 Music Bed Loader (BANNED: robotic sine drones & MIDI marimbas!)
# ---------------------------------------------------------------------------

def _resolve_music_path(mood: str) -> Path | None:
    m = (mood or "editorial_pulse").lower().strip()
    if m in ("none", "silent", "off"):
        return None
    p = Path(mood)
    if p.exists() and p.is_file():
        return p
    fname = MUSIC_MOOD_MAP.get(m)
    if fname and (MUSIC_DIR / fname).exists():
        return MUSIC_DIR / fname
    # Direct filename match
    if (MUSIC_DIR / f"{m}.mp3").exists():
        return MUSIC_DIR / f"{m}.mp3"
    # Default real CC0 fallback
    for fallback in ("editorial_pulse.mp3", "groove_beat.mp3", "emotional_piano.mp3", "cinematic_tension.mp3"):
        fp = MUSIC_DIR / fallback
        if fp.exists():
            return fp
    return None


def synth_music_bed(
    duration: float,
    mood: str = "editorial_pulse",
    seed: int = 7,
    offset_s: float = 0.0,
    climax_at: float | None = None,
    fade_in_s: float = 0.12,
    fade_out_s: float = 0.75,
) -> np.ndarray:
    """Load and shape a real CC0 studio music bed at 48kHz stereo.

    NOTE: Robotic NumPy sine-drones and MIDI marimbas are permanently removed.
    This function retains its legacy name solely for backwards compatibility.
    """
    del seed  # kept for signature compatibility
    n = max(1, int(round(duration * SR)))
    m = (mood or "editorial_pulse").lower().strip()
    if m in ("none", "silent", "off"):
        return np.zeros((n, 2), dtype=np.float32)

    music_path = _resolve_music_path(m)
    if music_path is None:
        print(f"[SFX v2] WARNING: no CC0 music file found for mood='{m}' in {MUSIC_DIR}; returning silence (sine drone banned).")
        return np.zeros((n, 2), dtype=np.float32)

    src = _read_audio_cached(music_path, sr=SR)
    if offset_s > 0 and len(src) > int(offset_s * SR) + SR:
        src = src[int(offset_s * SR):]

    # Gentle RMS normalize music bed to -16 dBFS nominal before mixing/ducking
    mono = np.mean(src, axis=1)
    src_rms = float(np.sqrt(np.mean(mono ** 2) + 1e-12))
    target_rms = _db_to_lin(-16.0)
    src = src * (target_rms / max(src_rms, 1e-5))
    pk = float(np.max(np.abs(src)))
    if pk > 0.90:
        src *= 0.90 / pk

    bed = _loop_with_crossfade(src, n, xfade_s=1.8)

    # Optional climax musical bloom/swell envelope (+2.5 dB soft crest around climax_at)
    if climax_at is not None and 0.0 <= climax_at <= duration:
        t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
        bloom = 1.0 + (_db_to_lin(2.8) - 1.0) * np.exp(-((t - climax_at) / 1.35) ** 2)
        bed *= bloom[:, None]

    # Clean fade-in & guaranteed tail fade-out down to silence (NEVER rising drone tail!)
    if fade_in_s > 0:
        fi = min(n, int(fade_in_s * SR))
        bed[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None] ** 0.8
    if fade_out_s > 0:
        fo = min(n, int(fade_out_s * SR))
        # Cosine fade down to 0 so final tail drops cleanly below -50 dB
        curve = (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32)))) ** 1.35
        bed[-fo:] *= curve[:, None]

    return np.clip(bed, -0.95, 0.95).astype(np.float32)


def _load_ambient_bed(ambient_bed: str | Path | None, duration: float, fade_out_s: float = 0.75) -> np.ndarray:
    n = max(1, int(round(duration * SR)))
    if not ambient_bed:
        return np.zeros((n, 2), dtype=np.float32)
    key = str(ambient_bed).strip()
    p = Path(key)
    if not (p.exists() and p.is_file()):
        spec = AMBIENT_MAP.get(key.lower())
        if not spec:
            return np.zeros((n, 2), dtype=np.float32)
        bucket, rel = spec
        p = (FOLEY_DIR / rel) if bucket == "foley" else (READY_SFX_DIR / rel)
        if not p.exists():
            return np.zeros((n, 2), dtype=np.float32)
    src = _read_audio_cached(p, sr=SR)
    mono = np.mean(src, axis=1)
    src_rms = float(np.sqrt(np.mean(mono ** 2) + 1e-12))
    src = src * (_db_to_lin(-18.0) / max(src_rms, 1e-5))
    amb = _loop_with_crossfade(src, n, xfade_s=1.2)
    fi = min(n, int(0.35 * SR))
    fo = min(n, int(max(0.15, fade_out_s) * SR))
    amb[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    amb[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
    return amb.astype(np.float32)


def _apply_silence_windows(bed: np.ndarray, windows: list[tuple[float, ...]] | None) -> np.ndarray:
    """Apply smooth surgical silence vacuums / stop-downs on the music bed.

    Each tuple may be `(start_s, end_s)` (defaults to -30 dB mute) or
    `(start_s, end_s, duck_db)`.
    """
    if not windows:
        return bed
    out = bed.copy()
    n = len(out)
    ramp_dn = max(1, int(0.022 * SR))
    ramp_up = max(1, int(0.032 * SR))
    for w in windows:
        if len(w) < 2:
            continue
        t0 = max(0.0, float(w[0]))
        t1 = min(n / SR, float(w[1]))
        duck_db = float(w[2]) if len(w) >= 3 else -30.0
        if t1 <= t0:
            continue
        i0 = int(round(t0 * SR))
        i1 = int(round(t1 * SR))
        floor_lin = _db_to_lin(duck_db)
        env = np.full(i1 - i0, floor_lin, dtype=np.float32)
        rd = min(ramp_dn, len(env) // 2)
        ru = min(ramp_up, len(env) // 2)
        if rd > 0:
            env[:rd] = np.linspace(1.0, floor_lin, rd, dtype=np.float32)
        if ru > 0:
            env[-ru:] = np.linspace(floor_lin, 1.0, ru, dtype=np.float32)
        out[i0:i1] *= env[:, None]
    return out


# ---------------------------------------------------------------------------
# Layer 2: Openverse CC0 Freesound client (strict license=cc0 & source=freesound)
# ---------------------------------------------------------------------------

def fetch_openverse_cc0(query: str, cache_dir: Path = OPENVERSE_CACHE_DIR, timeout: int = 8) -> dict[str, Any] | None:
    """Query Openverse API strictly for CC0 Freesound SFX previews and cache locally.

    Returns dict {path, title, creator, license, source_url, sha256} or None on offline/miss/429.
    """
    q = (query or "").strip()
    if not q:
        return None
    cache_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", q.lower()).strip("_")[:48]
    meta_path = cache_dir / f"{slug}.json"
    wav_path = cache_dir / f"{slug}.wav"
    if meta_path.exists() and wav_path.exists() and wav_path.stat().st_size > 1000:
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            meta["path"] = str(wav_path)
            return meta
        except Exception:
            pass

    params = urllib.parse.urlencode({
        "q": q,
        "source": "freesound",
        "license": "cc0",
        "page_size": "5",
    })
    url = f"https://api.openverse.org/v1/audio/?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SpeedyAIReels-SFX/2.0 (+local)"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

    picked = None
    for item in (payload.get("results") or []):
        dur_ms = int(item.get("duration") or 0)
        a_url = item.get("url") or ""
        if not a_url or (item.get("license") or "").lower() != "cc0" or item.get("source") != "freesound":
            continue
        if 0 < dur_ms <= 4500:
            picked = item
            break
    if not picked:
        return None

    try:
        tmp_dl = cache_dir / f"{slug}.dl"
        dl_req = urllib.request.Request(picked["url"], headers={"User-Agent": "SpeedyAIReels-SFX/2.0 (+local)"})
        with urllib.request.urlopen(dl_req, timeout=timeout) as resp:
            raw = resp.read()
        if len(raw) < 512:
            return None
        tmp_dl.write_bytes(raw)
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(tmp_dl), "-ar", str(SR), "-ac", "2", "-t", "2.5", str(wav_path)],
            check=True,
        )
        tmp_dl.unlink(missing_ok=True)
        sha = hashlib.sha256(wav_path.read_bytes()).hexdigest()[:16]
        meta = {
            "query": q,
            "title": picked.get("title"),
            "creator": picked.get("creator"),
            "license": "cc0",
            "source": "freesound",
            "source_url": picked.get("foreign_landing_url") or picked.get("url"),
            "duration_ms": picked.get("duration"),
            "sha256": sha,
            "path": str(wav_path),
        }
        meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return meta
    except Exception:
        return None


def _resolve_local_source(bucket: str, rel: str) -> Path | None:
    if bucket == "ready":
        p = READY_SFX_DIR / rel
    elif bucket == "local":
        p = LOCAL_SFX_DIR / rel
    elif bucket == "foley":
        p = FOLEY_DIR / rel
    else:
        p = Path(rel)
    return p if p.exists() else None


def load_sfx_clip(
    kind: str,
    use_openverse: bool = False,
    seed: int = 42,
    dur_override: float | None = None,
    pitch_semitones: float = 0.0,
    pan: float = 0.0,
) -> tuple[np.ndarray, str]:
    """Load real SFX in priority order:
      1. `assets/ready_packs/sfx/` (20 studio MP3s) & `assets/sfx/` (7 files)
      2. `assets/sfx_cache/foley/` (13 verified CC0 Freesound foley recordings)
      3. Direct path if `kind` is an existing audio file path
      4. Openverse CC0 Freesound cache/API lookup (if `use_openverse=True` or unmapped query)
      5. Minimal procedural fallback ONLY if completely missing locally
    """
    k_raw = (kind or "pop").strip()
    k = k_raw.lower()

    arr: np.ndarray | None = None
    src_label = ""

    # Direct file path cue support
    kp = Path(k_raw)
    if kp.exists() and kp.is_file():
        arr = _read_audio_cached(kp, sr=SR)
        src_label = f"file:{kp.name}"
    else:
        spec = CUE_DEFAULTS.get(k)
        # 1+2. Real local studio packs + CC0 Freesound foley library
        if spec:
            for bucket, rel in spec.get("sources", []):
                fp = _resolve_local_source(bucket, rel)
                if fp is not None:
                    try:
                        arr = _read_audio_cached(fp, sr=SR)
                        src_label = f"{bucket}:{rel}"
                        break
                    except Exception:
                        continue
            max_dur = float(dur_override or spec["max_dur"])
            ov_query = spec.get("ov_query")
        else:
            # Fuzzy fallback match inside local foley/ready packs before hitting network
            max_dur = float(dur_override or 1.2)
            ov_query = k_raw
            for folder_lbl, folder in (("foley", FOLEY_DIR), ("ready", READY_SFX_DIR), ("local", LOCAL_SFX_DIR)):
                if not folder.exists():
                    continue
                for f in sorted(folder.rglob("*")):
                    if f.is_file() and f.suffix.lower() in (".mp3", ".ogg", ".wav") and k in f.stem.lower():
                        try:
                            arr = _read_audio_cached(f, sr=SR)
                            src_label = f"{folder_lbl}:{f.relative_to(folder)}"
                            break
                        except Exception:
                            continue
                if arr is not None:
                    break

        # 3. Openverse CC0 Freesound cache/API (only if explicitly requested or unmapped miss)
        if (arr is None or (use_openverse and not spec)) and ov_query:
            ov = fetch_openverse_cc0(ov_query)
            if ov and Path(ov["path"]).exists():
                try:
                    arr = _read_audio_ffmpeg(Path(ov["path"]), sr=SR, channels=2)
                    src_label = f"openverse_cc0:{ov.get('title', '?')}"
                except Exception:
                    pass

        # 4. Closest local real clip before synth
        if arr is None:
            fallback_p = _resolve_local_source("local", "select_002.ogg") or _resolve_local_source("foley", "boing_pop.mp3")
            if fallback_p:
                try:
                    arr = _read_audio_cached(fallback_p, sr=SR)
                    src_label = f"local_fallback:{fallback_p.name}"
                except Exception:
                    pass

        if arr is None:
            arr = synth_sfx(k, seed=seed, dur_override=dur_override)
            src_label = f"procedural:{k}"

        max_n = int(max(0.06, max_dur) * SR)
        if len(arr) > max_n:
            arr = arr[:max_n].copy()
            fade = min(len(arr), int(0.035 * SR))
            arr[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]

    # Subtle pitch micro-variation + stereo pan for organic realism
    if abs(pitch_semitones) > 1e-3:
        arr = _resample_pitch(arr, pitch_semitones)
    arr = _to_stereo(arr, pan=pan)
    return _normalize_peak(arr, 0.85), src_label


# ---------------------------------------------------------------------------
# Layer 3: Dead-air tightening (+ time-remap), ducking, RMS envelope & mastering
# ---------------------------------------------------------------------------

def tighten_dead_air_with_map(
    audio: np.ndarray,
    max_gap_s: float = 0.12,
    threshold_db: float = -38.0,
    hold_silence: bool = False,
) -> tuple[np.ndarray, list[tuple[float, float, float]]]:
    """Tighten inter-beat silence gaps to <= max_gap_s AND return exact time-remap segments.

    Returns:
      (tight_audio, segments) where each segment is `(orig_start_s, orig_end_s, new_start_s)`.
    """
    if hold_silence or len(audio) == 0:
        return audio, [(0.0, len(audio) / SR, 0.0)]
    mono = np.mean(np.abs(audio), axis=1) if audio.ndim == 2 else np.abs(audio)
    frame = int(0.010 * SR)  # 10ms frames
    n_frames = len(mono) // frame
    if n_frames < 4:
        return audio, [(0.0, len(audio) / SR, 0.0)]
    rms = np.sqrt(np.mean(mono[: n_frames * frame].reshape(n_frames, frame) ** 2, axis=1) + 1e-12)
    thresh = _db_to_lin(threshold_db)
    active = rms >= thresh

    idx_active = np.where(active)[0]
    if len(idx_active) == 0:
        return audio, [(0.0, len(audio) / SR, 0.0)]
    pad_f = 2
    max_gap_f = max(1, int(round(max_gap_s / 0.010)))

    keep_chunks: list[np.ndarray] = []
    segments: list[tuple[float, float, float]] = []
    new_pos = 0
    start_f = max(0, int(idx_active[0]) - pad_f)
    end_f = min(n_frames, int(idx_active[-1]) + pad_f + 1)

    i = start_f
    while i < end_f:
        if active[i]:
            j = i
            while j < end_f and active[j]:
                j += 1
            chunk = audio[i * frame : j * frame]
            keep_chunks.append(chunk)
            segments.append((round(i * 0.010, 4), round(j * 0.010, 4), round(new_pos / SR, 4)))
            new_pos += len(chunk)
            i = j
        else:
            j = i
            while j < end_f and not active[j]:
                j += 1
            keep_f = min(j - i, max_gap_f)
            chunk = audio[i * frame : (i + keep_f) * frame]
            keep_chunks.append(chunk)
            segments.append((round(i * 0.010, 4), round((i + keep_f) * 0.010, 4), round(new_pos / SR, 4)))
            new_pos += len(chunk)
            i = j

    if not keep_chunks:
        return audio, [(0.0, len(audio) / SR, 0.0)]
    return np.concatenate(keep_chunks, axis=0).astype(np.float32), segments


def tighten_dead_air(
    audio: np.ndarray,
    max_gap_s: float = 0.12,
    threshold_db: float = -38.0,
    hold_silence: bool = False,
) -> np.ndarray:
    """Backwards-compatible wrapper returning only the tightened audio array."""
    out, _ = tighten_dead_air_with_map(
        audio, max_gap_s=max_gap_s, threshold_db=threshold_db, hold_silence=hold_silence
    )
    return out


_TIGHTEN_FN = tighten_dead_air_with_map


def remap_time(t_orig: float, segments: list[tuple[float, float, float]]) -> float:
    """Map an original timestamp onto post-tightened audio time using segments."""
    if not segments:
        return t_orig
    for o0, o1, n0 in segments:
        if t_orig < o0:
            return n0
        if o0 <= t_orig <= o1:
            return n0 + (t_orig - o0)
    o0, o1, n0 = segments[-1]
    return n0 + (o1 - o0)


def _sidechain_duck(
    bed: np.ndarray,
    vo: np.ndarray,
    duck_db: float = -14.0,
    attack_ms: float = 20.0,
    release_ms: float = 220.0,
) -> np.ndarray:
    """Smooth dynamic RMS sidechain ducking (12.5–16 dB pocket under VO, breathes in pauses)."""
    n = len(bed)
    vo_mono = np.mean(np.abs(vo), axis=1) if vo.ndim == 2 else np.abs(vo)
    if len(vo_mono) < n:
        vo_mono = np.pad(vo_mono, (0, n - len(vo_mono)))
    else:
        vo_mono = vo_mono[:n]

    step = int(0.010 * SR)  # 10ms RMS envelope
    m = max(1, n // step)
    env_raw = np.sqrt(np.mean(vo_mono[: m * step].reshape(m, step) ** 2, axis=1) + 1e-12)
    # Continuous soft threshold above -36 dBFS -> full duck above -22 dBFS
    lo = _db_to_lin(-36.0)
    hi = _db_to_lin(-22.0)
    speaking = np.clip((env_raw - lo) / max(hi - lo, 1e-6), 0.0, 1.0).astype(np.float32)

    att_c = math.exp(-10.0 / max(attack_ms, 1.0))
    rel_c = math.exp(-10.0 / max(release_ms, 1.0))
    sm = np.zeros(m, dtype=np.float32)
    val = 0.0
    for i in range(m):
        target = speaking[i]
        coeff = att_c if target > val else rel_c
        val = coeff * val + (1.0 - coeff) * target
        sm[i] = val
    duck_lin = _db_to_lin(duck_db)
    gain_env_10ms = 1.0 - sm * (1.0 - duck_lin)
    gain_full = np.interp(
        np.arange(n, dtype=np.float32),
        np.arange(m, dtype=np.float32) * step,
        gain_env_10ms,
    ).astype(np.float32)
    return (bed * gain_full[:, None]).astype(np.float32)


def export_audio_rms_envelope(wav_path: Path, out_json: Path, fps: int = 30, n_bands: int = 8) -> dict[str, Any]:
    """Compute normalized 30fps RMS + peak + log-spaced FFT bands for real audio-reactive visuals."""
    arr = _read_audio_ffmpeg(wav_path, sr=SR, channels=2)
    mono = np.mean(arr, axis=1)
    hop = max(1, int(round(SR / fps)))
    win = max(hop, int(round(SR / fps * 1.5)))
    n_frames = max(1, int(math.ceil(len(mono) / hop)))
    padded = np.pad(mono, (0, n_frames * hop + win))
    hann = np.hanning(win).astype(np.float32)
    freqs = np.fft.rfftfreq(win, d=1.0 / SR)
    edges = np.geomspace(50.0, 12000.0, n_bands + 1)
    band_masks = [(freqs >= edges[b]) & (freqs < edges[b + 1]) for b in range(n_bands)]

    rms_vals: list[float] = []
    pk_vals: list[float] = []
    bands_raw: list[list[float]] = []
    for i in range(n_frames):
        seg = padded[i * hop : i * hop + hop]
        rms_vals.append(float(np.sqrt(np.mean(seg ** 2) + 1e-12)))
        pk_vals.append(float(np.max(np.abs(seg))))
        wseg = padded[i * hop : i * hop + win] * hann
        spec = np.abs(np.fft.rfft(wseg))
        bands_raw.append([float(np.mean(spec[m])) if np.any(m) else 0.0 for m in band_masks])

    max_rms = max(max(rms_vals), 1e-6)
    max_pk = max(max(pk_vals), 1e-6)
    b_arr = np.asarray(bands_raw, dtype=np.float32)
    b_max = np.maximum(np.percentile(b_arr, 98, axis=0), 1e-6)
    b_norm = np.clip(b_arr / b_max[None, :], 0.0, 1.0)

    payload = {
        "fps": fps,
        "duration_s": round(len(mono) / SR, 3),
        "n_frames": n_frames,
        "rms": [round(min(1.0, v / max_rms), 4) for v in rms_vals],
        "peak": [round(min(1.0, v / max_pk), 4) for v in pk_vals],
        "bands": [[round(float(x), 4) for x in row] for row in b_norm],
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload), encoding="utf-8")
    return payload


def measure_audio_stats(wav_path: Path) -> dict[str, Any]:
    """Measure integrated LUFS, True Peak, RMS dB, Crest Factor (median & overall), DR, and silence %."""
    r = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(wav_path), "-af", "loudnorm=I=-14:TP=-1.8:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    ln: dict[str, Any] = json.loads(m.group(0)) if m else {}

    arr = _read_audio_ffmpeg(wav_path, sr=SR, channels=2)
    mono = np.mean(arr, axis=1)
    rms = float(np.sqrt(np.mean(mono ** 2) + 1e-12))
    peak = float(np.max(np.abs(arr)) + 1e-12)
    crest_overall = _lin_to_db(peak) - _lin_to_db(rms)

    # 250ms window median crest factor (matches micro_bible_visual_sound.md benchmark!)
    w250 = int(0.250 * SR)
    nw = len(mono) // w250
    if nw > 0:
        blocks = mono[: nw * w250].reshape(nw, w250)
        b_rms = np.sqrt(np.mean(blocks ** 2, axis=1) + 1e-12)
        b_pk = np.max(np.abs(blocks), axis=1) + 1e-12
        active_b = b_rms > _db_to_lin(-45.0)
        crests = 20.0 * np.log10(b_pk[active_b] / b_rms[active_b]) if np.any(active_b) else np.array([crest_overall])
        crest_med = float(np.median(crests))
    else:
        crest_med = crest_overall

    # 50ms frame silence ratio (< -42 dB) & DR
    fr = int(0.050 * SR)
    nf = len(mono) // fr
    if nf > 0:
        fr_rms = np.sqrt(np.mean(mono[: nf * fr].reshape(nf, fr) ** 2, axis=1) + 1e-12)
        sil_pct = float(np.mean(fr_rms < _db_to_lin(-42.0)) * 100.0)
        p95 = float(np.percentile(fr_rms, 95))
        p20 = float(np.percentile(fr_rms, 20))
        dr_db = _lin_to_db(p95) - _lin_to_db(max(p20, 1e-5))
    else:
        sil_pct = 0.0
        dr_db = 0.0

    def _f(val: Any, default: float = -99.0) -> float:
        try:
            v = float(val)
            return v if math.isfinite(v) else default
        except Exception:
            return default

    return {
        "lufs": round(_f(ln.get("input_i")), 2),
        "true_peak_db": round(_f(ln.get("input_tp"), _lin_to_db(peak)), 2),
        "lra": round(_f(ln.get("input_lra"), 0.0), 2),
        "rms_db": round(_lin_to_db(rms), 2),
        "peak_db": round(_lin_to_db(peak), 2),
        "crest_db": round(crest_overall, 2),
        "crest_med_db": round(crest_med, 2),
        "dr_db": round(dr_db, 2),
        "silence_pct": round(sil_pct, 2),
        "duration_s": round(len(mono) / SR, 3),
        "loudnorm_raw": ln,
    }


def _two_pass_loudnorm(
    in_wav: Path,
    out_wav: Path,
    target_i: float = -14.0,
    target_tp: float = -1.8,
    target_lra: float = 11.0,
) -> dict[str, Any]:
    stats1 = measure_audio_stats(in_wav)
    ln = stats1.get("loudnorm_raw") or {}
    in_i = ln.get("input_i")
    in_tp = ln.get("input_tp")
    in_lra = ln.get("input_lra")
    in_th = ln.get("input_thresh")
    off = ln.get("target_offset")
    if all(v is not None for v in (in_i, in_tp, in_lra, in_th, off)) and float(in_i) > -60.0:
        af = (
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"
            f":measured_I={in_i}:measured_TP={in_tp}:measured_LRA={in_lra}"
            f":measured_thresh={in_th}:offset={off}:linear=true:print_format=summary"
        )
    else:
        af = f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    # Tight true-peak safety limiter at -1.9 dBTP (0.80 linear) so AAC mux stays <= -1.5 dBTP
    full_af = f"{af},alimiter=limit=0.80:level=disabled"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(in_wav), "-af", full_af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    return measure_audio_stats(out_wav)


def verify_avsync(audio_path: Path, cues: list[dict[str, Any]], max_lag_ms: float = 20.0, window_ms: float = 120.0) -> dict[str, Any]:
    """Verify transient peaks land within <= max_lag_ms of every requested cue time."""
    arr = _read_audio_ffmpeg(audio_path, sr=SR, channels=2)
    mono = np.mean(np.abs(arr), axis=1)
    diff_env = np.abs(np.diff(mono, prepend=0.0))
    win = max(1, int(0.004 * SR))
    env = np.convolve(diff_env, np.ones(win, dtype=np.float32) / win, mode="same")
    noise_floor = float(np.percentile(env, 40)) + 1e-6

    checks: list[dict[str, Any]] = []
    max_abs_lag = 0.0
    matched = 0
    for c in cues:
        t_s = float(c.get("time_s", c.get("t", c.get("time_ms", 0.0) / 1000.0)))
        if t_s < 0 or t_s * SR >= len(env):
            checks.append({"event": c.get("event", c.get("type", "sfx")), "target_ms": round(t_s * 1000.0, 1), "lag_ms": None, "ok": False, "note": "out_of_range"})
            continue
        center = int(round(t_s * SR))
        half_w = int(round((window_ms / 1000.0) * SR))
        lo = max(0, center - half_w)
        hi = min(len(env), center + half_w)
        seg = env[lo:hi]
        inner_hw = int(round(0.045 * SR))
        ilo = max(0, center - inner_hw)
        ihi = min(len(env), center + inner_hw)
        iseg = env[ilo:ihi]
        if len(iseg) and float(np.max(iseg)) > noise_floor * 2.2:
            pk_idx = ilo + int(np.argmax(iseg))
            pk_val = float(np.max(iseg))
        else:
            pk_idx = lo + int(np.argmax(seg))
            pk_val = float(np.max(seg))
        lag_ms = (pk_idx - center) * 1000.0 / SR
        snr = pk_val / noise_floor
        ok = (abs(lag_ms) <= max_lag_ms) and (snr > 1.8)
        if ok:
            matched += 1
        max_abs_lag = max(max_abs_lag, abs(lag_ms))
        checks.append({
            "event": c.get("event", c.get("type", "sfx")),
            "target_ms": round(t_s * 1000.0, 1),
            "peak_ms": round(pk_idx * 1000.0 / SR, 1),
            "lag_ms": round(lag_ms, 1),
            "snr": round(snr, 2),
            "ok": ok,
        })

    return {
        "total_cues": len(cues),
        "matched_ok": matched,
        "max_lag_ms": round(max_abs_lag, 1),
        "threshold_ms": max_lag_ms,
        "passed": (matched == len(cues)) and (max_abs_lag <= max_lag_ms),
        "checks": checks,
        "sfxwright_installed": SFXWRIGHT_PATH.exists(),
    }


def _place_clip(bus: np.ndarray, clip: np.ndarray, start_s: float, gain_db: float) -> tuple[int, int]:
    gain = _db_to_lin(gain_db)
    n_bus = len(bus)
    st = int(round(start_s * SR))
    src_st = 0
    if st < 0:
        src_st = -st
        st = 0
    if st >= n_bus or src_st >= len(clip):
        return (0, 0)
    avail = min(n_bus - st, len(clip) - src_st)
    bus[st : st + avail] += clip[src_st : src_st + avail] * gain
    return (st, st + avail)


def master_reel_audio(
    vo_path: str | Path | None,
    cues: list[dict[str, Any]] | None,
    out_wav: str | Path,
    duration: float,
    music_mood: str = "editorial_pulse",
    silent_mode: bool = False,
    hold_silence: bool = False,
    use_openverse: bool = False,
    keep_sfx_stem: bool = False,
    *,
    tighten_dead_air: bool = False,
    silence_windows: list[tuple[float, ...]] | None = None,
    stop_downs: list[tuple[float, ...]] | None = None,
    ambient_bed: str | Path | None = None,
    ambient_gain_db: float = -26.0,
    music_gain_db: float | None = None,
    music_offset_s: float = 0.0,
    vo_duck_db: float = -14.0,
    climax_at: float | None = None,
    tail_fade_s: float = 0.75,
    audio_rms_path: str | Path | None = None,
    pitch_variation: bool = True,
) -> dict[str, Any]:
    """Build and master a broadcast-ready 48kHz stereo WAV (-14.0 LUFS / -1.8 dBTP).

    IMPORTANT (v2 drift fix):
      `tighten_dead_air` defaults to `False` so pre-aligned VO timestamps NEVER drift!
      Pass `tighten_dead_air=True` ONLY if re-aligning captions afterwards (returns `time_remap`).
    """
    cues = list(cues or [])
    out_path = Path(out_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    dur = max(0.5, float(duration))
    n_total = int(round(dur * SR))

    # 1. Voiceover bus (NO silent post-alignment drift!)
    vo_bus = np.zeros((n_total, 2), dtype=np.float32)
    has_vo = False
    time_remap: list[tuple[float, float, float]] = [(0.0, dur, 0.0)]
    if not silent_mode and vo_path and Path(vo_path).exists():
        raw_vo = _read_audio_ffmpeg(Path(vo_path), sr=SR, channels=2)
        if tighten_dead_air and not hold_silence:
            raw_vo, time_remap = _TIGHTEN_FN(raw_vo, max_gap_s=0.12, hold_silence=False)
        vo_mono = _fft_bandpass(np.mean(raw_vo, axis=1), SR, 75.0, 14500.0)
        vo_norm = _normalize_peak(np.stack([vo_mono, vo_mono], axis=1), 0.86)
        copy_n = min(n_total, len(vo_norm))
        vo_bus[:copy_n] = vo_norm[:copy_n]
        has_vo = copy_n > 0

    # 2. Real CC0 Music Bed + optional ambient bed + climax bloom + silence vacuums
    bed_mood = music_mood if music_mood else ("emotional_piano" if silent_mode else "editorial_pulse")
    bed = synth_music_bed(
        dur,
        mood=bed_mood,
        offset_s=music_offset_s,
        climax_at=climax_at,
        fade_in_s=0.10,
        fade_out_s=tail_fade_s,
    )
    if has_vo:
        # Dynamic RMS sidechain pocket: bed sits cleanly ~12.5–16 dB beneath active VO, breathes in pauses
        base_gain = -6.0 if music_gain_db is None else music_gain_db
        bed = _sidechain_duck(bed * _db_to_lin(base_gain), vo_bus, duck_db=vo_duck_db, attack_ms=20.0, release_ms=220.0)
    else:
        base_gain = (-1.5 if silent_mode else -3.5) if music_gain_db is None else music_gain_db
        bed = bed * _db_to_lin(base_gain)

    # Combine silence_windows [(t0, t1) or (t0, t1, db)] and stop_downs [(t0, dur, db)]
    merged_vacuums: list[tuple[float, ...]] = list(silence_windows or [])
    for sd in (stop_downs or []):
        if len(sd) >= 2:
            t0 = float(sd[0])
            t1 = t0 + float(sd[1])
            db = float(sd[2]) if len(sd) >= 3 else -28.0
            merged_vacuums.append((t0, t1, db))
    bed = _apply_silence_windows(bed, merged_vacuums)

    amb = _load_ambient_bed(ambient_bed, dur, fade_out_s=tail_fade_s)
    if ambient_bed:
        amb *= _db_to_lin(ambient_gain_db)
        if has_vo:
            amb = _sidechain_duck(amb, vo_bus, duck_db=-6.0, attack_ms=30.0, release_ms=280.0)
        amb = _apply_silence_windows(amb, merged_vacuums)

    # 3. Beat-synced real SFX & foley stem with pitch micro-variation & exact transient alignment
    sfx_bus = np.zeros((n_total, 2), dtype=np.float32)
    placed_log: list[dict[str, Any]] = []
    repeat_counts: dict[str, int] = {}
    for idx, cue in enumerate(cues):
        ctype = str(cue.get("type") or cue.get("kind") or "pop").lower().strip()
        spec = CUE_DEFAULTS.get(ctype, CUE_DEFAULTS["pop"])
        t_target = float(cue.get("t", cue.get("time_s", cue.get("time_ms", 0.0) / 1000.0)))
        gain_db = float(cue.get("gain_db", spec["gain_db"]))
        if silent_mode and "gain_db" not in cue:
            gain_db += 2.5

        rep_i = repeat_counts.get(ctype, 0)
        repeat_counts[ctype] = rep_i + 1
        if "pitch_semitones" in cue:
            pitch_st = float(cue["pitch_semitones"])
        elif pitch_variation and rep_i > 0:
            # Deterministic organic ±3.5% pitch micro-variation (±0.60 semitones)
            pattern = (0.45, -0.52, 0.72, -0.35, 0.28, -0.68)
            pitch_st = pattern[(rep_i - 1) % len(pattern)]
        else:
            pitch_st = 0.0
        pan = float(cue.get("pan", 0.0))

        clip, source = load_sfx_clip(
            ctype,
            use_openverse=use_openverse,
            seed=100 + idx,
            dur_override=cue.get("dur"),
            pitch_semitones=pitch_st,
            pan=pan,
        )
        pk_idx = _peak_sample_index(clip)
        start_s = t_target - (pk_idx / SR)
        st_i, en_i = _place_clip(sfx_bus, clip, start_s, gain_db)
        placed_log.append({
            "event": cue.get("event") or ctype,
            "type": ctype,
            "t": round(t_target, 4),
            "peak_offset_ms": round(pk_idx * 1000.0 / SR, 1),
            "gain_db": round(gain_db, 1),
            "pitch_st": round(pitch_st, 2),
            "source": source,
            "placed": en_i > st_i,
        })

    # 4. Sum mix + gentle safety clip (preserves transients & crest >= 9 dB!) + two-pass loudnorm
    mix = _soft_clip(vo_bus + bed + amb + sfx_bus, 1.04)
    # Apply final ultra-short 15ms safety fade at very end to avoid any DC click
    tail_pad = min(n_total, int(0.015 * SR))
    if tail_pad > 0:
        mix[-tail_pad:] *= np.linspace(1.0, 0.0, tail_pad, dtype=np.float32)[:, None]

    with tempfile.TemporaryDirectory(prefix="sfx_eng_") as td:
        tmp_mix = Path(td) / "raw_mix.wav"
        tmp_stem = Path(td) / "sfx_stem.wav"
        _write_wav_stereo(tmp_mix, mix, sr=SR)
        _write_wav_stereo(
            tmp_stem,
            _normalize_peak(sfx_bus, 0.85) if np.max(np.abs(sfx_bus)) > 1e-6 else sfx_bus,
            sr=SR,
        )
        final_stats = _two_pass_loudnorm(tmp_mix, out_path, target_i=-14.0, target_tp=-1.8, target_lra=11.0)
        avsync = (
            verify_avsync(tmp_stem, cues, max_lag_ms=20.0)
            if cues
            else {"total_cues": 0, "matched_ok": 0, "max_lag_ms": 0.0, "passed": True, "checks": []}
        )
        stem_path_str = None
        if keep_sfx_stem:
            stem_out = out_path.with_suffix(".sfx_stem.wav")
            stem_out.write_bytes(tmp_stem.read_bytes())
            stem_path_str = str(stem_out)

    rms_json_str = None
    if audio_rms_path:
        rp = Path(audio_rms_path)
        export_audio_rms_envelope(out_path, rp, fps=30, n_bands=8)
        rms_json_str = str(rp)

    return {
        "out_wav": str(out_path),
        "sfx_stem_wav": stem_path_str,
        "audio_rms_path": rms_json_str,
        "music_mood": bed_mood,
        "music_source": str(_resolve_music_path(bed_mood) or "none"),
        "ambient_bed": str(ambient_bed) if ambient_bed else None,
        "silent_mode": silent_mode,
        "has_vo": has_vo,
        "tightened_vo": bool(tighten_dead_air and not hold_silence),
        "time_remap": time_remap,
        "lufs": final_stats["lufs"],
        "true_peak_db": final_stats["true_peak_db"],
        "rms_db": final_stats["rms_db"],
        "peak_db": final_stats["peak_db"],
        "crest_db": final_stats["crest_db"],
        "crest_med_db": final_stats["crest_med_db"],
        "dr_db": final_stats["dr_db"],
        "silence_pct": final_stats["silence_pct"],
        "duration_s": final_stats["duration_s"],
        "avsync_max_lag_ms": avsync["max_lag_ms"],
        "avsync_passed": avsync["passed"],
        "avsync_report": avsync,
        "cues_placed": placed_log,
    }


def _run_demo() -> int:
    demo_dir = ROOT / "out" / "_sfx_demo"
    demo_dir.mkdir(parents=True, exist_ok=True)
    out_wav = demo_dir / "sfx_demo_master.wav"
    cues = [
        {"type": "impact_boom_drop", "t": 0.30, "event": "hook_slam"},
        {"type": "whoosh_flip", "t": 1.60, "event": "scene_wipe_1"},
        {"type": "hammer_wood", "t": 2.90, "event": "hammer_nail"},
        {"type": "camera_shutter", "t": 4.10, "event": "style_cut"},
        {"type": "type_key", "t": 5.30, "event": "key_tap"},
        {"type": "wood_thud", "t": 6.50, "event": "verdict_slam"},
        {"type": "bell_triumph", "t": 7.80, "event": "gold_payoff"},
    ]
    res = master_reel_audio(
        vo_path=None,
        cues=cues,
        out_wav=out_wav,
        duration=9.0,
        music_mood="editorial_pulse",
        silent_mode=True,
        silence_windows=[(6.05, 6.45, -30.0)],
        climax_at=7.8,
        keep_sfx_stem=True,
    )
    lufs_ok = -15.0 <= res["lufs"] <= -13.0
    tp_ok = res["true_peak_db"] <= -1.5
    sync_ok = res["avsync_passed"] and res["avsync_max_lag_ms"] <= 20.0
    print(json.dumps({
        "out_wav": res["out_wav"],
        "music_source": res["music_source"],
        "lufs": res["lufs"],
        "true_peak_db": res["true_peak_db"],
        "crest_db": res["crest_db"],
        "crest_med_db": res["crest_med_db"],
        "rms_db": res["rms_db"],
        "dr_db": res["dr_db"],
        "silence_pct": res["silence_pct"],
        "avsync_max_lag_ms": res["avsync_max_lag_ms"],
        "checks": {"lufs_ok": lufs_ok, "tp_ok": tp_ok, "avsync_ok": sync_ok},
    }, indent=2))
    return 0 if (lufs_ok and tp_ok and sync_ok) else 1


def main() -> None:
    ap = argparse.ArgumentParser(description="Broadcast v2 3-layer $0 SFX & CC0 Music mastering engine")
    ap.add_argument("--demo", action="store_true", help="Master & verify a 9s demo using real CC0 music & foley")
    ap.add_argument("--check-avsync", type=Path, default=None, help="Verify avsync lag on WAV/MP4")
    ap.add_argument("--cues", type=Path, default=None, help="JSON list of cue dicts for --check-avsync")
    ap.add_argument("--max-lag-ms", type=float, default=20.0)
    ap.add_argument("--openverse", default=None, help="Test-fetch a CC0 Freesound SFX query")
    args = ap.parse_args()

    if args.demo:
        sys.exit(_run_demo())
    if args.openverse:
        meta = fetch_openverse_cc0(args.openverse)
        print(json.dumps(meta or {"status": "offline_or_rate_limited_or_no_cc0_hit"}, indent=2))
        sys.exit(0)
    if args.check_avsync:
        cues = json.loads(args.cues.read_text(encoding="utf-8")) if args.cues else []
        rep = verify_avsync(args.check_avsync, cues, max_lag_ms=args.max_lag_ms)
        print(json.dumps(rep, indent=2))
        sys.exit(0 if rep["passed"] else 1)
    ap.print_help()


if __name__ == "__main__":
    main()
