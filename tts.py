#!/usr/bin/env python3
"""Free Edge-TTS voiceover generator with exact WordBoundary timestamps."""

from __future__ import annotations

import asyncio
import json
import subprocess
import time
from pathlib import Path
from typing import Any

import edge_tts

FALLBACK_VOICES = [
    "en-US-AndrewMultilingualNeural",
    "en-US-BrianMultilingualNeural",
    "en-US-GuyNeural",
    "en-US-ChristopherNeural",
]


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


async def _synthesize_async(
    text: str,
    mp3_path: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "+4%",
) -> list[dict[str, Any]]:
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


def synthesize_beat(
    text: str,
    out_wav: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
    rate: str = "+4%",
) -> dict[str, Any]:
    """Generate 48kHz mono WAV and exact word timestamps for one beat."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_mp3 = out_wav.with_suffix(".tmp.mp3")
    candidates = [voice, voice, voice] + [v for v in FALLBACK_VOICES if v != voice]
    last_err: Exception | None = None
    words: list[dict[str, Any]] = []
    for attempt in range(len(candidates)):
        v = candidates[attempt]
        try:
            words = asyncio.run(_synthesize_async(text, tmp_mp3, voice=v, rate=rate))
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 1000:
                if v != voice:
                    print(f"[TTS] fallback voice used: {v}")
                break
        except Exception as e:
            last_err = e
            print(f"[TTS] attempt {attempt + 1} failed ({v}): {e}; retrying...")
            time.sleep(1.5 * (attempt + 1))
    else:
        raise RuntimeError(f"Edge-TTS failed after 4 attempts: {last_err}")
    time.sleep(0.35)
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
        "text": text,
        "wav": str(out_wav),
        "duration": round(dur, 4),
        "words": words,
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--voice", default="en-US-AndrewMultilingualNeural")
    ap.add_argument("--rate", default="+4%")
    ap.add_argument("--timings", type=Path, default=None)
    args = ap.parse_args()
    meta = synthesize_beat(args.text, args.out, voice=args.voice, rate=args.rate)
    if args.timings:
        args.timings.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps({"duration": meta["duration"], "words": len(meta["words"])}))
