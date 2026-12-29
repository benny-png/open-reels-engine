#!/usr/bin/env python3
"""Standalone Kokoro-ONNX worker executed inside Python 3.12 venv (.venv312).

Zero-cost, unlimited local CPU speech synthesis (Apache-2.0 Kokoro v1.0 int8).
Benchmark on 12-core CPU: intra_op_num_threads=4 -> RTF ~0.91 (faster than real time).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
import soundfile as sf
from kokoro_onnx import Kokoro

BASE = Path(__file__).resolve().parent
DEFAULT_MODEL = BASE / "assets" / "tts_models" / "kokoro-v1.0.int8.onnx"
DEFAULT_VOICES = BASE / "assets" / "tts_models" / "voices-v1.0.bin"

VOICE_PRESETS: dict[str, str] = {
    "storyteller": "am_michael",
    "dramatic": "am_fenrir",
    "witty": "am_puck",
    "explainer_f": "af_heart",
    "doc_uk": "bm_george",
    "calm_m": "am_liam",
    "deep_m": "am_onyx",
    "bright_f": "af_bella",
    "narrator_uk": "bm_fable",
}


def resolve_voice(voice: str) -> tuple[str, str]:
    v = VOICE_PRESETS.get(voice, voice)
    lang = "en-gb" if v.startswith(("bm_", "bf_")) else "en-us"
    return v, lang


def synthesize(
    text: str,
    out_wav: Path,
    voice: str = "am_michael",
    speed: float = 1.08,
    model_path: Path = DEFAULT_MODEL,
    voices_path: Path = DEFAULT_VOICES,
    threads: int = 4,
) -> dict:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    voice_id, lang = resolve_voice(voice)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = threads
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(
        str(model_path),
        sess_options=opts,
        providers=["CPUExecutionProvider"],
    )
    kokoro = Kokoro.from_session(sess, str(voices_path))
    samples, sr = kokoro.create(text, voice=voice_id, speed=float(speed), lang=lang)
    samples = np.asarray(samples, dtype=np.float32)
    # Trim leading/trailing dead air lightly (> -48dB) while keeping natural breaths
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak > 1e-4:
        thr = peak * 0.004
        idx = np.where(np.abs(samples) > thr)[0]
        if idx.size:
            pad = int(sr * 0.04)
            s0 = max(0, int(idx[0]) - pad)
            s1 = min(samples.size, int(idx[-1]) + pad)
            samples = samples[s0:s1]
    tmp_wav = out_wav.with_suffix(".kokoro24k.wav")
    sf.write(str(tmp_wav), samples, sr)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(tmp_wav),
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
    tmp_wav.unlink(missing_ok=True)
    dur = float(samples.size) / float(sr)
    return {
        "engine": "kokoro",
        "voice": voice_id,
        "lang": lang,
        "speed": float(speed),
        "wav": str(out_wav),
        "duration": round(dur, 4),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--voice", default="am_michael")
    ap.add_argument("--speed", type=float, default=1.08)
    ap.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    ap.add_argument("--voices", type=Path, default=DEFAULT_VOICES)
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()
    meta = synthesize(
        args.text,
        args.out,
        voice=args.voice,
        speed=args.speed,
        model_path=args.model,
        voices_path=args.voices,
        threads=args.threads,
    )
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    sys.exit(main())
