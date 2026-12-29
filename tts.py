#!/usr/bin/env python3
"""Unified $0 voiceover engine: Kokoro-ONNX (local CPU), Gemini TTS (optional Free Tier), Edge-TTS fallback.

Outputs 48kHz mono PCM WAV + exact word-level timestamps aligned to original script tokens.
"""

from __future__ import annotations

import asyncio
import base64
import difflib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
KOKORO_PY = BASE / ".venv312" / "bin" / "python"
KOKORO_WORKER = BASE / "kokoro_worker.py"
KOKORO_MODEL = BASE / "assets" / "tts_models" / "kokoro-v1.0.int8.onnx"
KOKORO_VOICES = BASE / "assets" / "tts_models" / "voices-v1.0.bin"

# Workshop key ONLY — never reference any other project's .env.
WORKSHOP_GEMINI_ENV = Path(
    "./.gemini.env"
)

EDGE_FALLBACK_VOICES = [
    "en-US-AndrewMultilingualNeural",
    "en-US-BrianMultilingualNeural",
    "en-US-AvaMultilingualNeural",
    "en-US-GuyNeural",
]

KOKORO_VOICE_MAP = {
    "storyteller": "am_michael",
    "dramatic": "am_fenrir",
    "witty": "am_puck",
    "explainer_f": "af_heart",
    "doc_uk": "bm_george",
    "en-US-AndrewMultilingualNeural": "am_michael",
    "en-US-BrianMultilingualNeural": "am_fenrir",
    "en-US-GuyNeural": "am_puck",
    "en-US-ChristopherNeural": "am_onyx",
    "en-US-AvaMultilingualNeural": "af_heart",
    "en-GB-RyanNeural": "bm_george",
}

GEMINI_VOICE_MAP = {
    "storyteller": "Charon",
    "dramatic": "Fenrir",
    "witty": "Puck",
    "explainer_f": "Kore",
    "doc_uk": "Orus",
    "am_michael": "Charon",
    "am_fenrir": "Fenrir",
    "am_puck": "Puck",
    "af_heart": "Kore",
    "bm_george": "Orus",
    "en-US-AndrewMultilingualNeural": "Charon",
    "en-US-BrianMultilingualNeural": "Fenrir",
    "en-US-GuyNeural": "Puck",
    "en-US-AvaMultilingualNeural": "Kore",
}

EDGE_VOICE_MAP = {
    "storyteller": "en-US-AndrewMultilingualNeural",
    "dramatic": "en-US-BrianMultilingualNeural",
    "witty": "en-US-AndrewMultilingualNeural",
    "explainer_f": "en-US-AvaMultilingualNeural",
    "doc_uk": "en-GB-RyanNeural",
    "am_michael": "en-US-AndrewMultilingualNeural",
    "am_fenrir": "en-US-BrianMultilingualNeural",
    "am_puck": "en-US-GuyNeural",
    "af_heart": "en-US-AvaMultilingualNeural",
    "bm_george": "en-GB-RyanNeural",
}

_WHISPER_CACHE: dict[str, Any] = {}


def ffprobe_duration(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(r.stdout.strip())


def _kokoro_available() -> bool:
    return (
        KOKORO_PY.exists()
        and KOKORO_WORKER.exists()
        and KOKORO_MODEL.exists()
        and KOKORO_VOICES.exists()
    )


def _parse_rate_to_speed(rate: str | float | None) -> float:
    if isinstance(rate, (int, float)):
        return max(0.75, min(1.45, float(rate)))
    if not rate:
        return 1.08
    m = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)\s*%\s*$", str(rate))
    if m:
        return max(0.75, min(1.45, 1.0 + float(m.group(1)) / 100.0))
    return 1.08


def _speed_to_edge_rate(speed: float | str | None) -> str:
    if isinstance(speed, str) and "%" in speed:
        return speed
    sp = _parse_rate_to_speed(speed)
    pct = int(round((sp - 1.0) * 100))
    return f"{pct:+d}%"


def _norm_tok(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _align_words_whisper(wav_48k: Path, script_text: str, duration: float) -> list[dict[str, Any]]:
    """Run local faster-whisper (stdlib wave -> float32 to avoid PyAV bugs on Py3.14)
    and snap recognized word times cleanly onto original script tokens."""
    orig_tokens = [t for t in script_text.split() if t.strip()]
    if not orig_tokens:
        return []
    try:
        import numpy as np
        from faster_whisper import WhisperModel

        if "model" not in _WHISPER_CACHE:
            _WHISPER_CACHE["model"] = WhisperModel("base.en", device="cpu", compute_type="int8")
        model = _WHISPER_CACHE["model"]
        tmp16 = wav_48k.with_suffix(".align16k.wav")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(wav_48k),
                "-ar",
                "16000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(tmp16),
            ],
            check=True,
        )
        with wave.open(str(tmp16), "rb") as w:
            audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        tmp16.unlink(missing_ok=True)
        segs, _ = model.transcribe(audio, word_timestamps=True, vad_filter=False)
        asr_words: list[tuple[str, float, float]] = []
        for s in segs:
            for wd in (s.words or []):
                tok = wd.word.strip()
                if tok:
                    asr_words.append((tok, float(wd.start), max(float(wd.end), float(wd.start) + 0.05)))
    except Exception as e:
        print(f"[TTS] whisper align fallback (linear): {e}")
        asr_words = []

    if not asr_words:
        step = max(0.08, duration / len(orig_tokens))
        return [
            {
                "text": tok,
                "start": round(i * step, 4),
                "end": round(min(duration, (i + 1) * step), 4),
            }
            for i, tok in enumerate(orig_tokens)
        ]

    # Map original script tokens -> ASR timestamps via SequenceMatcher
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
            span = max(0.06 * (i2 - i1), t1 - t0)
            for k in range(i2 - i1):
                a = t0 + span * k / (i2 - i1)
                b = t0 + span * (k + 1) / (i2 - i1)
                mapped[i1 + k] = (a, b)

    # Interpolate any remaining gaps smoothly between neighboring anchors
    out: list[dict[str, Any]] = []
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
        right = mapped[j][0] if j < n and mapped[j] is not None else duration
        if right <= left:
            right = min(duration, left + 0.08 * (j - i))
        seg = (right - left) / max(1, j - i)
        for k in range(i, j):
            mapped[k] = (left + seg * (k - i), left + seg * (k - i + 1))
        i = j

    prev_end = 0.0
    for tok, pair in zip(orig_tokens, mapped):
        assert pair is not None
        st = max(prev_end, min(duration, pair[0]))
        en = max(st + 0.04, min(duration, pair[1]))
        out.append({"text": tok, "start": round(st, 4), "end": round(en, 4)})
        prev_end = st  # monotonic non-decreasing starts
    # Clamp overlaps cleanly
    for idx in range(len(out) - 1):
        if out[idx]["end"] > out[idx + 1]["start"]:
            out[idx]["end"] = round(max(out[idx]["start"] + 0.03, out[idx + 1]["start"]), 4)
    return out


def _read_workshop_gemini_key() -> str | None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    if WORKSHOP_GEMINI_ENV.exists():
        for line in WORKSHOP_GEMINI_ENV.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GEMINI_API_KEY"):
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return None


def _synth_kokoro(text: str, out_wav: Path, voice: str, rate: str) -> dict[str, Any]:
    kv = KOKORO_VOICE_MAP.get(voice, voice)
    if not kv.startswith(("am_", "af_", "bm_", "bf_")):
        kv = "am_michael"
    # Default slightly brisk natural explainer pace (1.08x)
    speed = _parse_rate_to_speed(rate)
    if rate in ("+4%", "+0%"):
        speed = 1.08
    cmd = [
        str(KOKORO_PY),
        str(KOKORO_WORKER),
        "--text",
        text,
        "--out",
        str(out_wav),
        "--voice",
        kv,
        "--speed",
        f"{speed:.2f}",
        "--threads",
        "4",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, check=True)
    meta = json.loads(r.stdout.strip().splitlines()[-1])
    dur = ffprobe_duration(out_wav)
    words = _align_words_whisper(out_wav, text, dur)
    return {
        "engine": "kokoro",
        "voice": meta["voice"],
        "text": text,
        "wav": str(out_wav),
        "duration": round(dur, 4),
        "words": words,
    }


def _synth_gemini_tts(
    text: str,
    out_wav: Path,
    voice: str,
    style_prompt: str | None = None,
) -> dict[str, Any]:
    api_key = _read_workshop_gemini_key()
    if not api_key:
        raise RuntimeError("No GEMINI_API_KEY found in env or workshop env file")
    gv = GEMINI_VOICE_MAP.get(voice, "Charon")
    prompt = text
    if style_prompt:
        prompt = f"Say in this tone ({style_prompt}):\n{text}"
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash-preview-tts:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": gv}}
            },
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini TTS HTTP {e.code}") from e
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
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "s16le",
            "-ar",
            src_rate,
            "-ac",
            "1",
            "-i",
            str(tmp_pcm),
            "-ar",
            "48000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )
    tmp_pcm.unlink(missing_ok=True)
    dur = ffprobe_duration(out_wav)
    words = _align_words_whisper(out_wav, text, dur)
    return {
        "engine": "gemini_tts",
        "voice": gv,
        "text": text,
        "wav": str(out_wav),
        "duration": round(dur, 4),
        "words": words,
    }


async def _synthesize_edge_async(
    text: str,
    mp3_path: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "+4%",
) -> list[dict[str, Any]]:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words: list[dict[str, Any]] = []
    with mp3_path.open("wb") as audio_file:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                start = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                words.append(
                    {
                        "text": chunk["text"],
                        "start": round(start, 4),
                        "end": round(start + max(dur, 0.06), 4),
                    }
                )
    return words


def _synth_edge(text: str, out_wav: Path, voice: str, rate: str) -> dict[str, Any]:
    ev = EDGE_VOICE_MAP.get(voice, voice)
    if "Neural" not in ev:
        ev = "en-US-AndrewMultilingualNeural"
    er = _speed_to_edge_rate(rate)
    tmp_mp3 = out_wav.with_suffix(".tmp.mp3")
    candidates = [ev, ev, ev] + [v for v in EDGE_FALLBACK_VOICES if v != ev]
    last_err: Exception | None = None
    words: list[dict[str, Any]] = []
    used_voice = ev
    for attempt, v in enumerate(candidates):
        try:
            words = asyncio.run(_synthesize_edge_async(text, tmp_mp3, voice=v, rate=er))
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 1000:
                used_voice = v
                if v != ev:
                    print(f"[TTS] edge fallback voice used: {v}")
                break
        except Exception as e:
            last_err = e
            print(f"[TTS] edge attempt {attempt + 1} failed ({v}): {e}; retrying...")
            time.sleep(1.5 * (attempt + 1))
    else:
        raise RuntimeError(f"Edge-TTS failed after {len(candidates)} attempts: {last_err}")
    time.sleep(0.25)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(tmp_mp3),
            "-ar",
            "48000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )
    tmp_mp3.unlink(missing_ok=True)
    dur = ffprobe_duration(out_wav)
    return {
        "engine": "edge",
        "voice": used_voice,
        "text": text,
        "wav": str(out_wav),
        "duration": round(dur, 4),
        "words": words,
    }


def synthesize_beat(
    text: str,
    out_wav: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "+4%",
    engine: str = "auto",
    style_prompt: str | None = None,
) -> dict[str, Any]:
    """Generate 48kHz mono WAV and exact word timestamps for one beat."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    eng = (engine or "auto").lower()
    if eng == "auto":
        eng = os.environ.get("TTS_ENGINE", "").lower() or ("kokoro" if _kokoro_available() else "edge")

    chain: list[str]
    if eng == "gemini_tts":
        chain = ["gemini_tts"] + (["kokoro"] if _kokoro_available() else []) + ["edge"]
    elif eng == "kokoro":
        chain = (["kokoro"] if _kokoro_available() else []) + ["edge"]
    elif eng == "edge":
        chain = ["edge"]
    else:
        chain = (["kokoro"] if _kokoro_available() else []) + ["edge"]

    last_err: Exception | None = None
    for cand in chain:
        try:
            if cand == "gemini_tts":
                return _synth_gemini_tts(text, out_wav, voice, style_prompt=style_prompt)
            if cand == "kokoro":
                return _synth_kokoro(text, out_wav, voice, rate)
            return _synth_edge(text, out_wav, voice, rate)
        except Exception as e:
            last_err = e
            print(f"[TTS] engine '{cand}' failed ({e}); trying next fallback...")
    raise RuntimeError(f"All TTS engines failed: {last_err}")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--voice", default="storyteller")
    ap.add_argument("--rate", default="+8%")
    ap.add_argument("--engine", default="auto", choices=["auto", "kokoro", "gemini_tts", "edge"])
    ap.add_argument("--style-prompt", default=None)
    ap.add_argument("--timings", type=Path, default=None)
    args = ap.parse_args()
    meta = synthesize_beat(
        args.text,
        args.out,
        voice=args.voice,
        rate=args.rate,
        engine=args.engine,
        style_prompt=args.style_prompt,
    )
    if args.timings:
        args.timings.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "engine": meta["engine"],
                "voice": meta["voice"],
                "duration": meta["duration"],
                "words": len(meta["words"]),
            }
        )
    )
