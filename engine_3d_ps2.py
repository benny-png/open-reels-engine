#!/usr/bin/env python3
"""Authentic Retro PS1/PS2 Low-Poly Deadpan Cutscene 3D Engine.

Format: ps2_cutscene_3d
Stack:  Three.js r169 (offline) + MIT threejs-psx-shader (PSXPipeline + applyPSXMaterial)
        + Kokoro-ONNX am_puck deadpan narration + procedural ambient drone + two-pass -14 LUFS
        + Node 22 Hardware-GPU WebGL2 renderer (render_webgl.mjs).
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
RENDER_WEBGL = BASE / "render_webgl.mjs"
SFX_DIR = BASE / "assets" / "sfx"

# Import local TTS module
sys.path.insert(0, str(BASE))
import tts  # noqa: E402


FLAGSHIP_SPEC: dict[str, Any] = {
    "id": "ps2_01_npc_realizes_3am",
    "title": "3:14 AM — The Road Never Loaded",
    "format": "ps2_cutscene_3d",
    "voice": "am_puck",
    "tts_engine": "kokoro",
    "tts_rate": "+2%",
    "hud_stamp_left": "MEM CARD 1",
    "hud_stamp_right": "03:14 AM",
    "error_title": "NO PLAYER DETECTED",
    "error_sub": "SECTOR 04 · UNLOADED",
    "caption": (
        "3:14 AM. Every night I check the barricade. Past this fence, the road never finished loading.\n\n"
        "Wait till the end.\n\n"
        "#ps2 #ps1 #liminalspace #retrogaming #3d #npc #nostalgia #deadpan #analoghorror"
    ),
    "beats": [
        {
            "id": "hook",
            "cam": "establishing",
            "text": "Three fourteen A.M. Past this fence, the road never finished loading.",
            "pause_after": 0.32,
            "sfx": "whoosh-fast-transition.mp3",
            "sfx_gain": 0.14,
        },
        {
            "id": "sedan",
            "cam": "sedan_low",
            "text": "My sedan has been idling since 2003. Same fuel needle. Silent radio.",
            "pause_after": 0.30,
            "sfx": "light-pop-whoosh.mp3",
            "sfx_gain": 0.13,
        },
        {
            "id": "fence_void",
            "cam": "barricade_front",
            "text": "Nobody moved the cones. The highway just drops into gray fog.",
            "pause_after": 0.32,
            "sfx": "whoosh-fast-transition.mp3",
            "sfx_gain": 0.12,
        },
        {
            "id": "ots_clerk",
            "cam": "ots_to_clerk",
            "text": "The last real player logged out in 2011 and never came back.",
            "pause_after": 0.30,
            "sfx": "tick_001.ogg",
            "sfx_gain": 0.20,
        },
        {
            "id": "ots_reverse",
            "cam": "ots_to_arthur",
            "text": "I asked the clerk if we should leave. He stared for forty-two minutes.",
            "pause_after": 0.36,
            "sfx": "click_002.ogg",
            "sfx_gain": 0.18,
        },
        {
            "id": "face_zoom",
            "cam": "face_zoom_coffee",
            "text": "I keep telling myself this is normal. Wait. Why is my coffee still warm?",
            "pause_after": 0.48,
            "sfx": "whoosh-impact.mp3",
            "sfx_gain": 0.15,
        },
        {
            "id": "pullback_glitch",
            "cam": "skyward_glitch",
            "text": "No one is playing anymore. Someone just left the console on.",
            "pause_after": 0.72,
            "sfx": "whoosh-impact.mp3",
            "sfx_gain": 0.22,
        },
    ],
    "black_tail": 0.40,
}


def _read_wav_mono_f32(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported sample width {sw} in {path}")
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, sr


def _write_wav_mono_s16(path: Path, samples: np.ndarray, sr: int = 48000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _decode_audio_to_f32(path: Path, sr: int = 48000) -> np.ndarray:
    r = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-i", str(path),
            "-f", "f32le", "-ac", "1", "-ar", str(sr), "-",
        ],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def _one_pole_lowpass(x: np.ndarray, cutoff_hz: float, sr: int) -> np.ndarray:
    # Fast vectorized approximation via FFT brick-ish smooth roll-off for deterministic beds
    freqs = np.fft.rfftfreq(len(x), d=1.0 / sr)
    h = 1.0 / np.sqrt(1.0 + (freqs / max(cutoff_hz, 1.0)) ** 4)
    spec = np.fft.rfft(x)
    return np.fft.irfft(spec * h, n=len(x)).astype(np.float32)


def build_ps2_ambient_bed(total_dur: float, sr: int = 48000) -> np.ndarray:
    """Synthesize moody liminal PS2 3AM night drone + sodium hum + filtered winter wind."""
    n = int(math.ceil(total_dur * sr))
    t = np.arange(n, dtype=np.float32) / sr

    # Detuned Silent-Hill-ish dark minor drone (A1 / E2 / F2 subtle tension)
    lfo1 = 0.72 + 0.28 * np.sin(2.0 * np.pi * 0.08 * t + 0.3)
    lfo2 = 0.65 + 0.35 * np.sin(2.0 * np.pi * 0.13 * t + 1.9)
    lfo3 = 0.50 + 0.50 * np.sin(2.0 * np.pi * 0.045 * t - 0.8)

    drone = (
        0.34 * np.sin(2.0 * np.pi * 55.0 * t + 0.08 * np.sin(2.0 * np.pi * 0.19 * t)) * lfo1
        + 0.22 * np.sin(2.0 * np.pi * 55.45 * t) * lfo2
        + 0.18 * np.sin(2.0 * np.pi * 82.41 * t) * lfo1
        + 0.12 * np.sin(2.0 * np.pi * 110.25 * t) * lfo3
        + 0.08 * np.sin(2.0 * np.pi * 65.41 * t) * (1.0 - lfo3 * 0.5)
    )
    # Slow eerie upper harmonic swell late in the reel
    swell = np.clip((t - total_dur * 0.58) / (total_dur * 0.35), 0.0, 1.0) ** 1.6
    drone += swell * 0.11 * np.sin(2.0 * np.pi * 233.08 * t + 0.2 * np.sin(2.0 * np.pi * 0.4 * t))
    drone = _one_pole_lowpass(drone.astype(np.float32), 290.0, sr)

    # Subtle distant sodium-lamp transformer hum
    hum = 0.025 * np.sin(2.0 * np.pi * 120.0 * t) + 0.012 * np.sin(2.0 * np.pi * 240.0 * t)

    # Soft drifting winter wind/snow noise
    rng = np.random.default_rng(314)
    white = rng.standard_normal(n).astype(np.float32)
    wind = _one_pole_lowpass(white, 420.0, sr)
    wind -= _one_pole_lowpass(wind, 85.0, sr)
    wind_env = 0.55 + 0.45 * np.sin(2.0 * np.pi * 0.11 * t + 0.7)
    wind *= 0.24 * wind_env

    # Subtle vinyl/CRT room tone floor
    bed = drone * 0.42 + hum + wind * 0.45
    # Fade in smoothly, cut abruptly on black tail
    fade_in = np.clip(t / 1.2, 0.0, 1.0)
    bed *= fade_in
    cut_at = max(0.0, total_dur - 0.40)
    tail_dt = np.clip(t - cut_at, 0.0, 2.0)
    cut_mask = np.where(t < cut_at, 1.0, np.exp(-tail_dt * 85.0)).astype(np.float32)
    bed *= cut_mask
    return bed.astype(np.float32)


def make_crt_poweroff_click(sr: int = 48000) -> np.ndarray:
    """Short authentic CRT power-off snap + thump."""
    dur = 0.22
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(2003)
    snap = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 220.0) * 0.55
    thump = np.sin(2.0 * np.pi * (95.0 * np.exp(-t * 14.0)) * t) * np.exp(-t * 28.0) * 0.65
    sweep = np.sin(2.0 * np.pi * (3800.0 * np.exp(-t * 40.0)) * t) * np.exp(-t * 45.0) * 0.10
    return np.clip(snap + thump + sweep, -1.0, 1.0).astype(np.float32)


def synthesize_narration(
    spec: dict[str, Any], out_dir: Path, reuse_audio: bool = False
) -> tuple[Path, list[dict[str, Any]], float]:
    """Synthesize each beat via tts.py (Kokoro am_puck), stitch timeline & voiceover WAV."""
    sr = 48000
    beats_dir = out_dir / "beats"
    beats_dir.mkdir(parents=True, exist_ok=True)
    voice_wav = out_dir / "voice.wav"
    timeline_path = out_dir / "timeline.json"

    if reuse_audio and voice_wav.exists() and timeline_path.exists():
        data = json.loads(timeline_path.read_text(encoding="utf-8"))
        return voice_wav, data["beats"], float(data["total_duration"])

    lead_in = 0.35
    cursor = lead_in
    chunks: list[np.ndarray] = [np.zeros(int(lead_in * sr), dtype=np.float32)]
    timeline_beats: list[dict[str, Any]] = []

    for i, beat in enumerate(spec["beats"]):
        bid = beat["id"]
        b_wav = beats_dir / f"{i:02d}_{bid}.wav"
        b_json = beats_dir / f"{i:02d}_{bid}.json"
        if reuse_audio and b_wav.exists() and b_json.exists():
            meta = json.loads(b_json.read_text(encoding="utf-8"))
        else:
            meta = tts.synthesize_beat(
                beat["text"],
                b_wav,
                voice=spec.get("voice", "am_puck"),
                rate=spec.get("tts_rate", "-6%"),
                engine=spec.get("tts_engine", "kokoro"),
            )
            b_json.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        samples, wav_sr = _read_wav_mono_f32(b_wav)
        assert wav_sr == sr, f"Expected {sr}Hz, got {wav_sr}Hz"
        dur = len(samples) / sr
        pause = float(beat.get("pause_after", 0.38))

        t_start = cursor
        t_end_speech = cursor + dur
        t_end = t_end_speech + pause

        words_shifted = []
        for w in meta.get("words", []):
            words_shifted.append({
                "word": w.get("word") if "word" in w else w.get("text", ""),
                "start": round(t_start + float(w["start"]), 4),
                "end": round(t_start + float(w["end"]), 4),
            })

        timeline_beats.append({
            "id": bid,
            "cam": beat["cam"],
            "text": beat["text"],
            "t_start": round(t_start, 4),
            "t_speech_end": round(t_end_speech, 4),
            "t_end": round(t_end, 4),
            "sfx": beat.get("sfx"),
            "sfx_gain": float(beat.get("sfx_gain", 0.14)),
            "words": words_shifted,
        })
        chunks.append(samples)
        chunks.append(np.zeros(int(pause * sr), dtype=np.float32))
        cursor = t_end
        print(f"[TTS] {bid}: {dur:.2f}s (+{pause:.2f}s pause) via {meta['engine']}/{meta['voice']}")

    black_tail = float(spec.get("black_tail", 0.42))
    # First beat visually owns t=0..lead_in as well
    if timeline_beats:
        timeline_beats[0]["t_vis_start"] = 0.0
        for idx in range(len(timeline_beats)):
            if idx > 0:
                timeline_beats[idx]["t_vis_start"] = timeline_beats[idx]["t_start"]
            timeline_beats[idx]["t_vis_end"] = timeline_beats[idx]["t_end"]
        timeline_beats[-1]["t_vis_end"] = round(cursor + black_tail, 4)

    chunks.append(np.zeros(int(black_tail * sr), dtype=np.float32))
    total_dur = round(cursor + black_tail, 4)
    full_voice = np.concatenate(chunks)
    _write_wav_mono_s16(voice_wav, full_voice, sr)

    timeline_path.write_text(
        json.dumps({"total_duration": total_dur, "black_tail": black_tail, "beats": timeline_beats}, indent=2),
        encoding="utf-8",
    )
    return voice_wav, timeline_beats, total_dur


def two_pass_loudnorm(in_wav: Path, out_wav: Path, target_i: float = -14.0, target_tp: float = -1.5, target_lra: float = 11.0) -> dict[str, str]:
    """Run FFmpeg two-pass loudnorm and return measured final loudness summary."""
    p1 = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(in_wav),
            "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if not m:
        raise RuntimeError(f"Could not parse loudnorm JSON:\n{p1.stderr[-600:]}")
    st = json.loads(m.group(0))

    filt = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"
        f":measured_I={st['input_i']}:measured_LRA={st['input_lra']}"
        f":measured_TP={st['input_tp']}:measured_thresh={st['input_thresh']}"
        f":offset={st['target_offset']}:linear=true:print_format=json"
    )
    p2 = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(in_wav),
            "-af", filt, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    m2 = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", p2.stderr, re.S)
    summary = json.loads(m2.group(0)) if m2 else {"note": "no json", "pass1": st}
    print(f"[AUDIO] Two-pass loudnorm -> I={summary.get('output_i')} LUFS, TP={summary.get('output_tp')} dBTP")
    return summary


def mix_audio(
    voice_wav: Path,
    timeline_beats: list[dict[str, Any]],
    total_dur: float,
    out_mix_wav: Path,
    black_tail: float = 0.42,
) -> dict[str, str]:
    sr = 48000
    voice, _ = _read_wav_mono_f32(voice_wav)
    n = int(math.ceil(total_dur * sr))
    if len(voice) < n:
        voice = np.pad(voice, (0, n - len(voice)))
    else:
        voice = voice[:n]

    # Subtle EQ / presence on deadpan narration (highpass rumble + slight warmth)
    voice_clean = voice - _one_pole_lowpass(voice, 75.0, sr)
    peak_v = float(np.max(np.abs(voice_clean)) + 1e-6)
    voice_clean = voice_clean * (0.72 / peak_v)

    bed = build_ps2_ambient_bed(total_dur, sr)[:n]
    # Duck bed softly under speech
    env_win = int(0.08 * sr)
    v_abs = np.abs(voice_clean)
    kernel = np.ones(env_win, dtype=np.float32) / env_win
    v_env = np.convolve(v_abs, kernel, mode="same")
    duck = 1.0 - 0.35 * np.clip(v_env * 6.0, 0.0, 1.0)
    mix = voice_clean + bed * 0.24 * duck

    # Layer subtle SFX cues at beat transitions
    sfx_cache: dict[str, np.ndarray] = {}
    for b in timeline_beats:
        sfile = b.get("sfx")
        if not sfile:
            continue
        p = SFX_DIR / sfile
        if not p.exists():
            continue
        if sfile not in sfx_cache:
            raw = _decode_audio_to_f32(p, sr)
            # Soft lowpass so SFX blend into moody tape/PS2 atmosphere
            sfx_cache[sfile] = _one_pole_lowpass(raw, 2800.0, sr)
        arr = sfx_cache[sfile]
        gain = float(b.get("sfx_gain", 0.14))
        idx = int(max(0.0, float(b["t_vis_start"]) - 0.06) * sr)
        end = min(n, idx + len(arr))
        if end > idx:
            mix[idx:end] += arr[: end - idx] * gain

    # Extra subtle impact hit right on "Wait." if present in face_zoom beat
    for b in timeline_beats:
        if b["cam"] == "face_zoom_coffee":
            for w in b.get("words", []):
                if re.sub(r"[^a-z]", "", w["word"].lower()) == "wait":
                    p = SFX_DIR / "whoosh-impact.mp3"
                    if p.exists():
                        arr = _one_pole_lowpass(_decode_audio_to_f32(p, sr), 1200.0, sr)
                        idx = int(max(0.0, float(w["start"]) - 0.05) * sr)
                        end = min(n, idx + len(arr))
                        if end > idx:
                            mix[idx:end] += arr[: end - idx] * 0.18
                    break

    # CRT dead-cut power-off snap right when screen cuts to black
    cut_t = max(0.0, total_dur - black_tail)
    click = make_crt_poweroff_click(sr)
    c_idx = int(cut_t * sr)
    c_end = min(n, c_idx + len(click))
    if c_end > c_idx:
        mix[c_idx:c_end] += click[: c_end - c_idx] * 0.38

    # Hard silence gate after 0.18s past cut
    raw_mix = out_mix_wav.with_suffix(".pre_norm.wav")
    _write_wav_mono_s16(raw_mix, np.tanh(mix * 1.45) * 0.90, sr)
    summary = two_pass_loudnorm(raw_mix, out_mix_wav, target_i=-14.0, target_tp=-1.0, target_lra=9.0)
    raw_mix.unlink(missing_ok=True)
    return summary


def build_subtitle_chunks(timeline_beats: list[dict[str, Any]], max_words: int = 4) -> list[dict[str, Any]]:
    """Group words into crisp 2-4 word deadpan subtitle chunks without crossing sentences."""
    chunks: list[dict[str, Any]] = []
    for b in timeline_beats:
        words = b.get("words", [])
        if not words:
            chunks.append({
                "start": b["t_start"],
                "end": b["t_speech_end"],
                "words": [{"word": w, "start": b["t_start"], "end": b["t_speech_end"]} for w in b["text"].split()],
            })
            continue
        cur: list[dict[str, Any]] = []
        for idx, w in enumerate(words):
            cur.append(w)
            punct_break = bool(re.search(r"[.?!,:;]$", w["word"]))
            if len(cur) >= max_words or (punct_break and len(cur) >= 2) or idx == len(words) - 1:
                # Hold slightly after last word of chunk up to next word or speech end
                end_t = cur[-1]["end"]
                if idx + 1 < len(words):
                    end_t = min(words[idx + 1]["start"], end_t + 0.32)
                else:
                    end_t = min(b["t_end"] - 0.08, end_t + 0.35)
                chunks.append({
                    "start": round(cur[0]["start"], 4),
                    "end": round(max(end_t, cur[-1]["end"]), 4),
                    "words": cur,
                })
                cur = []
    return chunks


def build_scene_html(
    spec: dict[str, Any],
    timeline_beats: list[dict[str, Any]],
    total_dur: float,
    black_tail: float,
    out_html: Path,
) -> Path:
    sub_chunks = build_subtitle_chunks(timeline_beats, max_words=4)
    payload = {
        "totalDuration": total_dur,
        "blackTail": black_tail,
        "cutTime": round(max(0.0, total_dur - black_tail), 4),
        "hudLeft": spec.get("hud_stamp_left", "MEM CARD 1"),
        "hudRight": spec.get("hud_stamp_right", "03:14 AM"),
        "errorTitle": spec.get("error_title", "NO PLAYER DETECTED"),
        "errorSub": spec.get("error_sub", "SECTOR 04 · UNLOADED"),
        "beats": timeline_beats,
        "subtitles": sub_chunks,
    }
    payload_json = json.dumps(payload, indent=2)

    html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>PS2 Cutscene 3D</title>
<style>
  @font-face {
    font-family: 'JBMono';
    src: url('/assets/fonts/JetBrainsMono-Variable.ttf') format('truetype');
    font-weight: 100 900;
    font-style: normal;
  }
  @font-face {
    font-family: 'InterTight';
    src: url('/assets/fonts/InterTight.ttf') format('truetype');
    font-weight: 100 900;
    font-style: normal;
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body {
    width: 100%; height: 100%; overflow: hidden;
    background: #000;
    font-family: 'JBMono', monospace;
  }
  #gl {
    display: block;
    width: 1080px;
    height: 1920px;
    image-rendering: pixelated;
  }
  #hud {
    position: fixed; inset: 0;
    width: 1080px; height: 1920px;
    pointer-events: none;
    z-index: 10;
  }
  /* Tiny authentic PS2 / VHS corner stamps inside safe top margin */
  .stamp {
    position: absolute;
    top: 118px;
    font-family: 'JBMono', monospace;
    font-size: 28px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: rgba(235, 232, 220, 0.82);
    text-shadow: 0 2px 0 rgba(0,0,0,0.92), 0 0 8px rgba(0,0,0,0.75);
    display: flex;
    align-items: center;
    gap: 12px;
  }
  #stamp-left { left: 72px; }
  #stamp-right { right: 72px; color: rgba(255, 206, 130, 0.82); }
  .rec-dot {
    width: 14px; height: 14px; border-radius: 50%;
    background: #d93b30;
    box-shadow: 0 0 8px rgba(217,59,48,0.85);
    display: inline-block;
  }
  /* Subtle horizontal CRT glitch tear bars (visible only on beat 7 pullback) */
  #glitch-layer {
    position: absolute; inset: 0;
    pointer-events: none;
    opacity: 0;
  }
  .g-bar {
    position: absolute; left: 0; width: 100%;
    background: rgba(215, 220, 255, 0.13);
    mix-blend-mode: screen;
  }
  /* Diegetic PS2 red memory-card alert on skyward pullback */
  #error-pop {
    position: absolute;
    left: 50%; top: 27%;
    transform: translate(-50%, -50%);
    min-width: 560px;
    padding: 20px 32px;
    background: rgba(14, 9, 12, 0.88);
    border: 4px solid #d93a32;
    outline: 3px solid rgba(0, 0, 0, 0.92);
    box-shadow: 0 0 30px rgba(217, 58, 50, 0.38), 8px 8px 0 rgba(0,0,0,0.68);
    text-align: center;
    opacity: 0;
  }
  #error-pop .err-kicker {
    font-family: 'JBMono', monospace;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: #ff6b5e;
    margin-bottom: 10px;
  }
  #error-pop .err-title {
    font-family: 'JBMono', monospace;
    font-size: 40px;
    font-weight: 800;
    letter-spacing: 0.08em;
    color: #f6ede8;
    text-shadow: 0 2px 0 #000;
  }
  #error-pop .err-sub {
    font-family: 'JBMono', monospace;
    font-size: 24px;
    font-weight: 600;
    letter-spacing: 0.16em;
    color: rgba(244, 198, 160, 0.88);
    margin-top: 10px;
  }
  /* Crisp Reels-safe subtitles ~70% down (clear of bottom IG/TikTok chrome) */
  #subs {
    position: absolute;
    left: 72px; right: 72px;
    top: 1320px;
    text-align: center;
    font-family: 'JBMono', monospace;
    font-size: 46px;
    font-weight: 800;
    line-height: 1.24;
    letter-spacing: 0.01em;
    color: #f5f2e8;
    text-shadow:
      -3px -3px 0 #08070a,
       3px -3px 0 #08070a,
      -3px  3px 0 #08070a,
       3px  3px 0 #08070a,
       0px  5px 0 rgba(0,0,0,0.85),
       0px  0px 18px rgba(0,0,0,0.75);
  }
  #subs .w { display: inline-block; margin: 0 7px; }
  #subs .w.active {
    color: #ffbe5c;
    text-shadow:
      -3px -3px 0 #08070a,
       3px -3px 0 #08070a,
      -3px  3px 0 #08070a,
       3px  3px 0 #08070a,
       0px  0px 22px rgba(255, 168, 60, 0.45);
  }
  /* Dead-cut CRT blackout */
  #blackout {
    position: fixed; inset: 0;
    background: #000;
    opacity: 0;
    z-index: 50;
  }
  #power-line {
    position: fixed; left: 50%; top: 50%;
    width: 1080px; height: 4px;
    transform: translate(-50%, -50%) scaleX(0);
    background: #fff4dd;
    box-shadow: 0 0 18px #ffd49c;
    opacity: 0;
    z-index: 51;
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
<canvas id="gl"></canvas>
<div id="hud">
  <div id="stamp-left" class="stamp"><span class="rec-dot" id="rec-dot"></span><span id="hud-left"></span></div>
  <div id="stamp-right" class="stamp"><span id="hud-right"></span></div>
  <div id="glitch-layer">
    <div class="g-bar" style="top:18%;height:6px;"></div>
    <div class="g-bar" style="top:41%;height:11px;background:rgba(255,95,80,0.16);"></div>
    <div class="g-bar" style="top:63%;height:5px;"></div>
    <div class="g-bar" style="top:80%;height:9px;background:rgba(120,235,255,0.13);"></div>
  </div>
  <div id="error-pop">
    <div class="err-kicker">&#9888; SYSTEM ALERT</div>
    <div class="err-title" id="err-title"></div>
    <div class="err-sub" id="err-sub"></div>
  </div>
  <div id="subs"></div>
</div>
<div id="blackout"></div>
<div id="power-line"></div>

<script>window.__PAYLOAD__ = __PAYLOAD_JSON__;</script>
<script type="module">
import * as THREE from 'three';
import {
  PSXPipeline,
  applyPSXMaterial,
  setJitterScale,
  setAffineCap,
  setAffineFade,
} from '/assets/three/psx/index.js';

const P = window.__PAYLOAD__;
document.getElementById('hud-left').textContent = P.hudLeft;
document.getElementById('hud-right').textContent = P.hudRight;
document.getElementById('err-title').textContent = P.errorTitle;
document.getElementById('err-sub').textContent = P.errorSub;

// Deterministic PRNG so every seek(t) produces identical output
function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeCanvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}

function finalizeTex(canvas, repeatX = 1, repeatY = 1, wrapClamp = false) {
  const tex = new THREE.CanvasTexture(canvas);
  tex.magFilter = THREE.NearestFilter;
  tex.minFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.colorSpace = THREE.SRGBColorSpace;
  if (wrapClamp) {
    tex.wrapS = THREE.ClampToEdgeWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
  } else {
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
  }
  tex.repeat.set(repeatX, repeatY);
  tex.needsUpdate = true;
  return tex;
}

function psxMat(opts) {
  const mat = new THREE.MeshLambertMaterial(opts);
  return applyPSXMaterial(mat, {
    snap: opts.snap !== undefined ? opts.snap : true,
    affine: opts.affine !== undefined ? opts.affine : 0.72,
  });
}

function psxBasic(opts) {
  const mat = new THREE.MeshBasicMaterial(opts);
  return applyPSXMaterial(mat, {
    snap: opts.snap !== undefined ? opts.snap : true,
    affine: opts.affine !== undefined ? opts.affine : 0.5,
  });
}

function loadImage(url) {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

// ------------------------------------------------------------
// Procedural low-res 64-128px NearestFilter PS1/PS2 textures
// ------------------------------------------------------------
function buildAsphaltTex(baseImg) {
  const c = makeCanvas(128, 256);
  const g = c.getContext('2d');
  const rng = mulberry32(1806);
  if (baseImg) {
    // Downscale real Poly Haven asphalt_02_diff.jpg for authentic grit
    g.drawImage(baseImg, 0, 0, 128, 256);
    const id = g.getImageData(0, 0, 128, 256);
    for (let i = 0; i < id.data.length; i += 4) {
      // Darken into wet cold cracked midnight asphalt matching /tmp/psx_ref.jpg
      id.data[i] = Math.min(255, id.data[i] * 0.38 + 8);
      id.data[i + 1] = Math.min(255, id.data[i + 1] * 0.37 + 8);
      id.data[i + 2] = Math.min(255, id.data[i + 2] * 0.42 + 12);
    }
    g.putImageData(id, 0, 0);
  } else {
    g.fillStyle = '#222128';
    g.fillRect(0, 0, 128, 256);
  }
  // Speckles + aggregate noise
  for (let i = 0; i < 1900; i++) {
    const v = 18 + Math.floor(rng() * 32);
    g.fillStyle = `rgb(${v},${v},${v + 5})`;
    g.fillRect(Math.floor(rng() * 128), Math.floor(rng() * 256), 1, 1);
  }
  // Dark damp tire tracks
  g.fillStyle = 'rgba(8, 8, 12, 0.38)';
  g.fillRect(26, 0, 14, 256);
  g.fillRect(88, 0, 14, 256);
  // Subtle bluish wet puddle patch
  g.fillStyle = 'rgba(88, 92, 118, 0.20)';
  g.fillRect(14, 52, 26, 38);
  g.fillRect(76, 148, 30, 44);
  // Jagged tar cracks across road (PS1 signature!)
  g.strokeStyle = 'rgba(6, 5, 8, 0.90)';
  g.lineWidth = 1;
  for (let k = 0; k < 16; k++) {
    let x = Math.floor(rng() * 128);
    let y = Math.floor(rng() * 256);
    g.beginPath(); g.moveTo(x, y);
    for (let s = 0; s < 8; s++) {
      x += Math.floor((rng() - 0.5) * 18);
      y += Math.floor(rng() * 18);
      g.lineTo(x, y);
    }
    g.stroke();
  }
  // Crisp worn double yellow center line (single clean pair!)
  const drawYellowLine = (lx) => {
    for (let y = 0; y < 256; y += 2) {
      if (rng() > 0.12) {
        const b = Math.floor(rng() * 22);
        g.fillStyle = `rgb(${178 + b},${138 + b},${46})`;
        g.fillRect(lx, y, 2, 2);
      }
    }
  };
  drawYellowLine(61);
  drawYellowLine(65);
  // Subtle faded edge white curb markings
  g.fillStyle = 'rgba(180, 176, 168, 0.42)';
  for (let y = 0; y < 256; y += 28) {
    g.fillRect(4, y, 3, 14);
    g.fillRect(121, y, 3, 14);
  }
  return finalizeTex(c, 1, 6);
}

function buildSidewalkTex() {
  const c = makeCanvas(64, 64);
  const g = c.getContext('2d');
  const rng = mulberry32(404);
  g.fillStyle = '#47454d';
  g.fillRect(0, 0, 64, 64);
  for (let i = 0; i < 650; i++) {
    const v = 54 + Math.floor(rng() * 30);
    g.fillStyle = `rgb(${v},${v - 2},${v + 3})`;
    g.fillRect(Math.floor(rng() * 64), Math.floor(rng() * 64), 1, 1);
  }
  g.fillStyle = '#2d2b32';
  g.fillRect(0, 0, 64, 2);
  g.fillRect(0, 32, 64, 2);
  g.fillRect(0, 0, 2, 64);
  g.fillRect(32, 0, 2, 64);
  // Damp edge stain
  g.fillStyle = 'rgba(26,24,28,0.45)';
  g.fillRect(56, 0, 8, 64);
  return finalizeTex(c, 2, 14);
}

function buildBuildingTex(variant) {
  const c = makeCanvas(128, 128);
  const g = c.getContext('2d');
  const rng = mulberry32(900 + variant * 137);
  if (variant === 0) {
    // Weathered concrete apartment block
    g.fillStyle = '#4e4b52';
    g.fillRect(0, 0, 128, 128);
    // Horizontal floor slab lines
    for (let y = 0; y < 128; y += 32) {
      g.fillStyle = '#3a373e';
      g.fillRect(0, y, 128, 3);
      g.fillStyle = '#5a565e';
      g.fillRect(0, y + 3, 128, 2);
    }
  } else if (variant === 1) {
    // Muted PS2 dark reddish-brown brick
    g.fillStyle = '#4c3a39';
    g.fillRect(0, 0, 128, 128);
    for (let y = 0; y < 128; y += 8) {
      g.fillStyle = 'rgba(24,18,18,0.38)';
      g.fillRect(0, y, 128, 1);
      const off = ((y / 8) % 2) * 8;
      for (let x = off; x < 128; x += 16) {
        g.fillStyle = rng() > 0.5 ? 'rgba(96,68,62,0.32)' : 'rgba(54,38,36,0.32)';
        g.fillRect(x, y + 1, 14, 6);
      }
    }
  } else {
    // Brutalist pale plaster tower
    g.fillStyle = '#484750';
    g.fillRect(0, 0, 128, 128);
    for (let x = 0; x < 128; x += 32) {
      g.fillStyle = 'rgba(30,28,36,0.38)';
      g.fillRect(x, 0, 2, 128);
    }
  }
  // Grit speckles & vertical rain streaks
  for (let i = 0; i < 900; i++) {
    const d = rng() > 0.5 ? 'rgba(220,215,210,0.06)' : 'rgba(12,10,16,0.12)';
    g.fillStyle = d;
    g.fillRect(Math.floor(rng() * 128), Math.floor(rng() * 128), 1, 1 + Math.floor(rng() * 3));
  }
  // Windows grid (4 cols x 4 rows) with glowing warm amber lit flats
  const cols = 4, rows = 4;
  for (let r = 0; r < rows; r++) {
    for (let cl = 0; cl < cols; cl++) {
      const wx = 8 + cl * 31;
      const wy = 7 + r * 31;
      const ww = 16, wh = 20;
      // Outer recessed frame
      g.fillStyle = '#242228';
      g.fillRect(wx - 2, wy - 2, ww + 4, wh + 4);
      // Rain stain streak below sill
      g.fillStyle = 'rgba(18,16,22,0.32)';
      g.fillRect(wx, wy + wh + 2, ww, 6 + Math.floor(rng() * 5));
      const litRoll = rng();
      if (litRoll > 0.72) {
        // Warm sodium-amber interior glow
        g.fillStyle = litRoll > 0.87 ? '#f7c16a' : '#b88242';
        g.fillRect(wx, wy, ww, wh);
        // Subtle blind / curtain shadow
        g.fillStyle = 'rgba(42,26,18,0.45)';
        g.fillRect(wx, wy, ww, 4 + Math.floor(rng() * 5));
        g.fillRect(wx + 7, wy, 2, wh);
      } else if (litRoll > 0.58) {
        // Cold dim TV glow flat
        g.fillStyle = '#536270';
        g.fillRect(wx, wy, ww, wh);
        g.fillStyle = 'rgba(20,24,32,0.5)';
        g.fillRect(wx + 7, wy, 2, wh);
      } else {
        // Dark reflective dusty glass
        g.fillStyle = '#1d1e27';
        g.fillRect(wx, wy, ww, wh);
        g.fillStyle = 'rgba(110,118,140,0.22)';
        g.fillRect(wx + 1, wy + 1, 5, wh - 2);
        g.fillStyle = '#2a2832';
        g.fillRect(wx + 7, wy, 2, wh);
        g.fillRect(wx, wy + 9, ww, 2);
      }
      // Concrete sill
      g.fillStyle = '#68646e';
      g.fillRect(wx - 3, wy + wh + 1, ww + 6, 3);
    }
  }
  return finalizeTex(c, 1, 1);
}

function buildChainLinkTex() {
  const c = makeCanvas(64, 64);
  const g = c.getContext('2d');
  g.clearRect(0, 0, 64, 64);
  g.strokeStyle = '#9aa0ab';
  g.lineWidth = 2;
  const step = 16;
  for (let i = -64; i <= 128; i += step) {
    g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 64, 64); g.stroke();
    g.beginPath(); g.moveTo(i + 64, 0); g.lineTo(i, 64); g.stroke();
  }
  // Highlight twist dots
  g.fillStyle = '#ced3de';
  for (let y = 0; y < 64; y += 8) {
    for (let x = ((y / 8) % 2) * 8; x < 64; x += 16) {
      g.fillRect(x - 1, y - 1, 2, 2);
    }
  }
  return finalizeTex(c, 2, 1.5);
}

function buildBarricadeTex() {
  const c = makeCanvas(160, 48);
  const g = c.getContext('2d');
  const rng = mulberry32(2001);
  // Dirty cream base
  g.fillStyle = '#dcd3be';
  g.fillRect(0, 0, 160, 48);
  // Diagonal hazard orange-red stripes
  g.fillStyle = '#cb4c25';
  for (let x = -48; x < 200; x += 22) {
    g.beginPath();
    g.moveTo(x, 48);
    g.lineTo(x + 12, 48);
    g.lineTo(x + 30, 0);
    g.lineTo(x + 18, 0);
    g.closePath();
    g.fill();
  }
  // Padded cream center band so ROAD CLOSED stencil reads 100% unclipped
  g.fillStyle = 'rgba(232, 224, 206, 0.90)';
  g.fillRect(20, 12, 120, 24);
  g.fillStyle = '#181416';
  g.font = 'bold 16px monospace';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText('ROAD CLOSED', 80, 25);
  // Scratches & rust grime
  for (let i = 0; i < 280; i++) {
    g.fillStyle = rng() > 0.5 ? 'rgba(30,22,18,0.22)' : 'rgba(240,235,220,0.12)';
    g.fillRect(Math.floor(rng() * 160), Math.floor(rng() * 48), 2, 1);
  }
  g.strokeStyle = '#382a20';
  g.lineWidth = 3;
  g.strokeRect(1, 1, 158, 46);
  return finalizeTex(c, 1, 1, true);
}

function buildHazardStripeTex() {
  const c = makeCanvas(128, 32);
  const g = c.getContext('2d');
  const rng = mulberry32(2002);
  g.fillStyle = '#dcd3be';
  g.fillRect(0, 0, 128, 32);
  g.fillStyle = '#cb4c25';
  for (let x = -32; x < 160; x += 22) {
    g.beginPath();
    g.moveTo(x, 32);
    g.lineTo(x + 11, 32);
    g.lineTo(x + 26, 0);
    g.lineTo(x + 15, 0);
    g.closePath();
    g.fill();
  }
  for (let i = 0; i < 160; i++) {
    g.fillStyle = rng() > 0.5 ? 'rgba(30,22,18,0.22)' : 'rgba(240,235,220,0.12)';
    g.fillRect(Math.floor(rng() * 128), Math.floor(rng() * 32), 2, 1);
  }
  g.strokeStyle = '#382a20';
  g.lineWidth = 2;
  g.strokeRect(1, 1, 126, 30);
  return finalizeTex(c, 1, 1, true);
}

function buildConeFadeTex() {
  const c = makeCanvas(32, 64);
  const g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, 64);
  gr.addColorStop(0.0, 'rgba(255,255,255,0.95)');
  gr.addColorStop(0.28, 'rgba(255,255,255,0.52)');
  gr.addColorStop(0.72, 'rgba(255,255,255,0.14)');
  gr.addColorStop(1.0, 'rgba(255,255,255,0.0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, 32, 64);
  return finalizeTex(c, 1, 1, true);
}

function buildWoodPostTex(baseImg) {
  const c = makeCanvas(64, 64);
  const g = c.getContext('2d');
  if (baseImg) {
    g.drawImage(baseImg, 0, 0, 64, 64);
  } else {
    g.fillStyle = '#4e3c2e';
    g.fillRect(0, 0, 64, 64);
  }
  g.fillStyle = 'rgba(22,18,16,0.35)';
  g.fillRect(0, 0, 64, 64);
  return finalizeTex(c, 1, 1);
}

function buildCarBodyTex() {
  const c = makeCanvas(128, 128);
  const g = c.getContext('2d');
  const rng = mulberry32(2003);
  // Faded olive-taupe early-2000s sedan paint (matches /tmp/psx_ref.jpg center!)
  g.fillStyle = '#625748';
  g.fillRect(0, 0, 128, 128);
  for (let i = 0; i < 650; i++) {
    const d = rng() > 0.5 ? 'rgba(255,245,225,0.06)' : 'rgba(18,16,12,0.10)';
    g.fillStyle = d;
    g.fillRect(Math.floor(rng() * 128), Math.floor(rng() * 128), 2, 1);
  }
  // Lower rust/mud grime band
  g.fillStyle = 'rgba(30,24,18,0.48)';
  g.fillRect(0, 88, 128, 40);
  // Trim strip
  g.fillStyle = '#2d2824';
  g.fillRect(0, 68, 128, 4);
  return finalizeTex(c, 1, 1);
}

function buildVendingTex() {
  const c = makeCanvas(64, 96);
  const g = c.getContext('2d');
  g.fillStyle = '#31424d';
  g.fillRect(0, 0, 64, 96);
  // Glowing retro display window
  g.fillStyle = '#9fe2eb';
  g.fillRect(6, 8, 52, 42);
  // Drink cans grid
  const cols = ['#d1443a', '#4aa866', '#e6a83c', '#3c77c4', '#f0e8da'];
  for (let r = 0; r < 3; r++) {
    g.fillStyle = '#293740';
    g.fillRect(6, 20 + r * 12, 52, 2);
    for (let cl = 0; cl < 6; cl++) {
      g.fillStyle = cols[(r * 3 + cl) % cols.length];
      g.fillRect(9 + cl * 8, 12 + r * 12, 5, 8);
    }
  }
  // Illuminated label strip
  g.fillStyle = '#f5d287';
  g.fillRect(8, 56, 48, 8);
  g.fillStyle = '#182228';
  g.font = 'bold 6px monospace';
  g.fillText('HOT COFFEE', 12, 62);
  // Pickup bin
  g.fillStyle = '#161b20';
  g.fillRect(10, 74, 38, 14);
  g.fillStyle = '#7ad4df';
  g.fillRect(50, 56, 6, 8);
  return finalizeTex(c, 1, 1, true);
}

function buildFaceTex(skinTone = '#cfa992', hairDark = '#241e1d', tired = true) {
  const c = makeCanvas(64, 64);
  const g = c.getContext('2d');
  g.fillStyle = skinTone;
  g.fillRect(0, 0, 64, 64);
  // Subtle jaw / cheek vertex-like shade
  g.fillStyle = 'rgba(65, 42, 34, 0.24)';
  g.fillRect(0, 44, 64, 20);
  g.fillRect(0, 0, 7, 64);
  g.fillRect(57, 0, 7, 64);
  // Hairline fringe
  g.fillStyle = hairDark;
  g.fillRect(0, 0, 64, 15);
  g.fillRect(0, 15, 10, 12);
  g.fillRect(54, 15, 10, 12);
  // Deadpan heavy brows
  g.fillStyle = '#241b18';
  g.fillRect(14, 22, 13, 3);
  g.fillRect(37, 22, 13, 3);
  // Tired 3AM dark eye bags
  if (tired) {
    g.fillStyle = 'rgba(68, 46, 56, 0.48)';
    g.fillRect(15, 31, 11, 4);
    g.fillRect(38, 31, 11, 4);
  }
  // Unblinking flat PS2 eyes
  g.fillStyle = '#e8e2d8';
  g.fillRect(15, 26, 11, 6);
  g.fillRect(38, 26, 11, 6);
  g.fillStyle = '#121014';
  g.fillRect(19, 27, 4, 4);
  g.fillRect(41, 27, 4, 4);
  // Tiny nose bridge shadow
  g.fillStyle = 'rgba(72, 46, 38, 0.40)';
  g.fillRect(30, 29, 4, 12);
  g.fillRect(28, 39, 8, 2);
  // Flat deadpan neutral mouth
  g.fillStyle = '#4e2f2a';
  g.fillRect(24, 48, 16, 3);
  // Faint stubble
  g.fillStyle = 'rgba(38,30,28,0.18)';
  for (let y = 44; y < 60; y += 3) {
    for (let x = 16; x < 48; x += 4) g.fillRect(x + (y % 2), y, 1, 1);
  }
  return finalizeTex(c, 1, 1, true);
}

function buildJacketTex(baseHex, trimHex, stripeHex) {
  const c = makeCanvas(64, 64);
  const g = c.getContext('2d');
  const rng = mulberry32(baseHex.charCodeAt(1) * 99 + 11);
  g.fillStyle = baseHex;
  g.fillRect(0, 0, 64, 64);
  for (let i = 0; i < 420; i++) {
    g.fillStyle = rng() > 0.5 ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.12)';
    g.fillRect(Math.floor(rng() * 64), Math.floor(rng() * 64), 2, 1);
  }
  // Collar & zipper & pockets
  g.fillStyle = trimHex;
  g.fillRect(0, 0, 64, 7);
  g.fillRect(30, 7, 4, 57);
  g.fillRect(10, 40, 14, 10);
  g.fillRect(40, 40, 14, 10);
  // Subtle reflective chest seam
  g.fillStyle = stripeHex;
  g.fillRect(0, 22, 64, 3);
  return finalizeTex(c, 1, 1);
}

function buildCupTex() {
  const c = makeCanvas(32, 32);
  const g = c.getContext('2d');
  g.fillStyle = '#e8e0cf';
  g.fillRect(0, 0, 32, 32);
  g.fillStyle = '#b4532a';
  g.fillRect(0, 10, 32, 10);
  g.fillStyle = '#362a24';
  g.fillRect(0, 0, 32, 4);
  return finalizeTex(c, 1, 1);
}

function buildWindowGlowTex() {
  const c = makeCanvas(64, 64);
  const g = c.getContext('2d');
  const gr = g.createRadialGradient(32, 32, 2, 32, 32, 31);
  gr.addColorStop(0, 'rgba(255, 200, 120, 0.92)');
  gr.addColorStop(0.35, 'rgba(255, 165, 72, 0.42)');
  gr.addColorStop(0.75, 'rgba(255, 140, 50, 0.10)');
  gr.addColorStop(1, 'rgba(255, 140, 50, 0.0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, 64, 64);
  return finalizeTex(c, 1, 1, true);
}

function buildSnowTex() {
  const c = makeCanvas(16, 16);
  const g = c.getContext('2d');
  g.clearRect(0, 0, 16, 16);
  g.fillStyle = 'rgba(225,222,235,0.85)';
  g.fillRect(5, 5, 6, 6);
  g.fillStyle = 'rgba(245,244,252,1.0)';
  g.fillRect(6, 6, 4, 4);
  return finalizeTex(c, 1, 1, true);
}

function buildBacklightFogTex() {
  const c = makeCanvas(64, 64);
  const g = c.getContext('2d');
  const gr = g.createRadialGradient(32, 34, 4, 32, 34, 31);
  gr.addColorStop(0, 'rgba(225, 224, 238, 0.56)');
  gr.addColorStop(0.55, 'rgba(182, 180, 200, 0.25)');
  gr.addColorStop(1, 'rgba(140, 138, 156, 0.0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, 64, 64);
  return finalizeTex(c, 1, 1, true);
}

// ------------------------------------------------------------
// Low-poly PS2 human character builder (articulated pivots)
// Local +Z = character FRONT, -X = RIGHT arm, +X = LEFT arm
// ------------------------------------------------------------
function createPS2Character({ jacketTex, pantsHex, skinHex, faceTex, hairHex, hasCup = false, beanie = false }) {
  const root = new THREE.Group();
  const body = new THREE.Group();
  root.add(body);

  const pantsMat = psxMat({ color: pantsHex, affine: 0.55 });
  const bootMat = psxMat({ color: 0x1b191d, affine: 0.3 });
  const jacketMat = psxMat({ map: jacketTex, affine: 0.65 });
  const skinMat = psxMat({ color: skinHex, affine: 0.35 });
  const hairMat = psxMat({ color: hairHex, affine: 0.35 });

  // Legs + chunky PS2 boots (grounded at Y=0.0)
  const makeLeg = (xOff) => {
    const leg = new THREE.Group();
    leg.position.set(xOff, 0.80, 0);
    const thigh = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.72, 0.20, 1, 2, 1), pantsMat);
    thigh.position.y = -0.36;
    leg.add(thigh);
    const boot = new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.14, 0.31), bootMat);
    boot.position.set(0, -0.73, 0.055);
    leg.add(boot);
    return leg;
  };
  const leftLeg = makeLeg(0.125);
  const rightLeg = makeLeg(-0.125);
  body.add(leftLeg, rightLeg);

  // Pelvis / waist
  const pelvis = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.18, 0.28), pantsMat);
  pelvis.position.set(0, 0.82, 0);
  body.add(pelvis);

  // Torso (boxy 2002 jacket)
  const torso = new THREE.Group();
  torso.position.set(0, 0.90, 0);
  body.add(torso);
  const chest = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.58, 0.32, 1, 2, 1), jacketMat);
  chest.position.y = 0.29;
  torso.add(chest);
  // Chunky collar rim
  const collar = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.09, 0.30), jacketMat);
  collar.position.set(0, 0.60, -0.01);
  torso.add(collar);

  // Head + neck pivot
  const headPivot = new THREE.Group();
  headPivot.position.set(0, 0.62, 0);
  torso.add(headPivot);

  const neck = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.10, 0.14), skinMat);
  neck.position.y = 0.04;
  headPivot.add(neck);

  const faceMat = psxMat({ map: faceTex, affine: 0.22 });
  // Material order: +x, -x, +y, -y, +z (face!), -z
  const headMats = [skinMat, skinMat, hairMat, skinMat, faceMat, hairMat];
  const headMesh = new THREE.Mesh(new THREE.BoxGeometry(0.29, 0.32, 0.29), headMats);
  headMesh.position.set(0, 0.22, 0);
  headPivot.add(headMesh);

  // Low-poly nose ridge wedge
  const nose = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.075, 0.065), skinMat);
  nose.position.set(0, 0.20, 0.155);
  headPivot.add(nose);

  if (beanie) {
    const beanieMat = psxMat({ color: 0x3b3532, affine: 0.4 });
    const cap = new THREE.Mesh(new THREE.BoxGeometry(0.315, 0.15, 0.315), beanieMat);
    cap.position.set(0, 0.34, -0.005);
    headPivot.add(cap);
    const cuff = new THREE.Mesh(new THREE.BoxGeometry(0.33, 0.06, 0.33), psxMat({ color: 0x4d4642, affine: 0.3 }));
    cuff.position.set(0, 0.285, -0.005);
    headPivot.add(cuff);
  } else {
    const hairTop = new THREE.Mesh(new THREE.BoxGeometry(0.315, 0.10, 0.315), hairMat);
    hairTop.position.set(0, 0.365, -0.01);
    headPivot.add(hairTop);
  }

  // Arms
  const leftArm = new THREE.Group();
  leftArm.position.set(0.335, 0.52, 0);
  const lSleeve = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.52, 0.17, 1, 2, 1), jacketMat);
  lSleeve.position.y = -0.24;
  const lHand = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.11, 0.12), skinMat);
  lHand.position.y = -0.52;
  leftArm.add(lSleeve, lHand);
  torso.add(leftArm);

  const rightArm = new THREE.Group();
  rightArm.position.set(-0.335, 0.52, 0);
  const rUpper = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.30, 0.17), jacketMat);
  rUpper.position.y = -0.14;
  rightArm.add(rUpper);
  const rForearmPivot = new THREE.Group();
  rForearmPivot.position.set(0, -0.28, 0);
  const rForearm = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.26, 0.16), jacketMat);
  rForearm.position.y = -0.12;
  const rHand = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.11, 0.12), skinMat);
  rHand.position.y = -0.27;
  rForearmPivot.add(rForearm, rHand);
  rightArm.add(rForearmPivot);
  torso.add(rightArm);

  let cupTop = null;
  if (hasCup) {
    const cupGroup = new THREE.Group();
    const cupTex = buildCupTex();
    const cupMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(0.056, 0.042, 0.145, 7),
      psxMat({ map: cupTex, affine: 0.25 })
    );
    const lid = new THREE.Mesh(
      new THREE.CylinderGeometry(0.062, 0.060, 0.025, 7),
      psxMat({ color: 0xf1ece2, affine: 0.2 })
    );
    lid.position.y = 0.075;
    cupGroup.add(cupMesh, lid);
    // Position cup right in hand, upright when rightArm is raised forward!
    cupGroup.position.set(0, -0.29, 0.08);
    cupGroup.rotation.x = 1.45;
    rForearmPivot.add(cupGroup);
    cupTop = new THREE.Object3D();
    cupTop.position.set(0, 0.10, 0);
    cupGroup.add(cupTop);
    // Pose arm slightly holding coffee cup forward
    rightArm.rotation.x = -0.68;
    rForearmPivot.rotation.x = -0.78;
    leftArm.rotation.z = 0.08;
    rightArm.rotation.z = -0.05;
  } else {
    leftArm.rotation.z = 0.09;
    rightArm.rotation.z = -0.09;
  }

  return { root, body, torso, headPivot, leftArm, rightArm, rForearmPivot, cupTop };
}

// ------------------------------------------------------------
// Chunky 2001 low-poly sedan (local -Z = FRONT headlights!)
// ------------------------------------------------------------
function createPS2Sedan(bodyTex, coneFadeTex) {
  const g = new THREE.Group();
  const bodyMat = psxMat({ map: bodyTex, affine: 0.72 });
  const trimMat = psxMat({ color: 0x222024, affine: 0.4 });
  const glassMat = psxMat({ color: 0x2c3442, affine: 0.45 });
  const tireMat = psxMat({ color: 0x161618, affine: 0.3 });
  const rimMat = psxMat({ color: 0x7e7d82, affine: 0.3 });
  const headMat = new THREE.MeshBasicMaterial({ color: 0xfff3c9 });
  const tailMat = new THREE.MeshBasicMaterial({ color: 0xd9362b });

  // Lower chassis box (resting 0.28 above ground, length 4.35m)
  const lower = new THREE.Mesh(new THREE.BoxGeometry(1.78, 0.56, 4.36, 2, 1, 4), bodyMat);
  lower.position.set(0, 0.56, 0);
  g.add(lower);
  // Sloped hood slight step + trunk
  const cabin = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.52, 2.02, 2, 1, 2), bodyMat);
  cabin.position.set(0, 1.09, 0.12);
  g.add(cabin);
  // Dark glass windshield, rear glass, side windows
  const wsF = new THREE.Mesh(new THREE.PlaneGeometry(1.42, 0.44), glassMat);
  wsF.position.set(0, 1.08, -0.90);
  wsF.rotation.y = Math.PI;
  wsF.rotation.x = -0.18;
  g.add(wsF);
  const wsB = new THREE.Mesh(new THREE.PlaneGeometry(1.42, 0.42), glassMat);
  wsB.position.set(0, 1.08, 1.14);
  wsB.rotation.x = -0.12;
  g.add(wsB);
  const swL = new THREE.Mesh(new THREE.PlaneGeometry(1.72, 0.36), glassMat);
  swL.position.set(-0.786, 1.10, 0.12);
  swL.rotation.y = -Math.PI / 2;
  g.add(swL);
  const swR = swL.clone();
  swR.position.x = 0.786;
  swR.rotation.y = Math.PI / 2;
  g.add(swR);
  // Bumpers
  const bmpF = new THREE.Mesh(new THREE.BoxGeometry(1.86, 0.19, 0.24), trimMat);
  bmpF.position.set(0, 0.34, -2.18);
  g.add(bmpF);
  const bmpB = bmpF.clone();
  bmpB.position.z = 2.18;
  g.add(bmpB);
  // Side mirrors
  const mirL = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.11, 0.12), trimMat);
  mirL.position.set(-0.92, 0.90, -0.70);
  const mirR = mirL.clone();
  mirR.position.x = 0.92;
  g.add(mirL, mirR);
  // Square 2001 headlights (-Z front)
  for (const sx of [-0.62, 0.62]) {
    const hl = new THREE.Mesh(new THREE.PlaneGeometry(0.32, 0.15), headMat);
    hl.position.set(sx, 0.62, -2.186);
    hl.rotation.y = Math.PI;
    g.add(hl);
    // Volumetric additive headlight beam cone with soft longitudinal fade
    const beamGeom = new THREE.ConeGeometry(1.55, 7.6, 10, 1, true);
    beamGeom.translate(0, -3.8, 0);
    beamGeom.rotateX(Math.PI / 2);
    const beamMat = new THREE.MeshBasicMaterial({
      color: 0xffecc0,
      map: coneFadeTex,
      transparent: true,
      opacity: 0.085,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const beam = new THREE.Mesh(beamGeom, beamMat);
    beam.position.set(sx, 0.58, -2.20);
    beam.rotation.x = 0.08;
    g.add(beam);
    // Rear taillights (+Z back)
    const tl = new THREE.Mesh(new THREE.PlaneGeometry(0.36, 0.13), tailMat);
    tl.position.set(sx, 0.64, 2.186);
    g.add(tl);
  }
  // 4 octagonal chunky wheels touching Y=0.0 exactly (radius=0.33)
  const wGeom = new THREE.CylinderGeometry(0.33, 0.33, 0.24, 8);
  wGeom.rotateZ(Math.PI / 2);
  const hubGeom = new THREE.CylinderGeometry(0.18, 0.18, 0.26, 6);
  hubGeom.rotateZ(Math.PI / 2);
  for (const wx of [-0.84, 0.84]) {
    for (const wz of [-1.36, 1.32]) {
      const wheel = new THREE.Mesh(wGeom, tireMat);
      wheel.position.set(wx, 0.33, wz);
      const hub = new THREE.Mesh(hubGeom, rimMat);
      hub.position.set(wx, 0.33, wz);
      g.add(wheel, hub);
    }
  }
  // License plate
  const plate = new THREE.Mesh(new THREE.PlaneGeometry(0.36, 0.16), psxMat({ color: 0xcfc8b4, affine: 0.2 }));
  plate.position.set(0, 0.44, 2.187);
  g.add(plate);
  // Subtle red rear glow sprite plane
  const rearGlow = new THREE.Mesh(
    new THREE.PlaneGeometry(0.95, 0.42),
    new THREE.MeshBasicMaterial({ color: 0xff3b2a, transparent: true, opacity: 0.20, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  rearGlow.position.set(0, 0.62, 2.24);
  g.add(rearGlow);

  return g;
}

// ------------------------------------------------------------
// Streetlamp with volumetric sodium light cone & ground pool
// ------------------------------------------------------------
function createStreetlamp(x, z, armDir, intensity, glowTex, coneFadeTex, hasCone = true) {
  const g = new THREE.Group();
  g.position.set(x, 0.14, z);
  const metalMat = psxMat({ color: 0x3b3c44, affine: 0.4 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.09, 5.4, 6), metalMat);
  pole.position.y = 2.7;
  const plinth = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.28, 0.32), psxMat({ color: 0x4d4c52 }));
  plinth.position.y = 0.14;
  const arm = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.09, 0.09), metalMat);
  arm.position.set(armDir * 0.85, 5.34, 0);
  const hood = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.16, 0.28), metalMat);
  hood.position.set(armDir * 1.65, 5.26, 0);
  const bulb = new THREE.Mesh(
    new THREE.BoxGeometry(0.40, 0.07, 0.20),
    new THREE.MeshBasicMaterial({ color: 0xffdca0 })
  );
  bulb.position.set(armDir * 1.65, 5.17, 0);
  g.add(plinth, pole, arm, hood, bulb);

  // Soft billboard halo around bulb
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTex,
    color: 0xffb85c,
    transparent: true,
    opacity: 0.72,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }));
  halo.position.set(armDir * 1.65, 5.12, 0);
  halo.scale.set(2.8, 2.8, 1);
  g.add(halo);

  let cone = null;
  if (hasCone) {
    const cGeom = new THREE.ConeGeometry(2.7, 5.2, 12, 1, true);
    cone = new THREE.Mesh(cGeom, new THREE.MeshBasicMaterial({
      color: 0xffaa48,
      map: coneFadeTex,
      transparent: true,
      opacity: 0.095,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    }));
    cone.position.set(armDir * 1.65, 2.52, 0);
    g.add(cone);
  }

  // Asphalt sodium pool decal
  const pool = new THREE.Mesh(
    new THREE.PlaneGeometry(5.6, 5.6),
    new THREE.MeshBasicMaterial({
      map: glowTex,
      color: 0xffa845,
      transparent: true,
      opacity: 0.34,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  pool.rotation.x = -Math.PI / 2;
  pool.position.set(armDir * 1.65, -0.125, 0);
  g.add(pool);

  const pt = new THREE.PointLight(0xffa947, intensity, 22, 1.42);
  pt.position.set(armDir * 1.65, 4.75, 0);
  g.add(pt);

  return { group: g, light: pt, halo, cone, pool, baseIntensity: intensity };
}

// ------------------------------------------------------------
// Boot WebGL + PSXPipeline
// ------------------------------------------------------------
async function init() {
  const W = 1080, H = 1920;
  const canvas = document.getElementById('gl');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  window.__glRenderer = renderer.getContext().getParameter(renderer.getContext().RENDERER);

  const scene = new THREE.Scene();
  const FOG_HEX = '#625e70'; // Cold dusty violet-slate twilight mist (matches ref left+center!)
  scene.background = new THREE.Color(FOG_HEX);

  const camera = new THREE.PerspectiveCamera(46, W / H, 0.25, 78);

  const psx = new PSXPipeline(renderer, scene, camera, { resolutionHeight: 384 });
  psx.setSize(W, H);
  // Crisp authentic PS1 GPU 4x4 ordered crosshatch dither + 15-bit color quantization
  psx.getEffect('pixelation').settings.resolutionHeight = 384; // exact 5x integer scale into 1080x1920!
  psx.getEffect('pixelation').settings.steps = 32;
  psx.getEffect('dithering').settings.pattern = 'psx';
  psx.getEffect('dithering').settings.mode = 'add';
  psx.getEffect('dithering').settings.strength = 0.92;
  psx.getEffect('fog').settings.color = FOG_HEX;
  psx.getEffect('fog').settings.density = 0.048;
  psx.getEffect('fog').settings.offset = 2.6;
  psx.getEffect('fog').settings.noiseScale = 4.6;
  psx.getEffect('fog').settings.noiseSpeed = 0.09;
  psx.getEffect('fog').settings.noiseStrength = 0.36;
  psx.getEffect('crt').settings.bend = 0;
  psx.getEffect('crt').settings.vignetteAmount = 0.44;
  psx.getEffect('crt').settings.vignetteSize = 1.06;
  psx.getEffect('crt').settings.vignetteRounding = 2.7;
  psx.getEffect('crt').settings.vignetteSmoothing = 0.72;
  psx.getEffect('crt').settings.scanlineWeight = 0.13;
  psx.getEffect('crt').settings.scanlineDensity = 0.5;
  psx.getEffect('crt').settings.grainWeight = 0.055;
  psx.getEffect('crt').settings.chromatic = 0.35;
  psx.getEffect('crt').settings.grilleOpacity = 0.06;

  setJitterScale(0.88);
  setAffineCap(0.030);
  setAffineFade(2.8);

  // Load Poly Haven textures to downscale into PS1 NearestFilter canvases
  const [asphaltImg, woodImg] = await Promise.all([
    loadImage('/assets/3d_cache/tex/asphalt_02_diff.jpg'),
    loadImage('/assets/3d_cache/tex/wood_planks_diff.jpg'),
  ]);

  const asphaltTex = buildAsphaltTex(asphaltImg);
  const sidewalkTex = buildSidewalkTex();
  const bTexA = buildBuildingTex(0);
  const bTexB = buildBuildingTex(1);
  const bTexC = buildBuildingTex(2);
  const fenceTex = buildChainLinkTex();
  const barricadeTex = buildBarricadeTex();
  const hazardTex = buildHazardStripeTex();
  const coneFadeTex = buildConeFadeTex();
  const woodTex = buildWoodPostTex(woodImg);
  const carTex = buildCarBodyTex();
  const vendTex = buildVendingTex();
  const glowTex = buildWindowGlowTex();
  const fogBackTex = buildBacklightFogTex();
  const snowTex = buildSnowTex();

  // ---- Lighting rig: moody, warm-vs-cool contrast, NEVER crushed black ----
  const hemi = new THREE.HemisphereLight(0xa2a6c2, 0x4d4654, 1.55);
  scene.add(hemi);
  const amb = new THREE.AmbientLight(0x646078, 0.58);
  scene.add(amb);
  const moon = new THREE.DirectionalLight(0xa8b2d4, 0.72);
  moon.position.set(10, 18, 9);
  scene.add(moon);

  // ---- Wet cracked asphalt road (ends sharply at Z = -10.4!) ----
  const roadLen = 29.0; // Z from +18.6 to -10.4
  const road = new THREE.Mesh(
    new THREE.PlaneGeometry(8.0, roadLen, 16, 48),
    psxMat({ map: asphaltTex, affine: 0.14 })
  );
  road.rotation.x = -Math.PI / 2;
  road.position.set(0, 0, 4.1);
  scene.add(road);

  // Sidewalks & raised curbs
  const swMat = psxMat({ map: sidewalkTex, affine: 0.65 });
  const swL = new THREE.Mesh(new THREE.BoxGeometry(3.8, 0.14, roadLen, 3, 1, 22), swMat);
  swL.position.set(-5.9, 0.07, 4.1);
  const swR = swL.clone();
  swR.position.x = 5.9;
  scene.add(swL, swR);

  // Curb highlights catching sodium light
  const curbMat = psxMat({ color: 0x625f68, affine: 0.5 });
  const curbL = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.155, roadLen, 1, 1, 18), curbMat);
  curbL.position.set(-4.02, 0.075, 4.1);
  const curbR = curbL.clone();
  curbR.position.x = 4.02;
  scene.add(curbL, curbR);

  // Jagged unloaded world void past Z = -10.4 (PS2 missing-sector aesthetic)
  const voidEdgeMat = psxMat({ color: 0x201e26, affine: 0.5 });
  const rng = mulberry32(2011);
  for (let i = 0; i < 8; i++) {
    const sw = 0.8 + rng() * 1.4;
    const sd = 0.7 + rng() * 1.8;
    const slab = new THREE.Mesh(new THREE.BoxGeometry(sw, 0.25, sd), voidEdgeMat);
    slab.position.set(-3.6 + i * 1.05 + (rng() - 0.5) * 0.4, -0.14 - rng() * 0.35, -10.6 - rng() * 1.4);
    slab.rotation.set((rng() - 0.5) * 0.12, (rng() - 0.5) * 0.25, (rng() - 0.5) * 0.08);
    scene.add(slab);
  }
  // Eerie faint debug wireframe grid floating past the fence & around island
  const wireGrid = new THREE.Group();
  const gridMat = new THREE.LineBasicMaterial({ color: 0x5d9d92, transparent: true, opacity: 0.24 });
  const gridVerts = [];
  for (let gx = -26; gx <= 26; gx += 2.0) {
    gridVerts.push(gx, -0.05, -10.5, gx, -0.05, -36);
  }
  for (let gz = -10.5; gz >= -36; gz -= 2.0) {
    gridVerts.push(-26, -0.05, gz, 26, -0.05, gz);
  }
  // Side void grid hints for skyward pullback
  for (let gx = -26; gx <= -13; gx += 2.5) gridVerts.push(gx, -0.05, 22, gx, -0.05, -10.5);
  for (let gx = 13; gx <= 26; gx += 2.5) gridVerts.push(gx, -0.05, 22, gx, -0.05, -10.5);
  for (let gz = 22; gz >= -10.5; gz -= 2.5) {
    gridVerts.push(-26, -0.05, gz, -13, -0.05, gz);
    gridVerts.push(13, -0.05, gz, 26, -0.05, gz);
  }
  const gGeo = new THREE.BufferGeometry();
  gGeo.setAttribute('position', new THREE.Float32BufferAttribute(gridVerts, 3));
  wireGrid.add(new THREE.LineSegments(gGeo, gridMat));
  scene.add(wireGrid);

  // ---- Apartment Blocks + rooftops + balconies ----
  const bSpecs = [
    // West side
    { x: -10.6, z: 9.2, w: 6.2, h: 15.0, d: 8.6, tex: bTexB, roof: true },
    { x: -10.8, z: -0.4, w: 6.6, h: 18.5, d: 9.4, tex: bTexA, roof: true, balconies: true },
    { x: -10.5, z: -8.6, w: 6.0, h: 12.8, d: 6.2, tex: bTexC, roof: false },
    // East side
    { x: 10.6, z: 8.8, w: 6.2, h: 16.5, d: 8.8, tex: bTexA, roof: true },
    { x: 10.7, z: -1.0, w: 6.4, h: 14.2, d: 9.2, tex: bTexB, roof: true, balconies: true },
    { x: 10.6, z: -9.2, w: 6.0, h: 12.0, d: 6.0, tex: bTexC, roof: false },
  ];
  const roofMat = psxMat({ color: 0x35333b, affine: 0.45 });
  const railMat = psxMat({ color: 0x26242b, affine: 0.4 });
  for (const bs of bSpecs) {
    const wallMat = psxMat({ map: bs.tex, affine: 0.65 });
    const mesh = new THREE.Mesh(
      new THREE.BoxGeometry(bs.w, bs.h, bs.d, 2, 4, 2),
      [wallMat, wallMat, roofMat, roofMat, wallMat, wallMat]
    );
    mesh.position.set(bs.x, 0.14 + bs.h / 2, bs.z);
    scene.add(mesh);

    if (bs.roof) {
      const vent = new THREE.Mesh(new THREE.BoxGeometry(1.8, 1.3, 2.0), roofMat);
      vent.position.set(bs.x + (bs.x < 0 ? 1.0 : -1.0), 0.14 + bs.h + 0.65, bs.z + 1.4);
      scene.add(vent);
    }
    if (bs.balconies) {
      const side = bs.x < 0 ? 1 : -1;
      for (const by of [4.2, 8.1]) {
        const ledge = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.18, 3.2), roofMat);
        ledge.position.set(bs.x + side * (bs.w / 2 + 0.45), by, bs.z);
        const rail = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.9, 3.2), railMat);
        rail.position.set(bs.x + side * (bs.w / 2 + 0.90), by + 0.48, bs.z);
        scene.add(ledge, rail);
      }
    }
  }

  // ---- Chain-link fence + backlit fog + ROAD CLOSED barricade ----
  const fenceGroup = new THREE.Group();
  fenceGroup.position.set(0, 0, -8.5);
  const fPostMat = psxMat({ color: 0x3f4048, affine: 0.4 });
  const fMeshMat = psxBasic({
    map: fenceTex,
    transparent: true,
    alphaTest: 0.36,
    side: THREE.DoubleSide,
    color: 0xc2c6d4,
    affine: 0.3,
  });
  for (let i = -2; i <= 2; i++) {
    const px = i * 2.15;
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 2.75, 5), fPostMat);
    post.position.set(px, 1.375, 0);
    fenceGroup.add(post);
    if (i < 2) {
      const panel = new THREE.Mesh(new THREE.PlaneGeometry(2.15, 2.55, 2, 2), fMeshMat);
      panel.position.set(px + 1.075, 1.28, 0);
      fenceGroup.add(panel);
    }
  }
  const topRail = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 8.7, 5), fPostMat);
  topRail.rotation.z = Math.PI / 2;
  topRail.position.set(0, 2.66, 0);
  fenceGroup.add(topRail);
  // Subtle backlit pale mist halo right behind center fence diamonds (matches /tmp/psx_ref.jpg left!)
  const fenceGlow = new THREE.Mesh(
    new THREE.PlaneGeometry(5.6, 4.4),
    new THREE.MeshBasicMaterial({ map: fogBackTex, transparent: true, opacity: 0.72, depthWrite: false })
  );
  fenceGlow.position.set(0, 1.55, -0.35);
  fenceGroup.add(fenceGlow);
  scene.add(fenceGroup);

  // Wooden ROAD CLOSED barricade (planks bolted cleanly on FRONT of A-frame posts so text never clips!)
  const barGroup = new THREE.Group();
  barGroup.position.set(0, 0, -6.95);
  const woodMat = psxMat({ map: woodTex, affine: 0.4 });
  const barBoard = new THREE.Mesh(
    new THREE.BoxGeometry(2.84, 0.56, 0.07, 2, 1, 1),
    [woodMat, woodMat, woodMat, woodMat, psxMat({ map: barricadeTex, affine: 0.25 }), woodMat]
  );
  barBoard.position.set(0, 0.96, 0.12);
  barGroup.add(barBoard);
  const lowerBoard = new THREE.Mesh(
    new THREE.BoxGeometry(2.56, 0.24, 0.06),
    [woodMat, woodMat, woodMat, woodMat, psxMat({ map: hazardTex, affine: 0.22 }), woodMat]
  );
  lowerBoard.position.set(0, 0.44, 0.15);
  barGroup.add(lowerBoard);
  for (const lx of [-1.14, 1.14]) {
    const legF = new THREE.Mesh(new THREE.BoxGeometry(0.11, 1.26, 0.11), woodMat);
    legF.position.set(lx, 0.61, 0.03);
    legF.rotation.x = -0.11;
    const legB = new THREE.Mesh(new THREE.BoxGeometry(0.11, 1.26, 0.11), woodMat);
    legB.position.set(lx, 0.61, -0.15);
    legB.rotation.x = 0.11;
    barGroup.add(legF, legB);
  }
  // Blinking amber barricade hazard beacon
  const beaconMat = new THREE.MeshBasicMaterial({ color: 0xffa438 });
  const beacon = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.14, 6), beaconMat);
  beacon.position.set(1.14, 1.32, 0.02);
  barGroup.add(beacon);
  const beaconHalo = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTex, color: 0xff8b2b, transparent: true, opacity: 0.72, blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  beaconHalo.position.set(1.14, 1.34, 0.02);
  beaconHalo.scale.set(1.2, 1.2, 1);
  barGroup.add(beaconHalo);
  const barLight = new THREE.PointLight(0xffb566, 9.5, 12, 1.45);
  barLight.position.set(0, 1.55, 1.35);
  barGroup.add(barLight);
  scene.add(barGroup);

  // Localized road spotlight pool in front of barricade (exact ref left frame echo!)
  const barPool = new THREE.Mesh(
    new THREE.PlaneGeometry(4.6, 3.6),
    new THREE.MeshBasicMaterial({
      map: glowTex, color: 0xd8c9a8, transparent: true, opacity: 0.25, blending: THREE.AdditiveBlending, depthWrite: false,
    })
  );
  barPool.rotation.x = -Math.PI / 2;
  barPool.position.set(0, 0.015, -6.4);
  scene.add(barPool);

  // Traffic cones flanking barricade
  const coneMat = psxMat({ color: 0xd45224, affine: 0.35 });
  const coneStripe = psxMat({ color: 0xe6e0d4, affine: 0.3 });
  for (const [cx, cz] of [[-2.35, -6.5], [2.25, -6.2], [-2.9, -4.6]]) {
    const cg = new THREE.Group();
    cg.position.set(cx, 0, cz);
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.05, 0.42), psxMat({ color: 0x201c1c }));
    base.position.y = 0.025;
    const body = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.62, 6), coneMat);
    body.position.y = 0.34;
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.115, 0.11, 6), coneStripe);
    ring.position.y = 0.42;
    cg.add(base, body, ring);
    scene.add(cg);
  }

  // ---- Sodium Streetlamps (warm pools cutting violet fog) ----
  const lampHero = createStreetlamp(-3.88, 1.35, 1, 20.0, glowTex, coneFadeTex, true);
  const lampMidR = createStreetlamp(3.88, -4.25, -1, 13.5, glowTex, coneFadeTex, true);
  const lampBackL = createStreetlamp(-3.88, -7.8, 1, 7.5, glowTex, coneFadeTex, false);
  scene.add(lampHero.group, lampMidR.group, lampBackL.group);

  // ---- Utility poles & sagging overhead power lines ----
  const poleMat = psxMat({ color: 0x2e2824, affine: 0.4 });
  const wireMat = new THREE.LineBasicMaterial({ color: 0x1a1922 });
  const poleCoords = [[-4.55, 6.2], [-4.55, -2.5], [4.55, 3.0], [4.55, -6.4]];
  for (const [px, pz] of poleCoords) {
    const p = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.12, 7.6, 5), poleMat);
    p.position.set(px, 3.94, pz);
    const bar = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.12, 0.12), poleMat);
    bar.position.set(px, 7.2, pz);
    scene.add(p, bar);
  }
  const addWire = (p0, p1, sag) => {
    const pts = [];
    for (let i = 0; i <= 10; i++) {
      const f = i / 10;
      pts.push(new THREE.Vector3(
        p0[0] + (p1[0] - p0[0]) * f,
        p0[1] + (p1[1] - p0[1]) * f - Math.sin(f * Math.PI) * sag,
        p0[2] + (p1[2] - p0[2]) * f
      ));
    }
    scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), wireMat));
  };
  addWire([-4.55, 7.2, 6.2], [-4.55, 7.2, -2.5], 0.65);
  addWire([-4.55, 7.2, -2.5], [4.55, 7.2, -6.4], 0.95);
  addWire([-4.55, 7.2, 6.2], [4.55, 7.2, 3.0], 0.85);
  addWire([4.55, 7.2, 3.0], [4.55, 7.2, -6.4], 0.62);

  // ---- Sidewalk Storytelling Props ----
  // Glowing retro vending machine on left sidewalk (iconic cool-cyan counter-key!)
  const vend = new THREE.Mesh(
    new THREE.BoxGeometry(0.95, 2.02, 1.15),
    [psxBasic({ map: vendTex, affine: 0.35 }), psxMat({ color: 0x26323a }), psxMat({ color: 0x26323a }), psxMat({ color: 0x26323a }), psxMat({ color: 0x2b3942 }), psxMat({ color: 0x2b3942 })]
  );
  vend.position.set(-6.85, 1.15, -2.35);
  scene.add(vend);
  const vendLight = new THREE.PointLight(0x88d4e0, 5.2, 9.5, 1.5);
  vendLight.position.set(-5.7, 1.45, -2.35);
  scene.add(vendLight);

  // Rusty trash bin
  const bin = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.25, 0.88, 7), psxMat({ color: 0x3b4042, affine: 0.4 }));
  bin.position.set(-4.55, 0.58, 3.1);
  scene.add(bin);
  // Fire hydrant
  const hyd = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, 0.68, 6), psxMat({ color: 0x8e332c }));
  hyd.position.set(-4.30, 0.48, -3.9);
  scene.add(hyd);
  // Bus stop pole on right sidewalk
  const busPole = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 2.8, 5), fPostMat);
  busPole.position.set(4.45, 1.54, 2.65);
  const busSign = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.62, 0.06), psxMat({ color: 0xd0a242, affine: 0.3 }));
  busSign.position.set(4.45, 2.65, 2.65);
  scene.add(busPole, busSign);

  // Damp cardboard boxes
  const boxMat = psxMat({ color: 0x6c563f, affine: 0.35 });
  const bx1 = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.52, 0.62), boxMat);
  bx1.position.set(6.55, 0.40, -0.8); bx1.rotation.y = 0.22;
  const bx2 = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.40, 0.46), boxMat);
  bx2.position.set(6.48, 0.86, -0.78); bx2.rotation.y = -0.35;
  scene.add(bx1, bx2);

  // ---- Parked 2001 Chunky Sedan ----
  const sedan = createPS2Sedan(carTex, coneFadeTex);
  sedan.position.set(1.78, 0.0, 2.05);
  sedan.rotation.y = -0.05;
  scene.add(sedan);
  // Sedan headlight spotlight piercing fog toward barricade
  const hlSpot = new THREE.SpotLight(0xfff0c4, 26.0, 22, 0.44, 0.62, 1.25);
  hlSpot.position.set(1.78, 0.62, -0.15);
  hlSpot.target.position.set(1.45, 0.1, -9.0);
  scene.add(hlSpot, hlSpot.target);

  // ---- Two Stylized Low-Poly PS2 Human Characters ----
  // Hero NPC 1 ("ARTHUR") under warm sodium lamp holding steaming coffee cup
  const arthur = createPS2Character({
    jacketTex: buildJacketTex('#5a533c', '#343023', '#7a7254'),
    pantsHex: 0x2a2b34,
    skinHex: 0xc9a48c,
    faceTex: buildFaceTex('#cfa992', '#26201e', true),
    hairHex: 0x26201e,
    hasCup: true,
    beanie: true,
  });
  arthur.root.position.set(-1.82, 0.0, 0.85);
  arthur.root.rotation.y = 3.04; // facing -Z toward barricade & lens on Beat 6!
  scene.add(arthur.root);

  // Subtle warm coffee cup rim light so cup & steam pop under sodium lamp
  const cupLight = new THREE.PointLight(0xffb45c, 2.6, 2.4, 1.5);
  scene.add(cupLight);

  // NPC 2 ("CLERK") standing stiffly in the mist near headlight edge / fence
  const clerk = createPS2Character({
    jacketTex: buildJacketTex('#38475a', '#232c38', '#8c99a8'),
    pantsHex: 0x23242b,
    skinHex: 0xbfa08e,
    faceTex: buildFaceTex('#c4a490', '#1e1b1d', true),
    hairHex: 0x1e1b1d,
    hasCup: false,
    beanie: false,
  });
  clerk.root.position.set(2.15, 0.0, -4.55);
  clerk.root.rotation.y = Math.PI + 0.22; // initially staring eerily at the fence (-Z), head snaps to Arthur on Beat 4!
  scene.add(clerk.root);

  // ---- Continuous Low-Poly Snow/Ash Streaks (deterministic of t) ----
  const SNOW_N = 260;
  const snowGroup = new THREE.Group();
  const snowMat = new THREE.SpriteMaterial({
    map: snowTex,
    color: 0xe6e4f2,
    transparent: true,
    opacity: 0.68,
    depthWrite: false,
  });
  const snowData = [];
  for (let i = 0; i < SNOW_N; i++) {
    const sp = new THREE.Sprite(snowMat);
    const sc = 0.065 + rng() * 0.095;
    sp.scale.set(sc, sc * 1.15, 1);
    snowGroup.add(sp);
    snowData.push({
      sp,
      bx: (rng() - 0.5) * 18.0,
      by: rng() * 11.0,
      bz: -11.5 + rng() * 25.0,
      speed: 0.9 + rng() * 1.1,
      swayAmp: 0.25 + rng() * 0.45,
      swayFreq: 0.5 + rng() * 0.8,
      phase: rng() * Math.PI * 2,
    });
  }
  scene.add(snowGroup);

  // ---- Rising Coffee Cup Steam Puffs (deterministic of t) ----
  const STEAM_N = 14;
  const steamData = [];
  for (let i = 0; i < STEAM_N; i++) {
    const m = new THREE.SpriteMaterial({
      map: fogBackTex,
      color: 0xffe4bc,
      transparent: true,
      opacity: 0.45,
      depthWrite: false,
    });
    const sp = new THREE.Sprite(m);
    scene.add(sp);
    steamData.push({ sp, mat: m, phase: i / STEAM_N, driftX: (rng() - 0.5) * 0.14 });
  }

  // ---- Timeline / Camera Interpolation ----
  const beats = P.beats;
  const tmpV = new THREE.Vector3();
  const camPos = new THREE.Vector3();
  const camLook = new THREE.Vector3();

  const easeInOut = (u) => u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
  const lerp3 = (out, a, b, u) => out.set(
    a[0] + (b[0] - a[0]) * u,
    a[1] + (b[1] - a[1]) * u,
    a[2] + (b[2] - a[2]) * u
  );

  function findBeat(t) {
    for (let i = 0; i < beats.length; i++) {
      if (t >= beats[i].t_vis_start && t <= beats[i].t_vis_end) return { beat: beats[i], idx: i };
    }
    return { beat: beats[beats.length - 1], idx: beats.length - 1 };
  }

  function updateSubtitles(t) {
    const el = document.getElementById('subs');
    if (t >= P.cutTime) { el.innerHTML = ''; return; }
    let activeChunk = null;
    for (const ch of P.subtitles) {
      if (t >= ch.start - 0.04 && t <= ch.end) { activeChunk = ch; break; }
    }
    if (!activeChunk) { el.innerHTML = ''; return; }
    const html = activeChunk.words.map((w) => {
      const isAct = t >= w.start - 0.02 && t <= w.end + 0.06;
      const esc = w.word.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      return `<span class="w${isAct ? ' active' : ''}">${esc}</span>`;
    }).join('');
    el.innerHTML = html;
  }

  function renderAtTime(tRaw) {
    const t = Math.max(0, Math.min(P.totalDuration, tRaw));
    const { beat } = findBeat(t);
    const dur = Math.max(0.01, beat.t_vis_end - beat.t_vis_start);
    const u = Math.max(0, Math.min(1, (t - beat.t_vis_start) / dur));
    const e = easeInOut(u);

    // Subtle deterministic sodium lamp flicker (spikes briefly on face_zoom "Wait.")
    let flicker = 1.0 + 0.03 * Math.sin(t * 23.0) + 0.02 * Math.sin(t * 59.0);
    if (Math.sin(t * 3.7) > 0.94) flicker *= 0.84;
    if (beat.cam === 'face_zoom_coffee' && u > 0.48 && u < 0.62) {
      flicker *= 0.72 + 0.25 * Math.sin(t * 95.0);
    }
    lampHero.light.intensity = lampHero.baseIntensity * flicker;
    lampHero.halo.material.opacity = 0.68 * flicker;
    if (lampHero.cone) lampHero.cone.material.opacity = 0.088 * flicker;
    lampHero.pool.material.opacity = 0.34 * flicker;

    // Barricade hazard beacon steady slow blink
    const blink = (Math.sin(t * 4.8) > -0.15) ? 1.0 : 0.18;
    beaconMat.color.setHex(blink > 0.5 ? 0xffa438 : 0x4d2510);
    beaconHalo.material.opacity = 0.75 * blink;
    barLight.intensity = 9.0 + 2.4 * blink;

    // Stiff authentic PS2 NPC idle breathing
    arthur.torso.position.y = 0.90 + Math.sin(t * 1.9) * 0.011;
    arthur.leftArm.rotation.x = Math.sin(t * 1.9) * 0.02;
    clerk.torso.position.y = 0.90 + Math.sin(t * 1.65 + 1.2) * 0.010;

    // Dramatic stiff head-turn on Clerk during Beat 4 ("ots_to_clerk")
    if (beat.cam === 'ots_to_clerk') {
      const turn = easeInOut(Math.max(0, Math.min(1, (u - 0.22) / 0.28)));
      clerk.headPivot.rotation.y = THREE.MathUtils.lerp(0.0, 2.55, turn);
    } else if (beat.cam === 'ots_to_arthur') {
      clerk.headPivot.rotation.y = 2.55;
    } else {
      clerk.headPivot.rotation.y = Math.sin(t * 0.55) * 0.08;
    }

    // Arthur slow eerie look straight at cup / camera during Beat 6
    if (beat.cam === 'face_zoom_coffee') {
      const lookTilt = easeInOut(Math.max(0, Math.min(1, (u - 0.42) / 0.30)));
      arthur.headPivot.rotation.x = THREE.MathUtils.lerp(0.0, 0.24, lookTilt);
      arthur.headPivot.rotation.y = THREE.MathUtils.lerp(0.0, -0.06, lookTilt);
      arthur.rightArm.rotation.x = THREE.MathUtils.lerp(-0.68, -0.86, lookTilt);
    } else {
      arthur.headPivot.rotation.x = 0.03;
      arthur.headPivot.rotation.y = Math.sin(t * 0.4) * 0.05;
      arthur.rightArm.rotation.x = -0.68;
    }

    // Camera beats (deadpan PS2 cutscene grammar)
    let fogDensity = 0.048;
    let chromatic = 0.35;
    let scanWeight = 0.13;
    let glitchAmt = 0.0;
    let showError = 0.0;
    let gridOpacity = 0.22;
    let camFov = 46;

    switch (beat.cam) {
      case 'establishing':
        // Wide foggy street establishing shot showing full Arthur + full sedan + ROAD CLOSED fence
        lerp3(camPos, [0.05, 2.55, 13.0], [-0.08, 2.18, 10.6], e);
        lerp3(camLook, [-0.05, 1.32, -2.5], [-0.05, 1.25, -3.5], e);
        camFov = 52;
        break;
      case 'sedan_low':
        // Iconic /tmp/psx_ref.jpg center frame: low beside chunky sedan + headlight cone into fog
        lerp3(camPos, [-1.65, 1.26, 7.6], [-1.05, 1.18, 5.4], e);
        lerp3(camLook, [1.25, 0.98, 0.5], [1.18, 0.98, -1.6], e);
        camFov = 50;
        break;
      case 'barricade_front':
        // Iconic /tmp/psx_ref.jpg left frame: straight-on FULL ROAD CLOSED + backlit chain-link fence
        lerp3(camPos, [-0.08, 1.48, -0.35], [-0.03, 1.42, -1.65], e);
        lerp3(camLook, [0.0, 1.16, -7.8], [0.0, 1.20, -8.4], e);
        gridOpacity = 0.42;
        camFov = 50;
        break;
      case 'ots_to_clerk':
        // Over-the-shoulder behind Arthur's shoulder (clean lower-left framing) toward Clerk in mist
        lerp3(camPos, [-3.08, 1.72, 3.45], [-2.85, 1.68, 3.05], e);
        lerp3(camLook, [1.75, 1.28, -4.55], [1.95, 1.36, -4.55], e);
        camFov = 48;
        break;
      case 'ots_to_arthur':
        // Reverse OTS behind Clerk's shoulder back toward Arthur under warm sodium pool
        lerp3(camPos, [2.98, 1.72, -6.65], [2.72, 1.66, -6.15], e);
        lerp3(camLook, [-1.72, 1.34, 0.85], [-1.80, 1.38, 0.85], e);
        camFov = 50;
        break;
      case 'face_zoom_coffee':
        // Slow deadpan zoom straight onto Arthur's blank low-poly face + FULL steaming coffee cup
        lerp3(camPos, [-1.22, 1.54, -2.05], [-1.42, 1.52, -1.25], e);
        lerp3(camLook, [-1.62, 1.40, 0.82], [-1.66, 1.44, 0.82], e);
        camFov = 47;
        fogDensity = 0.044;
        break;
      case 'skyward_glitch':
      default:
        // Dramatic skyward pullback exposing tiny glowing island floating in unloaded wireframe void
        lerp3(camPos, [-0.45, 2.8, 6.2], [5.4, 17.0, 21.0], e);
        lerp3(camLook, [-0.2, 1.15, -3.8], [-0.2, 0.25, -8.8], e);
        camFov = THREE.MathUtils.lerp(48, 56, e);
        fogDensity = THREE.MathUtils.lerp(0.044, 0.020, e);
        gridOpacity = THREE.MathUtils.lerp(0.24, 0.62, e);
        glitchAmt = Math.max(0, (u - 0.30) / 0.70);
        chromatic = 0.35 + glitchAmt * (3.8 + 2.8 * Math.sin(t * 48.0));
        scanWeight = 0.13 + glitchAmt * 0.14;
        // Subtle deterministic glitch camera nudge
        if (glitchAmt > 0.2 && Math.sin(t * 62.0) > 0.72) {
          camPos.x += Math.sin(t * 131.0) * 0.32 * glitchAmt;
          camPos.y += Math.cos(t * 97.0) * 0.16 * glitchAmt;
        }
        showError = u > 0.35 ? 1.0 : 0.0;
        break;
    }

    // Gentle PS2 camera breathing sway
    camPos.x += Math.sin(t * 0.75) * 0.022;
    camPos.y += Math.cos(t * 0.92) * 0.015;
    camera.fov = camFov;
    camera.updateProjectionMatrix();
    camera.position.copy(camPos);
    camera.lookAt(camLook);

    // Update pipeline uniforms deterministically
    psx.getEffect('fog').settings.density = fogDensity;
    psx.getEffect('crt').settings.chromatic = chromatic;
    psx.getEffect('crt').settings.scanlineWeight = scanWeight;
    gridMat.opacity = gridOpacity;

    // Update falling snow streaks deterministically
    for (const s of snowData) {
      const y = ((s.by - t * s.speed) % 11.0 + 11.0) % 11.0;
      const x = s.bx + Math.sin(t * s.swayFreq + s.phase) * s.swayAmp;
      const z = s.bz + Math.cos(t * s.swayFreq * 0.7 + s.phase) * 0.22;
      s.sp.position.set(x, y, z);
    }

    // Update world-space coffee cup steam puffs + rim light
    scene.updateMatrixWorld(true);
    arthur.cupTop.getWorldPosition(tmpV);
    cupLight.position.set(tmpV.x, tmpV.y + 0.18, tmpV.z - 0.12);
    for (const st of steamData) {
      const age = (t * 0.62 + st.phase) % 1.0;
      const rise = age * 0.68;
      st.sp.position.set(
        tmpV.x + st.driftX * age * 2.2 + Math.sin(t * 2.4 + st.phase * 12.0) * 0.045 * age,
        tmpV.y + 0.03 + rise,
        tmpV.z + Math.cos(t * 1.9 + st.phase * 9.0) * 0.035 * age
      );
      const sc = 0.12 + age * 0.34;
      st.sp.scale.set(sc, sc * 1.25, 1);
      st.mat.opacity = Math.sin(age * Math.PI) * 0.78;
    }

    // Deterministic render with exact time t
    psx.time = t;
    psx.render(0);

    // HUD overlays
    const recDot = document.getElementById('rec-dot');
    recDot.style.opacity = Math.sin(t * 3.14) > 0 ? '1' : '0.28';

    const glEl = document.getElementById('glitch-layer');
    glEl.style.opacity = glitchAmt > 0.18 && Math.sin(t * 43.0) > 0.2 ? String(Math.min(0.85, glitchAmt)) : '0';

    const errEl = document.getElementById('error-pop');
    errEl.style.opacity = showError > 0.5 && t < P.cutTime ? '1' : '0';

    updateSubtitles(t);

    // Dead-cut CRT line collapse on final black_tail
    const blackEl = document.getElementById('blackout');
    const lineEl = document.getElementById('power-line');
    if (t >= P.cutTime) {
      const bt = t - P.cutTime;
      blackEl.style.opacity = '1';
      if (bt < 0.12) {
        const lp = bt / 0.12;
        lineEl.style.opacity = String(1.0 - lp);
        lineEl.style.transform = `translate(-50%, -50%) scaleX(${Math.max(0.05, 1.0 - lp * 0.92)}) scaleY(${1.0 + (1.0 - lp) * 2.0})`;
      } else {
        lineEl.style.opacity = '0';
      }
    } else {
      blackEl.style.opacity = '0';
      lineEl.style.opacity = '0';
    }
  }

  window.__seek = async (t) => {
    renderAtTime(Number(t));
  };

  renderAtTime(0.5);
  window.__ready = true;
}

init().catch((err) => {
  console.error(err);
  window.__error = err && err.stack ? err.stack : String(err);
});
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html.replace("__PAYLOAD_JSON__", payload_json), encoding="utf-8")
    return out_html


def render_webgl(html_path: Path, out_dir: Path, total_dur: float, mix_wav: Path, probe: bool = False, probe_times: list[float] | None = None) -> None:
    qa_path = out_dir / "qa_strip.jpg"
    cmd = [
        str(NODE22),
        str(RENDER_WEBGL),
        "--html", str(html_path),
        "--root", str(BASE),
        "--duration", f"{total_dur:.3f}",
        "--fps", "30",
        "--qa", str(qa_path),
    ]
    if probe:
        cmd.append("--probe")
        if probe_times:
            cmd.extend(["--times", ",".join(f"{t:.3f}" for t in probe_times)])
    else:
        cmd.extend(["--audio", str(mix_wav), "--out", str(out_dir / "final_reel.mp4")])
    print("[RENDER]", " ".join(cmd))
    subprocess.run(cmd, check=True)


def render_ps2_cutscene(
    spec: dict[str, Any],
    out_dir: Path,
    probe: bool = False,
    reuse_audio: bool = False,
    skip_render: bool = False,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    voice_wav, timeline_beats, total_dur = synthesize_narration(spec, out_dir, reuse_audio=reuse_audio)
    mix_wav = out_dir / "mix.wav"
    black_tail = float(spec.get("black_tail", 0.42))
    if not (reuse_audio and mix_wav.exists()):
        loud = mix_audio(voice_wav, timeline_beats, total_dur, mix_wav, black_tail=black_tail)
    else:
        loud = {"reused": "true"}

    html_path = out_dir / "scene.html"
    build_scene_html(spec, timeline_beats, total_dur, black_tail, html_path)

    # Probe times sample one clear hero frame from every single beat + final glitch/error frame!
    probe_times = []
    for i, b in enumerate(timeline_beats):
        if i == len(timeline_beats) - 1:
            # Show mid-pullback + late error-pop!
            probe_times.append(round(b["t_vis_start"] + (b["t_end"] - b["t_vis_start"]) * 0.62, 3))
            probe_times.append(round(b["t_end"] - 0.15, 3))
        else:
            probe_times.append(round(b["t_vis_start"] + (b["t_end"] - b["t_vis_start"]) * 0.56, 3))

    if not skip_render:
        render_webgl(html_path, out_dir, total_dur, mix_wav, probe=probe, probe_times=probe_times if probe else None)

    if not probe and not skip_render:
        (out_dir / "caption.txt").write_text(spec.get("caption", ""), encoding="utf-8")
        meta = {
            "id": spec["id"],
            "title": spec["title"],
            "format": "ps2_cutscene_3d",
            "duration": total_dur,
            "voice": spec.get("voice", "am_puck"),
            "loudnorm": loud,
        }
        (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return meta
    return {
        "id": spec["id"],
        "title": spec["title"],
        "format": "ps2_cutscene_3d",
        "duration": total_dur,
        "probe": probe,
        "qa_strip": str(out_dir / "qa_strip.jpg"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="PS1/PS2 low-poly deadpan cutscene 3D engine")
    ap.add_argument("--spec", type=Path, default=None, help="Optional JSON spec path")
    ap.add_argument("--out-dir", type=Path, default=None, help="Output directory inside BASE")
    ap.add_argument("--probe", action="store_true", help="Fast 8-frame WebGL probe strip")
    ap.add_argument("--reuse-audio", action="store_true", help="Reuse cached voice/mix audio")
    ap.add_argument("--skip-render", action="store_true", help="Only build audio & HTML")
    args = ap.parse_args()

    spec = json.loads(args.spec.read_text(encoding="utf-8")) if args.spec else FLAGSHIP_SPEC
    out_dir = args.out_dir or (BASE / "out" / spec["id"])
    res = render_ps2_cutscene(spec, out_dir, probe=args.probe, reuse_audio=args.reuse_audio, skip_render=args.skip_render)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
