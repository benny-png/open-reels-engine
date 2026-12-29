#!/usr/bin/env python3
"""Real 3D '2D-in-3D' Painted Cartoon Storytelling Engine (claude-animated-shorts style).

Generates an offline Three.js r169 WebGL2 scene (HTML) with:
- Painted Broughton Valley & Suspension Bridge world (masonry stone towers,
  sagging catenary chains, dynamic suspender rods, 96 individual wooden deck
  planks physically bouncing & snapping, animated specular GLSL river with foam
  ripples, rolling hills, European town houses on both banks, stylized trees,
  period St. George's cross flags, smoke puffs, Break Step aftermath sign).
- Custom two-tone cel/painterly lighting shader (day / golden / midnight / alert)
  with camera-relative sun, untone() PBR-Neutral inversion, and crisp world-only
  depth+normal GLSL ink-edge outlines (NOINK layer for 2D billboards & sky).
- High-res 600x1000 Canvas2D bean-head billboard characters (plum ink #241726,
  stick limbs, shako hats, marching redcoats, smug sword-waving officer, deadpan
  engineer spectator) with walk cycle, blinks, expressions, talking mouth bounce,
  and grounded contact shadows moving dynamically with the bridge deck.
- Flying 3D camera with aerial establishing sweep, deck-level tracking, hero
  close-ups, side-profile X-ray resonance cutaway, bolt-snap + 7-frame flip-shake,
  and golden aftermath pan.
- Kokoro-ONNX am_michael narration + procedural march/ambient bed + SFX cues
  mixed at two-pass -14 LUFS.
- Word-synced clean safe-zone captions (2-4 words, active word #ffd65a).

Usage:
  .venv/bin/python engine_3d_cartoon.py --id story_01_bridge_soldiers_song --probe
  .venv/bin/python engine_3d_cartoon.py --id story_01_bridge_soldiers_song --render
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np

BASE = Path(__file__).resolve().parent
NODE22 = Path(os.environ.get("NODE_BIN") or __import__("shutil").which("node") or "node")
RENDER_MJS = BASE / "render_webgl.mjs"
QUEUE_FILE = BASE / "queue" / "scripts_pack_20.json"
SFX_DIR = BASE / "assets" / "sfx"

sys.path.insert(0, str(BASE))
import tts  # noqa: E402


def _load_story(story_id: str) -> dict[str, Any]:
    items = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    for it in items:
        if it.get("id") == story_id:
            return it
    raise KeyError(f"Story '{story_id}' not found in {QUEUE_FILE}")


def _read_wav_f32(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        nch = w.getnchannels()
        sw = w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported sample width {sw} in {path}")
    if nch > 1:
        data = data.reshape(-1, nch).mean(axis=1)
    return data, sr


def _write_wav_f32_stereo(path: Path, left: np.ndarray, right: np.ndarray, sr: int = 48000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    if peak > 0.98:
        scale = 0.95 / peak
        left = left * scale
        right = right * scale
    inter = np.empty(len(left) * 2, dtype=np.int16)
    inter[0::2] = np.clip(left * 32767.0, -32768, 32767).astype(np.int16)
    inter[1::2] = np.clip(right * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(inter.tobytes())


def _decode_sfx(path: Path, sr: int = 48000) -> np.ndarray:
    if not path.exists():
        return np.zeros(0, dtype=np.float32)
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ar", str(sr), "-ac", "1", "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def _add_at(buf: np.ndarray, sig: np.ndarray, start_s: float, sr: int = 48000, gain: float = 1.0) -> None:
    if sig.size == 0:
        return
    idx = int(round(start_s * sr))
    if idx >= len(buf) or idx + len(sig) <= 0:
        return
    s0 = max(0, -idx)
    d0 = max(0, idx)
    n = min(len(sig) - s0, len(buf) - d0)
    if n > 0:
        buf[d0 : d0 + n] += sig[s0 : s0 + n] * gain


def _synth_snare_hit(sr: int = 48000, accent: bool = False) -> np.ndarray:
    dur = 0.14
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(42 if accent else 7)
    noise = rng.standard_normal(n).astype(np.float32)
    # simple high-pass flavor via diff
    hp = np.diff(noise, prepend=0.0)
    body = np.sin(2.0 * np.pi * (185.0 if accent else 170.0) * t) * np.exp(-t * 42.0)
    snap = hp * np.exp(-t * (28.0 if accent else 36.0))
    return (0.45 * body + 0.55 * snap) * (1.2 if accent else 0.72)


def _synth_bolt_snap(sr: int = 48000) -> np.ndarray:
    dur = 0.9
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(99)
    crack = np.diff(rng.standard_normal(n).astype(np.float32), prepend=0.0) * np.exp(-t * 45.0)
    ping1 = np.sin(2.0 * np.pi * 1680.0 * t + 3.0 * np.exp(-t * 14.0)) * np.exp(-t * 7.0)
    ping2 = np.sin(2.0 * np.pi * 2410.0 * t) * np.exp(-t * 11.0)
    thump = np.sin(2.0 * np.pi * (120.0 * np.exp(-t * 6.0) + 42.0) * t) * np.exp(-t * 8.0)
    return 0.9 * crack + 0.35 * ping1 + 0.22 * ping2 + 0.75 * thump


def _synth_splash(sr: int = 48000) -> np.ndarray:
    dur = 1.6
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(123)
    noise = rng.standard_normal(n).astype(np.float32)
    # cheap band-ish water roar via moving avg
    k = 12
    smooth = np.convolve(noise, np.ones(k, dtype=np.float32) / k, mode="same")
    env = (1.0 - np.exp(-t * 25.0)) * np.exp(-t * 2.1)
    low = np.sin(2.0 * np.pi * (85.0 * np.exp(-t * 3.0) + 32.0) * t) * np.exp(-t * 3.5)
    return (0.75 * smooth * env + 0.45 * low) * 1.15


def _synth_creak(sr: int = 48000) -> np.ndarray:
    dur = 0.55
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    f = 135.0 + 42.0 * np.sin(2.0 * np.pi * 3.2 * t)
    sig = np.sin(2.0 * np.pi * np.cumsum(f) / sr)
    sig = np.tanh(sig * 2.5) * np.sin(np.pi * t / dur)
    return sig.astype(np.float32) * 0.22


def build_audio_and_timeline(
    story: dict[str, Any], out_dir: Path, skip_audio: bool = False
) -> dict[str, Any]:
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    tl_path = out_dir / "timeline.json"
    mix_path = audio_dir / "mix.wav"

    if skip_audio and tl_path.exists() and mix_path.exists():
        print(f"[AUDIO] Reusing cached {tl_path} and {mix_path}")
        return json.loads(tl_path.read_text(encoding="utf-8"))

    sr = 48000
    voice = story.get("voice", "storyteller")
    rate = story.get("rate", "+8%")
    engine = story.get("tts_engine", "kokoro")

    beat_records: list[dict[str, Any]] = []
    all_words: list[dict[str, Any]] = []
    voice_chunks: list[np.ndarray] = []

    cursor = 0.22  # subtle lead-in before first word
    lead_pad = np.zeros(int(round(cursor * sr)), dtype=np.float32)
    voice_chunks.append(lead_pad)

    beats = story.get("beats", [])
    for bi, beat in enumerate(beats):
        bid = beat.get("id", f"beat_{bi:02d}")
        text = beat["voiceover"].strip()
        wav_path = audio_dir / f"beat_{bi:02d}_{bid}.wav"
        meta_path = audio_dir / f"beat_{bi:02d}_{bid}.json"

        meta = None
        if meta_path.exists() and wav_path.exists():
            cached = json.loads(meta_path.read_text(encoding="utf-8"))
            if cached.get("text") == text and cached.get("engine") in ("kokoro", "gemini_tts", "edge"):
                meta = cached
                print(f"[TTS] Cached beat {bi} ({bid}): {meta['engine']} {meta['voice']} {meta['duration']:.2f}s")
        if meta is None:
            print(f"[TTS] Synthesizing beat {bi} ({bid}) via {engine}/{voice}...")
            meta = tts.synthesize_beat(text, wav_path, voice=voice, rate=rate, engine=engine)
            meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        wav_data, wav_sr = _read_wav_f32(wav_path)
        if wav_sr != sr:
            # resample via ffmpeg
            tmp = wav_path.with_suffix(".48k.wav")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav_path), "-ar", str(sr), "-ac", "1", str(tmp)], check=True)
            wav_data, _ = _read_wav_f32(tmp)
            tmp.unlink(missing_ok=True)

        dur = len(wav_data) / sr
        b_start = cursor
        b_end = cursor + dur

        emph_tokens = {
            re.sub(r"[^a-z0-9]+", "", w.lower())
            for w in str(beat.get("emphasis", "")).split()
            if w.strip()
        }
        for w in meta.get("words", []):
            wt = w["text"].strip()
            if not wt:
                continue
            wn = re.sub(r"[^a-z0-9]+", "", wt.lower())
            all_words.append(
                {
                    "text": wt,
                    "start": round(b_start + float(w["start"]), 4),
                    "end": round(b_start + float(w["end"]), 4),
                    "beat_idx": bi,
                    "beat_id": bid,
                    "emph": bool(wn and wn in emph_tokens),
                }
            )

        rec = {
            "idx": bi,
            "id": bid,
            "start": round(b_start, 4),
            "end": round(b_end, 4),
            "duration": round(dur, 4),
            "light": beat.get("light", "day"),
            "mode": beat.get("mode", "normal"),
            "expr": beat.get("expr", "neutral"),
            "rival_expr": beat.get("rival_expr", "deadpan"),
            "two_chars": bool(beat.get("two_chars", False)),
            "tag": beat.get("tag", ""),
            "headline": beat.get("headline", ""),
            "stat": beat.get("stat", ""),
            "stat_label": beat.get("stat_label", ""),
            "emphasis": beat.get("emphasis", ""),
            "cutaway_title": beat.get("cutaway_title", ""),
            "cutaway_sub": beat.get("cutaway_sub", ""),
            "voiceover": text,
        }
        beat_records.append(rec)
        voice_chunks.append(wav_data)

        # Narrative breathing pause between beats
        next_id = beats[bi + 1]["id"] if bi + 1 < len(beats) else None
        if bi == len(beats) - 1:
            gap_s = 0.85
        elif next_id == "crisis":
            gap_s = 0.24
        elif bid == "hook":
            gap_s = 0.22
        else:
            gap_s = 0.16
        voice_chunks.append(np.zeros(int(round(gap_s * sr)), dtype=np.float32))
        cursor = b_end + gap_s

    voice_full = np.concatenate(voice_chunks)
    total_dur = len(voice_full) / sr
    t_arr = np.arange(len(voice_full), dtype=np.float32) / sr

    # Build ambient bed + marching cadence + musical chords
    bed_l = np.zeros_like(voice_full)
    bed_r = np.zeros_like(voice_full)

    # Gentle river wind ambience
    rng = np.random.default_rng(2026)
    wn = rng.standard_normal(len(voice_full)).astype(np.float32)
    wind = np.convolve(wn, np.ones(48, dtype=np.float32) / 48.0, mode="same")
    bed_l += wind * 0.045
    bed_r += np.roll(wind, 320) * 0.045

    # Locate key story moments
    def _b(name: str, default: float = 0.0) -> tuple[float, float]:
        for r in beat_records:
            if r["id"] == name:
                return float(r["start"]), float(r["end"])
        return default, default + 5.0

    hook_s, hook_e = _b("hook")
    setup_s, setup_e = _b("setup")
    turn_s, turn_e = _b("turn")
    xray_s, xray_e = _b("xray")
    crisis_s, crisis_e = _b("crisis")
    twist_s, twist_e = _b("twist")

    snap_t = crisis_s + 0.34 * (crisis_e - crisis_s)
    splash_t = crisis_s + 0.62 * (crisis_e - crisis_s)

    # Marching snare cadence (120 BPM = 0.5s/step) through hook, setup, turn, and early xray
    snare_hi = _synth_snare_hit(sr, accent=True)
    snare_lo = _synth_snare_hit(sr, accent=False)
    step_t = 0.25
    step_idx = 0
    while step_t < snap_t - 0.12:
        in_xray = xray_s <= step_t < xray_e
        gain = 0.095 if not in_xray else 0.045
        if turn_s <= step_t < turn_e:
            gain = 0.125
        hit = snare_hi if (step_idx % 2 == 0) else snare_lo
        pan = 0.55 if (step_idx % 2 == 0) else 0.45
        _add_at(bed_l, hit, step_t, sr, gain * (1.0 - pan * 0.3))
        _add_at(bed_r, hit, step_t, sr, gain * (0.7 + pan * 0.3))
        # Subtle boot thump on the wooden bridge
        th = np.sin(2.0 * np.pi * (95.0 * np.exp(-np.arange(int(0.08 * sr)) / sr * 35.0) + 40.0) * (np.arange(int(0.08 * sr)) / sr)).astype(np.float32) * np.exp(-np.arange(int(0.08 * sr)) / sr * 28.0)
        _add_at(bed_l, th, step_t, sr, gain * 0.9)
        _add_at(bed_r, th, step_t, sr, gain * 0.9)
        step_t += 0.5
        step_idx += 1

    # Gentle British folk march pad / harmonic progression
    music = np.zeros_like(voice_full)
    for r in beat_records:
        s0 = max(0, int(r["start"] * sr))
        s1 = min(len(voice_full), int((r["end"] + 0.18) * sr))
        if s1 <= s0:
            continue
        seg_t = (np.arange(s1 - s0, dtype=np.float32) / sr)
        env = np.minimum(1.0, seg_t / 0.35) * np.minimum(1.0, (seg_t[-1] - seg_t) / 0.35)
        if r["id"] in ("hook", "setup"):
            freqs = (146.83, 220.00, 293.66, 369.99)  # D major
            amp = 0.032
        elif r["id"] == "turn":
            freqs = (164.81, 246.94, 329.63, 392.00)  # E minor -> tension
            amp = 0.036
        elif r["id"] == "xray":
            freqs = (110.00, 164.81, 220.00, 261.63)  # A minor blueprint mystery
            amp = 0.038
        elif r["id"] == "crisis":
            freqs = (130.81, 185.00, 246.94)  # tense tritone drone
            amp = 0.025
        else:
            freqs = (146.83, 220.00, 293.66, 369.99)  # resolved D major golden aftermath
            amp = 0.038
        pad = np.zeros_like(seg_t)
        for fi, f in enumerate(freqs):
            pad += np.sin(2.0 * np.pi * f * seg_t + fi * 0.4) * (0.45 / (fi * 0.35 + 1.0))
        music[s0:s1] += pad * env * amp

    # Duck music slightly under active voice
    win = int(0.06 * sr)
    v_env = np.sqrt(np.convolve(voice_full ** 2, np.ones(win, dtype=np.float32) / win, mode="same"))
    duck = np.clip(1.0 - v_env * 2.4, 0.38, 1.0)
    bed_l += music * duck
    bed_r += np.roll(music, 140) * duck

    # SFX cues
    sfx_whoosh = _decode_sfx(SFX_DIR / "whoosh-fast-transition.mp3", sr)
    sfx_impact = _decode_sfx(SFX_DIR / "whoosh-impact.mp3", sr)
    sfx_pop = _decode_sfx(SFX_DIR / "light-pop-whoosh.mp3", sr)
    sfx_confirm = _decode_sfx(SFX_DIR / "confirmation_001.ogg", sr)
    sfx_click = _decode_sfx(SFX_DIR / "click_002.ogg", sr)

    sfx_l = np.zeros_like(voice_full)
    sfx_r = np.zeros_like(voice_full)

    # Opening hook punch & beat transitions
    _add_at(sfx_l, sfx_pop, max(0.0, hook_s - 0.04), sr, 0.28)
    _add_at(sfx_r, sfx_pop, max(0.0, hook_s - 0.04), sr, 0.28)
    for r in beat_records[1:]:
        _add_at(sfx_l, sfx_whoosh, max(0.0, r["start"] - 0.14), sr, 0.22)
        _add_at(sfx_r, sfx_whoosh, max(0.0, r["start"] - 0.14), sr, 0.22)

    # Creaks during turn / xray
    creak = _synth_creak(sr)
    for ct in (turn_s + 1.1, turn_s + 2.6, xray_s + 1.4, xray_s + 3.0):
        _add_at(sfx_l, creak, ct, sr, 0.30)
        _add_at(sfx_r, creak, ct, sr, 0.22)

    # Blueprint tick
    _add_at(sfx_l, sfx_click, xray_s + 0.1, sr, 0.35)
    _add_at(sfx_r, sfx_click, xray_s + 0.1, sr, 0.35)

    # Dramatic bolt snap & river splash
    bolt_sfx = _synth_bolt_snap(sr)
    splash_sfx = _synth_splash(sr)
    _add_at(sfx_l, bolt_sfx, snap_t, sr, 0.55)
    _add_at(sfx_r, bolt_sfx, snap_t, sr, 0.55)
    _add_at(sfx_l, sfx_impact, snap_t, sr, 0.35)
    _add_at(sfx_r, sfx_impact, snap_t, sr, 0.35)
    _add_at(sfx_l, splash_sfx, splash_t, sr, 0.52)
    _add_at(sfx_r, splash_sfx, splash_t, sr, 0.52)

    # Reveal confirmation chime
    _add_at(sfx_l, sfx_confirm, twist_s + 0.15, sr, 0.26)
    _add_at(sfx_r, sfx_confirm, twist_s + 0.15, sr, 0.26)

    # Master pre-norm mix
    mix_l = voice_full * 0.95 + bed_l * 0.85 + sfx_l * 0.85
    mix_r = voice_full * 0.95 + bed_r * 0.85 + sfx_r * 0.85
    raw_mix = audio_dir / "mix_raw.wav"
    _write_wav_f32_stereo(raw_mix, mix_l, mix_r, sr)

    # Two-pass ffmpeg loudnorm -> -14 LUFS
    p1 = subprocess.run(
        [
            "ffmpeg", "-y", "-v", "info", "-i", str(raw_mix),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", p1.stderr, re.S)
    if m:
        stats = json.loads(m.group(0))
        af = (
            f"loudnorm=I=-14:TP=-1.5:LRA=11:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
    else:
        af = "loudnorm=I=-14:TP=-1.5:LRA=11"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw_mix), "-af", af, "-ar", "48000", "-ac", "2", str(mix_path)],
        check=True,
    )
    raw_mix.unlink(missing_ok=True)

    timeline = {
        "id": story["id"],
        "title": story.get("title", ""),
        "series_tag": story.get("story_data", {}).get("series_tag", "TRUE STORY · PHYSICS"),
        "hero_coat": story.get("story_data", {}).get("hero_coat", "#c7443d"),
        "rival_coat": story.get("story_data", {}).get("rival_coat", "#3b6ea5"),
        "cta_keyword": story.get("cta_keyword", "BRIDGE"),
        "duration": round(total_dur, 4),
        "snap_t": round(snap_t, 4),
        "splash_t": round(splash_t, 4),
        "beats": beat_records,
        "words": all_words,
    }
    tl_path.write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    print(f"[AUDIO] Mixed {total_dur:.2f}s (-14 LUFS) -> {mix_path} ({len(all_words)} words)")
    return timeline


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>3D Cartoon Story</title>
<style>
  @font-face {
    font-family: 'Clash';
    src: url('/assets/fonts/ClashDisplay-Variable.ttf') format('truetype');
    font-weight: 400 700;
  }
  @font-face {
    font-family: 'InterVar';
    src: url('/assets/fonts/Inter-Variable.ttf') format('truetype');
    font-weight: 400 900;
  }
  @font-face {
    font-family: 'Satoshi';
    src: url('/assets/fonts/Satoshi-Variable.ttf') format('truetype');
    font-weight: 400 900;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1080px; height: 1920px; overflow: hidden;
    background: #1a2433;
    font-family: 'InterVar', system-ui, sans-serif;
  }
  #c {
    position: absolute; inset: 0; width: 1080px; height: 1920px; display: block;
  }
  /* Crisp subtle flash overlay */
  #flash {
    position: absolute; inset: 0; background: #fffdf5; opacity: 0; pointer-events: none; z-index: 12;
  }
  /* Blueprint grid subtle overlay during X-ray beat */
  #bp-grid {
    position: absolute; inset: 0; pointer-events: none; z-index: 5; opacity: 0;
    background-image:
      linear-gradient(rgba(96, 224, 255, 0.14) 1.5px, transparent 1.5px),
      linear-gradient(90deg, rgba(96, 224, 255, 0.14) 1.5px, transparent 1.5px);
    background-size: 54px 54px;
    mask-image: radial-gradient(ellipse 90% 72% at 50% 48%, rgba(0,0,0,0.75) 20%, transparent 92%);
    -webkit-mask-image: radial-gradient(ellipse 90% 72% at 50% 48%, rgba(0,0,0,0.75) 20%, transparent 92%);
  }
  /* Minimal floating stat badge — upper safe zone ONLY, never bulky PowerPoint cards */
  #badge-wrap {
    position: absolute; top: 132px; left: 0; right: 0;
    display: flex; flex-direction: column; align-items: center; gap: 10px;
    pointer-events: none; z-index: 14; opacity: 0; transform: translateY(-10px);
  }
  .badge-pill {
    display: inline-flex; align-items: baseline; gap: 14px;
    padding: 12px 30px;
    border-radius: 999px;
    background: #1d1522;
    border: 4.5px solid #ffd65a;
    box-shadow: 0 8px 0 rgba(15, 10, 20, 0.65);
    color: #fff;
  }
  .badge-num {
    font-family: 'Clash', 'InterVar', sans-serif;
    font-weight: 700; font-size: 62px; line-height: 1; color: #ffd65a; letter-spacing: -0.02em;
  }
  .badge-lbl {
    font-family: 'InterVar', sans-serif;
    font-weight: 900; font-size: 28px; letter-spacing: 0.12em; color: #fff8e7;
  }
  .badge-sub {
    font-family: 'InterVar', sans-serif; font-weight: 800; font-size: 24px;
    letter-spacing: 0.08em; color: #fff8e7;
    text-transform: uppercase;
    background: rgba(24, 16, 30, 0.78);
    border: 2px solid rgba(255, 214, 90, 0.45);
    border-radius: 999px;
    padding: 5px 18px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);
  }
  /* Compact blueprint swing analogy mini-diagram (only during X-ray beat) */
  #swing-card {
    position: absolute; top: 215px; right: 56px; width: 320px; height: 260px;
    background: rgba(12, 26, 48, 0.84);
    border: 3.5px solid #63e6ff;
    border-radius: 22px;
    box-shadow: 0 10px 28px rgba(0,0,0,0.45), inset 0 0 28px rgba(99,230,255,0.16);
    z-index: 14; opacity: 0; pointer-events: none; padding: 12px 14px;
    display: flex; flex-direction: column; align-items: center;
  }
  #swing-title {
    font-size: 19px; font-weight: 900; letter-spacing: 0.1em; color: #7ff0ff;
    margin-bottom: 2px; text-transform: uppercase;
  }
  #swing-canvas { width: 288px; height: 198px; }
  /* Clean 2-4 word safe-zone captions ~72% down frame */
  #caps {
    position: absolute; left: 42px; right: 42px; top: 72%;
    transform: translateY(-50%);
    display: flex; flex-wrap: wrap; justify-content: center; align-items: baseline;
    gap: 12px 34px;
    pointer-events: none; z-index: 20;
  }
  .cw {
    font-family: 'InterVar', system-ui, sans-serif;
    font-weight: 900;
    font-size: 64px;
    line-height: 1.08;
    letter-spacing: -0.01em;
    color: #ffffff;
    -webkit-text-stroke: 11px #18101c;
    paint-order: stroke fill;
    filter: drop-shadow(0 6px 0 rgba(16, 10, 22, 0.85));
    transform-origin: center center;
  }
  .cw.active {
    color: #ffd65a;
    transform: scale(1.08);
  }
  /* Tiny corner tag — unobtrusive */
  #tag {
    position: absolute; top: 76px; left: 56px; z-index: 15; pointer-events: none;
    font-size: 23px; font-weight: 900; letter-spacing: 0.12em; color: #fff8e7;
    background: rgba(24, 16, 30, 0.72);
    border: 2.5px solid rgba(255, 214, 90, 0.82);
    padding: 7px 18px; border-radius: 999px;
    text-transform: uppercase;
  }
</style>
<script type="importmap">
{
  "imports": {
    "three": "/assets/three/three.module.js",
    "three/addons/": "/assets/three/jsm/"
  }
}
</script>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<div id="bp-grid"></div>
<div id="flash"></div>
<div id="tag"></div>
<div id="badge-wrap">
  <div class="badge-pill">
    <span class="badge-num" id="b-num"></span>
    <span class="badge-lbl" id="b-lbl"></span>
  </div>
  <div class="badge-sub" id="b-sub"></div>
</div>
<div id="swing-card">
  <div id="swing-title">RESONANCE = SWING</div>
  <canvas id="swing-canvas" width="288" height="198"></canvas>
</div>
<div id="caps"></div>

<script type="module">
import * as THREE from 'three';

const TL = __TIMELINE_JSON__;

// ============================================================
// CONSTANTS & STORY TIMINGS
// ============================================================
const W = 1080, H = 1920;
const NOINK = 3; // Layer excluded from world ink outlines (characters, sky, clouds, fx)
const D0 = 6.0;  // Bridge deck height above river (6.0m ~ 18-20 ft!)
const SPAN_HALF = 30.0;
const TOWER_Z = 27.0;
const DECK_W = 7.2;
const ANCHOR_Z = 38.0;
const TOP_Y = 16.6;
const BOLT_POS = new THREE.Vector3(3.4, D0 + 0.85, ANCHOR_Z);

const BEAT_BY_ID = Object.fromEntries(TL.beats.map(b => [b.id, b]));
const B_HOOK = BEAT_BY_ID.hook || TL.beats[0];
const B_SETUP = BEAT_BY_ID.setup || TL.beats[Math.min(1, TL.beats.length - 1)];
const B_TURN = BEAT_BY_ID.turn || TL.beats[Math.min(2, TL.beats.length - 1)];
const B_XRAY = BEAT_BY_ID.xray || TL.beats[Math.min(3, TL.beats.length - 1)];
const B_CRISIS = BEAT_BY_ID.crisis || TL.beats[Math.min(4, TL.beats.length - 1)];
const B_TWIST = BEAT_BY_ID.twist || TL.beats[TL.beats.length - 1];
const SNAP_T = TL.snap_t;
const SPLASH_T = TL.splash_t;

// ============================================================
// MATH HELPERS
// ============================================================
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
const smoother = (t) => { t = clamp(t, 0, 1); return t * t * t * (t * (t * 6 - 15) + 10); };
const rnd = (s, k = 1) => { const x = Math.sin(s * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
const rad = (d) => d * Math.PI / 180;
const V = (x, y, z) => new THREE.Vector3(x, y, z);

function mulHex(c, m) {
  const n = parseInt(c.slice(1), 16);
  const ch = (v, k) => Math.min(255, Math.max(0, Math.round(v * k))).toString(16).padStart(2, '0');
  return '#' + ch((n >> 16) & 255, m[0]) + ch((n >> 8) & 255, m[1]) + ch(n & 255, m[2]);
}

// ============================================================
// MEASURED LIGHT PRESETS (claude-animated-shorts lights.ts!)
// ============================================================
const PRESETS = {
  day: {
    az: 72, el: 46,
    lit: [1.58, 1.50, 1.33], shade: [0.32, 0.31, 0.40], lift: [0.05, 0.06, 0.11],
    lambert: 0.35, sideK: 0.84, term: 0.22, bounce: [0, 0, 0], sat: 1.08,
    skyC: ['#b8d0ec', '#9cbfea', '#6a9fe0', '#4f8cdb', '#3373cc'], skyE: [0, 3, 9, 18, 42],
    fog: '#b8d0ec', fogNear: 38, fogFar: 320,
    waterNear: '#22a7b6', waterMid: '#167fb2', waterFar: '#1a5596', waterCrest: '#80e4ec', waterGlint: '#ffffff',
    cloudLit: '#fbf8f1', cloudMid: '#e1e5f3', cloudShade: '#c3cbe9',
    sunDisc: '#000000', sunVis: 0,
    charTint: [1.0, 0.96, 0.94], charShade: 0.90,
    gradeMid: 0.59, gradeSat: 1.05, tintS: [0.008, 0.001], vig: 0.11,
  },
  golden: {
    az: 14, el: 10,
    lit: [1.52, 0.72, 0.28], shade: [0.18, 0.18, 0.34], lift: [0.04, 0.06, 0.17],
    lambert: 0.35, sideK: 0.82, term: 0.10, bounce: [0.06, 0.03, 0.0], sat: 1.12,
    skyC: ['#ffc47c', '#f7ae78', '#e8967c', '#c4848e', '#7e6288'], skyE: [0, 4, 11, 22, 42],
    fog: '#efb489', fogNear: 52, fogFar: 360,
    waterNear: '#1e3f72', waterMid: '#3a6298', waterFar: '#d9a48a', waterCrest: '#f0b892', waterGlint: '#ffe4b4',
    cloudLit: '#ffd4ab', cloudMid: '#f2a48f', cloudShade: '#a48ac2',
    sunDisc: '#ffcf9e', sunVis: 1,
    charTint: [1.0, 0.84, 0.66], charShade: 0.92,
    gradeMid: 0.54, gradeSat: 1.14, tintS: [0.018, 0.002], vig: 0.18,
  },
  midnight: {
    az: 58, el: 34,
    lit: [0.62, 0.96, 1.32], shade: [0.10, 0.16, 0.32], lift: [0.03, 0.06, 0.15],
    lambert: 0.35, sideK: 0.80, term: 0.18, bounce: [0.0, 0.05, 0.08], sat: 0.88,
    skyC: ['#2c5985', '#1d3c66', '#14294c', '#0e1d38', '#091326'], skyE: [0, 5, 13, 24, 44],
    fog: '#23446d', fogNear: 48, fogFar: 290,
    waterNear: '#144468', waterMid: '#123254', waterFar: '#1a4268', waterCrest: '#6ce2ff', waterGlint: '#a8f4ff',
    cloudLit: '#547aa8', cloudMid: '#32527c', cloudShade: '#1d3556',
    sunDisc: '#bcefff', sunVis: 0.45,
    charTint: [0.76, 0.90, 1.0], charShade: 0.88,
    gradeMid: 0.49, gradeSat: 1.08, tintS: [0.012, -0.008], vig: 0.24,
  },
  alert: {
    az: 30, el: 22,
    lit: [1.55, 0.72, 0.52], shade: [0.22, 0.15, 0.28], lift: [0.07, 0.03, 0.08],
    lambert: 0.35, sideK: 0.80, term: 0.14, bounce: [0.05, 0.01, 0.01], sat: 1.12,
    skyC: ['#d47452', '#a8484c', '#6e3046', '#3d2238', '#22182b'], skyE: [0, 5, 12, 24, 44],
    fog: '#8e454a', fogNear: 45, fogFar: 300,
    waterNear: '#1a4c62', waterMid: '#243c5c', waterFar: '#944a4c', waterCrest: '#f4c0a8', waterGlint: '#ffd8aa',
    cloudLit: '#e89678', cloudMid: '#8c4e5c', cloudShade: '#4a2b3e',
    sunDisc: '#ffb07c', sunVis: 0.5,
    charTint: [1.0, 0.86, 0.80], charShade: 0.92,
    gradeMid: 0.50, gradeSat: 1.16, tintS: [0.010, 0.012], vig: 0.22,
  },
};

// PBR-Neutral tone map inversion so sky/fog/water hit exact sRGB target
function neutralTM(c) {
  const x = Math.min(c[0], c[1], c[2]);
  const off = x < 0.08 ? x - 6.25 * x * x : 0.04;
  const v = c.map(k => k - off);
  const peak = Math.max(v[0], v[1], v[2]), S = 0.76;
  if (peak < S) return v;
  const d = 1 - S, np = 1 - (d * d) / (peak + d - S), g = 1 - 1 / (0.15 * (peak - np) + 1);
  return v.map(k => (k * np) / peak * (1 - g) + np * g);
}
function untone(hex, out = new THREE.Color()) {
  const t = new THREE.Color(hex);
  const tt = [t.r, t.g, t.b].map(k => Math.min(k, 0.985));
  let c = tt.slice();
  for (let i = 0; i < 45; i++) {
    const y = neutralTM(c);
    c = c.map((k, j) => Math.max(0, k + (tt[j] - y[j])));
  }
  return out.setRGB(c[0], c[1], c[2]);
}

// ============================================================
// TWO-TONE PAINTERLY MATERIAL SYSTEM
// ============================================================
const TONE_UNIFORMS = {
  uLitCol: { value: new THREE.Vector3(1.58, 1.50, 1.33) },
  uShadeCol: { value: new THREE.Vector3(0.32, 0.31, 0.40) },
  uShadeLift: { value: new THREE.Vector3(0.05, 0.06, 0.11) },
  uLambert: { value: 0.35 },
  uSideK: { value: 0.84 },
  uTerm: { value: 0.22 },
  uBounce: { value: new THREE.Vector3(0, 0, 0) },
  uSat: { value: 1.08 },
};

const LFB_PATCHED = THREE.ShaderChunk.lights_fragment_begin
  .replace(
    'directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ]',
    'sunVis = ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ]'
  )
  .replace(
    'vDirectionalShadowCoord[ i ] ) : 1.0;',
    'vDirectionalShadowCoord[ i ] ) : 1.0;\n\t\tdirectLight.color *= sunVis;'
  );

const TWO_TONE_FRAG = `
#if NUM_DIR_LIGHTS > 0
{
  vec3 sunV = directionalLights[ 0 ].direction;
  vec3 upV = normalize( ( viewMatrix * vec4( 0.0, 1.0, 0.0, 0.0 ) ).xyz );
  float ndl = max( dot( geometryNormal, sunV ), 0.0 );
  float sunTerm = sunVis * smoothstep( 0.0, uTerm, ndl );
  float skyK = mix( uSideK, 1.0, 0.5 + 0.5 * dot( geometryNormal, upV ) );
  vec3 lit = uLitCol * mix( 1.0, ndl, uLambert );
  float facing = max( dot( geometryNormal, geometryViewDir ), 0.0 );
  vec3 alb = max( mix( vec3( dot( diffuseColor.rgb, vec3( 0.2126, 0.7152, 0.0722 ) ) ), diffuseColor.rgb, uSat ), 0.0 );
  reflectedLight.directDiffuse = alb * ( mix( uShadeCol, lit, sunTerm ) * skyK + uBounce * facing * clamp( 1.0 - dot( geometryNormal, upV ), 0.0, 1.0 ) * ( 1.0 - sunTerm ) )
    + uShadeLift * LIFT_K * ( 1.0 - sunTerm );
  reflectedLight.indirectDiffuse = vec3( 0.0 );
}
#endif
`;
const TONE_DECL = `#include <common>
uniform vec3 uLitCol; uniform vec3 uShadeCol; uniform vec3 uShadeLift;
uniform float uLambert; uniform float uSideK; uniform float uTerm;
uniform vec3 uBounce; uniform float uSat;`;

function twoTone(mat, liftK = 1.0) {
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, TONE_UNIFORMS);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', TONE_DECL + `\n#define LIFT_K ${liftK.toFixed(3)}`)
      .replace('#include <lights_fragment_begin>', 'float sunVis = 1.0;\n' + LFB_PATCHED)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + TWO_TONE_FRAG);
  };
  mat.customProgramCacheKey = () => 'twoToneCartoon_' + liftK.toFixed(3);
  return mat;
}

// ============================================================
// PAINTED HD CANVAS2D TEXTURES (seams as dark tints!)
// ============================================================
function makeCanvasTex(w, h, fn, repX = 1, repY = 1, srgb = true) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const g = cv.getContext('2d');
  fn(g, w, h);
  const tx = new THREE.CanvasTexture(cv);
  tx.wrapS = tx.wrapT = THREE.RepeatWrapping;
  tx.repeat.set(repX, repY);
  tx.anisotropy = 4;
  if (srgb) tx.colorSpace = THREE.SRGBColorSpace;
  return tx;
}

function texStone(palette, mortar, rx = 1, ry = 1, seed = 1) {
  return makeCanvasTex(512, 512, (g, w, h) => {
    g.fillStyle = mortar; g.fillRect(0, 0, w, h);
    const rows = 8, rh = h / rows;
    for (let r = 0; r < rows; r++) {
      const cols = 4 + (r % 2), off = (r % 2) * (w / cols) * 0.45;
      const bw = w / cols;
      for (let c = -1; c <= cols; c++) {
        const s = seed * 31 + r * 17 + c * 7;
        g.fillStyle = palette[Math.floor(rnd(s, 1) * palette.length)];
        const x = c * bw + off + 4, y = r * rh + 4;
        g.beginPath();
        g.roundRect(x, y, bw - 8, rh - 8, 5);
        g.fill();
        // subtle top highlight & bottom shade
        g.fillStyle = 'rgba(255,250,240,0.14)';
        g.fillRect(x + 3, y + 3, bw - 14, 7);
        g.fillStyle = 'rgba(40,30,45,0.13)';
        g.fillRect(x + 3, y + rh - 16, bw - 14, 7);
        // painted speckles
        for (let k = 0; k < 5; k++) {
          g.fillStyle = k % 2 ? 'rgba(60,50,55,0.08)' : 'rgba(255,248,236,0.09)';
          g.fillRect(x + rnd(s, k + 2) * (bw - 18), y + rnd(s, k + 9) * (rh - 18), 6, 4);
        }
      }
    }
  }, rx, ry);
}

function texPlanks(rx = 1, ry = 1) {
  return makeCanvasTex(512, 512, (g, w, h) => {
    const base = ['#c79253', '#bd8649', '#ce9a5b', '#b57c41', '#c48d4f'];
    const n = 8, ph = h / n;
    for (let i = 0; i < n; i++) {
      g.fillStyle = base[i % base.length];
      g.fillRect(0, i * ph, w, ph);
      // wood grain brush streaks
      for (let k = 0; k < 14; k++) {
        const y = i * ph + rnd(i * 19 + k, 1) * (ph - 4);
        g.fillStyle = k % 2 ? 'rgba(110,64,28,0.16)' : 'rgba(248,216,162,0.14)';
        g.fillRect(0, y, w, 2 + rnd(i + k, 2) * 3);
      }
      // dark painted plank seam
      g.fillStyle = '#3b2416';
      g.fillRect(0, i * ph, w, 5);
      // nail dots
      for (const nx of [36, w - 36, w * 0.5]) {
        g.fillStyle = '#2e1d17';
        g.beginPath(); g.arc(nx, i * ph + ph * 0.35, 3.5, 0, Math.PI * 2); g.fill();
        g.beginPath(); g.arc(nx, i * ph + ph * 0.72, 3.5, 0, Math.PI * 2); g.fill();
      }
    }
  }, rx, ry);
}

function texGrass(rx = 1, ry = 1) {
  return makeCanvasTex(512, 512, (g, w, h) => {
    g.fillStyle = '#6eb051'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 420; i++) {
      const x = rnd(i, 1) * w, y = rnd(i, 2) * h;
      const col = i % 3 === 0 ? '#5c9f43' : i % 3 === 1 ? '#7bc05a' : '#80c65c';
      g.fillStyle = col;
      g.beginPath();
      g.ellipse(x, y, 8 + rnd(i, 3) * 16, 4 + rnd(i, 4) * 8, rnd(i, 5) * Math.PI, 0, Math.PI * 2);
      g.fill();
    }
    // painted grass tufts
    g.strokeStyle = '#3d7430'; g.lineWidth = 2.6; g.lineCap = 'round';
    for (let i = 0; i < 95; i++) {
      const x = rnd(i + 500, 1) * w, y = rnd(i + 500, 2) * h;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x - 4, y - 10);
      g.moveTo(x, y); g.lineTo(x + 1, y - 13);
      g.moveTo(x, y); g.lineTo(x + 5, y - 9); g.stroke();
    }
  }, rx, ry);
}

function texCobble(rx = 1, ry = 1) {
  return makeCanvasTex(512, 512, (g, w, h) => {
    g.fillStyle = '#6f655c'; g.fillRect(0, 0, w, h);
    const palette = ['#b7a999', '#a89a8c', '#c3b6a6', '#9e9184'];
    const rows = 12, rh = h / rows;
    for (let r = 0; r < rows; r++) {
      const cols = 8, cw = w / cols, off = (r % 2) * cw * 0.5;
      for (let c = -1; c <= cols; c++) {
        g.fillStyle = palette[(r * 7 + c * 3 + 20) % palette.length];
        g.beginPath(); g.roundRect(c * cw + off + 3, r * rh + 3, cw - 6, rh - 6, 8); g.fill();
      }
    }
  }, rx, ry);
}

function texRoof(col, dark, rx = 1, ry = 1) {
  return makeCanvasTex(256, 256, (g, w, h) => {
    g.fillStyle = col; g.fillRect(0, 0, w, h);
    const rows = 8, rh = h / rows;
    for (let r = 0; r < rows; r++) {
      const cols = 6, cw = w / cols, off = (r % 2) * cw * 0.5;
      for (let c = -1; c <= cols; c++) {
        const s = r * 13 + c * 5 + 3;
        g.fillStyle = rnd(s, 1) > 0.5 ? col : mulHex(col, [0.92, 0.90, 0.92]);
        g.beginPath(); g.roundRect(c * cw + off + 1, r * rh + 1, cw - 2, rh - 2, 4); g.fill();
        g.strokeStyle = dark; g.lineWidth = 2.5; g.stroke();
      }
    }
  }, rx, ry);
}

function texFacade(wallHex, trimHex, winRows, winCols, isBrick = false, doorBottom = true, seed = 1) {
  return makeCanvasTex(512, 512, (g, w, h) => {
    g.fillStyle = wallHex; g.fillRect(0, 0, w, h);
    if (isBrick) {
      g.fillStyle = mulHex(wallHex, [0.80, 0.78, 0.80]);
      for (let r = 0; r < 24; r++) {
        const y = r * (h / 24);
        g.fillRect(0, y, w, 2);
        const off = (r % 2) * 20;
        for (let x = off; x < w; x += 40) g.fillRect(x, y, 2, h / 24);
      }
    } else {
      // soft stucco brush patches
      for (let i = 0; i < 40; i++) {
        g.fillStyle = i % 2 ? 'rgba(255,250,240,0.06)' : 'rgba(60,45,50,0.05)';
        g.fillRect(rnd(seed + i, 1) * w, rnd(seed + i, 2) * h, 60 + rnd(seed + i, 3) * 80, 35);
      }
    }
    // plinth stone band at bottom
    g.fillStyle = '#928578'; g.fillRect(0, h - 52, w, 52);
    g.fillStyle = '#3b2e35'; g.fillRect(0, h - 52, w, 4);
    // cornice band at top
    g.fillStyle = trimHex; g.fillRect(0, 0, w, 20);
    g.fillStyle = '#3b2e35'; g.fillRect(0, 20, w, 4);

    // painted Georgian windows with sills & hoods
    const topPad = 48, botPad = doorBottom ? 132 : 76;
    const cellW = w / winCols, cellH = (h - topPad - botPad) / Math.max(1, winRows);
    for (let r = 0; r < winRows; r++) {
      for (let c = 0; c < winCols; c++) {
        const cx = (c + 0.5) * cellW, cy = topPad + (r + 0.5) * cellH;
        const ww = Math.min(68, cellW * 0.44), wh = Math.min(92, cellH * 0.62);
        // hood
        g.fillStyle = trimHex;
        g.fillRect(cx - ww / 2 - 8, cy - wh / 2 - 12, ww + 16, 12);
        // dark glazing with blue-violet tint & diagonal reflection
        g.fillStyle = '#2c3d59';
        g.fillRect(cx - ww / 2, cy - wh / 2, ww, wh);
        g.fillStyle = 'rgba(180,215,245,0.28)';
        g.beginPath();
        g.moveTo(cx - ww / 2 + 6, cy + wh / 2 - 12);
        g.lineTo(cx + ww / 2 - 12, cy - wh / 2 + 6);
        g.lineTo(cx + ww / 2 - 4, cy - wh / 2 + 6);
        g.lineTo(cx - ww / 2 + 16, cy + wh / 2 - 12);
        g.fill();
        // frame & mullions
        g.strokeStyle = trimHex; g.lineWidth = 7;
        g.strokeRect(cx - ww / 2, cy - wh / 2, ww, wh);
        g.lineWidth = 4;
        g.beginPath();
        g.moveTo(cx, cy - wh / 2); g.lineTo(cx, cy + wh / 2);
        g.moveTo(cx - ww / 2, cy); g.lineTo(cx + ww / 2, cy);
        g.stroke();
        // ink outline around frame
        g.strokeStyle = '#231824'; g.lineWidth = 2.5;
        g.strokeRect(cx - ww / 2 - 3.5, cy - wh / 2 - 3.5, ww + 7, wh + 7);
        // sill
        g.fillStyle = trimHex;
        g.fillRect(cx - ww / 2 - 10, cy + wh / 2 + 2, ww + 20, 12);
        g.strokeStyle = '#231824'; g.lineWidth = 2;
        g.strokeRect(cx - ww / 2 - 10, cy + wh / 2 + 2, ww + 20, 12);
      }
    }
    if (doorBottom) {
      const dx = w * 0.5, dw = 68, dh = 104, dy = h - dh;
      g.fillStyle = '#5e3c28';
      g.beginPath(); g.roundRect(dx - dw / 2, dy, dw, dh, [10, 10, 0, 0]); g.fill();
      g.strokeStyle = '#231824'; g.lineWidth = 4; g.stroke();
      g.fillStyle = '#d4a65a';
      g.beginPath(); g.arc(dx + 18, dy + dh * 0.54, 4.5, 0, Math.PI * 2); g.fill();
    }
  }, 1, 1);
}

function texCloud(palette, seed = 1) {
  return makeCanvasTex(512, 256, (g, w, h) => {
    g.clearRect(0, 0, w, h);
    const puffs = [
      [140, 152, 68], [210, 122, 82], [292, 118, 76], [362, 148, 62],
      [252, 155, 84], [186, 165, 58], [326, 166, 56],
    ];
    // shade underlayer
    g.fillStyle = palette.shade;
    for (const [x, y, r] of puffs) {
      g.beginPath(); g.arc(x + (rnd(seed, x) - 0.5) * 14, y + 14, r, 0, Math.PI * 2); g.fill();
    }
    // mid body
    g.fillStyle = palette.mid;
    for (const [x, y, r] of puffs) {
      g.beginPath(); g.arc(x + (rnd(seed, x) - 0.5) * 14, y + 4, r * 0.94, 0, Math.PI * 2); g.fill();
    }
    // sunlit top crown
    g.fillStyle = palette.lit;
    for (const [x, y, r] of puffs) {
      g.beginPath(); g.arc(x + (rnd(seed, x) - 0.5) * 14, y - 6, r * 0.80, 0, Math.PI * 2); g.fill();
    }
  }, 1, 1);
}

function texFlagStGeorge() {
  return makeCanvasTex(256, 160, (g, w, h) => {
    g.fillStyle = '#f8f5ec'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#be2b2f';
    g.fillRect(0, h * 0.40, w, h * 0.20);
    g.fillRect(w * 0.42, 0, w * 0.16, h);
    g.strokeStyle = '#241726'; g.lineWidth = 6; g.strokeRect(3, 3, w - 6, h - 6);
  }, 1, 1);
}

function texBreakStepSign() {
  return makeCanvasTex(512, 320, (g, w, h) => {
    g.fillStyle = '#f2e4c4'; g.fillRect(0, 0, w, h);
    // weathered wood border
    g.strokeStyle = '#4e3120'; g.lineWidth = 22; g.strokeRect(11, 11, w - 22, h - 22);
    g.strokeStyle = '#241726'; g.lineWidth = 6; g.strokeRect(3, 3, w - 6, h - 6);
    g.fillStyle = '#241726';
    g.textAlign = 'center';
    g.font = '900 44px InterVar, sans-serif';
    g.fillText('ORDER · 1831', w / 2, 82);
    g.fillStyle = '#b42c2f';
    g.font = '900 72px Clash, InterVar, sans-serif';
    g.fillText('BREAK STEP', w / 2, 178);
    g.fillStyle = '#33222a';
    g.font = '800 32px InterVar, sans-serif';
    g.fillText('ON ALL BRIDGES', w / 2, 242);
  }, 1, 1);
}

// ============================================================
// CHARACTER DRAWING (600x1000 Canvas2D, claude-animated-shorts toon.ts!)
// ============================================================
const CHAR_INK = '#241726';
const SKINS = ['#ffe2c2', '#f5c9a0', '#ecd0b6', '#c99067'];

function blobPts(cx, cy, a, b, nTop, nBot, egg, asym, rot, seed, n = 48) {
  const ph = [rnd(seed, 11), rnd(seed, 12), rnd(seed, 13)].map(v => v * Math.PI * 2);
  const pts = [];
  for (let i = 0; i < n; i++) {
    const t = (i / n) * Math.PI * 2, c = Math.cos(t), s = Math.sin(t);
    const e = 2 / (s < 0 ? nTop : nBot);
    let X = Math.sign(c) * Math.abs(c) ** e;
    const Y = Math.sign(s) * Math.abs(s) ** e;
    X *= (1 + egg * Y) * (1 + asym * Math.sign(X));
    const r = 1 + 0.008 * (Math.cos(2 * t + ph[0]) + 0.7 * Math.cos(3 * t + ph[1]));
    const x = a * X * r, y = b * Y * r;
    pts.push([cx + x * Math.cos(rot) - y * Math.sin(rot), cy + x * Math.sin(rot) + y * Math.cos(rot)]);
  }
  return pts;
}

function tracePoly(g, pts, close = true) {
  g.beginPath();
  pts.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]));
  if (close) g.closePath();
}

function inkRing(g, pts, w0, thickAng, k = 0.42) {
  const n = pts.length;
  let cx = 0, cy = 0;
  for (const [x, y] of pts) { cx += x / n; cy += y / n; }
  const out = [], inn = [];
  for (let i = 0; i < n; i++) {
    const a = pts[(i + n - 1) % n], q = pts[i], b = pts[(i + 1) % n];
    let nx = b[1] - a[1], ny = a[0] - b[0];
    const l = Math.hypot(nx, ny) || 1; nx /= l; ny /= l;
    const h = 0.5 * w0 * (1 + k * Math.cos(Math.atan2(q[1] - cy, q[0] - cx) - thickAng));
    out.push([q[0] + nx * h, q[1] + ny * h]);
    inn.push([q[0] - nx * h, q[1] - ny * h]);
  }
  g.beginPath();
  out.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y));
  g.closePath();
  for (let i = inn.length - 1; i >= 0; i--) {
    if (i === inn.length - 1) g.moveTo(inn[i][0], inn[i][1]);
    else g.lineTo(inn[i][0], inn[i][1]);
  }
  g.closePath();
  g.fillStyle = CHAR_INK;
  g.fill('evenodd');
}

function drawCharacter(cv, opts) {
  const g = cv.getContext('2d');
  g.clearRect(0, 0, 600, 1000);
  const {
    role = 'soldier', // 'soldier' | 'officer' | 'engineer'
    coat = '#c7443d',
    pants = '#3b4240',
    skin = '#ffe2c2',
    expr = 'neutral', // neutral | smug | shocked | panic | deadpan | eureka | laugh | dazed
    walk = 0,         // 0..1 phase
    blink = false,
    talk = 0,         // 0..1 mouth open
    seed = 1,
    facing = 1,       // 1 = slightly right, -1 = slightly left
    swordWave = 0,    // radians
    wet = false,      // twist aftermath shallow river water drops
  } = opts;

  const isStout = role === 'officer';
  const cx = 300;
  const soleY = 968;
  const stride = Math.sin(walk * Math.PI * 2);
  const bob = Math.abs(stride) * 18;
  const lean = (role === 'engineer' ? 0 : stride * 0.035) * facing;
  const hipY = 678 - bob * 0.65;
  const shY = 472 - bob;
  const headY = 304 - bob * 1.1;
  const headR = isStout ? 124 : 116;

  g.save();
  g.translate(cx, soleY);
  g.rotate(lean);
  g.translate(-cx, -soleY);

  // Legs (single-stroke stick limbs + rounded boots planted at soleY!)
  const legSpread = role === 'engineer' ? 0 : 44 * stride;
  const footHalf = role === 'engineer' ? 46 : 34;
  const lLift = role === 'engineer' ? 0 : Math.max(0, stride) * 26;
  const rLift = role === 'engineer' ? 0 : Math.max(0, -stride) * 26;
  const lFootX = cx - footHalf + legSpread, lFootY = soleY - lLift;
  const rFootX = cx + footHalf - legSpread, rFootY = soleY - rLift;

  g.lineCap = 'round'; g.lineJoin = 'round';
  for (const [hx, fx, fy] of [[cx - (role === 'engineer' ? 38 : 28), lFootX, lFootY], [cx + (role === 'engineer' ? 38 : 28), rFootX, rFootY]]) {
    const mx = (hx + fx) * 0.5 + (role === 'engineer' ? 0 : stride * 8);
    const my = (hipY + fy) * 0.5;
    // plum-ink limb
    g.strokeStyle = CHAR_INK; g.lineWidth = 22;
    g.beginPath(); g.moveTo(hx, hipY); g.quadraticCurveTo(mx, my, fx, fy - 12); g.stroke();
    g.strokeStyle = pants; g.lineWidth = 10;
    g.beginPath(); g.moveTo(hx, hipY); g.quadraticCurveTo(mx, my, fx, fy - 12); g.stroke();
    // stout boot
    g.fillStyle = CHAR_INK;
    g.beginPath(); g.ellipse(fx + facing * 12, fy - 8, 28, 15, 0, 0, Math.PI * 2); g.fill();
  }

  // Back arm / rifle or clipboard
  if (role === 'soldier') {
    // shouldered musket behind front hand
    g.save();
    g.strokeStyle = CHAR_INK; g.lineWidth = 14;
    g.beginPath(); g.moveTo(cx - 58, shY + 122); g.lineTo(cx - 102, shY - 210); g.stroke();
    g.strokeStyle = '#754d32'; g.lineWidth = 8;
    g.beginPath(); g.moveTo(cx - 58, shY + 122); g.lineTo(cx - 88, shY - 40); g.stroke();
    g.strokeStyle = '#7e8692'; g.lineWidth = 6;
    g.beginPath(); g.moveTo(cx - 88, shY - 40); g.lineTo(cx - 102, shY - 210); g.stroke();
    // bayonet tip
    g.strokeStyle = '#cdd6e0'; g.lineWidth = 5;
    g.beginPath(); g.moveTo(cx - 102, shY - 210); g.lineTo(cx - 107, shY - 250); g.stroke();
    g.restore();
  }

  // Bean torso (broader bottom for stout officer)
  const torsoW = isStout ? 104 : 84;
  const torsoPts = blobPts(cx, (shY + hipY) * 0.52, torsoW, 128, 2.2, 2.0, isStout ? 0.16 : 0.08, 0.03 * facing, 0, seed + 5, 42);
  g.save();
  tracePoly(g, torsoPts, true);
  g.clip();
  const tg = g.createLinearGradient(cx - torsoW, shY, cx + torsoW, hipY);
  tg.addColorStop(0, coat);
  tg.addColorStop(0.58, coat);
  tg.addColorStop(1, mulHex(coat, [0.64, 0.65, 0.74]));
  g.fillStyle = tg;
  g.fillRect(cx - 140, shY - 40, 280, 320);

  // Uniform details
  if (role === 'soldier' || role === 'officer') {
    // white cross-belt for soldier
    if (role === 'soldier') {
      g.strokeStyle = CHAR_INK; g.lineWidth = 28;
      g.beginPath(); g.moveTo(cx - 72, shY - 12); g.lineTo(cx + 76, hipY - 18); g.stroke();
      g.beginPath(); g.moveTo(cx + 72, shY - 12); g.lineTo(cx - 76, hipY - 18); g.stroke();
      g.strokeStyle = '#f2efe6'; g.lineWidth = 18;
      g.beginPath(); g.moveTo(cx - 72, shY - 12); g.lineTo(cx + 76, hipY - 18); g.stroke();
      g.beginPath(); g.moveTo(cx + 72, shY - 12); g.lineTo(cx - 76, hipY - 18); g.stroke();
    } else {
      // officer crimson sash & gold trim
      g.strokeStyle = '#241726'; g.lineWidth = 34;
      g.beginPath(); g.moveTo(cx - 88, shY - 8); g.lineTo(cx + 94, hipY - 24); g.stroke();
      g.strokeStyle = '#e8c45a'; g.lineWidth = 22;
      g.beginPath(); g.moveTo(cx - 88, shY - 8); g.lineTo(cx + 94, hipY - 24); g.stroke();
      // waist belt
      g.fillStyle = '#a0262a'; g.fillRect(cx - 110, hipY - 58, 220, 24);
    }
    // brass buttons
    const btnCol = role === 'officer' ? '#f2cf62' : '#e0e4e8';
    for (let bi = 0; bi < 4; bi++) {
      g.fillStyle = btnCol; g.strokeStyle = CHAR_INK; g.lineWidth = 3;
      g.beginPath(); g.arc(cx, shY + 34 + bi * 38, 7.5, 0, Math.PI * 2); g.fill(); g.stroke();
    }
  } else {
    // Engineer waistcoat + tie + pocket square
    g.fillStyle = '#dfd6c2';
    g.beginPath(); g.moveTo(cx - 28, shY - 20); g.lineTo(cx + 28, shY - 20); g.lineTo(cx + 12, hipY + 10); g.lineTo(cx - 12, hipY + 10); g.closePath(); g.fill();
    g.fillStyle = '#9e3836';
    g.beginPath(); g.moveTo(cx - 7, shY + 16); g.lineTo(cx + 7, shY + 16); g.lineTo(cx + 10, shY + 95); g.lineTo(cx, shY + 115); g.lineTo(cx - 10, shY + 95); g.closePath(); g.fill();
    g.strokeStyle = '#241726'; g.lineWidth = 4; g.stroke();
  }
  g.restore();
  inkRing(g, torsoPts, 14, 1.15, 0.35);

  // Epaulets on officer
  if (role === 'officer') {
    for (const s of [-1, 1]) {
      g.fillStyle = '#f0ca58'; g.strokeStyle = CHAR_INK; g.lineWidth = 6;
      g.beginPath(); g.ellipse(cx + s * 86, shY + 8, 28, 16, s * 0.25, 0, Math.PI * 2); g.fill(); g.stroke();
    }
  }

  // Arms (stick limbs + ink dot hands)
  const armSwing = role === 'engineer' ? 0 : -stride * 42;
  const drawArm = (sx, sy, ex, ey) => {
    g.strokeStyle = CHAR_INK; g.lineWidth = 14;
    g.beginPath(); g.moveTo(sx, sy); g.quadraticCurveTo((sx + ex) * 0.5 + 14 * facing, (sy + ey) * 0.5 + 18, ex, ey); g.stroke();
    g.fillStyle = CHAR_INK;
    g.beginPath(); g.arc(ex, ey, 11.5, 0, Math.PI * 2); g.fill();
  };
  if (role === 'officer') {
    // left arm on hip
    drawArm(cx - 84, shY + 18, cx - 96, hipY - 36);
    // right arm raised waving curved saber!
    const raise = -135 + Math.sin(swordWave) * 58;
    const handX = cx + 128 + Math.cos(swordWave) * 28;
    const handY = shY + raise * 0.72;
    drawArm(cx + 84, shY + 18, handX, handY);
    g.save();
    g.translate(handX, handY);
    g.rotate(-0.55 + Math.sin(swordWave) * 0.52);
    // curved cavalry sword
    g.strokeStyle = CHAR_INK; g.lineWidth = 18; g.lineCap = 'round';
    g.beginPath(); g.moveTo(0, 0); g.quadraticCurveTo(54, -90, 22, -210); g.stroke();
    g.strokeStyle = '#dde5ee'; g.lineWidth = 9;
    g.beginPath(); g.moveTo(0, 0); g.quadraticCurveTo(54, -90, 22, -210); g.stroke();
    // gold guard
    g.strokeStyle = '#e8c45a'; g.lineWidth = 10;
    g.beginPath(); g.moveTo(-22, -8); g.lineTo(24, 6); g.stroke();
    g.restore();
  } else if (role === 'engineer') {
    // holding brass blueprint clipboard
    drawArm(cx - 72, shY + 16, cx - 54, shY + 122);
    drawArm(cx + 72, shY + 16, cx + 62, shY + 106);
    g.save();
    g.translate(cx + 52, shY + 108);
    g.rotate(-0.18);
    g.fillStyle = '#c8efff'; g.strokeStyle = CHAR_INK; g.lineWidth = 6;
    g.fillRect(-38, -50, 76, 98); g.strokeRect(-38, -50, 76, 98);
    g.strokeStyle = '#1b5d8a'; g.lineWidth = 4;
    g.beginPath(); g.moveTo(-24, -10); g.quadraticCurveTo(0, -34, 24, -10); g.stroke();
    g.beginPath(); g.moveTo(-24, 14); g.lineTo(24, 14); g.stroke();
    g.restore();
  } else {
    drawArm(cx - 72, shY + 16, cx - 72, shY + 120);
    drawArm(cx + 72, shY + 16, cx + 92 + armSwing * 0.4, shY + 116 - Math.abs(armSwing) * 0.35);
  }

  // ---- HEAD (bean shape h/w = 0.94, pointed crown, fuller jaw, plum ink!) ----
  const hPts = blobPts(cx, headY, headR, headR * 0.94, 1.75, 2.30, -0.12, 0.07 * facing, 0.04 * (rnd(seed, 7) - 0.5), seed, 56);
  g.save();
  tracePoly(g, hPts, true);
  g.clip();
  const hg = g.createRadialGradient(cx - 34, headY - 38, 12, cx + 10, headY + 12, headR * 1.32);
  hg.addColorStop(0, skin);
  hg.addColorStop(0.68, skin);
  hg.addColorStop(1, mulHex(skin, [0.92, 0.82, 0.80]));
  g.fillStyle = hg;
  g.fillRect(cx - headR - 20, headY - headR - 20, headR * 2 + 40, headR * 2 + 40);
  g.restore();
  inkRing(g, hPts, 15.5, 1.12, 0.44);

  // ---- FACIAL FEATURES (no blush, no eye gloss catchlights!) ----
  const fx = cx + facing * 14;
  const ey = headY - 8;
  const eyeSep = headR * 0.38;
  const exL = fx - eyeSep, exR = fx + eyeSep;

  // Brows
  g.strokeStyle = CHAR_INK; g.lineWidth = 10; g.lineCap = 'round';
  const brow = (x0, y0, x1, y1) => { g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); };

  // Eyes + expression mapping
  const drawEye = (x, y, mode) => {
    if (blink || mode === 'dash') {
      g.strokeStyle = CHAR_INK; g.lineWidth = 9;
      g.beginPath(); g.moveTo(x - 16, y); g.lineTo(x + 16, y); g.stroke();
    } else if (mode === 'shock') {
      g.fillStyle = '#ffffff'; g.strokeStyle = CHAR_INK; g.lineWidth = 6.5;
      g.beginPath(); g.ellipse(x, y, 21, 24, 0, 0, Math.PI * 2); g.fill(); g.stroke();
      g.fillStyle = CHAR_INK;
      g.beginPath(); g.arc(x + facing * 2, y + 1, 7.5, 0, Math.PI * 2); g.fill();
    } else if (mode === 'smug' || mode === 'deadpan' || mode === 'neutral') {
      g.fillStyle = CHAR_INK;
      g.beginPath(); g.arc(x, y + 3, 10.5, 0, Math.PI * 2); g.fill();
      if (mode === 'smug' || mode === 'deadpan') {
        // heavy deadpan upper lid!
        g.fillStyle = skin;
        g.fillRect(x - 18, y - 16, 36, mode === 'deadpan' ? 18 : 16);
        g.strokeStyle = CHAR_INK; g.lineWidth = 8;
        g.beginPath(); g.moveTo(x - 16, y + (mode === 'deadpan' ? 2 : 0)); g.lineTo(x + 16, y + (mode === 'deadpan' ? 2 : 0)); g.stroke();
      }
    } else if (mode === 'laugh') {
      g.strokeStyle = CHAR_INK; g.lineWidth = 8.5;
      g.beginPath(); g.arc(x, y + 6, 15, Math.PI * 1.12, Math.PI * 1.88); g.stroke();
    } else if (mode === 'spiral') {
      g.strokeStyle = CHAR_INK; g.lineWidth = 4.5;
      g.beginPath();
      for (let a = 0; a < Math.PI * 4.5; a += 0.25) {
        const r = a * 1.3;
        const px = x + Math.cos(a) * r, py = y + Math.sin(a) * r;
        if (a === 0) g.moveTo(px, py); else g.lineTo(px, py);
      }
      g.stroke();
    } else {
      g.fillStyle = '#ffffff'; g.strokeStyle = CHAR_INK; g.lineWidth = 6;
      g.beginPath(); g.ellipse(x, y, 16, 18, 0, 0, Math.PI * 2); g.fill(); g.stroke();
      g.fillStyle = CHAR_INK;
      g.beginPath(); g.arc(x + facing * 3, y, 7, 0, Math.PI * 2); g.fill();
    }
  };

  if (expr === 'shocked' || expr === 'panic') {
    drawEye(exL, ey, 'shock'); drawEye(exR, ey, 'shock');
    brow(exL - 16, ey - 38, exL + 14, ey - 46);
    brow(exR - 14, ey - 46, exR + 16, ey - 38);
  } else if (expr === 'smug') {
    drawEye(exL, ey, 'smug'); drawEye(exR, ey, 'smug');
    brow(exL - 16, ey - 24, exL + 14, ey - 20);
    brow(exR - 14, ey - 32, exR + 18, ey - 22);
  } else if (expr === 'laugh') {
    drawEye(exL, ey, 'laugh'); drawEye(exR, ey, 'laugh');
    brow(exL - 16, ey - 32, exL + 14, ey - 36);
    brow(exR - 14, ey - 36, exR + 16, ey - 32);
  } else if (expr === 'deadpan') {
    drawEye(exL, ey, 'deadpan'); drawEye(exR, ey, 'deadpan');
    brow(exL - 16, ey - 16, exL + 16, ey - 16);
    brow(exR - 16, ey - 16, exR + 16, ey - 16);
  } else if (expr === 'eureka') {
    drawEye(exL, ey, 'wide'); drawEye(exR, ey, 'wide');
    brow(exL - 16, ey - 32, exL + 14, ey - 38);
    brow(exR - 14, ey - 38, exR + 16, ey - 32);
  } else if (expr === 'dazed') {
    drawEye(exL, ey, 'spiral'); drawEye(exR, ey, 'spiral');
    brow(exL - 16, ey - 26, exL + 14, ey - 18);
    brow(exR - 14, ey - 18, exR + 16, ey - 26);
  } else {
    drawEye(exL, ey, 'neutral'); drawEye(exR, ey, 'neutral');
    brow(exL - 15, ey - 24, exL + 15, ey - 20);
    brow(exR - 15, ey - 20, exR + 15, ey - 24);
  }

  // Engineer wire spectacles
  if (role === 'engineer') {
    g.strokeStyle = '#3a2d36'; g.lineWidth = 4.5;
    g.beginPath(); g.arc(exL, ey + 2, 23, 0, Math.PI * 2); g.stroke();
    g.beginPath(); g.arc(exR, ey + 2, 23, 0, Math.PI * 2); g.stroke();
    g.beginPath(); g.moveTo(exL + 23, ey + 2); g.lineTo(exR - 23, ey + 2); g.stroke();
  }

  // Moustache (officer & half the soldiers)
  const mY = headY + 34;
  if (role === 'officer' || seed % 3 === 1) {
    g.fillStyle = role === 'officer' ? '#4b3022' : '#3a2a24';
    g.strokeStyle = CHAR_INK; g.lineWidth = 4;
    g.beginPath();
    g.moveTo(fx, mY - 5);
    g.quadraticCurveTo(fx - 26, mY - 12, fx - 44, mY + (role === 'officer' ? -8 : 10));
    g.quadraticCurveTo(fx - 24, mY + 12, fx, mY + 5);
    g.quadraticCurveTo(fx + 24, mY + 12, fx + 44, mY + (role === 'officer' ? -8 : 10));
    g.quadraticCurveTo(fx + 26, mY - 12, fx, mY - 5);
    g.fill(); g.stroke();
  }

  // Mouth (animated talking bounce synced to narration!)
  const mouthY = headY + 52;
  const openH = talk > 0.15 ? 8 + talk * 16 : 0;
  if (expr === 'shocked' || expr === 'panic') {
    g.fillStyle = '#5a1e28'; g.strokeStyle = CHAR_INK; g.lineWidth = 6.5;
    g.beginPath(); g.ellipse(fx, mouthY + 4, 22, 24 + openH * 0.4, 0, 0, Math.PI * 2); g.fill(); g.stroke();
    g.fillStyle = '#e86e78';
    g.beginPath(); g.ellipse(fx, mouthY + 18, 12, 8, 0, 0, Math.PI * 2); g.fill();
  } else if (expr === 'laugh' || (expr === 'smug' && openH > 6)) {
    g.fillStyle = '#5a1e28'; g.strokeStyle = CHAR_INK; g.lineWidth = 6;
    g.beginPath(); g.arc(fx, mouthY - 4, 26, 0, Math.PI); g.closePath(); g.fill(); g.stroke();
    g.fillStyle = '#fff'; g.fillRect(fx - 18, mouthY - 4, 36, 8);
  } else if (expr === 'smug') {
    g.strokeStyle = CHAR_INK; g.lineWidth = 7;
    g.beginPath(); g.moveTo(fx - 18, mouthY + 4); g.quadraticCurveTo(fx + 4, mouthY + 8, fx + 24, mouthY - 6); g.stroke();
  } else if (openH > 6) {
    g.fillStyle = '#5a1e28'; g.strokeStyle = CHAR_INK; g.lineWidth = 6;
    g.beginPath(); g.ellipse(fx, mouthY, 16, openH * 0.72, 0, 0, Math.PI * 2); g.fill(); g.stroke();
  } else {
    g.strokeStyle = CHAR_INK; g.lineWidth = 7;
    g.beginPath(); g.moveTo(fx - 18, mouthY); g.lineTo(fx + 18, mouthY + (expr === 'deadpan' ? 0 : 2)); g.stroke();
  }

  // Sweat drop on panic
  if (expr === 'panic' || expr === 'shocked') {
    g.fillStyle = '#92d8ff'; g.strokeStyle = CHAR_INK; g.lineWidth = 5;
    g.beginPath();
    g.moveTo(cx + 88, headY - 38);
    g.quadraticCurveTo(cx + 104, headY - 8, cx + 88, headY - 2);
    g.quadraticCurveTo(cx + 72, headY - 8, cx + 88, headY - 38);
    g.fill(); g.stroke();
  }

  // ---- HATS ----
  if (role === 'soldier' || role === 'officer') {
    const hatH = role === 'officer' ? 148 : 118;
    const hatW = role === 'officer' ? 106 : 94;
    const hy = headY - headR * 0.65;
    // brim visor
    g.fillStyle = '#1f1c24'; g.strokeStyle = CHAR_INK; g.lineWidth = 8;
    g.beginPath(); g.ellipse(cx + facing * 10, hy + 8, hatW + 10, 18, 0, 0, Math.PI * 2); g.fill(); g.stroke();
    // shako cylinder
    const shGrad = g.createLinearGradient(cx - hatW, hy - hatH, cx + hatW, hy);
    shGrad.addColorStop(0, '#3a3748'); shGrad.addColorStop(0.55, '#2b2836'); shGrad.addColorStop(1, '#1a1822');
    g.fillStyle = shGrad;
    g.beginPath();
    g.moveTo(cx - hatW + 8, hy + 4);
    g.lineTo(cx - hatW - 4, hy - hatH);
    g.lineTo(cx + hatW + 4, hy - hatH);
    g.lineTo(cx + hatW - 8, hy + 4);
    g.closePath(); g.fill();
    g.strokeStyle = CHAR_INK; g.lineWidth = 10; g.stroke();
    // brass band & plate
    g.fillStyle = role === 'officer' ? '#f2cf62' : '#d2d7de';
    g.fillRect(cx - 24 + facing * 8, hy - hatH * 0.56, 48, 38);
    g.strokeStyle = CHAR_INK; g.lineWidth = 4; g.strokeRect(cx - 24 + facing * 8, hy - hatH * 0.56, 48, 38);
    if (role === 'officer') {
      // gold plume
      g.fillStyle = '#f6d458'; g.strokeStyle = CHAR_INK; g.lineWidth = 6;
      g.beginPath(); g.ellipse(cx + 22, hy - hatH - 22, 22, 34, 0.3, 0, Math.PI * 2); g.fill(); g.stroke();
      g.fillStyle = '#cf373d';
      g.beginPath(); g.ellipse(cx + 18, hy - hatH - 4, 14, 18, 0.2, 0, Math.PI * 2); g.fill(); g.stroke();
    } else {
      // red pom-pom tuft
      g.fillStyle = '#cf383e'; g.strokeStyle = CHAR_INK; g.lineWidth = 6;
      g.beginPath(); g.arc(cx + facing * 12, hy - hatH - 12, 16, 0, Math.PI * 2); g.fill(); g.stroke();
    }
  } else {
    // Engineer bowler/top hat
    const hy = headY - headR * 0.68;
    g.fillStyle = '#2c2f3b'; g.strokeStyle = CHAR_INK; g.lineWidth = 9;
    g.beginPath(); g.ellipse(cx, hy + 8, 122, 18, 0, 0, Math.PI * 2); g.fill(); g.stroke();
    g.beginPath(); g.roundRect(cx - 82, hy - 118, 164, 126, [14, 14, 0, 0]); g.fill(); g.stroke();
    g.fillStyle = '#c88c42';
    g.fillRect(cx - 80, hy - 22, 160, 20);
  }

  // Wet aftermath comic water ring droplets
  if (wet) {
    g.fillStyle = '#8ef0ff'; g.strokeStyle = CHAR_INK; g.lineWidth = 4;
    for (const [dx, dy, r] of [[-120, 480, 9], [116, 440, 10], [-95, 220, 7], [108, 300, 8]]) {
      g.beginPath(); g.arc(cx + dx, dy, r, 0, Math.PI * 2); g.fill(); g.stroke();
    }
  }

  g.restore();
}

// ============================================================
// RENDERER, COMPOSER & WORLD-ONLY INK OUTLINE PASS
// ============================================================
const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: true });
renderer.setSize(W, H, false);
renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const gl = renderer.getContext();
const dbg = gl.getExtension('WEBGL_debug_renderer_info');
window.__glRenderer = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);

const scene = new THREE.Scene();
scene.fog = new THREE.Fog('#b8d0ec', 38, 320);

const camera = new THREE.PerspectiveCamera(44, W / H, 0.25, 1600);
camera.layers.enable(0);
camera.layers.enable(NOINK);

// Offscreen normal+depth target for world-only ink pass (layer 0 ONLY)
const worldRT = new THREE.WebGLRenderTarget(W, H, {
  type: THREE.HalfFloatType,
  minFilter: THREE.NearestFilter,
  magFilter: THREE.NearestFilter,
  depthBuffer: true,
});
worldRT.depthTexture = new THREE.DepthTexture(W, H);
worldRT.depthTexture.type = THREE.UnsignedIntType;
worldRT.depthTexture.minFilter = THREE.NearestFilter;
worldRT.depthTexture.magFilter = THREE.NearestFilter;

const normalOverride = new THREE.MeshNormalMaterial({ side: THREE.DoubleSide });

// Separate full-scene color+depth target (never bound as output during post pass -> zero WebGL2 feedback loop!)
const colorRT = new THREE.WebGLRenderTarget(W, H, {
  type: THREE.HalfFloatType,
  minFilter: THREE.LinearFilter,
  magFilter: THREE.LinearFilter,
  depthBuffer: true,
});
colorRT.depthTexture = new THREE.DepthTexture(W, H);
colorRT.depthTexture.type = THREE.UnsignedIntType;
colorRT.depthTexture.minFilter = THREE.NearestFilter;
colorRT.depthTexture.magFilter = THREE.NearestFilter;

// Direct full-screen Post Quad: World-only Ink + Color Grade + PBR-Neutral ToneMap + sRGB Encode
const inkGradeMat = new THREE.ShaderMaterial({
  uniforms: {
    tColor: { value: colorRT.texture },
    tWorldN: { value: worldRT.texture },
    tWorldD: { value: worldRT.depthTexture },
    tMainD: { value: colorRT.depthTexture },
    uTexel: { value: new THREE.Vector2(1 / W, 1 / H) },
    uNear: { value: 0.25 },
    uFar: { value: 1600.0 },
    uInkCol: { value: new THREE.Color('#09080c') },
    uGradeMid: { value: 0.59 },
    uGradeSat: { value: 1.05 },
    uTintS: { value: new THREE.Vector2(0.008, 0.001) },
    uVig: { value: 0.11 },
    uBlueTint: { value: 0.0 },
  },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
  fragmentShader: `
    #include <packing>
    uniform sampler2D tColor, tWorldN, tWorldD, tMainD;
    uniform vec2 uTexel, uTintS;
    uniform float uNear, uFar, uGradeMid, uGradeSat, uVig, uBlueTint;
    uniform vec3 uInkCol;
    varying vec2 vUv;

    float linZ(sampler2D t, vec2 u) {
      float d = texture2D(t, u).x;
      return -perspectiveDepthToViewZ(d, uNear, uFar);
    }

    vec3 decodeN(vec3 c) {
      vec3 n = c * 2.0 - 1.0;
      float l = length(n);
      return l > 0.001 ? n / l : vec3(0.0, 0.0, 1.0);
    }

    vec3 neutralToneMap(vec3 color) {
      const float startCompression = 0.8 - 0.04;
      const float desaturation = 0.15;
      float x = min(color.r, min(color.g, color.b));
      float offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
      color -= offset;
      float peak = max(color.r, max(color.g, color.b));
      if (peak < startCompression) return max(color, 0.0);
      float d = 1.0 - startCompression;
      float newPeak = 1.0 - d * d / (peak + d - startCompression);
      color *= newPeak / peak;
      float g = 1.0 - 1.0 / (desaturation * (peak - newPeak) + 1.0);
      return max(mix(color, newPeak * vec3(1.0), g), 0.0);
    }

    vec3 linToSrgb(vec3 c) {
      c = clamp(c, 0.0, 1.0);
      return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c));
    }

    void main() {
      vec3 col = texture2D(tColor, vUv).rgb;

      // Subtle blueprint cyan wash during X-ray beat
      col = mix(col, col * vec3(0.72, 1.04, 1.28) + vec3(0.0, 0.025, 0.07), uBlueTint);

      // Compute world ink outline (depth jumps + normal creases)
      vec4 nw = texture2D(tWorldN, vUv);
      float zw = linZ(tWorldD, vUv);
      float zm = linZ(tMainD, vUv);
      float ink = 0.0;

      // Skip ink where sky or a NOINK billboard character sits in front!
      if (zw < uFar * 0.90 && !(zm < zw * 0.985 - 0.06)) {
        float distK = clamp(log(max(zw, 4.0) / 6.0) / log(110.0 / 6.0), 0.0, 1.0);
        float px = mix(3.4, 2.1, distK);
        vec3 n0 = decodeN(nw.rgb);
        float fade = 1.0 - smoothstep(140.0, 340.0, zw);

        for (int i = 0; i < 4; i++) {
          vec2 dir = i == 0 ? vec2(1.0, 0.0) : (i == 1 ? vec2(0.0, 1.0) : (i == 2 ? vec2(0.707, 0.707) : vec2(0.707, -0.707)));
          vec2 d1 = dir * uTexel * px;
          vec2 d2 = dir * uTexel * (px * 0.6);

          float za = linZ(tWorldD, vUv + d1);
          float zb = linZ(tWorldD, vUv - d1);
          float jump = max(za - zw, zb - zw) / max(zw, 0.2);
          float sil = smoothstep(0.018, 0.055, jump);

          vec3 na = decodeN(texture2D(tWorldN, vUv + d2).rgb);
          vec3 nb = decodeN(texture2D(tWorldN, vUv - d2).rgb);
          float cr = 0.0;
          if (abs(linZ(tWorldD, vUv + d2) - zw) < zw * 0.025)
            cr = max(cr, 1.0 - smoothstep(0.32, 0.78, dot(n0, na)));
          if (abs(linZ(tWorldD, vUv - d2) - zw) < zw * 0.025)
            cr = max(cr, 1.0 - smoothstep(0.32, 0.78, dot(n0, nb)));

          ink = max(ink, max(sil, cr * 0.74));
        }
        ink *= fade * mix(1.0, 0.78, distK);
      }

      // Tone map first, then blend ink in display gamma for razor crispness!
      col = neutralToneMap(max(col, 0.0));
      vec3 srgb = linToSrgb(col);
      srgb = mix(srgb, uInkCol, clamp(ink, 0.0, 0.94));

      // Gentle filmic saturation + cool shadow split-tone + soft vignette
      float lum = dot(srgb, vec3(0.2126, 0.7152, 0.0722));
      srgb = clamp(vec3(lum) + (srgb - vec3(lum)) * uGradeSat, 0.0, 1.0);
      float wS = 1.0 - smoothstep(0.0, 0.45, lum);
      srgb += wS * vec3(uTintS.y * 0.9, -uTintS.x * 0.15, uTintS.x * 1.15);
      vec2 p = vUv * 2.0 - 1.0;
      float r = length(p) * 0.7071;
      srgb *= 1.0 - uVig * smoothstep(0.42, 1.0, r);

      gl_FragColor = vec4(clamp(srgb, 0.0, 1.0), 1.0);
    }
  `,
  depthTest: false,
  depthWrite: false,
});
const postScene = new THREE.Scene();
const postCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
postScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), inkGradeMat));
// Back-compat alias used by applyLight()
const inkGradePass = { uniforms: inkGradeMat.uniforms };

// ============================================================
// SKY, LIGHTS, CLOUDS & SUN
// ============================================================
const skyMat = new THREE.ShaderMaterial({
  uniforms: {
    c0: { value: new THREE.Color() }, c1: { value: new THREE.Color() },
    c2: { value: new THREE.Color() }, c3: { value: new THREE.Color() },
    c4: { value: new THREE.Color() }, e: { value: new THREE.Vector4() },
  },
  vertexShader: `varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `
    uniform vec3 c0, c1, c2, c3, c4; uniform vec4 e; varying vec3 vP;
    void main() {
      float el = asin(clamp(normalize(vP).y, -1.0, 1.0));
      vec3 c = mix(c0, c1, smoothstep(0.0, e.x, el));
      c = mix(c, c2, smoothstep(e.x, e.y, el));
      c = mix(c, c3, smoothstep(e.y, e.z, el));
      c = mix(c, c4, smoothstep(e.z, e.w, el));
      gl_FragColor = vec4(c, 1.0);
    }
  `,
  side: THREE.BackSide, depthWrite: false, fog: false,
});
const skyMesh = new THREE.Mesh(new THREE.SphereGeometry(1200, 40, 20), skyMat);
skyMesh.layers.set(NOINK); skyMesh.renderOrder = -2; skyMesh.frustumCulled = false;
scene.add(skyMesh);

// Sun disc & golden halo sprites
const sunDiscTex = makeCanvasTex(128, 128, (g) => {
  const gr = g.createRadialGradient(64, 64, 48, 64, 64, 64);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
}, 1, 1, false);
const sunHaloTex = makeCanvasTex(256, 256, (g) => {
  const gr = g.createRadialGradient(128, 128, 8, 128, 128, 126);
  gr.addColorStop(0, 'rgba(255,220,165,0.65)');
  gr.addColorStop(0.45, 'rgba(255,180,115,0.25)');
  gr.addColorStop(1, 'rgba(255,160,90,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
}, 1, 1, false);
const sunDisc = new THREE.Sprite(new THREE.SpriteMaterial({ map: sunDiscTex, fog: false, depthWrite: false }));
const sunHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: sunHaloTex, fog: false, depthWrite: false, transparent: true, blending: THREE.AdditiveBlending }));
sunDisc.layers.set(NOINK); sunHalo.layers.set(NOINK);
scene.add(sunDisc, sunHalo);

const hemiLight = new THREE.HemisphereLight('#cfe6ff', '#6c5c8c', 0.55);
const sunLight = new THREE.DirectionalLight('#fff3e0', 2.8);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 5;
sunLight.shadow.camera.far = 220;
sunLight.shadow.camera.left = -58;
sunLight.shadow.camera.right = 58;
sunLight.shadow.camera.top = 58;
sunLight.shadow.camera.bottom = -58;
sunLight.shadow.bias = -0.0005;
sunLight.shadow.normalBias = 0.03;
scene.add(hemiLight, sunLight, sunLight.target);

// Clouds
const cloudTexSet = {};
for (const k of ['day', 'golden', 'midnight', 'alert']) {
  const p = PRESETS[k];
  cloudTexSet[k] = [0, 1, 2].map(i => texCloud({ lit: p.cloudLit, mid: p.cloudMid, shade: p.cloudShade }, i + 1));
}
const clouds = [];
for (let i = 0; i < 11; i++) {
  const ang = (i / 11) * Math.PI * 2 + 0.18;
  const dist = 340 + (i % 3) * 85;
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({ map: cloudTexSet.day[i % 3], transparent: true, depthWrite: false, fog: false })
  );
  const w = 95 + (i % 4) * 28;
  m.position.set(Math.cos(ang) * dist, 68 + (i % 4) * 24, Math.sin(ang) * dist);
  m.scale.set(w, w * 0.5, 1);
  m.layers.set(NOINK);
  clouds.push(m);
  scene.add(m);
}

// ============================================================
// WORLD MATERIALS
// ============================================================
const M = {
  grass: twoTone(new THREE.MeshLambertMaterial({ map: texGrass(28, 18) })),
  grassHill: twoTone(new THREE.MeshLambertMaterial({ map: texGrass(14, 14), color: '#d8efc8' })),
  cobble: twoTone(new THREE.MeshLambertMaterial({ map: texCobble(18, 2.5) })),
  road: twoTone(new THREE.MeshLambertMaterial({ map: texCobble(3, 18) })),
  wall: twoTone(new THREE.MeshLambertMaterial({ map: texStone(['#c9bcaa', '#bfb19f', '#d1c5b4', '#b8aa97'], '#75685a', 26, 2, 3) })),
  cope: twoTone(new THREE.MeshLambertMaterial({ map: texStone(['#e6dccd', '#ddd3c3', '#ece4d6'], '#8e8274', 20, 1, 7) })),
  tower: twoTone(new THREE.MeshLambertMaterial({ map: texStone(['#d4c7b4', '#c5b7a2', '#dfd4c3', '#b8a993'], '#6c5f52', 2, 4, 11) })),
  towerDark: twoTone(new THREE.MeshLambertMaterial({ map: texStone(['#a89a87', '#9c8f7d', '#b4a795'], '#584c42', 2, 1, 13) })),
  plankA: twoTone(new THREE.MeshLambertMaterial({ map: texPlanks(1, 0.5), color: '#f2ddba' })),
  plankB: twoTone(new THREE.MeshLambertMaterial({ map: texPlanks(1, 0.5), color: '#dfb888' })),
  timber: twoTone(new THREE.MeshLambertMaterial({ color: '#784f32' })),
  iron: twoTone(new THREE.MeshPhongMaterial({ color: '#3b404c', specular: '#8a94a2', shininess: 50 }), 0.25),
  steel: twoTone(new THREE.MeshPhongMaterial({ color: '#8a929e', specular: '#d4dce6', shininess: 65 }), 0.2),
  rock: twoTone(new THREE.MeshLambertMaterial({ color: '#8c8982' })),
  trunk: twoTone(new THREE.MeshLambertMaterial({ color: '#6e4931' })),
  leaf1: twoTone(new THREE.MeshLambertMaterial({ color: '#5ba647' })),
  leaf2: twoTone(new THREE.MeshLambertMaterial({ color: '#4d933f' })),
  leaf3: twoTone(new THREE.MeshLambertMaterial({ color: '#72b853' })),
  roofTerra: twoTone(new THREE.MeshLambertMaterial({ map: texRoof('#b85d44', '#5c2a1f', 2, 2) })),
  roofSlate: twoTone(new THREE.MeshLambertMaterial({ map: texRoof('#586578', '#2a303c', 2, 2) })),
  roofOchre: twoTone(new THREE.MeshLambertMaterial({ map: texRoof('#9b5240', '#4f271e', 2, 2) })),
};

// ============================================================
// VALLEY, RIVER SHADER, EMBANKMENTS & ROLLING HILLS
// ============================================================
// Animated cartoon painted river shader
const waterMat = new THREE.ShaderMaterial({
  uniforms: {
    uTime: { value: 0 },
    uNear: { value: new THREE.Color('#22a7b6') },
    uMid: { value: new THREE.Color('#167fb2') },
    uFar: { value: new THREE.Color('#1a5596') },
    uCrest: { value: new THREE.Color('#80e4ec') },
    uGlint: { value: new THREE.Color('#ffffff') },
    uSplashPos: { value: new THREE.Vector3(0, 0, 10) },
    uSplashR: { value: -1.0 },
    uFogCol: { value: new THREE.Color('#b8d0ec') },
    uFogNear: { value: 38 }, uFogFar: { value: 320 },
  },
  vertexShader: `
    varying vec3 vW;
    void main() {
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vW = wp.xyz;
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  fragmentShader: `
    uniform float uTime, uSplashR, uFogNear, uFogFar;
    uniform vec3 uNear, uMid, uFar, uCrest, uGlint, uSplashPos, uFogCol;
    varying vec3 vW;
    void main() {
      vec2 p = vW.xz;
      float dist = length(cameraPosition - vW);
      vec3 col = mix(uNear, uMid, smoothstep(14.0, 62.0, dist));
      col = mix(col, uFar, smoothstep(55.0, 165.0, dist));

      // Painted flowing river streak ribbons (horizontal stylized currents along X)
      float flow = p.x * 0.09 - uTime * 1.1;
      float w1 = sin(flow + sin(p.y * 0.35 + uTime * 0.45) * 1.4);
      float w2 = sin(p.x * 0.16 - uTime * 1.65 + p.y * 0.85);
      float band = smoothstep(0.68, 0.88, w1 * 0.62 + w2 * 0.42);
      col = mix(col, uCrest, band * 0.62);

      // Sleek horizontal specular shimmer streaks (never chunky diagonal ovals!)
      float sx = sin(p.x * 0.24 - uTime * 2.1 + p.y * 0.42);
      float sy = cos(p.y * 2.1 + sin(p.x * 0.15) * 1.6 - uTime * 0.7);
      float spark = smoothstep(0.93, 0.99, sx * sy);
      col = mix(col, uGlint, spark * 0.58);

      // Bank shoreline foam along z = +-30
      float bankD = 30.0 - abs(p.y);
      float foam = (1.0 - smoothstep(0.0, 2.2, bankD)) * (0.65 + 0.35 * sin(p.x * 0.8 + uTime * 2.4));
      col = mix(col, vec3(0.92, 0.98, 1.0), clamp(foam * 0.88, 0.0, 1.0));

      // Expanding collapse splash ripples!
      if (uSplashR > 0.0) {
        float sd = length(vW.xz - uSplashPos.xz);
        float ring1 = exp(-pow((sd - uSplashR) * 0.55, 2.0));
        float ring2 = exp(-pow((sd - (uSplashR - 4.8)) * 0.65, 2.0)) * step(4.0, uSplashR);
        float ringA = clamp(1.0 - uSplashR / 36.0, 0.0, 1.0);
        col = mix(col, vec3(0.95, 0.99, 1.0), (ring1 + ring2 * 0.7) * ringA * 0.92);
      }

      float f = smoothstep(uFogNear, uFogFar, dist);
      col = mix(col, uFogCol, f);
      gl_FragColor = vec4(col, 1.0);
    }
  `,
});
const river = new THREE.Mesh(new THREE.PlaneGeometry(900, 62), waterMat);
river.rotation.x = -Math.PI / 2;
river.position.y = 0.0;
river.receiveShadow = true;
river.layers.set(NOINK); // keep painted ripples crisp without ink noise!
scene.add(river);

// Banks, stone quay walls, coping parapets, cobblestone approaches & roads
for (const s of [-1, 1]) {
  const bank = new THREE.Mesh(new THREE.BoxGeometry(520, D0, 260), M.grass);
  bank.position.set(0, D0 * 0.5, s * (SPAN_HALF + 130));
  bank.receiveShadow = true;
  scene.add(bank);

  const quayWall = new THREE.Mesh(new THREE.BoxGeometry(520, D0 + 0.5, 1.4), M.wall);
  quayWall.position.set(0, D0 * 0.5 - 0.15, s * (SPAN_HALF + 0.7));
  quayWall.receiveShadow = true; quayWall.castShadow = true;
  scene.add(quayWall);

  // Promenade cobble strip along riverbank
  const prom = new THREE.Mesh(new THREE.BoxGeometry(220, 0.12, 8.2), M.cobble);
  prom.position.set(0, D0 + 0.02, s * (SPAN_HALF + 4.1));
  prom.receiveShadow = true;
  scene.add(prom);

  // Town road straight off the bridge
  const road = new THREE.Mesh(new THREE.BoxGeometry(8.6, 0.13, 140), M.road);
  road.position.set(0, D0 + 0.02, s * (SPAN_HALF + 72));
  road.receiveShadow = true;
  scene.add(road);

  // Stone coping parapet with gap for the bridge
  for (const [x0, x1] of [[-180, -4.6], [4.6, 180]]) {
    const cope = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, 0.9, 0.75), M.cope);
    cope.position.set((x0 + x1) * 0.5, D0 + 0.45, s * (SPAN_HALF + 0.38));
    cope.castShadow = true; cope.receiveShadow = true;
    scene.add(cope);
  }
}

// Rolling background hills framing the horizon cleanly!
const hillSpecs = [
  [-95, -145, 78, 28, 52], [45, -165, 92, 34, 58], [150, -135, 76, 26, 48],
  [-125, 148, 86, 30, 56], [20, 175, 108, 36, 60], [140, 142, 84, 28, 52],
  [-190, 0, 62, 22, 85], [190, 0, 66, 24, 88],
];
for (const [hx, hz, rx, ry, rz] of hillSpecs) {
  const h = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 12), M.grassHill);
  h.scale.set(rx, ry, rz);
  h.position.set(hx, D0 - 2.0, hz);
  h.receiveShadow = true;
  scene.add(h);
}

// Shoreline boulders
for (let i = 0; i < 24; i++) {
  const s = i % 2 === 0 ? 1 : -1;
  const rx = (rnd(i, 3) - 0.5) * 140;
  if (Math.abs(rx) < 8) continue;
  const rk = new THREE.Mesh(new THREE.DodecahedronGeometry(0.9 + rnd(i, 4) * 1.1, 0), M.rock);
  rk.scale.set(1.2, 0.65, 1.0);
  rk.position.set(rx, 0.35, s * (SPAN_HALF - 0.9 - rnd(i, 5) * 1.8));
  rk.rotation.y = rnd(i, 6) * Math.PI * 2;
  rk.castShadow = true; rk.receiveShadow = true;
  scene.add(rk);
}

// ============================================================
// EUROPEAN TOWN HOUSES, CHURCH TOWER & LAYERED TREES
// ============================================================
const WALL_PAL = [
  ['#c46850', '#f0e7d8', true],
  ['#e5d6ba', '#f7f1e3', false],
  ['#d4a65a', '#f2e8d4', false],
  ['#b8634d', '#ebe0cd', true],
  ['#96a88c', '#f2ece0', false],
  ['#cf8e68', '#f5ecdd', false],
  ['#7c91a6', '#f2efe6', false],
];
const ROOFS = [M.roofTerra, M.roofSlate, M.roofOchre];
const chimneyTops = [];

function addHouse(x, z, w, h, d, yaw, idx) {
  const grp = new THREE.Group();
  grp.position.set(x, D0, z);
  grp.rotation.y = yaw;

  const [wc, tc, br] = WALL_PAL[idx % WALL_PAL.length];
  const fTex = texFacade(wc, tc, h > 8.6 ? 3 : 2, w > 8.5 ? 3 : 2, br, true, idx + 1);
  const fMat = twoTone(new THREE.MeshLambertMaterial({ map: fTex }));
  const sMat = twoTone(new THREE.MeshLambertMaterial({ color: wc }));

  const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), [sMat, sMat, sMat, sMat, fMat, fMat]);
  body.position.y = h * 0.5;
  body.castShadow = true; body.receiveShadow = true;
  grp.add(body);

  // Pitched gable roof
  const rh = 2.6 + (idx % 3) * 0.6;
  const roofShape = new THREE.Shape();
  roofShape.moveTo(-d * 0.58, 0);
  roofShape.lineTo(0, rh);
  roofShape.lineTo(d * 0.58, 0);
  roofShape.closePath();
  const rGeo = new THREE.ExtrudeGeometry(roofShape, { depth: w + 0.8, bevelEnabled: false });
  rGeo.translate(0, 0, -(w + 0.8) * 0.5);
  rGeo.rotateY(Math.PI / 2);
  const roof = new THREE.Mesh(rGeo, ROOFS[idx % ROOFS.length]);
  roof.position.y = h;
  roof.castShadow = true; roof.receiveShadow = true;
  grp.add(roof);

  // Chimney + terracotta pot
  const ch = new THREE.Mesh(new THREE.BoxGeometry(1.1, rh + 1.6, 1.1), M.towerDark);
  ch.position.set(w * 0.25 * (idx % 2 ? 1 : -1), h + rh * 0.68, d * 0.14);
  ch.castShadow = true;
  grp.add(ch);
  const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.30, 0.55, 8), M.roofTerra);
  pot.position.set(ch.position.x, ch.position.y + (rh + 1.6) * 0.5 + 0.25, ch.position.z);
  grp.add(pot);

  const wp = new THREE.Vector3();
  grp.localToWorld(wp.copy(pot.position));
  chimneyTops.push(wp);
  scene.add(grp);
}

// Place varied houses along both embankments — keep |x| > 13.5 clear on south plaza for camera sight lines!
let hi = 0;
for (const s of [-1, 1]) {
  const rowX = s > 0
    ? [-58, -46, -35, -26, -17.5, 17.5, 26, 35, 46, 58]
    : [-56, -44, -33, -22, -13, 13, 22, 33, 44, 56];
  for (const x of rowX) {
    const w = s > 0 && Math.abs(x) < 20 ? 7.4 : (7.6 + rnd(hi, 1) * 3.0);
    const h = [7.0, 8.4, 9.8, 10.6][hi % 4];
    const d = 7.4 + rnd(hi, 2) * 2.2;
    const zOff = s * (SPAN_HALF + 13.5 + (hi % 2) * 2.2);
    addHouse(x, zOff, w, h, d, s < 0 ? 0 : Math.PI, hi);
    hi++;
  }
  // Second row of houses deeper into town for lush aerial skyline
  for (const x of [-48, -32, -18, 18, 32, 48]) {
    const w = 8.4 + rnd(hi, 3) * 2.8;
    const h = [8.4, 9.8, 11.4][hi % 3];
    const d = 8.0;
    const zOff = s * (SPAN_HALF + 32.0 + (hi % 3) * 3.0);
    addHouse(x, zOff, w, h, d, s < 0 ? 0 : Math.PI, hi);
    hi++;
  }
}

// Distant charm church / clock tower on North Bank (-z)
{
  const g = new THREE.Group();
  g.position.set(-28, D0, -76);
  const shaft = new THREE.Mesh(new THREE.BoxGeometry(6.8, 22, 6.8), M.tower);
  shaft.position.y = 11; shaft.castShadow = true; shaft.receiveShadow = true;
  g.add(shaft);
  const trim = new THREE.Mesh(new THREE.BoxGeometry(7.6, 1.0, 7.6), M.cope);
  trim.position.y = 22; g.add(trim);
  const spire = new THREE.Mesh(new THREE.ConeGeometry(4.4, 14, 4), M.roofSlate);
  spire.position.y = 29.5; spire.rotation.y = Math.PI / 4; spire.castShadow = true;
  g.add(spire);
  // clock face
  const cTex = makeCanvasTex(128, 128, (ctx) => {
    ctx.fillStyle = '#f8f2e4'; ctx.beginPath(); ctx.arc(64, 64, 58, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#241726'; ctx.lineWidth = 8; ctx.stroke();
    ctx.beginPath(); ctx.moveTo(64, 64); ctx.lineTo(64, 24); ctx.moveTo(64, 64); ctx.lineTo(92, 74); ctx.stroke();
  });
  const clk = new THREE.Mesh(new THREE.CircleGeometry(1.75, 24), new THREE.MeshBasicMaterial({ map: cTex }));
  clk.position.set(0, 17.8, 3.46); g.add(clk);
  scene.add(g);
}

// Stylized layered trees (never teal!)
function addTree(x, z, scale = 1.0, seed = 1) {
  const g = new THREE.Group();
  g.position.set(x, D0, z);
  const tr = new THREE.Mesh(new THREE.CylinderGeometry(0.28 * scale, 0.44 * scale, 3.2 * scale, 7), M.trunk);
  tr.position.y = 1.6 * scale; tr.castShadow = true; g.add(tr);
  const mats = [M.leaf1, M.leaf2, M.leaf3];
  const blobs = [
    [0, 4.1, 0, 1.95], [-1.05, 3.4, 0.6, 1.38], [1.0, 3.55, -0.5, 1.45],
    [0.15, 5.2, 0.25, 1.25], [0.4, 3.2, 0.9, 1.2],
  ];
  for (let i = 0; i < blobs.length; i++) {
    const [bx, by, bz, r] = blobs[i];
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(r * scale, 1), mats[(seed + i) % 3]);
    m.position.set(bx * scale, by * scale, bz * scale);
    m.scale.set(1.0 + rnd(seed, i) * 0.16, 0.86, 1.0);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  }
  scene.add(g);
}

const treeCoords = [
  // Keep south-bank aftermath camera lane (x=-18..14, z=32..56) completely clear!
  [-18.8, 39.2, 1.05], [16.8, 39.6, 1.05], [-9.6, -37.2, 1.0], [10.2, -37.0, 0.92],
  [-28.5, 39.0, 1.15], [27.5, 38.6, 1.08], [-39.5, 40.0, 1.2], [38.2, 39.5, 1.1],
  [-27.2, -38.5, 1.1], [27.8, -38.2, 1.18], [-49.5, -39.0, 1.15], [49.5, -39.2, 1.0],
  [-62, 48, 1.4], [62, 48, 1.35], [-66, -46, 1.45], [66, -46, 1.4],
  [-23, 62, 1.2], [18, 64, 1.15], [-14, -58, 1.25], [15, -60, 1.2],
  [-36, 76, 1.35], [36, 78, 1.4], [0, -88, 1.5], [28, -82, 1.3],
];
treeCoords.forEach(([x, z, s], i) => addTree(x, z, s, i + 1));

// Chimney smoke puffs (NOINK layer)
const smokePuffs = [];
for (let i = 0; i < Math.min(8, chimneyTops.length); i++) {
  const top = chimneyTops[i];
  for (let k = 0; k < 3; k++) {
    const sm = new THREE.Mesh(
      new THREE.SphereGeometry(0.65 + k * 0.25, 10, 8),
      new THREE.MeshBasicMaterial({ color: '#edeaf0', transparent: true, opacity: 0.65 - k * 0.16, depthWrite: false })
    );
    sm.layers.set(NOINK);
    scene.add(sm);
    smokePuffs.push({ m: sm, top, k, phase: i * 0.7 + k * 1.1 });
  }
}

// St. George's Cross Flags atop both stone tower portals (1831 accurate!)
const flagTex = texFlagStGeorge();
const flagMat = new THREE.MeshBasicMaterial({ map: flagTex, side: THREE.DoubleSide });
const flags = [];
for (const tz of [-TOWER_Z, TOWER_Z]) {
  for (const sx of [-3.9, 3.9]) {
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.10, 4.6, 8), M.iron);
    pole.position.set(sx, TOP_Y + 2.3, tz);
    scene.add(pole);
    const fl = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 1.6, 8, 1), flagMat);
    fl.position.set(sx + 1.3, TOP_Y + 3.7, tz);
    fl.layers.set(NOINK);
    flags.push({ m: fl, baseX: sx + 1.3, baseZ: tz });
    scene.add(fl);
  }
}

// Period Wooden Signpost ("BREAK STEP · 1831") on South Bank near bridge approach (unlit readable face!)
// Mount posts BEHIND the sign board (z = -0.22) so nothing ever clips the lettering!
const signGroup = new THREE.Group();
signGroup.position.set(-6.2, D0, 34.4);
signGroup.rotation.y = -0.22;
const sp1 = new THREE.Mesh(new THREE.BoxGeometry(0.24, 3.3, 0.24), M.timber); sp1.position.set(-1.15, 1.65, -0.22); signGroup.add(sp1);
const sp2 = new THREE.Mesh(new THREE.BoxGeometry(0.24, 3.3, 0.24), M.timber); sp2.position.set(1.15, 1.65, -0.22); signGroup.add(sp2);
const signBoardMat = new THREE.MeshBasicMaterial({ map: texBreakStepSign() });
const signBack = twoTone(new THREE.MeshLambertMaterial({ color: '#6c4932' }));
const signBoard = new THREE.Mesh(new THREE.BoxGeometry(3.6, 2.25, 0.18), [signBack, signBack, signBack, signBack, signBoardMat, signBack]);
signBoard.position.set(0, 3.3, 0.0);
signGroup.add(signBoard);
scene.add(signGroup);

// ============================================================
// SUSPENSION BRIDGE (Towers, Anchor Blocks, Chains, Rods, 96 Individual Planks!)
// ============================================================
// 4 Masonry Stone Towers + Arched Portal Lintels
for (const tz of [-TOWER_Z, TOWER_Z]) {
  for (const sx of [-4.15, 4.15]) {
    const plinth = new THREE.Mesh(new THREE.BoxGeometry(2.8, 2.2, 3.2), M.towerDark);
    plinth.position.set(sx, D0 + 1.1, tz); plinth.castShadow = true; plinth.receiveShadow = true;
    scene.add(plinth);
    const col = new THREE.Mesh(new THREE.BoxGeometry(2.15, 9.2, 2.4), M.tower);
    col.position.set(sx, D0 + 6.4, tz); col.castShadow = true; col.receiveShadow = true;
    scene.add(col);
    const cornice = new THREE.Mesh(new THREE.BoxGeometry(2.75, 0.85, 3.0), M.cope);
    cornice.position.set(sx, TOP_Y - 0.15, tz); cornice.castShadow = true;
    scene.add(cornice);
    // Iron chain saddle cap
    const cap = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.7, 2.2), M.iron);
    cap.position.set(sx * 0.82, TOP_Y + 0.45, tz);
    scene.add(cap);
  }
  // Overhead stone portal beam connecting the pair
  const lintel = new THREE.Mesh(new THREE.BoxGeometry(9.8, 1.55, 2.3), M.tower);
  lintel.position.set(0, TOP_Y - 1.55, tz); lintel.castShadow = true; lintel.receiveShadow = true;
  scene.add(lintel);
  const topCap = new THREE.Mesh(new THREE.BoxGeometry(10.6, 0.65, 2.7), M.cope);
  topCap.position.set(0, TOP_Y - 0.52, tz);
  scene.add(topCap);
}

// Stone Anchor Blocks behind towers
for (const tz of [-ANCHOR_Z, ANCHOR_Z]) {
  for (const sx of [-3.4, 3.4]) {
    const blk = new THREE.Mesh(new THREE.BoxGeometry(2.4, 2.0, 2.8), M.towerDark);
    blk.position.set(sx, D0 + 0.2, tz); blk.castShadow = true; blk.receiveShadow = true;
    scene.add(blk);
    const plate = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.35, 10), M.iron);
    plate.rotation.x = Math.PI / 2;
    plate.position.set(sx, D0 + 0.85, tz - Math.sign(tz) * 1.4);
    scene.add(plate);
  }
}

// Hero Snap Bolt (forged iron clevis + two halves that violently separate on SNAP_T!)
const boltA = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 1.05, 12), M.iron);
boltA.rotation.z = Math.PI / 2; boltA.position.copy(BOLT_POS);
scene.add(boltA);
const boltB = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 1.05, 12), M.iron);
boltB.rotation.z = Math.PI / 2; boltB.position.copy(BOLT_POS);
scene.add(boltB);
const boltGlowTex = makeCanvasTex(256, 256, (g) => {
  const gr = g.createRadialGradient(128, 128, 6, 128, 128, 124);
  gr.addColorStop(0, 'rgba(255,255,235,1.0)');
  gr.addColorStop(0.25, 'rgba(255,212,92,0.92)');
  gr.addColorStop(0.55, 'rgba(255,115,38,0.42)');
  gr.addColorStop(1, 'rgba(255,80,20,0.0)');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
  // Crisp comic starburst spikes
  g.fillStyle = 'rgba(255,252,215,0.92)';
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2;
    g.save(); g.translate(128, 128); g.rotate(a);
    g.beginPath(); g.moveTo(0, -10); g.lineTo(i % 2 ? 84 : 118, 0); g.lineTo(0, 10); g.closePath(); g.fill();
    g.restore();
  }
}, 1, 1, false);
const boltGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: boltGlowTex, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false }));
boltGlow.position.copy(BOLT_POS); boltGlow.scale.set(5.4, 5.4, 1); boltGlow.layers.set(NOINK);
scene.add(boltGlow);

// Individual wooden deck planks (96 distinct beveled planks!)
const N_PLANKS = 96;
const plankLen = (SPAN_HALF * 2) / N_PLANKS;
const planks = [];
for (let i = 0; i < N_PLANKS; i++) {
  const z = -SPAN_HALF + (i + 0.5) * plankLen;
  const m = new THREE.Mesh(
    new THREE.BoxGeometry(DECK_W, 0.32, plankLen * 0.88),
    i % 2 === 0 ? M.plankA : M.plankB
  );
  m.position.set(0, D0, z);
  m.castShadow = true; m.receiveShadow = true;
  planks.push({ m, z, i });
  scene.add(m);
}

// Side timber curb beams & iron railing posts (dynamic per frame)
const posts = [];
for (let z = -SPAN_HALF; z <= SPAN_HALF; z += 2.0) {
  for (const sx of [-DECK_W * 0.48, DECK_W * 0.48]) {
    const p = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.15, 0.16), M.iron);
    p.castShadow = true;
    posts.push({ m: p, sx, z });
    scene.add(p);
  }
}

// Dynamic vertical suspender rods
const hangers = [];
for (let z = -25.5; z <= 25.5; z += 1.5) {
  for (const sx of [-3.4, 3.4]) {
    const h = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 1.0, 6), M.iron);
    hangers.push({ m: h, sx, z });
    scene.add(h);
  }
}

// Dynamic chain tubes & top rail tubes (rebuilt efficiently along curves)
function makeChainLine(radius = 0.24, nSeg = 34, mat = M.iron) {
  const segs = [];
  for (let i = 0; i < nSeg; i++) {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, 1.0, 8), mat);
    m.castShadow = true;
    segs.push(m);
    scene.add(m);
  }
  return segs;
}
const chainL = makeChainLine(0.24, 32, M.iron);
const chainR = makeChainLine(0.24, 32, M.iron);
const backstayFL = makeChainLine(0.22, 6, M.iron);
const backstayFR = makeChainLine(0.22, 6, M.iron);
const backstayBL = makeChainLine(0.22, 6, M.iron);
const backstayBR = makeChainLine(0.22, 6, M.iron);
const railL = makeChainLine(0.09, 30, M.timber);
const railR = makeChainLine(0.09, 30, M.timber);

const _up = new THREE.Vector3(0, 1, 0);
const _dir = new THREE.Vector3();
function placeSeg(mesh, a, b) {
  _dir.subVectors(b, a);
  const len = Math.max(0.05, _dir.length());
  mesh.position.copy(a).addScaledVector(_dir, 0.5);
  mesh.scale.set(1, len, 1);
  mesh.quaternion.setFromUnitVectors(_up, _dir.normalize());
}

// Glowing Cyan 3D Resonance Sine-Wave Overlay + Force Arrows (visible ONLY in X-ray beat!)
const resGroup = new THREE.Group();
resGroup.layers.set(NOINK);
const resMat = new THREE.MeshBasicMaterial({ color: '#4ff0ff', transparent: true, opacity: 0.92 });
const resGlowMat = new THREE.MeshBasicMaterial({ color: '#18c8ff', transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false });
const resSegs = [];
for (let i = 0; i < 40; i++) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 1.0, 8), resMat);
  const g = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.46, 1.0, 8), resGlowMat);
  m.layers.set(NOINK); g.layers.set(NOINK);
  resGroup.add(m, g);
  resSegs.push({ m, g });
}
const forceArrows = [];
for (let i = 0; i < 5; i++) {
  const ag = new THREE.Group();
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 2.4, 8), new THREE.MeshBasicMaterial({ color: '#ffd65a' }));
  const tip = new THREE.Mesh(new THREE.ConeGeometry(0.58, 1.3, 10), new THREE.MeshBasicMaterial({ color: '#ffd65a' }));
  tip.position.y = -1.8; tip.rotation.x = Math.PI;
  shaft.layers.set(NOINK); tip.layers.set(NOINK);
  ag.add(shaft, tip);
  resGroup.add(ag);
  forceArrows.push({ g: ag, z: -16 + i * 8 });
}
resGroup.visible = false;
scene.add(resGroup);

// Soft painted radial foam/mist plume textures (NO flat geometric hexagons!)
const splashPlumeTex = makeCanvasTex(256, 256, (g) => {
  const puffs = [
    [128, 134, 82, 0.85], [96, 150, 62, 0.72], [160, 148, 66, 0.72],
    [128, 102, 64, 0.78], [108, 118, 52, 0.65], [148, 120, 52, 0.65],
  ];
  for (const [x, y, r, a] of puffs) {
    const gr = g.createRadialGradient(x, y, r * 0.08, x, y, r);
    gr.addColorStop(0.0, `rgba(255,255,255,${a})`);
    gr.addColorStop(0.55, `rgba(224,247,255,${(a * 0.68).toFixed(2)})`);
    gr.addColorStop(0.85, `rgba(176,232,248,${(a * 0.25).toFixed(2)})`);
    gr.addColorStop(1.0, 'rgba(176,232,248,0)');
    g.fillStyle = gr;
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
  }
}, 1, 1, false);

const splashDropTex = makeCanvasTex(64, 64, (g) => {
  const gr = g.createRadialGradient(32, 32, 2, 32, 32, 30);
  gr.addColorStop(0.0, 'rgba(255,255,255,0.95)');
  gr.addColorStop(0.55, 'rgba(220,248,255,0.55)');
  gr.addColorStop(1.0, 'rgba(200,240,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
}, 1, 1, false);

// 3D Splash mist plume & spray droplet pool on collapse!
const splashGroup = new THREE.Group();
const splashParts = [];
for (let i = 0; i < 64; i++) {
  const isPlume = i < 36;
  const mat = new THREE.SpriteMaterial({
    map: isPlume ? splashPlumeTex : splashDropTex,
    color: i % 4 === 0 ? '#e8faff' : '#ffffff',
    transparent: true,
    opacity: isPlume ? 0.62 : 0.88,
    depthWrite: false,
  });
  const p = new THREE.Sprite(mat);
  p.layers.set(NOINK);
  splashGroup.add(p);
  const side = i % 2 === 0 ? -1 : 1;
  splashParts.push({
    m: p,
    isPlume,
    baseScale: isPlume ? (1.8 + rnd(i, 10) * 2.1) : (0.38 + rnd(i, 10) * 0.55),
    baseOp: isPlume ? (0.48 + rnd(i, 12) * 0.24) : 0.82,
    x0: side * (2.0 + rnd(i, 1) * 3.8),
    z0: 6 + (rnd(i, 2) - 0.5) * 22.0,
    vx: side * (1.8 + rnd(i, 3) * 6.5),
    vy: isPlume ? (4.8 + rnd(i, 4) * 9.5) : (8.0 + rnd(i, 4) * 14.5),
    vz: (rnd(i, 5) - 0.5) * 6.0,
  });
}
splashGroup.visible = false;
scene.add(splashGroup);

// Spark streaks at snap bolt (bright golden-white forged metal fracture!)
const sparkParts = [];
for (let i = 0; i < 24; i++) {
  const sp = new THREE.Mesh(
    new THREE.BoxGeometry(0.14, 1.15, 0.14),
    new THREE.MeshBasicMaterial({ color: i % 3 === 0 ? '#ffffff' : (i % 2 ? '#ffe678' : '#ff8a28') })
  );
  sp.layers.set(NOINK); sp.visible = false;
  scene.add(sp);
  const a = (i / 24) * Math.PI * 2;
  sparkParts.push({ m: sp, vx: Math.cos(a) * (4.5 + rnd(i, 3) * 8.0), vy: Math.sin(a) * (4.5 + rnd(i, 4) * 7.5) + 3.0, vz: (rnd(i, 5) - 0.5) * 6.5 });
}

// Flying splinter debris planks on collapse
const debris = [];
for (let i = 0; i < 8; i++) {
  const dm = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.24, 0.52), M.plankB);
  dm.visible = false;
  scene.add(dm);
  debris.push({
    m: dm,
    x0: (rnd(i, 21) - 0.5) * 6.5, z0: 10 + (rnd(i, 22) - 0.5) * 18,
    vx: (rnd(i, 23) - 0.5) * 7, vy: 5 + rnd(i, 24) * 6, vz: (rnd(i, 25) - 0.5) * 5,
    rx: 3 + rnd(i, 26) * 6, rz: 2 + rnd(i, 27) * 5,
  });
}

// ============================================================
// BRIDGE PHYSICS (Pure function of time t!)
// ============================================================
function bridgeState(t) {
  let bounce = 0, drop = 0, snapGap = 0;
  if (t < B_SETUP.start) {
    bounce = 0.08 * Math.sin(t * Math.PI * 2.0);
  } else if (t < B_TURN.start) {
    bounce = 0.34 * Math.sin(t * Math.PI * 2.0);
  } else if (t < B_XRAY.start) {
    const p = smooth((t - B_TURN.start) / 2.2);
    bounce = lerp(0.38, 1.05, p) * Math.sin(t * Math.PI * 2.0);
  } else if (t < B_CRISIS.start) {
    // Big unmistakable sine-wave bounce for the resonance X-ray!
    const xt = t - B_XRAY.start;
    bounce = 2.65 * Math.sin(xt * Math.PI * 1.45 + 0.85);
  } else if (t < SNAP_T) {
    bounce = 2.45 * Math.sin(t * Math.PI * 2.0);
  } else {
    const dt = t - SNAP_T;
    snapGap = clamp(dt * 3.8, 0, 1.6);
    // Drop accelerates hard like gravity into shallow river (18 ft ~ 5.5m!)
    const gFall = clamp(dt / Math.max(0.28, SPLASH_T - SNAP_T), 0, 1);
    drop = Math.min(1.0, gFall * gFall * 1.08);
    if (t >= SPLASH_T) {
      drop = 1.0;
      // tiny settle shudder
      bounce = 0.14 * Math.exp(-(t - SPLASH_T) * 4.0) * Math.sin((t - SPLASH_T) * 18.0);
    } else {
      bounce = 1.6 * (1 - drop) * Math.sin(t * Math.PI * 2.0);
    }
  }
  return { bounce, drop, snapGap };
}

function shapeZ(z) {
  return Math.sin(Math.PI * (z + SPAN_HALF) / (SPAN_HALF * 2));
}
function dropW(z) {
  // Near-right half (+z side) tears loose & plunges into river, tilting dramatically!
  return smooth((z + 10.0) / 36.0);
}
function deckY(z, bs) {
  return D0 + bs.bounce * shapeZ(z) - bs.drop * 5.65 * dropW(z);
}
function deckTiltX(z, bs) {
  // Side twist when right-hand anchor bolt snaps first!
  return bs.drop * 0.24 * dropW(z);
}
function catY(z) {
  return 8.5 + 8.1 * (z / TOWER_Z) ** 2;
}
function chainY(z, sideX, bs) {
  const intact = catY(z) + bs.bounce * shapeZ(z) * 0.85;
  const sideDrop = sideX > 0 ? 1.0 : 0.42;
  const k = bs.drop * dropW(z) * sideDrop;
  return intact + (deckY(z, bs) + 0.35 - intact) * k;
}

// ============================================================
// CAST OF 16 EXPRESSIVE 2D-IN-3D BILLBOARD CHARACTERS (NOINK!)
// ============================================================
const contactTex = makeCanvasTex(128, 128, (g) => {
  const gr = g.createRadialGradient(64, 64, 6, 64, 64, 60);
  gr.addColorStop(0, 'rgba(20,14,26,0.68)');
  gr.addColorStop(0.55, 'rgba(20,14,26,0.34)');
  gr.addColorStop(1, 'rgba(20,14,26,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
}, 1, 1, false);

const cast = [];
function createActor(cfg) {
  const cv = document.createElement('canvas');
  cv.width = 600; cv.height = 1000;
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.LinearFilter;
  const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.08, side: THREE.DoubleSide });
  const hWorld = cfg.role === 'officer' ? 2.55 : 2.38;
  const wWorld = hWorld * 0.6;
  const geo = new THREE.PlaneGeometry(wWorld, hWorld);
  geo.translate(0, hWorld * 0.484, 0); // align canvas soleY=968 right onto y=0!
  const mesh = new THREE.Mesh(geo, mat);
  mesh.layers.set(NOINK);

  const shadow = new THREE.Mesh(
    new THREE.PlaneGeometry(1.18, 0.72),
    new THREE.MeshBasicMaterial({ map: contactTex, transparent: true, depthWrite: false })
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.layers.set(NOINK);
  scene.add(mesh, shadow);

  const actor = { ...cfg, cv, tex, mat, mesh, shadow, lastKey: '' };
  cast.push(actor);
  return actor;
}

// Officer leading at the front of the column
createActor({
  id: 'officer', role: 'officer', coat: TL.hero_coat || '#c7443d', pants: '#3b4240',
  skin: '#ffe2c2', seed: 101, baseX: 0.0, baseZ: 12.5, facing: 1,
});
// 14 marching redcoat soldiers (2 columns x 7 rows)
for (let r = 0; r < 7; r++) {
  for (let c = 0; c < 2; c++) {
    const idx = r * 2 + c;
    createActor({
      id: `s_${idx}`, role: 'soldier', coat: TL.hero_coat || '#c7443d', pants: '#3b4240',
      skin: SKINS[idx % SKINS.length], seed: idx + 11,
      baseX: c === 0 ? -1.32 : 1.32,
      baseZ: 9.2 - r * 2.55,
      facing: c === 0 ? 1 : -1,
    });
  }
}
// Deadpan Engineer Spectator safely on the stone embankment quay edge!
createActor({
  id: 'engineer', role: 'engineer', coat: TL.rival_coat || '#3b6ea5', pants: '#363a48',
  skin: '#f5c9a0', seed: 202, baseX: 6.8, baseZ: 32.8, facing: -1,
});

// Helper: is the narrator currently speaking (word active)?
function talkAmount(t) {
  for (const w of TL.words) {
    if (t >= w.start && t <= w.end) {
      const p = (t - w.start) / Math.max(0.05, w.end - w.start);
      return 0.35 + 0.65 * Math.sin(p * Math.PI);
    }
  }
  return 0;
}

function getBeatAt(t) {
  for (let i = TL.beats.length - 1; i >= 0; i--) {
    if (t >= TL.beats[i].start) return TL.beats[i];
  }
  return TL.beats[0];
}

function columnShiftZ(t) {
  const walkStop = t >= SPLASH_T - 0.15;
  const marchAdvance = walkStop ? (SPLASH_T - 0.15) * 0.72 : t * 0.72;
  return Math.min(8.5, marchAdvance) * 0.45;
}

// ============================================================
// CAMERA CHOREOGRAPHY (Dynamic Flying 3D + Smooth Glides + 7f Flip-Shake!)
// ============================================================
function getCameraPose(t) {
  let pos, look, fov = 44, roll = 0;
  const bs = bridgeState(t);
  const offZ = clamp(12.5 + columnShiftZ(t), -24, 24.5);
  const offY = deckY(offZ, bs);

  if (t < B_SETUP.start) {
    // BEAT 0 (HOOK, DAY): Aerial establishing sweep -> smooth swoop toward front of marching column!
    const u = smoother(clamp((t - 0.0) / Math.max(1.0, B_SETUP.start), 0, 1));
    pos = [lerp(-24.0, -7.2, u), lerp(24.0, 9.8, u), lerp(44.0, 24.8, u)];
    look = [lerp(0.0, 0.0, u), lerp(7.2, 8.2, u), lerp(4.0, 9.2, u)];
    fov = lerp(48, 42, u);
    roll = Math.sin(u * Math.PI) * -0.05;
  } else if (t < B_TURN.start) {
    // BEAT 1 (SETUP, DAY): First half deck-level tracking boots -> second half show deadpan engineer!
    const half = (B_SETUP.start + B_SETUP.end) * 0.54;
    if (t < half) {
      const u = clamp((t - B_SETUP.start) / Math.max(0.5, half - B_SETUP.start), 0, 1);
      pos = [lerp(5.8, 4.9, u), lerp(7.6, 8.2, u), lerp(18.5, 13.5, u)];
      look = [0.0, 7.8, lerp(8.0, 5.0, u)];
      fov = 42;
      roll = 0.025;
    } else {
      const u = smooth(clamp((t - half) / Math.max(0.5, B_TURN.start - half), 0, 1));
      pos = [lerp(10.8, 9.9, u), lerp(8.1, 8.3, u), lerp(39.4, 38.6, u)];
      look = [lerp(6.0, 5.5, u), 7.6, 31.2];
      fov = 38;
      roll = -0.015;
    }
  } else if (t < B_XRAY.start) {
    // BEAT 2 (TURN, GOLDEN): Track RIGHT IN FRONT of officer looking slightly UP into peach golden sunset sky!
    const u = clamp((t - B_TURN.start) / Math.max(0.8, B_XRAY.start - B_TURN.start), 0, 1);
    const dist = lerp(7.8, 6.4, u);
    pos = [lerp(1.4, 0.9, u), offY + 1.55, offZ + dist];
    look = [0.0, offY + 2.35, offZ - 3.5];
    fov = lerp(42, 38, u);
    roll = -0.028;
  } else if (t < B_CRISIS.start) {
    // BEAT 3 (XRAY, MIDNIGHT): Wider cutaway side-profile showing BOTH towers + full dramatic sine-wave arch!
    const u = clamp((t - B_XRAY.start) / Math.max(0.8, B_CRISIS.start - B_XRAY.start), 0, 1);
    pos = [lerp(46.0, 41.0, smoother(u)), lerp(14.0, 12.6, u), lerp(5.0, 3.0, u)];
    look = [0.0, 8.0, 0.0];
    fov = 52;
    roll = 0.01;
  } else if (t < B_TWIST.start) {
    // BEAT 4 (CRISIS, ALERT): Centered 3/4 view of anchor bolt snap w/ fiery starburst + towers & bridge behind -> HARD CUT to plunge!
    if (t < SNAP_T + 0.35) {
      const u = clamp((t - B_CRISIS.start) / Math.max(0.25, (SNAP_T + 0.35) - B_CRISIS.start), 0, 1);
      pos = [lerp(13.2, 11.8, u), lerp(11.4, 10.6, u), lerp(49.2, 47.6, u)];
      look = [2.6, 7.6, 33.8];
      fov = 47;
      roll = 0.035;
    } else {
      const u = clamp((t - (SNAP_T + 0.35)) / Math.max(0.4, B_TWIST.start - (SNAP_T + 0.35)), 0, 1);
      pos = [lerp(21.5, 24.5, smoother(u)), lerp(11.6, 13.8, u), lerp(25.5, 29.0, u)];
      look = [0.0, lerp(5.0, 3.6, u), 9.0];
      fov = 48;
      roll = lerp(-0.06, -0.02, u);
    }
  } else {
    // BEAT 5 (TWIST, GOLDEN AFTERMATH): Clear riverfront plaza pan smoothly centering the full BREAK STEP sign to the final frame!
    const u = smoother(clamp((t - B_TWIST.start) / Math.max(0.8, TL.duration - B_TWIST.start), 0, 1));
    pos = [lerp(-8.2, -8.8, u), lerp(10.8, 10.4, u), lerp(48.0, 46.2, u)];
    look = [lerp(-2.2, -3.2, u), lerp(6.4, 7.1, u), lerp(22.0, 22.8, u)];
    fov = lerp(49, 46, u);
    roll = 0.012;
  }

  // 7-frame flip-shake on bolt snap AND water splash!
  for (const impT of [SNAP_T, SPLASH_T]) {
    const dt = t - impT;
    if (dt >= 0 && dt < 0.28) {
      const f = Math.floor(dt * 30);
      const decay = Math.exp(-dt * 12.0);
      const sign = f % 2 === 0 ? 1 : -1;
      pos[0] += sign * 0.55 * decay;
      pos[1] += sign * 0.42 * decay;
      roll += sign * 0.045 * decay;
    }
  }
  return { pos, look, fov, roll };
}

// ============================================================
// LIGHT / SKY PRESET APPLICATION
// ============================================================
let activeLightKey = '';
function applyLight(lightKey, camDir) {
  const p = PRESETS[lightKey] || PRESETS.day;
  if (activeLightKey !== lightKey) {
    activeLightKey = lightKey;
    TONE_UNIFORMS.uLitCol.value.set(...p.lit);
    TONE_UNIFORMS.uShadeCol.value.set(...p.shade);
    TONE_UNIFORMS.uShadeLift.value.set(...p.lift);
    TONE_UNIFORMS.uLambert.value = p.lambert;
    TONE_UNIFORMS.uSideK.value = p.sideK;
    TONE_UNIFORMS.uTerm.value = p.term;
    TONE_UNIFORMS.uBounce.value.set(...p.bounce);
    TONE_UNIFORMS.uSat.value = p.sat;

    for (let i = 0; i < 5; i++) untone(p.skyC[i], skyMat.uniforms['c' + i].value);
    skyMat.uniforms.e.value.set(rad(p.skyE[1]), rad(p.skyE[2]), rad(p.skyE[3]), rad(p.skyE[4]));

    const fogUntoned = untone(p.fog);
    scene.fog.color.copy(fogUntoned);
    scene.fog.near = p.fogNear; scene.fog.far = p.fogFar;
    waterMat.uniforms.uFogCol.value.copy(fogUntoned);
    waterMat.uniforms.uFogNear.value = p.fogNear; waterMat.uniforms.uFogFar.value = p.fogFar;

    untone(p.waterNear, waterMat.uniforms.uNear.value);
    untone(p.waterMid, waterMat.uniforms.uMid.value);
    untone(p.waterFar, waterMat.uniforms.uFar.value);
    untone(p.waterCrest, waterMat.uniforms.uCrest.value);
    untone(p.waterGlint, waterMat.uniforms.uGlint.value);

    clouds.forEach((cm, i) => { cm.material.map = cloudTexSet[lightKey][i % 3]; cm.material.needsUpdate = true; });
    inkGradePass.uniforms.uGradeMid.value = p.gradeMid;
    inkGradePass.uniforms.uGradeSat.value = p.gradeSat;
    inkGradePass.uniforms.uTintS.value.set(p.tintS[0], p.tintS[1]);
    inkGradePass.uniforms.uVig.value = p.vig;
    inkGradePass.uniforms.uBlueTint.value = lightKey === 'midnight' ? 0.25 : 0.0;

    // Tint character billboards subtly to match environment light (no emissive flatness!)
    cast.forEach(a => a.mat.color.setRGB(...p.charTint));
  }

  // Camera-relative sun direction so front/backlighting always reads cleanly!
  const fwd = camDir.clone().setY(0).normalize();
  const right = new THREE.Vector3().crossVectors(fwd, _up).normalize();
  const azR = rad(p.az), elR = rad(p.el);
  const sDir = new THREE.Vector3()
    .addScaledVector(fwd, Math.cos(azR) * Math.cos(elR))
    .addScaledVector(right, Math.sin(azR) * Math.cos(elR))
    .addScaledVector(_up, Math.sin(elR))
    .normalize();
  sunLight.position.copy(sDir).multiplyScalar(85).add(new THREE.Vector3(0, 8, 12));
  sunLight.target.position.set(0, 6, 12);

  // Place visible sun disc & halo behind bridge during golden/midnight/alert
  sunDisc.visible = p.sunVis > 0.01;
  sunHalo.visible = p.sunVis > 0.01;
  if (sunDisc.visible) {
    const sp = sDir.clone().multiplyScalar(820);
    sunDisc.position.copy(sp); sunDisc.scale.set(92, 92, 1);
    sunDisc.material.color.set(p.sunDisc).multiplyScalar(2.4);
    sunHalo.position.copy(sp); sunHalo.scale.set(420, 420, 1);
    sunHalo.material.opacity = 0.65 * p.sunVis;
  }
}

// ============================================================
// UI: CAPTIONS, BADGES & BLUEPRINT SWING DIAGRAM
// ============================================================
const capsEl = document.getElementById('caps');
const tagEl = document.getElementById('tag');
const badgeWrap = document.getElementById('badge-wrap');
const bNum = document.getElementById('b-num');
const bLbl = document.getElementById('b-lbl');
const bSub = document.getElementById('b-sub');
const bpGrid = document.getElementById('bp-grid');
const flashEl = document.getElementById('flash');
const swingCard = document.getElementById('swing-card');
const swingCanvas = document.getElementById('swing-canvas');
const sg = swingCanvas.getContext('2d');

// Pre-chunk words into crisp 2-4 word phrases per beat
const PHRASES = [];
{
  let i = 0;
  while (i < TL.words.length) {
    const bi = TL.words[i].beat_idx;
    let take = 3;
    if (i + 1 < TL.words.length && TL.words[i + 1].beat_idx !== bi) take = 1;
    else if (i + 2 < TL.words.length && TL.words[i + 2].beat_idx !== bi) take = 2;
    else if (i + 3 < TL.words.length && TL.words[i + 3].beat_idx === bi && TL.words[i].text.length + TL.words[i + 1].text.length + TL.words[i + 2].text.length < 13) take = 4;
    const chunk = TL.words.slice(i, i + take);
    PHRASES.push({ start: chunk[0].start - 0.05, end: chunk[chunk.length - 1].end + 0.14, words: chunk });
    i += take;
  }
}

function drawSwingAnalogy(t) {
  sg.clearRect(0, 0, 288, 198);
  const swingAng = 0.72 * Math.sin(t * Math.PI * 2.0);
  const px = 144, py = 26, len = 112;
  // A-frame support legs (two separate ropes! NEVER one rope -> readable swing!)
  sg.strokeStyle = '#63e6ff'; sg.lineWidth = 4; sg.lineCap = 'round';
  sg.beginPath(); sg.moveTo(46, 178); sg.lineTo(74, py); sg.lineTo(214, py); sg.lineTo(242, 178); sg.stroke();
  const bx = px + Math.sin(swingAng) * len;
  const by = py + Math.cos(swingAng) * len;
  // two ropes to a wide seat plank
  sg.strokeStyle = '#bfefff'; sg.lineWidth = 2.6;
  sg.beginPath(); sg.moveTo(px - 22, py); sg.lineTo(bx - 18, by); sg.stroke();
  sg.beginPath(); sg.moveTo(px + 22, py); sg.lineTo(bx + 18, by); sg.stroke();
  sg.fillStyle = '#ffd65a'; sg.strokeStyle = '#18101c'; sg.lineWidth = 3;
  sg.fillRect(bx - 24, by - 4, 48, 10); sg.strokeRect(bx - 24, by - 4, 48, 10);
  // cute tiny stick kid seated between ropes
  sg.fillStyle = '#ffe2c2'; sg.strokeStyle = '#18101c'; sg.lineWidth = 3;
  sg.beginPath(); sg.arc(bx, by - 36, 14, 0, Math.PI * 2); sg.fill(); sg.stroke();
  sg.strokeStyle = '#ff9248'; sg.lineWidth = 8;
  sg.beginPath(); sg.moveTo(bx, by - 22); sg.lineTo(bx, by - 4); sg.stroke();
  // push pulse arrow on downstroke
  const push = Math.max(0, Math.cos(t * Math.PI * 2.0));
  if (push > 0.25) {
    sg.strokeStyle = `rgba(255,214,90,${push.toFixed(2)})`; sg.lineWidth = 5;
    sg.beginPath(); sg.moveTo(bx - 56, by - 22); sg.lineTo(bx - 26, by - 22); sg.stroke();
    sg.beginPath(); sg.moveTo(bx - 34, by - 30); sg.lineTo(bx - 24, by - 22); sg.lineTo(bx - 34, by - 14); sg.stroke();
  }
  // sine resonance trace along bottom
  sg.strokeStyle = 'rgba(99,230,255,0.65)'; sg.lineWidth = 2.5;
  sg.beginPath();
  for (let x = 24; x <= 264; x += 6) {
    const amp = 4 + ((x - 24) / 240) * 14;
    const y = 178 + Math.sin((x - 24) * 0.08 - t * 6.0) * amp;
    if (x === 24) sg.moveTo(x, y); else sg.lineTo(x, y);
  }
  sg.stroke();
}

function updateUI(t, beat) {
  tagEl.textContent = TL.series_tag || 'TRUE STORY · PHYSICS';

  // Crisp subtle white flash right on beat punch (never stuck on frame 0!)
  let fl = 0;
  if (t > 0.12 && t < 0.26) fl = 0.0;
  if (t >= B_HOOK.start + 0.02 && t < B_HOOK.start + 0.18) {
    fl = Math.max(0, 1 - (t - (B_HOOK.start + 0.02)) / 0.16) * 0.0; // clean clear start frame!
  }
  if (t >= SNAP_T && t < SNAP_T + 0.11) {
    fl = Math.max(0, 1 - (t - SNAP_T) / 0.11) * 0.45;
  }
  flashEl.style.opacity = fl.toFixed(3);

  // Blueprint grid & swing mini-card ONLY during xray beat
  const isXray = beat.id === 'xray';
  bpGrid.style.opacity = isXray ? '0.78' : '0';
  swingCard.style.opacity = isXray ? '1' : '0';
  if (isXray) drawSwingAnalogy(t);

  // Upper floating metric badge (ONLY on stat/headline beats)
  let showBadge = false;
  if (beat.stat) {
    bNum.textContent = beat.stat;
    bLbl.textContent = beat.stat_label || '';
    bSub.textContent = beat.headline || '';
    showBadge = true;
  } else if (beat.headline) {
    bNum.textContent = '1831';
    bLbl.textContent = 'BREAK STEP RULE';
    bSub.textContent = beat.id === 'twist' ? 'No army marches in step on bridges' : beat.headline;
    showBadge = true;
  }
  if (showBadge) {
    bSub.style.display = bSub.textContent ? 'inline-block' : 'none';
    const enter = smooth((t - beat.start) / 0.28);
    badgeWrap.style.opacity = String(enter);
    badgeWrap.style.transform = `translateY(${lerp(-18, 0, enter).toFixed(1)}px)`;
  } else {
    badgeWrap.style.opacity = '0';
  }

  // Word-synced clean 2-4 word captions
  const phr = PHRASES.find(p => t >= p.start && t <= p.end);
  if (!phr) {
    capsEl.innerHTML = '';
  } else {
    capsEl.innerHTML = phr.words.map(w => {
      const active = t >= w.start - 0.02 && t <= w.end + 0.05;
      return `<span class="cw${active ? ' active' : ''}">${w.text.toUpperCase()}</span>`;
    }).join('');
  }
}

// ============================================================
// DETERMINISTIC FRAME UPDATE: window.__seek(t)
// ============================================================
function updateScene(t) {
  t = clamp(t, 0, TL.duration);
  const beat = getBeatAt(t);
  const bs = bridgeState(t);

  // Update planks, posts, hangers, chains, rails
  planks.forEach(p => {
    const y = deckY(p.z, bs);
    const rx = deckTiltX(p.z, bs);
    p.m.position.set(0, y, p.z);
    p.m.rotation.z = rx;
  });

  posts.forEach(pt => {
    const baseY = deckY(pt.z, bs);
    const tilt = deckTiltX(pt.z, bs);
    pt.m.position.set(pt.sx, baseY + 0.65 + pt.sx * Math.sin(tilt), pt.z);
    pt.m.rotation.z = tilt;
  });

  const cPtsL = [], cPtsR = [], rPtsL = [], rPtsR = [];
  for (let i = 0; i <= 32; i++) {
    const z = -TOWER_Z + (i / 32) * (TOWER_Z * 2);
    cPtsL.push(V(-3.4, chainY(z, -3.4, bs), z));
    cPtsR.push(V(3.4, chainY(z, 3.4, bs), z));
  }
  for (let i = 0; i < 32; i++) {
    placeSeg(chainL[i], cPtsL[i], cPtsL[i + 1]);
    placeSeg(chainR[i], cPtsR[i], cPtsR[i + 1]);
  }
  for (let i = 0; i <= 30; i++) {
    const z = -SPAN_HALF + (i / 30) * (SPAN_HALF * 2);
    const tilt = deckTiltX(z, bs);
    rPtsL.push(V(-DECK_W * 0.48, deckY(z, bs) + 1.18 - DECK_W * 0.48 * Math.sin(tilt), z));
    rPtsR.push(V(DECK_W * 0.48, deckY(z, bs) + 1.18 + DECK_W * 0.48 * Math.sin(tilt), z));
  }
  for (let i = 0; i < 30; i++) {
    placeSeg(railL[i], rPtsL[i], rPtsL[i + 1]);
    placeSeg(railR[i], rPtsR[i], rPtsR[i + 1]);
  }

  // Backstays (front-right snaps loose from anchor bolt!)
  const updateStay = (segs, a, b) => {
    for (let i = 0; i < segs.length; i++) {
      const p0 = a.clone().lerp(b, i / segs.length);
      const p1 = a.clone().lerp(b, (i + 1) / segs.length);
      placeSeg(segs[i], p0, p1);
    }
  };
  updateStay(backstayBL, V(-3.4, D0 + 0.85, -ANCHOR_Z), V(-3.4, TOP_Y + 0.4, -TOWER_Z));
  updateStay(backstayBR, V(3.4, D0 + 0.85, -ANCHOR_Z), V(3.4, TOP_Y + 0.4, -TOWER_Z));
  updateStay(backstayFL, V(-3.4, D0 + 0.85, ANCHOR_Z), V(-3.4, TOP_Y + 0.4, TOWER_Z));
  const frEnd = V(3.4 + bs.snapGap * 0.4, D0 + 0.85 + bs.drop * 2.2, ANCHOR_Z - bs.snapGap * 2.4 - bs.drop * 5.0);
  updateStay(backstayFR, frEnd, V(3.4, TOP_Y + 0.4, TOWER_Z));

  // Hero snap bolt halves flying apart
  boltA.position.set(BOLT_POS.x - bs.snapGap * 1.1, BOLT_POS.y + bs.snapGap * 0.7, BOLT_POS.z + bs.snapGap * 0.4);
  boltB.position.set(BOLT_POS.x + bs.snapGap * 1.6, BOLT_POS.y + bs.snapGap * 0.3, BOLT_POS.z - bs.snapGap * 0.5);
  boltA.rotation.set(bs.snapGap * 2.5, 0, Math.PI / 2 + bs.snapGap);
  boltB.rotation.set(-bs.snapGap * 2.0, 0, Math.PI / 2 - bs.snapGap * 1.4);
  const boltHot = t >= B_CRISIS.start && t < SNAP_T + 0.85;
  const glowOp = boltHot ? (t >= SNAP_T ? Math.max(0, 1 - (t - SNAP_T) / 0.85) * 1.0 : 0.45 + 0.35 * Math.sin(t * 28.0)) : 0;
  boltGlow.material.opacity = glowOp;
  const glowSc = t >= SNAP_T ? 5.8 + (t - SNAP_T) * 4.5 : 3.2 + 0.8 * Math.sin(t * 24.0);
  boltGlow.scale.set(glowSc, glowSc, 1);

  // Sparks burst right at SNAP_T
  sparkParts.forEach((sp, i) => {
    const dt = t - SNAP_T;
    if (dt >= 0 && dt < 0.95) {
      sp.m.visible = true;
      sp.m.position.set(BOLT_POS.x + sp.vx * dt, BOLT_POS.y + sp.vy * dt - 6.2 * dt * dt, BOLT_POS.z + sp.vz * dt);
      sp.m.rotation.set(dt * 8, i, dt * 6);
      sp.m.scale.setScalar(Math.max(0.08, (1 - dt / 0.95) * 1.25));
    } else sp.m.visible = false;
  });

  // Suspender rods
  hangers.forEach(h => {
    const cy = chainY(h.z, h.sx, bs);
    const tilt = deckTiltX(h.z, bs);
    const dy = deckY(h.z, bs) + h.sx * Math.sin(tilt);
    placeSeg(h.m, V(h.sx, dy, h.z), V(h.sx, cy, h.z));
  });

  // X-ray cyan sine resonance overlay!
  resGroup.visible = beat.id === 'xray';
  if (resGroup.visible) {
    for (let i = 0; i < resSegs.length; i++) {
      const z0 = -SPAN_HALF + (i / resSegs.length) * SPAN_HALF * 2;
      const z1 = -SPAN_HALF + ((i + 1) / resSegs.length) * SPAN_HALF * 2;
      const a = V(3.85, deckY(z0, bs) + 0.7, z0);
      const b = V(3.85, deckY(z1, bs) + 0.7, z1);
      placeSeg(resSegs[i].m, a, b);
      placeSeg(resSegs[i].g, a, b);
    }
    forceArrows.forEach((fa, idx) => {
      const phase = (t * 2.0) % 1;
      const pulse = Math.sin(phase * Math.PI);
      fa.g.position.set(3.9, deckY(fa.z, bs) + 4.4 - pulse * 1.4, fa.z);
      fa.g.scale.setScalar(0.85 + pulse * 0.35);
    });
  }

  // Water shader + soft radial splash mist plumes + flying splinter planks
  waterMat.uniforms.uTime.value = t;
  const splDt = t - SPLASH_T;
  waterMat.uniforms.uSplashR.value = splDt > -0.05 && splDt < 5.5 ? Math.max(0.2, (splDt + 0.05) * 9.5) : -1.0;
  splashGroup.visible = splDt >= -0.05 && splDt < 2.2;
  if (splashGroup.visible) {
    const dt = Math.max(0.0, splDt + 0.05);
    const fade = Math.max(0.0, 1.0 - dt / 2.2);
    splashParts.forEach(sp => {
      const y = sp.isPlume
        ? Math.max(0.5, 0.3 + sp.vy * dt - 8.2 * dt * dt)
        : Math.max(0.1, 0.4 + sp.vy * dt - 15.0 * dt * dt);
      sp.m.position.set(sp.x0 + sp.vx * dt, y, sp.z0 + sp.vz * dt);
      const grow = sp.isPlume ? (0.7 + dt * 1.15) : Math.max(0.2, fade);
      const s = sp.baseScale * grow;
      sp.m.scale.set(s * (sp.isPlume ? 1.18 : 1.0), s, 1);
      sp.m.material.opacity = sp.baseOp * Math.pow(fade, sp.isPlume ? 0.85 : 1.1);
    });
  }
  debris.forEach(db => {
    const dt = t - SNAP_T;
    if (dt >= 0 && dt < 2.6) {
      db.m.visible = true;
      db.m.position.set(db.x0 + db.vx * dt, Math.max(0.18, D0 + db.vy * dt - 12.0 * dt * dt), db.z0 + db.vz * dt);
      db.m.rotation.set(db.rx * dt, dt * 1.4, db.rz * dt);
    } else db.m.visible = false;
  });

  // Flags waving in breeze & rising smoke puffs
  flags.forEach((f, idx) => {
    const pos = f.m.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const lx = pos.getX(i) + 1.3; // 0 at pole -> 2.6 at tip
      pos.setZ(i, Math.sin(lx * 2.1 - t * 5.2 + idx) * 0.22 * (lx / 2.6));
    }
    pos.needsUpdate = true;
  });
  smokePuffs.forEach(sp => {
    const cyc = (t * 0.35 + sp.phase) % 1;
    sp.m.position.set(sp.top.x + cyc * 3.8, sp.top.y + 0.6 + cyc * 7.2, sp.top.z - cyc * 1.6);
    sp.m.scale.setScalar(0.55 + cyc * 1.45);
    sp.m.material.opacity = (1 - cyc) * 0.58;
  });

  // Camera
  const cam = getCameraPose(t);
  camera.fov = cam.fov;
  camera.updateProjectionMatrix();
  camera.position.set(...cam.pos);
  camera.up.set(Math.sin(cam.roll), Math.cos(cam.roll), 0);
  camera.lookAt(...cam.look);
  camera.updateMatrixWorld();

  // Clouds gently face camera
  clouds.forEach(cm => cm.lookAt(camera.position));

  // Lighting preset
  const camDir = new THREE.Vector3();
  camera.getWorldDirection(camDir);
  applyLight(beat.light || 'day', camDir);

  // Cast positions, expressions, walk cycles, blinks, talking mouths
  const talk = talkAmount(t);
  const walkStop = t >= SPLASH_T - 0.15;
  const zShift45 = columnShiftZ(t);

  cast.forEach(a => {
    let wx = a.baseX, wz = a.baseZ, wy = D0;
    if (a.role === 'engineer') {
      wx = a.baseX; wz = a.baseZ; wy = D0 + 0.08;
    } else {
      wz = clamp(a.baseZ + zShift45, -24, 24.5);
      const tilt = deckTiltX(wz, bs);
      wy = deckY(wz, bs) + wx * Math.sin(tilt) * 0.7;
      if (t >= SPLASH_T) wy = Math.max(0.15, wy); // ankle-deep in shallow water!
    }
    a.mesh.position.set(wx, wy, wz);
    // Cylindrical billboard facing camera horizontally
    a.mesh.rotation.set(0, Math.atan2(camera.position.x - wx, camera.position.z - wz), 0);
    a.shadow.position.set(wx, Math.max(0.06, wy + 0.06), wz);
    a.shadow.material.opacity = a.role === 'engineer' ? 0.88 : (t >= SPLASH_T ? 0.45 : 0.78);

    // Expression & quantized pose key for fast Texture caching
    let expr = 'neutral';
    if (a.role === 'officer') {
      if (beat.id === 'hook') expr = 'smug';
      else if (beat.id === 'setup') expr = 'smug';
      else if (beat.id === 'turn') expr = 'laugh';
      else if (beat.id === 'xray') expr = 'smug';
      else if (beat.id === 'crisis') expr = t < SNAP_T ? 'shocked' : 'panic';
      else expr = 'dazed';
    } else if (a.role === 'engineer') {
      if (beat.id === 'setup') expr = 'deadpan';
      else if (beat.id === 'xray') expr = 'eureka';
      else if (beat.id === 'crisis') expr = 'shocked';
      else expr = 'deadpan';
    } else {
      if (beat.id === 'turn') expr = a.seed % 2 ? 'smug' : 'laugh';
      else if (beat.id === 'crisis') expr = t < SNAP_T ? 'shocked' : 'panic';
      else if (beat.id === 'twist') expr = 'dazed';
      else expr = 'neutral';
    }

    const walkPh = (a.role === 'engineer' || walkStop) ? 0 : Math.floor(((t * 1.0) % 1) * 12) / 12;
    const blink = ((t + a.seed * 0.43) % 2.1) > 1.98 && expr !== 'shocked' && expr !== 'panic' && expr !== 'dazed';
    const talkQ = (a.role === 'officer' && (beat.id === 'turn' || beat.id === 'hook')) || (a.role === 'engineer' && beat.id === 'xray')
      ? Math.round(talk * 3) / 3 : 0;
    const swQ = a.role === 'officer' ? Math.round(Math.sin(t * 6.0) * 4) / 4 : 0;
    const wet = beat.id === 'twist' && a.role !== 'engineer';
    const key = `${expr}|${walkPh.toFixed(2)}|${blink ? 1 : 0}|${talkQ.toFixed(2)}|${swQ.toFixed(2)}|${wet ? 1 : 0}`;
    if (key !== a.lastKey) {
      a.lastKey = key;
      drawCharacter(a.cv, {
        role: a.role, coat: a.coat, pants: a.pants, skin: a.skin, expr,
        walk: walkPh, blink, talk: talkQ, seed: a.seed, facing: a.facing,
        swordWave: swQ * 1.2, wet,
      });
      a.tex.needsUpdate = true;
    }
  });

  // UI overlays
  updateUI(t, beat);

  // Pass 1: Render WORLD ONLY (layer 0) into worldRT for crisp world-only ink outlines!
  const prevOverride = scene.overrideMaterial;
  const prevMask = camera.layers.mask;
  const prevBg = scene.background;
  camera.layers.set(0);
  scene.overrideMaterial = normalOverride;
  scene.background = null;
  renderer.setRenderTarget(worldRT);
  renderer.setClearColor(0x000000, 0.0);
  renderer.clear(true, true, true);
  renderer.render(scene, camera);

  // Pass 2: Render FULL scene (world + NOINK sky/clouds/river/characters/FX) into colorRT
  scene.overrideMaterial = prevOverride;
  camera.layers.mask = prevMask;
  scene.background = prevBg;
  renderer.setRenderTarget(colorRT);
  renderer.setClearColor(0x000000, 1.0);
  renderer.clear(true, true, true);
  renderer.render(scene, camera);

  // Pass 3: World-only Ink + Grade + PBR-Neutral ToneMap + sRGB straight to canvas!
  renderer.setRenderTarget(null);
  renderer.render(postScene, postCam);
}

// ============================================================
// BOOT & DETERMINISTIC HOOK
// ============================================================
window.__seek = async (t) => {
  updateScene(t);
};

async function init() {
  try {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    updateScene(0.45);
    window.__ready = true;
  } catch (e) {
    window.__error = String(e && e.stack ? e.stack : e);
  }
}
init();
</script>
</body>
</html>
"""


def write_scene_html(timeline: dict[str, Any], out_dir: Path) -> Path:
    html_path = out_dir / "scene.html"
    html = HTML_TEMPLATE.replace("__TIMELINE_JSON__", json.dumps(timeline))
    html_path.write_text(html, encoding="utf-8")
    print(f"[HTML] Wrote {html_path} ({len(html):,} bytes)")
    return html_path


def _probe_times(tl: dict[str, Any]) -> list[float]:
    beats = {b["id"]: b for b in tl["beats"]}
    def mid(name: str, frac: float = 0.5) -> float:
        b = beats.get(name, tl["beats"][0])
        return round(float(b["start"]) + (float(b["end"]) - float(b["start"])) * frac, 2)
    xray_s = float(beats["xray"]["start"])
    xray_peak = round(xray_s + 3.26, 2)
    if xray_peak > float(beats["xray"]["end"]) - 0.5:
        xray_peak = mid("xray", 0.5)
    return [
        round(float(beats["hook"]["start"]) + 0.35, 2),  # 0: wide aerial establishing sweep
        mid("hook", 0.72),                                # 1: glide close to marching redcoats
        mid("setup", 0.78),                               # 2: engineer deadpan spectator on bank
        mid("turn", 0.55),                                # 3: golden hour smug officer close-up
        xray_peak,                                        # 4: midnight blueprint sine wave + swing card
        round(float(tl["snap_t"]) + 0.14, 2),             # 5: anchor bolt snap spark!
        round(float(tl["splash_t"]) + 0.32, 2),           # 6: 18 ft plunge & soft foam plumes
        mid("twist", 0.65),                               # 7: golden aftermath collapsed bridge + Break Step sign
    ]


def _verify_mp4(mp4: Path) -> None:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,duration",
            "-show_entries", "format=size,duration",
            "-of", "json", str(mp4),
        ],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(r.stdout)
    lr = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    lufs_m = re.search(r"Integrated loudness:\s*I:\s*([-\d.]+)\s*LUFS", lr.stderr)
    print(f"[VERIFY] {mp4.name}: {json.dumps(info)} | LUFS={lufs_m.group(1) if lufs_m else 'n/a'}")


def run_engine(story_id: str, probe: bool = False, render: bool = False, skip_audio: bool = False, times: str | None = None) -> None:
    story = _load_story(story_id)
    out_dir = BASE / "out" / story_id
    out_dir.mkdir(parents=True, exist_ok=True)

    tl = build_audio_and_timeline(story, out_dir, skip_audio=skip_audio)
    html_path = write_scene_html(tl, out_dir)

    caption_lines = story.get("caption_lines", [])
    (out_dir / "caption.txt").write_text("\n".join(caption_lines) + "\n", encoding="utf-8")
    (out_dir / "meta.json").write_text(
        json.dumps(
            {
                "id": story["id"],
                "title": story.get("title", ""),
                "format": "cartoon_3d",
                "duration": tl["duration"],
                "engine": "engine_3d_cartoon.py",
                "voice": "kokoro am_michael",
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    qa_path = out_dir / "qa_strip.jpg"
    if probe or not render:
        tlist = times or ",".join(str(x) for x in _probe_times(tl))
        cmd = [
            str(NODE22), str(RENDER_MJS),
            "--html", str(html_path),
            "--root", str(BASE),
            "--duration", str(tl["duration"]),
            "--fps", "30",
            "--probe",
            "--times", tlist,
            "--qa", str(qa_path),
        ]
        print(f"[PROBE] Running: {' '.join(cmd)}")
        subprocess.run(cmd, check=True)
        print(f"[PROBE] Done -> {qa_path}")

    if render:
        mp4_path = out_dir / "final_reel.mp4"
        mix_path = out_dir / "audio" / "mix.wav"
        cmd = [
            str(NODE22), str(RENDER_MJS),
            "--html", str(html_path),
            "--root", str(BASE),
            "--duration", str(tl["duration"]),
            "--fps", "30",
            "--audio", str(mix_path),
            "--out", str(mp4_path),
            "--qa", str(qa_path),
        ]
        print(f"[RENDER] Running: {' '.join(cmd)}")
        subprocess.run(cmd, check=True)
        _verify_mp4(mp4_path)
        print(f"[RENDER] Done -> {mp4_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="story_01_bridge_soldiers_song")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--skip-audio", action="store_true")
    ap.add_argument("--times", default=None)
    args = ap.parse_args()
    run_engine(args.id, probe=args.probe, render=args.render, skip_audio=args.skip_audio, times=args.times)
