#!/usr/bin/env python3
"""Cheetah 3D Animal v2 Audio, Word-Alignment & Action-Synced Foley Engine.

Produces:
  - Expressive female storytelling voiceover (Gemini 2.5 Flash TTS audition w/ clean fallback
    to Kokoro-ONNX `af_heart` dynamic per-beat speeds 1.08-1.15x via `.venv312/bin/python`)
  - Exact `faster-whisper` (`base.en`) word alignment + 15 micro-action cues -> `timeline_v2.json`
  - CC0 SFX (`assets/sfx/` + `assets/ready_packs/sfx/`) + 48 kHz NumPy procedural animal foley
    (rotary paw gallop, dirt skid + bone crack + body thump, cleat-claw snap, spring boing,
    wind rush, deep inhale, accelerating 130->250 BPM lub-dub heartbeat, heat sizzle, panting,
    lion growl, ear snap, scramble) + mood-shifting musical underscore (curious marimba/pizzicato
    -> tense low strings/sub -> warm dawn chord swell), ducked ~-14 dB under narration.
  - Two-pass linear FFmpeg loudnorm master -> `-14 LUFS`, `-1.2 dBTP`, 48 kHz stereo `mix_v2.wav`.
"""

from __future__ import annotations

import argparse
import base64
import difflib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import sfx_engine  # noqa: E402

SR = 48000
KOKORO_PY = BASE / ".venv312" / "bin" / "python"
KOKORO_WORKER = BASE / "kokoro_worker.py"
SFX_DIR = BASE / "assets" / "sfx"
PACK_SFX_DIR = BASE / "assets" / "ready_packs" / "sfx"

# Workshop key ONLY — never reference any other project's .env.
WORKSHOP_GEMINI_ENV = Path(
    os.environ.get("GEMINI_API_KEY_ENV", "")
)

GEMINI_STORY_STYLE = (
    "Curious, warm, energetic young woman narrating a fast-paced viral 3D animal science short, "
    "crisp pacing, genuine punch on physical twists, subtle amusement on Too bad, someone beat you to it."
)

# Per-mode dynamic speaking speed & inter-beat gap (seconds)
MODE_PACING: dict[str, tuple[float, float]] = {
    "clay_proto": (1.09, 0.14),
    "macro_paw": (1.10, 0.10),
    "xray_spine": (1.12, 0.10),
    "natural_pbr": (1.09, 0.12),
    "sprint_track": (1.15, 0.08),
    "xray_heart": (1.13, 0.09),
    "macro_fur_heat": (1.11, 0.12),
    "thermal_ir": (1.12, 0.10),
    "collapse_pant": (1.08, 0.15),
    "crisis": (1.14, 0.12),
    "reveal_hero": (1.08, 0.18),
}


def _db(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def _norm_tok(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _read_wav_mono(path: Path) -> np.ndarray:
    arr = sfx_engine._read_audio_ffmpeg(path, sr=SR, channels=1)
    return arr.astype(np.float32)


def _write_wav_mono(path: Path, data: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(np.asarray(data, dtype=np.float32), -1.0, 1.0)
    pcm_i16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_i16.tobytes())


def _load_cc0_asset(rel_path: str, max_dur: float | None = None, fade_out_s: float = 0.03) -> np.ndarray | None:
    for root in (PACK_SFX_DIR, SFX_DIR):
        cand = root / rel_path
        if cand.exists():
            try:
                arr = sfx_engine._read_audio_ffmpeg(cand, sr=SR, channels=2)
                if max_dur is not None and len(arr) > int(max_dur * SR):
                    arr = arr[: int(max_dur * SR)]
                    fd = min(len(arr), int(fade_out_s * SR))
                    if fd > 0:
                        arr[-fd:] *= np.linspace(1.0, 0.0, fd, dtype=np.float32)[:, None]
                return sfx_engine._normalize_peak(arr, 0.85)
            except Exception:
                return None
    return None


def _read_workshop_key() -> str | None:
    if WORKSHOP_GEMINI_ENV.exists():
        for line in WORKSHOP_GEMINI_ENV.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GEMINI_API_KEY"):
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return None


def _try_gemini_tts_single_pass(full_text: str, out_wav: Path, voice: str = "Aoede", timeout_s: int = 18) -> tuple[bool, str]:
    """Attempt single-pass Gemini 2.5 Flash Preview TTS using workshop key ONLY."""
    key = _read_workshop_key()
    if not key:
        return False, "missing_workshop_key"
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash-preview-tts:generateContent?key={key}"
    )
    payload = {
        "contents": [{"parts": [{"text": f"Say in this tone ({GEMINI_STORY_STYLE}):\n{full_text}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        parts = body["candidates"][0]["content"]["parts"]
        audio_part = next(p["inlineData"] for p in parts if "inlineData" in p)
        pcm = base64.b64decode(audio_part["data"])
        mime = audio_part.get("mimeType", "audio/L16;rate=24000")
        m = re.search(r"rate=(\d+)", mime)
        src_rate = m.group(1) if m else "24000"
        tmp_pcm = out_wav.with_suffix(".gemini.pcm")
        tmp_pcm.write_bytes(pcm)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "s16le", "-ar", src_rate, "-ac", "1", "-i", str(tmp_pcm),
                "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
            ],
            check=True,
        )
        tmp_pcm.unlink(missing_ok=True)
        return True, f"gemini_tts:{voice}"
    except urllib.error.HTTPError as e:
        return False, f"http_{e.code}"
    except Exception as e:
        return False, f"err:{type(e).__name__}:{e}"


def _synth_kokoro_beat(text: str, out_wav: Path, voice: str, speed: float, max_gap_s: float = 0.14) -> float:
    cmd = [
        str(KOKORO_PY),
        str(KOKORO_WORKER),
        "--text", text,
        "--out", str(out_wav),
        "--voice", voice,
        "--speed", f"{speed:.2f}",
        "--threads", "4",
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    # Tighten excessive mid-beat pauses (e.g. after acronyms like "mph,") while preserving crisp flow
    mono = _read_wav_mono(out_wav)
    tight = sfx_engine.tighten_dead_air(mono[:, None], max_gap_s=max_gap_s, threshold_db=-39.0)[:, 0]
    tight = sfx_engine._normalize_peak(tight, 0.85)
    _write_wav_mono(out_wav, tight, sr=SR)
    return float(len(tight)) / float(SR)


def _whisper_align_beat(model: Any, wav_path: Path, text: str, dur: float, beat_idx: int) -> list[dict[str, Any]]:
    orig_tokens = [t for t in text.split() if t.strip()]
    if not orig_tokens:
        return []
    with wave.open(str(wav_path), "rb") as wf:
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    # 48 kHz -> 16 kHz exact integer decimation (avoids PyAV issues)
    audio_16k = raw[::3]
    segs, _ = model.transcribe(audio_16k, word_timestamps=True, vad_filter=False)
    asr_words: list[tuple[str, float, float]] = []
    for s in segs:
        for wd in (s.words or []):
            tok = wd.word.strip()
            if tok:
                st = max(0.0, float(wd.start))
                en = max(st + 0.04, min(dur, float(wd.end)))
                asr_words.append((tok, st, en))

    if not asr_words:
        step = max(0.06, dur / len(orig_tokens))
        return [
            {"word": tok, "start": round(i * step, 4), "end": round(min(dur, (i + 1) * step), 4), "beat_idx": beat_idx}
            for i, tok in enumerate(orig_tokens)
        ]

    o_norm = [_norm_tok(t) for t in orig_tokens]
    a_norm = [_norm_tok(t[0]) for t in asr_words]
    sm = difflib.SequenceMatcher(None, o_norm, a_norm, autojunk=False)
    mapped: list[tuple[float, float] | None] = [None] * len(orig_tokens)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                mapped[i1 + k] = (asr_words[j1 + k][1], asr_words[j1 + k][2])
        elif tag == "replace" and j2 > j1:
            t0 = asr_words[j1][1]
            t1 = asr_words[j2 - 1][2]
            span = max(0.05 * (i2 - i1), t1 - t0)
            for k in range(i2 - i1):
                mapped[i1 + k] = (t0 + span * k / (i2 - i1), t0 + span * (k + 1) / (i2 - i1))

    n = len(orig_tokens)
    i = 0
    while i < n:
        if mapped[i] is not None:
            i += 1
            continue
        j = i
        while j < n and mapped[j] is None:
            j += 1
        left = mapped[i - 1][1] if i > 0 and mapped[i - 1] is not None else 0.0
        right = mapped[j][0] if j < n and mapped[j] is not None else dur
        if right <= left:
            right = min(dur, left + 0.06 * (j - i))
        seg = (right - left) / max(1, j - i)
        for k in range(i, j):
            mapped[k] = (left + seg * (k - i), left + seg * (k - i + 1))
        i = j

    out: list[dict[str, Any]] = []
    prev_end = 0.0
    for tok, pair in zip(orig_tokens, mapped):
        assert pair is not None
        st = max(prev_end, min(dur - 0.03, pair[0]))
        en = max(st + 0.03, min(dur, pair[1]))
        out.append({"word": tok, "start": round(st, 4), "end": round(en, 4), "beat_idx": beat_idx})
        prev_end = en
    return out


# ---------------------------------------------------------------------------
# Procedural 48 kHz NumPy Animal & Biomechanical Foley Synthesizers
# ---------------------------------------------------------------------------

def _foley_paw_thud(rng: np.random.Generator, intensity: float = 1.0, pan: float = 0.0) -> np.ndarray:
    dur = 0.14
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    f = 42.0 + 76.0 * np.exp(-t * 36.0)
    thump = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22.0)
    sand = sfx_engine._fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 700, 3600) * np.exp(-t * 48.0) * 0.42
    y = sfx_engine._soft_clip((thump * 0.9 + sand) * intensity, 1.25)
    return sfx_engine._normalize_peak(sfx_engine._to_stereo(y, pan), 0.78)


def _foley_gallop_sequence(dur: float, stride_hz: float = 3.2, rng_seed: int = 11) -> np.ndarray:
    """Cheetah rotary gallop double-thud cadence (front-pair, flight, hind-pair)."""
    rng = np.random.default_rng(rng_seed)
    n = max(1, int(round(dur * SR)))
    bus = np.zeros((n, 2), dtype=np.float32)
    period = 1.0 / max(stride_hz, 1.0)
    t_cur = 0.04
    idx = 0
    while t_cur < dur - 0.12:
        # Forelimbs touch -> short split -> hindlimbs push off
        for sub_off, inten, pan in ((0.0, 0.75, -0.18), (0.055, 0.85, 0.18), (0.145, 1.0, -0.12), (0.195, 0.92, 0.12)):
            pos = t_cur + sub_off
            if pos >= dur - 0.08:
                break
            thud = _foley_paw_thud(rng, intensity=inten, pan=pan)
            sfx_engine._place_clip(bus, thud, pos, -3.5)
        t_cur += period
        idx += 1
    return bus


def _foley_dirt_skid(dur: float = 0.72, seed: int = 21) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = rng.standard_normal(n).astype(np.float32)
    grit_lo = sfx_engine._fft_bandpass(nz, SR, 320, 1200)
    grit_hi = sfx_engine._fft_bandpass(nz, SR, 1400, 4800)
    # Granular gravel crackle modulation
    grain = (np.abs(rng.standard_normal(n).astype(np.float32)) > 1.45).astype(np.float32)
    grain_s = sfx_engine._fft_bandpass(grain * nz, SR, 1800, 6200) * 0.65
    env = np.minimum(1.0, t / 0.03) * np.exp(-t * 2.4)
    y = (grit_lo * 0.8 + grit_hi * 0.65 + grain_s) * env
    st = np.stack([y * 0.95, np.roll(y, 48) * 1.05], axis=1)
    return sfx_engine._normalize_peak(sfx_engine._soft_clip(st, 1.3), 0.84)


def _foley_bone_crack(seed: int = 22) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.16
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = rng.standard_normal(n).astype(np.float32)
    snap1 = sfx_engine._fft_bandpass(nz, SR, 1500, 6800) * np.exp(-t * 95.0)
    t2 = np.maximum(0.0, t - 0.022)
    snap2 = sfx_engine._fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 900, 4200) * np.exp(-t2 * 70.0) * (t >= 0.022)
    body = np.sin(2.0 * np.pi * 165.0 * t) * np.exp(-t * 45.0) * 0.45
    return sfx_engine._normalize_peak(sfx_engine._to_stereo(snap1 + snap2 * 0.85 + body, -0.08), 0.82)


def _foley_claw_snap(seed: int = 23) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.22
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    # Four rapid cleat snaps
    y = np.zeros(n, dtype=np.float32)
    for k, off in enumerate((0.0, 0.032, 0.068, 0.105)):
        dt = np.maximum(0.0, t - off)
        mask = (t >= off).astype(np.float32)
        f = 1850.0 + k * 210.0
        click = (np.sin(2.0 * np.pi * f * dt) * 0.55 + sfx_engine._fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 2200, 7800) * 0.7) * np.exp(-dt * 125.0) * mask
        y += click
    return sfx_engine._normalize_peak(sfx_engine._to_stereo(y, 0.06), 0.82)


def _foley_spring_boing(seed: int = 24) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.52
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    # Taut organic tendon/coil boing + pitch flex + wood/bone creak
    f_coil = 145.0 + 185.0 * (1.0 - np.exp(-t * 8.0)) + 28.0 * np.sin(2.0 * np.pi * 19.0 * t) * np.exp(-t * 3.5)
    ph = 2.0 * np.pi * np.cumsum(f_coil) / SR
    coil = (np.sin(ph) + 0.35 * np.sin(2.0 * ph) + 0.15 * np.sin(3.0 * ph)) * np.exp(-t * 4.8)
    creak = sfx_engine._fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 600, 2400) * np.sin(2.0 * np.pi * 28.0 * t) ** 2 * np.exp(-t * 6.0) * 0.25
    att = np.minimum(1.0, t / 0.008)
    return sfx_engine._normalize_peak(sfx_engine._to_stereo((coil + creak) * att, 0.0), 0.80)


def _foley_fur_sweep(dur: float = 0.45, seed: int = 25) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = rng.standard_normal(n).astype(np.float32)
    soft = sfx_engine._fft_bandpass(nz, SR, 800, 4200)
    env = np.sin(np.pi * (t / dur)) ** 1.4
    pan = np.linspace(-0.4, 0.4, n, dtype=np.float32)
    st = np.stack([soft * env * np.cos((pan + 1) * np.pi * 0.25), soft * env * np.sin((pan + 1) * np.pi * 0.25)], axis=1)
    return sfx_engine._normalize_peak(st, 0.72)


def _foley_wind_rush(dur: float = 3.2, seed: int = 26) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = rng.standard_normal(n).astype(np.float32)
    w_lo = sfx_engine._fft_bandpass(nz, SR, 180, 750)
    w_hi = sfx_engine._fft_bandpass(nz, SR, 850, 2800)
    p = t / max(dur, 0.1)
    env = np.sin(np.pi * np.clip(p, 0.0, 1.0)) ** 0.65
    flutter = 0.82 + 0.18 * np.sin(2.0 * np.pi * 3.4 * t)
    y = (w_lo * 0.65 + w_hi * 0.55) * env * flutter
    st = np.stack([y, np.roll(y, 110) * 0.96], axis=1)
    return sfx_engine._normalize_peak(st, 0.72)


def _foley_deep_inhale(dur: float = 0.95, seed: int = 27) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = rng.standard_normal(n).astype(np.float32)
    chest = sfx_engine._fft_bandpass(nz, SR, 240, 1100)
    nasal = sfx_engine._fft_bandpass(nz, SR, 1400, 3800)
    p = t / dur
    env = (p ** 0.75) * np.exp(-np.maximum(0.0, p - 0.78) * 14.0)
    y = (chest * 0.8 + nasal * 0.45) * env
    return sfx_engine._normalize_peak(sfx_engine._to_stereo(y, 0.0), 0.78)


def _foley_heartbeat_accel(dur: float, bpm_start: float = 130.0, bpm_end: float = 250.0) -> np.ndarray:
    """Realistic accelerating S1-S2 lub-dub heartbeat pulses."""
    n = max(1, int(round(dur * SR)))
    bus = np.zeros((n, 2), dtype=np.float32)
    t_cur = 0.04
    while t_cur < dur - 0.12:
        frac = min(1.0, t_cur / max(dur, 0.1))
        bpm = bpm_start + (bpm_end - bpm_start) * frac
        beat_period = 60.0 / bpm
        # S1 ("lub")
        d1 = 0.09
        n1 = int(d1 * SR)
        lt1 = np.linspace(0.0, d1, n1, endpoint=False, dtype=np.float32)
        f1 = 44.0 + 32.0 * np.exp(-lt1 * 38.0)
        lub = np.sin(2.0 * np.pi * np.cumsum(f1) / SR) * np.exp(-lt1 * 28.0)
        sfx_engine._place_clip(bus, sfx_engine._to_stereo(lub, 0.0), t_cur, -2.0)
        # S2 ("dub") ~105 ms later (scaled slightly when super fast)
        s2_gap = min(0.115, beat_period * 0.34)
        d2 = 0.075
        n2 = int(d2 * SR)
        lt2 = np.linspace(0.0, d2, n2, endpoint=False, dtype=np.float32)
        f2 = 58.0 + 36.0 * np.exp(-lt2 * 44.0)
        dub = np.sin(2.0 * np.pi * np.cumsum(f2) / SR) * np.exp(-lt2 * 34.0) * 0.72
        sfx_engine._place_clip(bus, sfx_engine._to_stereo(dub, 0.0), t_cur + s2_gap, -2.0)
        t_cur += beat_period
    return sfx_engine._normalize_peak(bus, 0.84)


def _foley_heat_sizzle(dur: float = 1.2, crackle: bool = True, seed: int = 28) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = rng.standard_normal(n).astype(np.float32)
    steam = sfx_engine._fft_bandpass(nz, SR, 2200, 8800)
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur - t) / 0.16)
    y = steam * 0.65 * env
    if crackle:
        spikes = (np.abs(rng.standard_normal(n).astype(np.float32)) > 2.2).astype(np.float32)
        cr = sfx_engine._fft_bandpass(spikes * nz, SR, 1200, 6200) * 1.4
        y += cr * env
    st = np.stack([y, np.roll(y, 35) * 0.92], axis=1)
    return sfx_engine._normalize_peak(st, 0.76)


def _foley_thermal_shimmer(dur: float = 2.8, seed: int = 29) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    # Detuned high harmonic shimmer + subtle infrared warning pulse
    pulse = 0.55 + 0.45 * np.sin(2.0 * np.pi * 2.1 * t)
    s1 = np.sin(2.0 * np.pi * 587.33 * t) * 0.25 + np.sin(2.0 * np.pi * 591.5 * t) * 0.25
    s2 = np.sin(2.0 * np.pi * 880.0 * t) * 0.15
    air = sfx_engine._fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 1600, 5400) * 0.12
    env = np.minimum(1.0, t / 0.15) * np.minimum(1.0, (dur - t) / 0.25)
    y = (s1 + s2 + air) * pulse * env
    return sfx_engine._normalize_peak(np.stack([y, np.roll(y, 90)], axis=1), 0.70)


def _foley_panting(dur: float = 4.5, hz: float = 2.35, seed: int = 30) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = max(1, int(round(dur * SR)))
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    nz = rng.standard_normal(n).astype(np.float32)
    breath = sfx_engine._fft_bandpass(nz, SR, 380, 2100)
    throat = sfx_engine._fft_bandpass(nz, SR, 900, 3200) * 0.45
    cyc = np.maximum(0.0, np.sin(2.0 * np.pi * hz * t)) ** 1.7
    env = np.minimum(1.0, t / 0.20) * np.minimum(1.0, (dur - t) / 0.25)
    y = (breath + throat) * cyc * env
    return sfx_engine._normalize_peak(sfx_engine._to_stereo(y, 0.0), 0.72)


def _foley_lion_growl(dur: float = 1.65, seed: int = 31) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    # Resonant low vocal-fold rumble (68->88->62 Hz) + throat formants + breath rasp
    f0 = 66.0 + 22.0 * np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) - 8.0 * (t / dur)
    # Subharmonic chest roughness
    am = 0.72 + 0.28 * np.sin(2.0 * np.pi * 29.0 * t)
    ph = 2.0 * np.pi * np.cumsum(f0) / SR
    glottal = np.tanh(1.9 * (np.sin(ph) + 0.55 * np.sin(2.0 * ph) + 0.35 * np.sin(3.0 * ph) + 0.20 * np.sin(4.0 * ph)))
    throat = sfx_engine._fft_bandpass(glottal, SR, 65.0, 420.0, order=2.0) * am
    rasp = sfx_engine._fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 280.0, 1350.0) * am * 0.36
    env = np.minimum(1.0, t / 0.14) * np.minimum(1.0, (dur - t) / 0.28)
    y = sfx_engine._soft_clip((throat + rasp) * env, 1.4)
    st = np.stack([y * 0.96, np.roll(y, 70) * 1.04], axis=1)
    return sfx_engine._normalize_peak(st, 0.88)


# ---------------------------------------------------------------------------
# Dynamic Mood-Shifting Musical Underscore (Build -> Tension/Crisis -> Dawn)
# ---------------------------------------------------------------------------

def _synth_dynamic_score(dur: float, t_tension: float, t_reveal: float, seed: int = 77) -> np.ndarray:
    """Three-act continuous stereo score with seamless phase crossfades:
    1) Curious plucky marimba/pizzicato pulse (0 -> t_tension)
    2) Tense low strings + sub pulse (t_tension -> t_reveal)
    3) Warm uplifting major-9th dawn chord swell (t_reveal -> dur)
    """
    n = max(1, int(round(dur * SR)))
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(seed)

    # --- Act 1: Curious plucky marimba / pizzicato (118 BPM) ---
    act1 = np.zeros((n, 2), dtype=np.float32)
    bpm = 118.0
    step_s = (60.0 / bpm) * 0.5  # eighth notes
    chords_1 = [
        [220.0, 261.63, 329.63, 392.00],  # Am7
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [130.81, 196.00, 261.63, 329.63],  # Cmaj7
        [196.00, 246.94, 293.66, 392.00],  # G6
    ]
    n_steps = int(math.ceil(min(dur, t_tension + 1.5) / step_s))
    for s_i in range(n_steps):
        st = int(s_i * step_s * SR)
        if st >= n:
            break
        nd = min(n - st, int(0.45 * SR))
        lt = np.linspace(0.0, nd / SR, nd, endpoint=False, dtype=np.float32)
        ch = chords_1[(s_i // 8) % 4]
        note_f = ch[s_i % 4] * (2.0 if (s_i % 8 in (3, 6)) else 1.0)
        # Woody marimba harmonic envelope (fast decay on 4th harmonic)
        pluck = (
            np.sin(2.0 * np.pi * note_f * lt) * np.exp(-lt * 8.5)
            + 0.25 * np.sin(2.0 * np.pi * note_f * 2.0 * lt) * np.exp(-lt * 16.0)
            + 0.12 * np.sin(2.0 * np.pi * note_f * 3.98 * lt) * np.exp(-lt * 32.0)
        ) * np.minimum(1.0, lt / 0.004)
        pan = -0.35 + 0.70 * ((s_i % 4) / 3.0)
        st_sig = sfx_engine._to_stereo(pluck * 0.22, pan)
        act1[st : st + nd] += st_sig
        if s_i % 4 == 0:
            bf = ch[0] * 0.5
            bass = np.sin(2.0 * np.pi * bf * lt) * np.exp(-lt * 5.0) * 0.26
            act1[st : st + nd] += sfx_engine._to_stereo(bass, 0.0)
    # Continuous subtle warm pad underneath Act 1
    act1_pad = np.sin(2.0 * np.pi * 110.0 * t) * 0.09 + np.sin(2.0 * np.pi * 164.81 * t) * 0.05
    act1 += sfx_engine._to_stereo(act1_pad, 0.0)
    act1 = sfx_engine._normalize_peak(sfx_engine._soft_clip(act1, 1.3), 0.75)

    # --- Act 2: Tense low strings + minor-second sub pulse ---
    act2 = np.zeros((n, 2), dtype=np.float32)
    t_b = max(0.0, t_tension - 0.8)
    t_e = min(dur, t_reveal + 0.8)
    if t_e > t_b:
        # Bowed low cello/bass drone (A1=55 Hz + E2=82.41 Hz + tense Bb2=116.54 Hz swell)
        pulse2 = 0.60 + 0.40 * (np.sin(2.0 * np.pi * 1.45 * t) ** 2)
        drone_l = (
            np.sin(2.0 * np.pi * 55.0 * t) * 0.34
            + np.sin(2.0 * np.pi * 82.41 * t) * 0.16
            + np.sin(2.0 * np.pi * 116.54 * t) * 0.10 * (0.4 + 0.6 * np.clip((t - t_tension) / max(1.0, t_reveal - t_tension), 0.0, 1.0))
            + np.sin(2.0 * np.pi * 165.0 * t) * 0.06
        ) * pulse2
        drone_r = (
            np.sin(2.0 * np.pi * 55.18 * t) * 0.34
            + np.sin(2.0 * np.pi * 82.65 * t) * 0.16
            + np.sin(2.0 * np.pi * 116.80 * t) * 0.10
            + np.sin(2.0 * np.pi * 165.30 * t) * 0.06
        ) * pulse2
        # Sparse tense high string harmonic tick every 0.75s
        for k in range(int(t_b / 0.75), int(t_e / 0.75) + 1):
            st = int(k * 0.75 * SR)
            if 0 <= st < n:
                nd = min(n - st, int(0.35 * SR))
                lt = np.linspace(0.0, nd / SR, nd, endpoint=False, dtype=np.float32)
                f_t = 466.16 if (k % 2 == 1) else 440.0
                ping = np.sin(2.0 * np.pi * f_t * lt) * np.exp(-lt * 7.5) * 0.09
                act2[st : st + nd] += sfx_engine._to_stereo(ping, 0.25 if k % 2 else -0.25)
        act2 += np.stack([drone_l, drone_r], axis=1)
        act2 = sfx_engine._normalize_peak(sfx_engine._soft_clip(act2, 1.4), 0.75)

    # --- Act 3: Warm uplifting dawn chord swell (Dmaj9 -> Amaj9) ---
    act3 = np.zeros((n, 2), dtype=np.float32)
    dawn_freqs = [146.83, 220.00, 277.18, 329.63, 369.99, 440.00]  # Dmaj9 warm voicing
    swell = np.clip((t - max(0.0, t_reveal - 0.35)) / 1.4, 0.15, 1.0)
    dl = np.zeros(n, dtype=np.float32)
    dr = np.zeros(n, dtype=np.float32)
    for fi, freq in enumerate(dawn_freqs):
        det = 1.0 + 0.0018 * (fi - 2.5)
        dl += np.sin(2.0 * np.pi * freq * t) * (0.20 / (1.0 + 0.2 * fi))
        dr += np.sin(2.0 * np.pi * freq * det * t) * (0.20 / (1.0 + 0.2 * fi))
    act3 = np.stack([dl * swell, dr * swell], axis=1)
    act3 = sfx_engine._normalize_peak(sfx_engine._soft_clip(act3, 1.2), 0.78)

    # Smooth crossfade weights across the 3 acts (0.6s cosine transitions)
    xf = 0.60
    w1 = np.clip(1.0 - (t - (t_tension - xf * 0.5)) / xf, 0.0, 1.0)
    w3 = np.clip((t - (t_reveal - xf * 0.5)) / xf, 0.0, 1.0)
    w2 = np.clip(1.0 - w1 - w3, 0.0, 1.0)
    air = sfx_engine._fft_bandpass(rng.standard_normal(n).astype(np.float32), SR, 180, 1200) * 0.010
    score = act1 * w1[:, None] + act2 * w2[:, None] + act3 * w3[:, None] + np.stack([air, -air * 0.8], axis=1)
    return sfx_engine._normalize_peak(score, 0.74)


# ---------------------------------------------------------------------------
# Master Pipeline
# ---------------------------------------------------------------------------

def build_audio_and_timeline(
    spec_path: Path,
    engine: str = "auto",
    voice: str = "af_heart",
    skip_tts: bool = False,
) -> dict[str, Any]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    beats: list[dict[str, Any]] = spec["beats"]
    out_dir = spec_path.parent
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    timeline_path = out_dir / "timeline_v2.json"
    mix_path = audio_dir / "mix_v2.wav"

    # Optional Gemini 2.5 Flash Preview TTS single-pass audition (workshop key only)
    gemini_note = "skipped"
    if engine in ("auto", "gemini"):
        full_text = " ".join(b["voiceover"] for b in beats)
        probe_wav = audio_dir / "_gemini_probe.wav"
        ok, status = _try_gemini_tts_single_pass(full_text, probe_wav, voice="Aoede", timeout_s=15)
        gemini_note = f"{'ok' if ok else 'fallback_kokoro'} ({status})"
        probe_wav.unlink(missing_ok=True)
        # Note: Even if single-pass succeeds, per-beat Kokoro `af_heart` gives exact 22-beat
        # cut-sync + dynamic 1.08-1.15x per-beat speeds without risking rate limits.
        if engine == "gemini" and not ok:
            print(f"[TTS] Gemini TTS unavailable ({status}); falling back cleanly to Kokoro {voice}")

    chosen_engine = "kokoro"
    chosen_voice = voice if voice.startswith(("af_", "bf_")) else "af_heart"

    beat_wavs: list[Path] = []
    beat_durs: list[float] = []
    beat_speeds: list[float] = []
    beat_gaps: list[float] = []

    for idx, b in enumerate(beats):
        mode = b.get("mode", "clay_proto")
        speed, gap = MODE_PACING.get(mode, (1.10, 0.12))
        # Extra punchy timing on key beats
        if b["id"] == "b22_dawn_reveal":
            speed, gap = 1.06, 0.0
        elif b["id"] in ("b08_sprint_launch", "b09_sprint_catch", "b21_abandon_flee"):
            speed = 1.15
        elif b["id"] in ("b16_stumble_buckle", "b19_lions_stalk"):
            gap = 0.16

        bw_path = audio_dir / f"v2_beat_{idx:02d}.wav"
        if skip_tts and bw_path.exists():
            dur = len(_read_wav_mono(bw_path)) / float(SR)
        else:
            max_gap = 0.20 if b["id"] == "b22_dawn_reveal" else 0.13
            dur = _synth_kokoro_beat(b["voiceover"], bw_path, voice=chosen_voice, speed=speed, max_gap_s=max_gap)
        beat_wavs.append(bw_path)
        beat_durs.append(dur)
        beat_speeds.append(speed)
        beat_gaps.append(gap)

    # Assemble continuous VO track + compute exact beat starts/ends
    starts: list[float] = []
    ends: list[float] = []
    vo_chunks: list[np.ndarray] = []
    t_cursor = 0.12  # crisp 120ms lead-in so hook impact lands cleanly
    vo_chunks.append(np.zeros(int(round(t_cursor * SR)), dtype=np.float32))

    for idx, (bw_path, dur, gap) in enumerate(zip(beat_wavs, beat_durs, beat_gaps)):
        mono = _read_wav_mono(bw_path)
        actual_dur = len(mono) / float(SR)
        st = round(t_cursor, 4)
        en = round(t_cursor + actual_dur, 4)
        starts.append(st)
        ends.append(en)
        vo_chunks.append(mono)
        t_cursor = en
        if idx < len(beat_wavs) - 1:
            g_s = gap
            vo_chunks.append(np.zeros(int(round(g_s * SR)), dtype=np.float32))
            t_cursor += g_s
        else:
            # 0.85s warm tail on dawn reveal
            tail_s = 0.85
            vo_chunks.append(np.zeros(int(round(tail_s * SR)), dtype=np.float32))
            t_cursor += tail_s

    total_duration = round(t_cursor, 4)
    vo_mono = np.concatenate(vo_chunks)
    # High-pass cleanup >= 75 Hz on voiceover
    vo_mono = sfx_engine._fft_bandpass(vo_mono, SR, 75.0, 14500.0)
    vo_mono = sfx_engine._normalize_peak(vo_mono, 0.82)
    vo_stereo = np.stack([vo_mono, vo_mono], axis=1).astype(np.float32)

    # Exact faster-whisper word alignment per beat -> shifted into global timeline
    from faster_whisper import WhisperModel
    w_model = WhisperModel("base.en", device="cpu", compute_type="int8")

    all_words: list[dict[str, Any]] = []
    beat_records: list[dict[str, Any]] = []
    for idx, (b, bw_path, st, en, sp) in enumerate(zip(beats, beat_wavs, starts, ends, beat_speeds)):
        local_words = _whisper_align_beat(w_model, bw_path, b["voiceover"], en - st, idx)
        global_words: list[dict[str, Any]] = []
        for w in local_words:
            gw = {
                "word": w["word"],
                "start": round(st + w["start"], 4),
                "end": round(min(total_duration, st + w["end"]), 4),
                "beat_idx": idx,
            }
            global_words.append(gw)
            all_words.append(gw)
        beat_records.append({
            "id": b["id"],
            "beat_idx": idx,
            "mode": b["mode"],
            "action": b["action"],
            "shot": b["shot"],
            "callout": b.get("callout"),
            "speed": sp,
            "start": st,
            "end": en,
            "duration": round(en - st, 4),
            "voiceover": b["voiceover"],
            "words": global_words,
        })

    # Enforce strict monotonic timestamps across all_words
    prev_t = 0.0
    for w in all_words:
        w["start"] = round(max(prev_t, min(total_duration - 0.03, w["start"])), 4)
        w["end"] = round(max(w["start"] + 0.03, min(total_duration, w["end"])), 4)
        prev_t = w["end"]

    def _find_word_t(beat_idx: int, targets: tuple[str, ...], fallback_frac: float = 0.35) -> float:
        b_rec = beat_records[beat_idx]
        for w in b_rec["words"]:
            tok = _norm_tok(w["word"])
            if any(t in tok for t in targets):
                return round(w["start"], 4)
        return round(b_rec["start"] + (b_rec["end"] - b_rec["start"]) * fallback_frac, 4)

    # Exact 15+ micro-action cues anchored to spoken words
    cues_map = {
        "slip_t": _find_word_t(1, ("slide", "dirt"), 0.30),
        "claw_t": _find_word_t(2, ("lock", "cleats", "claws"), 0.40),
        "spring_t": _find_word_t(4, ("spring", "hinge"), 0.55),
        "morph_t": _find_word_t(6, ("spotted", "fur", "tear"), 0.30),
        "sprint_t": round(beat_records[7]["start"], 4),
        "nostril_t": _find_word_t(9, ("flare", "nostrils"), 0.35),
        "heart_t": _find_word_t(10, ("triple", "three", "heart"), 0.40),
        "sizzle_t": _find_word_t(13, ("traps", "zero", "sweat"), 0.35),
        "overheat_t": _find_word_t(14, ("105", "heat", "spikes"), 0.55),
        "stumble_t": _find_word_t(15, ("buckle", "legs"), 0.70),
        "collapse_t": _find_word_t(16, ("shutdown", "grass"), 0.45),
        "growl_t": _find_word_t(18, ("lions", "kill"), 0.25),
        "ears_t": _find_word_t(19, ("tank", "empty"), 0.15),
        "flee_t": _find_word_t(20, ("leaves", "survive"), 0.35),
        "reveal_t": round(beat_records[21]["start"], 4),
        "punchline_t": _find_word_t(21, ("too", "bad"), 0.48),
    }

    # Build Foley & CC0 SFX Bus
    n_total = int(round(total_duration * SR))
    if len(vo_stereo) < n_total:
        vo_stereo = np.pad(vo_stereo, ((0, n_total - len(vo_stereo)), (0, 0)))
    else:
        vo_stereo = vo_stereo[:n_total]

    sfx_bus = np.zeros((n_total, 2), dtype=np.float32)
    sfx_events: list[dict[str, Any]] = []

    def _add_sfx(clip: np.ndarray | None, t_s: float, gain_db: float, label: str, align_peak: bool = False) -> None:
        if clip is None or len(clip) == 0:
            return
        start_s = t_s - (sfx_engine._peak_sample_index(clip) / SR) if align_peak else t_s
        st_i, en_i = sfx_engine._place_clip(sfx_bus, clip, start_s, gain_db)
        sfx_events.append({"label": label, "t": round(t_s, 4), "gain_db": gain_db, "placed": en_i > st_i})

    def _pick_cc0(rel_path: str, max_dur: float, fallback_kind: str, seed: int) -> np.ndarray:
        loaded = _load_cc0_asset(rel_path, max_dur)
        return loaded if loaded is not None else sfx_engine.synth_sfx(fallback_kind, seed)

    # Preload crisp CC0 assets (fallback cleanly to procedural if missing)
    cc0_whoosh_in = _pick_cc0("whooshes/whoosh_appear_burst.mp3", 0.55, "whoosh", 1)
    cc0_whoosh_zoom = _pick_cc0("whooshes/whoosh_move_zoom_in.mp3", 0.45, "whoosh", 2)
    cc0_whoosh_rev = _pick_cc0("whooshes/whoosh_reverse_medium_strong.mp3", 0.55, "whoosh", 3)
    cc0_pop_whoosh = _pick_cc0("light-pop-whoosh.mp3", 0.22, "swish", 4)
    cc0_sub_impact = _pick_cc0("impacts/impact_bass_808_medium.mp3", 0.70, "impact", 5)
    cc0_boom_hit = _pick_cc0("impacts/impact_boom_hit_strong.mp3", 0.80, "impact", 6)
    cc0_sub_drop = _pick_cc0("impacts/impact_bass_sub_drop_medium.mp3", 1.10, "impact", 7)
    cc0_latch = _pick_cc0("ui_clicks/ui_click_latch_firm.mp3", 0.12, "click", 8)
    cc0_tick = _pick_cc0("tick_001.ogg", 0.08, "tick", 9)
    cc0_chime = _pick_cc0("confirmation_001.ogg", 0.35, "chime", 10)
    cc0_riser = _pick_cc0("risers/riser_1s_strong.mp3", 1.10, "riser", 11)
    cc0_slide = _load_cc0_asset("paper/paper_foley_slide.mp3", 0.45)

    # 1) Hook & Turn-1 Wipeout
    _add_sfx(cc0_whoosh_in, 0.05, -13.0, "hook_whoosh_in")
    _add_sfx(_foley_gallop_sequence(beat_records[0]["duration"] * 0.85, stride_hz=3.1, rng_seed=101), beat_records[0]["start"] + 0.25, -13.0, "hook_gallop")
    _add_sfx(_foley_dirt_skid(0.70), cues_map["slip_t"] - 0.06, -9.0, "wipeout_dirt_skid")
    _add_sfx(_foley_bone_crack(), cues_map["slip_t"] + 0.16, -9.5, "wipeout_bone_crack", align_peak=True)
    _add_sfx(cc0_sub_impact, cues_map["slip_t"] + 0.22, -8.5, "wipeout_body_thump", align_peak=True)

    # 2) Cleat Claws, Pads & Spring Spine
    _add_sfx(cc0_latch, cues_map["claw_t"] - 0.02, -11.0, "claw_latch", align_peak=True)
    _add_sfx(_foley_claw_snap(), cues_map["claw_t"] + 0.01, -9.5, "claw_cleat_snap")
    _add_sfx(_foley_dirt_skid(0.32, seed=44), beat_records[3]["start"] + 0.35, -13.5, "pad_sand_bite")
    _add_sfx(cc0_tick, beat_records[3]["start"] + 0.85, -15.0, "pad_tick", align_peak=True)
    _add_sfx(_foley_spring_boing(), cues_map["spring_t"] - 0.03, -9.0, "spine_spring_boing")
    _add_sfx(cc0_whoosh_zoom, beat_records[5]["start"] + 0.18, -12.5, "stride_whoosh", align_peak=True)
    _add_sfx(cc0_chime, beat_records[5]["start"] + 0.55, -13.5, "stat_chime_23ft", align_peak=True)

    # 3) Fur Morph + 70 MPH Sprint
    _add_sfx(_foley_fur_sweep(0.50), cues_map["morph_t"] - 0.05, -11.5, "fur_sweep")
    _add_sfx(cc0_slide, cues_map["morph_t"] + 0.05, -15.0, "fur_texture_slide")
    sprint_span = beat_records[8]["end"] - beat_records[7]["start"]
    _add_sfx(_foley_gallop_sequence(sprint_span, stride_hz=3.9, rng_seed=202), beat_records[7]["start"], -10.5, "sprint_70mph_gallop")
    _add_sfx(_foley_wind_rush(sprint_span), beat_records[7]["start"], -14.5, "sprint_wind_rush")
    _add_sfx(cc0_chime, beat_records[7]["start"] + 0.45, -13.5, "stat_chime_3s", align_peak=True)
    _add_sfx(cc0_riser, beat_records[8]["end"] - 0.95, -15.5, "oxygen_catch_riser")

    # 4) Nostrils, 3x Heart & 250 BPM
    _add_sfx(_foley_deep_inhale(0.90), cues_map["nostril_t"] - 0.05, -10.0, "deep_inhale")
    heart_span = beat_records[11]["end"] - beat_records[10]["start"]
    _add_sfx(_foley_heartbeat_accel(heart_span, 130.0, 250.0), beat_records[10]["start"], -9.5, "heartbeat_130_250bpm")
    _add_sfx(cc0_chime, cues_map["heart_t"] + 0.05, -13.5, "stat_chime_3x", align_peak=True)
    _add_sfx(cc0_chime, beat_records[11]["start"] + 0.65, -13.5, "stat_chime_250bpm", align_peak=True)

    # 5) Overheat Trap, Thermal 105F & Stumble
    _add_sfx(_foley_heat_sizzle(0.95, crackle=True, seed=303), beat_records[12]["start"] + 0.30, -13.0, "muscle_crackle")
    _add_sfx(_foley_heat_sizzle(1.15, crackle=True, seed=304), cues_map["sizzle_t"] - 0.05, -11.0, "sweatless_heat_sizzle")
    thermal_span = beat_records[15]["end"] - beat_records[14]["start"]
    _add_sfx(_foley_thermal_shimmer(thermal_span), beat_records[14]["start"], -15.0, "thermal_shimmer")
    _add_sfx(cc0_chime, cues_map["overheat_t"], -13.0, "stat_chime_105f", align_peak=True)
    _add_sfx(cc0_boom_hit, cues_map["stumble_t"], -9.0, "stumble_buckle_thud", align_peak=True)

    # 6) Grass Collapse & Panting
    _add_sfx(_foley_dirt_skid(0.45, seed=401), cues_map["collapse_t"] - 0.05, -12.0, "grass_collapse_rustle")
    _add_sfx(cc0_pop_whoosh, beat_records[16]["start"], -15.0, "cut_pop_collapse")
    pant_span = beat_records[17]["end"] - cues_map["collapse_t"] - 0.15
    _add_sfx(_foley_panting(max(1.2, pant_span), hz=2.35), cues_map["collapse_t"] + 0.15, -11.5, "collapse_panting")

    # 7) Lions Crisis, Ear Pin, Scramble & Dawn Reveal
    _add_sfx(cc0_sub_drop, beat_records[18]["start"], -9.5, "lions_bass_drop")
    _add_sfx(_foley_lion_growl(1.60), cues_map["growl_t"] - 0.04, -8.5, "lion_growl")
    _add_sfx(cc0_latch, cues_map["ears_t"], -12.0, "ears_pin_snap", align_peak=True)
    _add_sfx(_foley_dirt_skid(0.50, seed=501), cues_map["flee_t"] - 0.08, -11.5, "scramble_grit")
    _add_sfx(_foley_gallop_sequence(1.25, stride_hz=4.0, rng_seed=502), cues_map["flee_t"], -11.0, "escape_gallop")
    _add_sfx(cc0_whoosh_rev, beat_records[21]["start"] - 0.12, -13.0, "reveal_whoosh")
    _add_sfx(cc0_chime, cues_map["punchline_t"] + 0.65, -12.0, "payoff_chime", align_peak=True)

    # Mood-shifting continuous musical score ducked ~-14 dB under narration
    t_tension = beat_records[12]["start"]
    t_reveal = beat_records[21]["start"]
    score_raw = _synth_dynamic_score(total_duration, t_tension=t_tension, t_reveal=t_reveal)
    score_ducked = sfx_engine._sidechain_duck(
        score_raw * _db(-14.5),
        vo_stereo,
        duck_db=-10.0,
        attack_ms=18.0,
        release_ms=220.0,
    )

    # Mix buses + clean two-pass linear FFmpeg loudnorm (-14.0 LUFS / -1.2 dBTP)
    raw_mix = sfx_engine._soft_clip(vo_stereo + score_ducked + sfx_bus, 1.06)
    with tempfile.TemporaryDirectory(prefix="animal_v2_") as td:
        tmp_mix = Path(td) / "raw_mix.wav"
        sfx_engine._write_wav_stereo(tmp_mix, raw_mix, sr=SR)
        stats1 = sfx_engine.measure_audio_stats(tmp_mix)
        ln = stats1.get("loudnorm_raw") or {}
        if all(ln.get(k) is not None for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")):
            af = (
                f"loudnorm=I=-14.0:TP=-1.2:LRA=8.0"
                f":measured_I={ln['input_i']}:measured_TP={ln['input_tp']}"
                f":measured_LRA={ln['input_lra']}:measured_thresh={ln['input_thresh']}"
                f":offset={ln['target_offset']}:linear=true:print_format=summary"
            )
        else:
            af = "loudnorm=I=-14.0:TP=-1.2:LRA=8.0"
        # Safety brickwall ceiling at -1.25 dBTP (0.866 linear) so TP is strictly <= -1.0 dBTP
        full_af = f"{af},alimiter=limit=0.86:level=disabled"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(tmp_mix), "-af", full_af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(mix_path)],
            check=True,
        )

    final_stats = sfx_engine.measure_audio_stats(mix_path)

    timeline = {
        "version": 2,
        "id": spec.get("id", "animal_01_cheetah_overheat"),
        "engine": chosen_engine,
        "voice": chosen_voice,
        "gemini_audition": gemini_note,
        "total_duration": total_duration,
        "beat_count": len(beat_records),
        "starts": starts,
        "ends": ends,
        "cues": cues_map,
        "beats": beat_records,
        "words": all_words,
        "sfx_events": sfx_events,
        "audio_stats": {
            "mix_wav": str(mix_path),
            "lufs": final_stats["lufs"],
            "true_peak_db": final_stats["true_peak_db"],
            "lra": final_stats["lra"],
            "rms_db": final_stats["rms_db"],
            "duration_s": final_stats["duration_s"],
            "sample_rate": SR,
            "channels": 2,
        },
    }
    timeline_path.write_text(json.dumps(timeline, indent=2) + "\n", encoding="utf-8")
    return timeline


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Cheetah v2 female VO, Whisper timeline, and -14 LUFS foley mix")
    ap.add_argument("--spec", type=Path, default=BASE / "out" / "animal_01_cheetah_overheat" / "spec_v2.json")
    ap.add_argument("--engine", default="auto", choices=["auto", "gemini", "kokoro"])
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--skip-tts", action="store_true")
    args = ap.parse_args()

    tl = build_audio_and_timeline(args.spec, engine=args.engine, voice=args.voice, skip_tts=args.skip_tts)
    print(json.dumps({
        "engine": tl["engine"],
        "voice": tl["voice"],
        "gemini_audition": tl["gemini_audition"],
        "beat_count": tl["beat_count"],
        "total_duration": tl["total_duration"],
        "words_count": len(tl["words"]),
        "cues": tl["cues"],
        "audio_stats": tl["audio_stats"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
