#!/usr/bin/env python3
"""Full-Bleed Kinetic Editorial Motion Engine (v2) — ContentLab x Bruno x Apple Motion Craft.

Complete rebuild replacing the rejected v1 static PowerPoint box (0.86 motion diff,
3.6s caption lag, 5.4s rising sine drone tail, silent SFX pads, fake Math.sin bars):

  1. Voice & Exact Word Sync (`tts.py` v3 `synthesize_timeline`):
     - Gemini TTS (`gemini-2.5-flash-preview-tts`, Benny's workshop key ONLY) with per-beat
       emotion cues (`hook`, `explain`, `tension`, `payoff`, `cta`) + pronunciation map.
     - Single-pass `faster_whisper` alignment on the final tightened VO stem.
     - Asserts `align_method == "faster_whisper"` and `word_dur_std > 0.025s`.
     - Passes `tighten_dead_air=False` to `sfx_engine.py` v2 so captions stay ±20ms locked!
     - Strict tail lock: `duration = vo_duration + 0.70s` (clean fade to <-40 dB, zero dead tail).

  2. Real Live Audio Proof (`sfx_engine.py` v2):
     - Real CC0 `editorial_pulse` music bed with `-14.0 dB` RMS sidechain ducking.
     - Surgical `silence_windows` stop-downs right before the live SFX demo & payoff drop.
     - 22+ transient-aligned real studio & CC0 foley cues synced straight to Whisper word
       timestamps — including LIVE solo-audible `whoosh_flip`, `impact_boom_drop`, `bell_triumph`.
     - Exports 30fps real RMS + 8-band FFT JSON (`audio_rms.json`) driving EVERY visualizer
       bar, VU meter, waveform envelope, and radial pulse ring (ZERO fake Math.sin bars!).

  3. Full-Bleed 5-Scene 3D Kinetic Stage (1080×1920 @ 30fps, target median diff >= 3.5):
     - Scene 1 (Hook): 3D tilted `$30/mo` card slashed by crimson laser → 3D rotateY flip
       into brushed emerald-lime `$0 PRO STACK` with glass sheen & `FREE` stamp slam.
     - Scene 2 (Layer 1): Scrolling 40-file wall + 3D hardware sampler board, live 8-band
       FFT OLED screen, 3 chunky neo-brutalist pads (`WHOOSH` / `IMPACT` / `BELL`) physically
       depressing + shockwave rings EXACTLY as each real SFX fires live!
     - Scene 3 (Layer 2): Cascading 3D Freesound CC0 clip wall + animated cursor typing
       `"freesound cc0"` + spline-synced odometer (`0 → 591,899+`) + `CC0 SAFE ✓` stamp slam.
     - Scene 4 (Layer 3): Miniature DAW timeline with real audio RMS waveform, 4 SFX clips
       snapping to markers (`±4ms LOCKED`), racing `-24 → -14.0 LUFS` gauge on `riser_1s`.
     - Scene 5 (CTA): Stacked 3-layer summary + animated `Follow → Following ✓` + comment
       `"SFX"` → typing dots → `Repo Sent! ✓` DM bubble. Captions stay ON across ALL 5 scenes!
     - Multi-echo horizontal whip-pan blur (`filter: blur(22px)`) between all 5 scenes,
       damped `#cam` impact shake, white/lime `#flash`, 12fps procedural grain canvas,
       scrolling 3D perspective studio floor grid, 28 drifting bokeh motes, and ContentLab
       Figma/AE yellow-corner selection-box karaoke captions!

CLI & Python API remain 100% compatible:
  render_contentlab(spec, probe=False, out_dir=None)
  python engine_contentlab_motion.py --id clab_01_zero_dollar_sfx_stack [--probe] [--reuse-vo]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
NODE_BIN = Path("$HOME/.nvm/versions/node/v22.18.0/bin/node")
RENDER_MJS = ROOT / "render_webgl.mjs"
FONTS_SRC = ROOT / "assets" / "fonts"
OUT_ROOT = ROOT / "out"

sys.path.insert(0, str(ROOT))
from sfx_engine import master_reel_audio

FONT_FILES = (
    "ClashDisplay-Variable.ttf",
    "Satoshi-Variable.ttf",
    "InterTight.ttf",
    "JetBrainsMono-Variable.ttf",
)

# Upgraded, bug-free editorial script for clab_01_zero_dollar_sfx_stack
# (fixes v1's nonsense "next three repos" copy + adds crisp live SFX demo beat!).
CLAB01_V2_OVERRIDE: dict[str, Any] = {
    "id": "clab_01_zero_dollar_sfx_stack",
    "music_mood": "editorial_pulse",
    "accent": "#D9FF3F",
    "accent2": "#38BDF8",
    "cta_keyword": "SFX",
    "repo_label": "sfx_engine.py · MIT + CC0",
    "watermark": "@your_handle",
    "dm_reply_preview": "sfx_engine.py + 40 real SFX + CC0 setup",
    "caption_lines": [
        "Stop paying $30/mo for sound effects. This $0 Python stack hits harder.",
        "",
        "Layer 1: 40 real studio & CC0 foley files ready on disk (whoosh, impact, bell).",
        "Layer 2: Freesound CC0 — 591,000+ public-domain sounds, zero copyright strikes.",
        "Layer 3: NumPy peak sync + FFmpeg loudnorm locks hits within ±4ms at -14.0 LUFS.",
        "",
        "Comment SFX and I'll send the repo.",
        "#sounddesign #ffmpeg #motiongraphics #opensource #aiworkflow",
    ],
    "beats": [
        {
            "id": "hook",
            "emotion": "hook",
            "pause_after_s": 0.14,
            "style_prompt": "Brisk, punchy, confident US male tech creator speaking close to a studio mic at ~185 WPM. Sharp energetic hook, warm crisp articulation, zero dragging or shouting.",
            "kicker_top": "STOP PAYING",
            "kicker_accent": "$30/MO FOR SFX",
            "voiceover": "Stop paying thirty bucks a month for sound effects. This zero-dollar stack hits harder.",
        },
        {
            "id": "layer1",
            "emotion": "explain",
            "pause_after_s": 0.68,
            "style_prompt": "Brisk, upbeat, crisp US male tech creator (~185 WPM) speaking close to a studio mic. Clear rhythmic cadence, short crisp beat after each word: whoosh, impact, bell. Never slow or whispery.",
            "kicker_top": "LAYER 01 · FOLEY",
            "kicker_accent": "40 REAL SOUNDS",
            "voiceover": "Layer one: forty real studio and CC0 foley files ready on disk. Listen — whoosh... impact... bell.",
        },
        {
            "id": "layer2",
            "emotion": "explain",
            "pause_after_s": 0.16,
            "style_prompt": "Brisk, energetic, conversational US male tech creator (~185 WPM) close to a studio mic. Full confident normal speaking volume — NEVER whisper. Clear crisp pronunciation of 'copyright strikes' and 'CC0'.",
            "kicker_top": "LAYER 02 · SEARCH",
            "kicker_accent": "591K+ CC0 CLIPS",
            "voiceover": "Layer two: Freesound CC0 — over five hundred thousand public-domain sounds, zero copyright strikes.",
        },
        {
            "id": "layer3",
            "emotion": "explain",
            "pause_after_s": 0.16,
            "style_prompt": "Brisk, precise, confident US male tech creator (~185 WPM) close to a studio mic. Crisp technical authority, normal conversational energy, zero robotic monotone.",
            "kicker_top": "LAYER 03 · MASTER",
            "kicker_accent": "-14.0 LUFS LOCK",
            "voiceover": "Layer three: NumPy sync plus FFmpeg mastering locks every hit within four milliseconds at minus fourteen LUFS.",
        },
        {
            "id": "cta",
            "emotion": "cta",
            "pause_after_s": 0.0,
            "style_prompt": "Warm, brisk, direct US male tech creator (~185 WPM) close to a studio mic. Confident payoff smile and crisp quick sign-off.",
            "kicker_top": "GET THE REPO",
            "kicker_accent": 'COMMENT "SFX"',
            "voiceover": "Same loudness as pro studios, zero dollars spent. Comment SFX and I'll send the repo.",
        },
    ],
}

# Real filenames on disk shown scrolling in Scene 2's depth wall
REAL_SFX_CATALOG = [
    "whoosh_appear_flip_quick.mp3",
    "impact_boom_drop_strong.mp3",
    "bell_triumph.mp3",
    "whoosh_move_zoom_in.mp3",
    "impact_bass_808_medium.mp3",
    "type_key.mp3",
    "camera_shutter.mp3",
    "riser_1s_strong.mp3",
    "paper_book_pages_flip.mp3",
    "wood_thud.mp3",
    "ui_click_snap_firm.mp3",
    "boing_pop.mp3",
    "hammer_wood.mp3",
    "metal_clank.mp3",
    "footstep_wood.mp3",
    "pencil_scratch.mp3",
    "whoosh_appear_burst.mp3",
    "impact_bass_sub_drop.mp3",
    "error_buzz.mp3",
    "faller_1s_strong.mp3",
    "confirmation_001.ogg",
    "tick_001.ogg",
    "ui_click_mouse_firm.mp3",
    "light-pop-whoosh.mp3",
]


def _resolve_node() -> str:
    return str(NODE_BIN) if NODE_BIN.exists() else (shutil.which("node") or "node")


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def _find_word_time(
    words: list[dict[str, Any]],
    needle: str,
    *,
    t_min: float = 0.0,
    t_max: float = 1e9,
    edge: str = "start",
    default: float | None = None,
) -> float:
    n = _norm(needle)
    for w in words:
        st = float(w["start"])
        if st < t_min or st > t_max:
            continue
        if n and (n == _norm(w["text"]) or n in _norm(w["text"])):
            return float(w["end"] if edge == "end" else w["start"])
    if default is not None:
        return default
    return t_min


def _word_dur_std(words: list[dict[str, Any]]) -> float:
    if len(words) < 2:
        return 0.0
    durs = [max(0.0, float(w["end"]) - float(w["start"])) for w in words]
    mean = sum(durs) / len(durs)
    return float((sum((d - mean) ** 2 for d in durs) / len(durs)) ** 0.5)


def _apply_v2_spec_defaults(spec: dict[str, Any]) -> dict[str, Any]:
    out = dict(spec)
    if str(out.get("id") or "") == "clab_01_zero_dollar_sfx_stack":
        for k, v in CLAB01_V2_OVERRIDE.items():
            out[k] = v
    else:
        # Generic typo safeguard for any other queue spec
        beats = []
        for b in (out.get("beats") or []):
            nb = dict(b)
            vo = str(nb.get("voiceover") or nb.get("text") or "")
            vo = vo.replace("next three repos hit studio loudness", "next three reels hit studio loudness")
            nb["voiceover"] = vo
            beats.append(nb)
        out["beats"] = beats
    return out


def _build_probe_timings(spec: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], float]:
    """Deterministic speech-paced timings strictly for fast `--probe` layout checks."""
    raw_beats = spec.get("beats") or []
    beats: list[dict[str, Any]] = []
    all_words: list[dict[str, Any]] = []
    clock = 0.0
    for idx, b in enumerate(raw_beats):
        txt = str(b.get("voiceover") or b.get("text") or "").strip()
        toks = txt.split()
        # Slightly varied lengths (avoid linear look in probe)
        durs = [0.16 + 0.028 * min(8, len(_norm(t))) + (0.09 if t.endswith((".", "!", "?", "—", ":")) else 0.0) for t in toks]
        bd = sum(durs) if durs else 3.0
        st = clock
        bw: list[dict[str, Any]] = []
        cur = st
        for tk, d in zip(toks, durs):
            wobj = {"text": tk, "start": round(cur, 4), "end": round(cur + d, 4), "beat": idx}
            bw.append(wobj)
            all_words.append(wobj)
            cur += d
        pause = float(b.get("pause_after_s", 0.18 if idx < len(raw_beats) - 1 else 0.0))
        beats.append({
            "idx": idx,
            "id": b.get("id", f"b{idx+1}"),
            "emotion": b.get("emotion", "explain"),
            "kicker_top": str(b.get("kicker_top") or b.get("tag") or f"STEP {idx+1}").upper(),
            "kicker_accent": str(b.get("kicker_accent") or b.get("callout") or "").upper(),
            "voiceover": txt,
            "start": round(st, 4),
            "end": round(st + bd, 4),
            "scene_start": round(st if idx == 0 else st - 0.08, 4),
            "scene_end": round(st + bd + (pause if idx < len(raw_beats) - 1 else 0.70), 4),
            "words": bw,
        })
        clock = st + bd + (pause if idx < len(raw_beats) - 1 else 0.0)
    if beats:
        for i in range(1, len(beats)):
            beats[i]["scene_start"] = beats[i - 1]["scene_end"]
        beats[-1]["scene_end"] = round(clock + 0.70, 3)
    return beats, all_words, round(clock + 0.70, 3)


def _splice_demo_breaths(vo_wav: Path, out_wav: Path, words_pre: list[dict[str, Any]], b1_start: float, b1_end: float) -> bool:
    """Ensure clean solo breathing space (~0.32s) after `whoosh`, `impact`, `bell` in Layer 1.

    Splices silence cleanly at the lowest-energy valley RIGHT after each demo word BEFORE
    the final single-pass `faster_whisper` alignment runs!
    """
    import numpy as np
    import wave

    targets = []
    for key, gap_s in (("whoosh", 0.36), ("impact", 0.42), ("bell", 0.62)):
        t_end = _find_word_time(words_pre, key, t_min=b1_start, t_max=b1_end + 0.25, edge="end", default=-1.0)
        if t_end > 0:
            targets.append((key, t_end, gap_s))
    if len(targets) < 3:
        return False

    with wave.open(str(vo_wav), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw != 2 or nch != 1:
        return False
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32)

    # Check if there is already plenty of quiet breath after each target word
    inserts: list[tuple[int, int]] = []
    for key, t_end, want_gap in targets:
        lo = max(0, int((t_end - 0.02) * sr))
        hi = min(len(pcm), int((t_end + 0.22) * sr))
        if hi <= lo + int(0.02 * sr):
            continue
        seg = np.abs(pcm[lo:hi])
        win = max(1, int(0.015 * sr))
        env = np.convolve(seg, np.ones(win) / win, mode="same")
        # Quiet region count below ~-36 dBFS (520 / 32768)
        quiet_s = float(np.sum(env < 520.0)) / sr
        need = want_gap - quiet_s
        if need > 0.08:
            # Cut at the quietest valley right after word end
            v_lo = max(0, int((t_end - 0.01) * sr))
            v_hi = min(len(pcm), int((t_end + 0.14) * sr))
            v_seg = np.abs(pcm[v_lo:v_hi])
            v_env = np.convolve(v_seg, np.ones(win) / win, mode="same")
            cut_i = v_lo + int(np.argmin(v_env))
            inserts.append((cut_i, int(round(need * sr))))

    if not inserts:
        return False

    inserts.sort(key=lambda x: x[0])
    chunks: list[np.ndarray] = []
    prev = 0
    fade = min(int(0.008 * sr), 240)
    for cut_i, pad_n in inserts:
        part = pcm[prev:cut_i].copy()
        if len(part) > fade:
            part[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        chunks.append(part)
        chunks.append(np.zeros(pad_n, dtype=np.float32))
        prev = cut_i
    tail = pcm[prev:].copy()
    if len(tail) > fade:
        tail[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    chunks.append(tail)

    merged = np.clip(np.concatenate(chunks), -32768, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(merged.tobytes())
    return True


def _synthesize_vo_v2(
    spec: dict[str, Any],
    work_dir: Path,
    reuse_vo: bool = False,
) -> tuple[Path, list[dict[str, Any]], list[dict[str, Any]], float, dict[str, Any], list[Path]]:
    """Run `tts.py` v3 `synthesize_timeline()` with strict single-pass faster_whisper lock."""
    from tts import _align_words_whisper_meta, ffprobe_duration, synthesize_timeline

    raw_beats = spec.get("beats") or []
    vo_wav = work_dir / "_vo_master.wav"
    meta_path = work_dir / "_vo_meta.json"
    temp_files: list[Path] = []

    if reuse_vo and vo_wav.exists() and meta_path.exists():
        tl = json.loads(meta_path.read_text(encoding="utf-8"))
        print(f"[CLAB v2] Reusing cached VO: {vo_wav} ({tl['duration']:.2f}s, {tl['engine']}/{tl['voice']})")
    else:
        tts_beats = []
        for b in raw_beats:
            txt = str(b.get("voiceover") or b.get("text") or "").strip()
            if not txt:
                continue
            tts_beats.append({
                "text": txt,
                "emotion": str(b.get("emotion") or "explain"),
                "pause_after_s": float(b.get("pause_after_s", 0.20)),
                "style_prompt": b.get("style_prompt"),
            })
        tl = synthesize_timeline(
            tts_beats,
            vo_wav,
            voice=str(spec.get("voice") or "witty"),
            rate=str(spec.get("rate") or "+10%"),
            engine=str(spec.get("tts_engine") or "gemini_tts"),
            default_pause_s=0.16,
            polish=True,
        )
        # Enforce uniform narrator voice (never mix Gemini Puck + Kokoro mid-reel on a timeout!)
        engines_set = {str(b.get("engine") or "") for b in tl["beats"]}
        if len(engines_set) > 1 and "gemini_tts" in engines_set:
            print(f"[CLAB v2] Mixed TTS engines detected ({engines_set}) — re-fetching timed-out beats via Gemini TTS for uniform voice!")
            from tts import _concat_wavs_with_pauses, _synth_gemini_tts
            import tempfile
            with tempfile.TemporaryDirectory(prefix="clab_fixvo_") as td:
                parts: list[tuple[Path, float]] = []
                for idx, br in enumerate(tl["beats"]):
                    bw = Path(td) / f"b_{idx:02d}.wav"
                    target_emo = str(br.get("emotion") or "explain")
                    target_style = tts_beats[idx].get("style_prompt") if idx < len(tts_beats) else None
                    # Synthesize cleanly with up to 2 retries on transient timeout
                    ok = False
                    for attempt in range(3):
                        try:
                            meta = _synth_gemini_tts(
                                br["text"], bw, voice=str(spec.get("voice") or "witty"),
                                style_prompt=target_style, emotion=target_emo, polish=True, align=False,
                            )
                            br["engine"] = meta["engine"]
                            br["voice"] = meta["voice"]
                            br["duration"] = meta["duration"]
                            ok = True
                            break
                        except Exception as err:
                            print(f"[CLAB v2] Beat {idx} Gemini retry {attempt + 1} failed: {err}")
                    if not ok:
                        raise RuntimeError(f"Uniform Gemini TTS failed on beat {idx}; refusing mixed voices.")
                    parts.append((bw, float(br.get("pause_after_s", 0.16))))
                _concat_wavs_with_pauses(parts, vo_wav)
            tl["engine"] = "gemini_tts"
            tl["duration"] = round(ffprobe_duration(vo_wav), 4)
            full_disp = " ".join(b["text"] for b in tl["beats"])
            words_u, am_u, wstd_u = _align_words_whisper_meta(vo_wav, full_disp, float(tl["duration"]))
            tl["words"], tl["align_method"], tl["word_dur_std"] = words_u, am_u, wstd_u
            for br in tl["beats"]:
                wi0, wi1 = int(br["word_start_idx"]), int(br["word_end_idx"])
                if 0 <= wi0 < wi1 <= len(words_u):
                    br["start"] = round(float(words_u[wi0]["start"]), 4)
                    br["end"] = round(float(words_u[wi1 - 1]["end"]), 4)
                    br["duration"] = round(br["end"] - br["start"], 4)

        # Keep creator pace snappy (~26–30s total) via clean pitch-preserving atempo BEFORE Whisper!
        cur_dur = float(tl["duration"])
        target_max_vo = float(spec.get("target_max_vo_s") or 30.8)
        did_tempo = False
        if cur_dur > target_max_vo:
            tempo = min(1.18, round(cur_dur / (target_max_vo - 0.6), 3))
            if tempo >= 1.03:
                tmp_fast = vo_wav.with_suffix(".fast.wav")
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-i", str(vo_wav), "-af", f"atempo={tempo:.3f}", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(tmp_fast)],
                    check=True,
                )
                tmp_fast.replace(vo_wav)
                did_tempo = True
                print(f"[CLAB v2] Applied crisp creator pace atempo={tempo:.3f} ({cur_dur:.2f}s -> {ffprobe_duration(vo_wav):.2f}s)")

        # Re-align words if tempo changed so demo-breath slicer sees exact timestamps
        if did_tempo:
            full_disp = " ".join(b["text"] for b in tl["beats"])
            nd = ffprobe_duration(vo_wav)
            wn, am, ws = _align_words_whisper_meta(vo_wav, full_disp, nd)
            tl["duration"], tl["words"], tl["align_method"], tl["word_dur_std"] = round(nd, 4), wn, am, ws
            for br in tl["beats"]:
                wi0, wi1 = int(br["word_start_idx"]), int(br["word_end_idx"])
                if 0 <= wi0 < wi1 <= len(wn):
                    br["start"] = round(float(wn[wi0]["start"]), 4)
                    br["end"] = round(float(wn[wi1 - 1]["end"]), 4)
                    br["duration"] = round(br["end"] - br["start"], 4)

        # If Layer 1 says "whoosh... impact... bell." too tightly, open crisp solo breaths
        # and re-run single-pass faster_whisper ONCE on the final WAV!
        if len(tl["beats"]) >= 2:
            b1 = tl["beats"][1]
            spliced = _splice_demo_breaths(vo_wav, vo_wav, tl["words"], float(b1["start"]), float(b1["end"]))
            if spliced:
                full_disp = " ".join(b["text"] for b in tl["beats"])
                new_dur = ffprobe_duration(vo_wav)
                words_new, am, wstd = _align_words_whisper_meta(vo_wav, full_disp, new_dur)
                tl["duration"] = round(new_dur, 4)
                tl["words"] = words_new
                tl["align_method"] = am
                tl["word_dur_std"] = wstd
                for br in tl["beats"]:
                    wi0 = int(br["word_start_idx"])
                    wi1 = int(br["word_end_idx"])
                    if 0 <= wi0 < wi1 <= len(words_new):
                        br["start"] = round(float(words_new[wi0]["start"]), 4)
                        br["end"] = round(float(words_new[wi1 - 1]["end"]), 4)
                        br["duration"] = round(br["end"] - br["start"], 4)
                print(f"[CLAB v2] Opened solo SFX demo breaths -> dur={new_dur:.2f}s, align={am}, std={wstd:.4f}s")
        meta_path.write_text(json.dumps(tl, indent=2), encoding="utf-8")

    # HARD QA GATES (zero silent linear-fallback!)
    align_method = str(tl.get("align_method") or "")
    word_dur_std = float(tl.get("word_dur_std") or _word_dur_std(tl.get("words") or []))
    if align_method != "faster_whisper":
        raise RuntimeError(f"Alignment gate FAILED: align_method={align_method!r} (expected 'faster_whisper')")
    if word_dur_std <= 0.025:
        raise RuntimeError(f"Alignment gate FAILED: word_dur_std={word_dur_std:.4f}s (<=0.025s looks linear!)")

    vo_dur = float(tl["duration"])
    total_dur = round(vo_dur + 0.70, 3)

    # Map beat metadata + word slices cleanly using exact word_start_idx/word_end_idx
    all_words_raw = tl["words"]
    all_words: list[dict[str, Any]] = []
    aligned_beats: list[dict[str, Any]] = []
    tl_beats = tl["beats"]
    for idx, br in enumerate(tl_beats):
        sb = raw_beats[idx] if idx < len(raw_beats) else {}
        wi0 = int(br.get("word_start_idx", 0))
        wi1 = int(br.get("word_end_idx", len(all_words_raw)))
        bw = []
        for w in all_words_raw[wi0:wi1]:
            wobj = {"text": w["text"], "start": round(float(w["start"]), 4), "end": round(float(w["end"]), 4), "beat": idx}
            bw.append(wobj)
            all_words.append(wobj)
        st = float(bw[0]["start"]) if bw else float(br["start"])
        en = float(bw[-1]["end"]) if bw else float(br["end"])
        aligned_beats.append({
            "idx": idx,
            "id": sb.get("id", f"b{idx+1}"),
            "emotion": br.get("emotion") or sb.get("emotion") or "explain",
            "kicker_top": str(sb.get("kicker_top") or sb.get("tag") or f"STEP {idx+1}").upper(),
            "kicker_accent": str(sb.get("kicker_accent") or sb.get("callout") or "").upper(),
            "voiceover": br["text"],
            "start": round(st, 4),
            "end": round(en, 4),
            "scene_end": 0.0,  # filled next
            "words": bw,
        })

    # Scene visual boundaries sit midway through inter-beat pauses, EXCEPT B1->B2 holds
    # >= 0.56s after "bell." so the lime DING! pad flash & ring-out play visibly before whip-pan!
    for idx in range(len(aligned_beats)):
        if idx == 0:
            aligned_beats[idx]["scene_start"] = 0.0
        else:
            prev_en = aligned_beats[idx - 1]["end"]
            cur_st = aligned_beats[idx]["start"]
            frac = 0.86 if idx == 2 else 0.45
            mid = round(prev_en + (cur_st - prev_en) * frac, 4)
            aligned_beats[idx]["scene_start"] = mid
            aligned_beats[idx - 1]["scene_end"] = mid
    if aligned_beats:
        aligned_beats[-1]["scene_end"] = total_dur

    temp_files = [vo_wav, meta_path]
    meta_summary = {
        "engine": tl.get("engine"),
        "voice": tl.get("voice"),
        "vo_duration": round(vo_dur, 4),
        "align_method": align_method,
        "word_dur_std": round(word_dur_std, 4),
        "word_count": len(all_words),
    }
    return vo_wav, aligned_beats, all_words, total_dur, meta_summary, temp_files


def _build_timeline_events_and_cues(
    beats: list[dict[str, Any]],
    all_words: list[dict[str, Any]],
    total_dur: float,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[tuple[float, float, float]]]:
    """Compute exact word-synced animation triggers, 22+ real SFX cues, and silence vacuums."""
    b = lambda i: beats[min(i, len(beats) - 1)]
    b0, b1, b2, b3, b4 = b(0), b(1), b(2), b(3), b(4)

    # --- Scene 1: Hook ---
    t_slash = _find_word_time(all_words, "thirty", t_min=b0["scene_start"], t_max=b0["scene_end"], default=b0["start"] + 0.55)
    t_zero_flip = _find_word_time(all_words, "zero", t_min=t_slash + 0.2, t_max=b0["scene_end"], default=b0["start"] + 2.35)
    t_free_stamp = _find_word_time(all_words, "stack", t_min=t_zero_flip, t_max=b0["scene_end"], default=t_zero_flip + 0.55)

    # --- Scene 2: Layer 1 (LIVE SFX PADS!) ---
    t_listen = _find_word_time(all_words, "listen", t_min=b1["scene_start"], t_max=b1["scene_end"], default=b1["start"] + 2.6)
    t_whoosh_w = _find_word_time(all_words, "whoosh", t_min=b1["scene_start"], t_max=b1["scene_end"], edge="end", default=t_listen + 0.65)
    t_impact_w = _find_word_time(all_words, "impact", t_min=t_whoosh_w - 0.1, t_max=b1["scene_end"], edge="end", default=t_whoosh_w + 0.85)
    t_bell_w = _find_word_time(all_words, "bell", t_min=t_impact_w - 0.1, t_max=b1["scene_end"], edge="end", default=t_impact_w + 0.85)
    # Trigger each real live SFX demo cleanly right after the spoken cue word (~+0.05s)
    t_pad_whoosh = round(min(b1["scene_end"] - 1.35, t_whoosh_w + 0.05), 3)
    t_pad_impact = round(min(b1["scene_end"] - 0.92, max(t_pad_whoosh + 0.46, t_impact_w + 0.05)), 3)
    t_pad_bell = round(min(b1["scene_end"] - 0.56, max(t_pad_impact + 0.48, t_bell_w + 0.04)), 3)

    # --- Scene 3: Layer 2 (Freesound CC0 Funnel) ---
    t_fs_start = b2["scene_start"]
    t_type_start = round(t_fs_start + 0.30, 3)
    t_odo_start = _find_word_time(all_words, "five", t_min=t_fs_start, t_max=b2["scene_end"], default=t_fs_start + 2.0)
    t_odo_end = _find_word_time(all_words, "sounds", t_min=t_odo_start, t_max=b2["scene_end"], edge="end", default=t_odo_start + 1.5)
    t_cc0_stamp = _find_word_time(all_words, "strikes", t_min=t_odo_start, t_max=b2["scene_end"], default=b2["end"] - 0.35)

    # --- Scene 4: Layer 3 (DAW Sync + -14.0 LUFS Master) ---
    t_l3 = b3["scene_start"]
    t_snap_base = round(t_l3 + 0.42, 3)
    t_lufs_lock = _find_word_time(all_words, "fourteen", t_min=t_l3, t_max=b3["scene_end"], default=b3["end"] - 0.55)
    if t_lufs_lock < t_l3 + 1.6:
        t_lufs_lock = round(b3["end"] - 0.45, 3)
    t_riser_peak = round(max(t_l3 + 1.2, t_lufs_lock - 0.16), 3)

    # --- Scene 5: CTA DM Funnel ---
    t_cta = b4["scene_start"]
    t_comment_w = _find_word_time(all_words, "comment", t_min=t_cta, t_max=b4["scene_end"], default=b4["start"] + 2.2)
    t_sfx_kw = _find_word_time(all_words, "sfx", t_min=t_comment_w, t_max=b4["scene_end"], default=t_comment_w + 0.35)
    t_dm_sent = _find_word_time(all_words, "repo", t_min=t_sfx_kw, t_max=b4["scene_end"], default=b4["end"] - 0.30)

    events = {
        "hook": {
            "slash": round(t_slash, 3),
            "flip": round(t_zero_flip, 3),
            "stamp": round(t_free_stamp, 3),
        },
        "layer1": {
            "listen": round(t_listen, 3),
            "pad_whoosh": t_pad_whoosh,
            "pad_impact": t_pad_impact,
            "pad_bell": t_pad_bell,
        },
        "layer2": {
            "type_start": t_type_start,
            "type_dur": 1.05,
            "filter_1": round(t_type_start + 1.15, 3),
            "filter_2": round(t_type_start + 1.48, 3),
            "odo_start": round(t_odo_start, 3),
            "odo_end": round(max(t_odo_start + 0.9, t_odo_end), 3),
            "stamp": round(t_cc0_stamp, 3),
        },
        "layer3": {
            "snaps": [round(t_snap_base + i * 0.28, 3) for i in range(4)],
            "riser_start": round(max(t_l3 + 0.95, t_lufs_lock - 1.10), 3),
            "lufs_lock": round(t_lufs_lock, 3),
        },
        "cta": {
            "follow_click": round(t_cta + 0.62, 3),
            "comment_type": round(t_comment_w, 3),
            "typing_dots": round(min(t_dm_sent - 0.25, t_sfx_kw + 0.24), 3),
            "dm_sent": round(t_dm_sent, 3),
        },
        "shakes": [
            {"t": round(t_slash, 3), "amp": 18},
            {"t": round(t_zero_flip + 0.14, 3), "amp": 14},
            {"t": round(t_free_stamp, 3), "amp": 11},
            {"t": t_pad_impact, "amp": 22},
            {"t": round(t_cc0_stamp, 3), "amp": 16},
            {"t": round(t_lufs_lock, 3), "amp": 15},
        ],
        "flashes": [
            {"t": round(t_slash, 3), "color": "#FF3B5C", "alpha": 0.34},
            {"t": round(t_zero_flip + 0.12, 3), "color": "#D9FF3F", "alpha": 0.38},
            {"t": t_pad_impact, "color": "#FFFFFF", "alpha": 0.32},
            {"t": round(t_cc0_stamp, 3), "color": "#22C55E", "alpha": 0.26},
            {"t": round(t_lufs_lock, 3), "color": "#D9FF3F", "alpha": 0.34},
        ],
    }

    # --- 24 Tight Real Studio & CC0 SFX Cues (peak-aligned by sfx_engine.py v2!) ---
    cues: list[dict[str, Any]] = [
        # Scene 1: Hook
        {"type": "whoosh_zoom", "t": 0.10, "event": "hook_intro_whoosh", "gain_db": -12.0, "pan": -0.20},
        {"type": "error_buzz", "t": round(t_slash, 3), "event": "slash_buzz", "gain_db": -10.5, "pan": 0.15},
        {"type": "whoosh_flip", "t": round(t_zero_flip, 3), "event": "price_card_flip", "gain_db": -9.5, "pan": -0.15},
        {"type": "impact_boom_hit", "t": round(t_zero_flip + 0.16, 3), "event": "zero_stack_land", "gain_db": -7.5},
        {"type": "stamp", "t": round(t_free_stamp, 3), "event": "free_stamp_slam", "gain_db": -8.5, "pan": 0.12},
        # Whip 1 -> 2
        {"type": "whoosh_burst", "t": round(b1["scene_start"], 3), "event": "whip_s1_s2", "gain_db": -10.0, "pan": 0.25},
        # Scene 2: LIVE REAL SFX DEMOS! (Prominent & crisp over ducked/vacuumed music!)
        {"type": "click_snap", "t": round(b1["scene_start"] + 0.48, 3), "event": "board_lock", "gain_db": -12.5},
        {"type": "whoosh_flip", "t": t_pad_whoosh, "event": "live_demo_whoosh", "gain_db": -4.2, "pan": -0.22},
        {"type": "impact_boom_drop", "t": t_pad_impact, "event": "live_demo_impact", "gain_db": -3.2, "pan": 0.0},
        {"type": "bell_triumph", "t": t_pad_bell, "event": "live_demo_bell", "gain_db": -4.5, "pan": 0.22},
        # Whip 2 -> 3
        {"type": "whoosh_zoom", "t": round(b2["scene_start"], 3), "event": "whip_s2_s3", "gain_db": -10.5, "pan": -0.22},
        # Scene 3: Freesound search typing + filter clicks + odometer ticks + CC0 stamp
        {"type": "type_key", "t": round(t_type_start + 0.05, 3), "event": "type_1", "gain_db": -13.0, "pan": -0.10},
        {"type": "type_key", "t": round(t_type_start + 0.28, 3), "event": "type_2", "gain_db": -13.0, "pan": 0.05},
        {"type": "type_key", "t": round(t_type_start + 0.51, 3), "event": "type_3", "gain_db": -13.2, "pan": -0.05},
        {"type": "type_key", "t": round(t_type_start + 0.78, 3), "event": "type_4", "gain_db": -13.0, "pan": 0.10},
        {"type": "click_snap", "t": round(t_type_start + 1.15, 3), "event": "filter_freesound", "gain_db": -11.5},
        {"type": "click_snap", "t": round(t_type_start + 1.48, 3), "event": "filter_cc0", "gain_db": -11.0},
        {"type": "tick", "t": round(t_odo_start + 0.18, 3), "event": "odo_tick_1", "gain_db": -15.0},
        {"type": "tick", "t": round(t_odo_start + 0.52, 3), "event": "odo_tick_2", "gain_db": -14.8},
        {"type": "tick", "t": round(t_odo_start + 0.86, 3), "event": "odo_tick_3", "gain_db": -14.5},
        {"type": "stamp", "t": round(t_cc0_stamp, 3), "event": "cc0_safe_stamp", "gain_db": -7.5, "pan": 0.12},
        # Whip 3 -> 4
        {"type": "swish", "t": round(b3["scene_start"], 3), "event": "whip_s3_s4", "gain_db": -11.0, "pan": 0.20},
        # Scene 4: 4 clip snaps + riser into -14.0 LUFS slam!
        {"type": "tick", "t": round(t_snap_base, 3), "event": "clip_snap_1", "gain_db": -13.0, "pan": -0.25},
        {"type": "tick", "t": round(t_snap_base + 0.28, 3), "event": "clip_snap_2", "gain_db": -13.0, "pan": -0.08},
        {"type": "tick", "t": round(t_snap_base + 0.56, 3), "event": "clip_snap_3", "gain_db": -13.0, "pan": 0.08},
        {"type": "click_latch", "t": round(t_snap_base + 0.84, 3), "event": "clip_snap_4", "gain_db": -11.5, "pan": 0.22},
        {"type": "riser_1s", "t": t_riser_peak, "event": "lufs_riser", "gain_db": -13.5},
        {"type": "impact_boom_drop", "t": round(t_lufs_lock, 3), "event": "lufs_lock_slam", "gain_db": -6.5},
        # Whip 4 -> 5
        {"type": "whoosh_flip", "t": round(b4["scene_start"], 3), "event": "whip_s4_s5", "gain_db": -10.5, "pan": -0.20},
        # Scene 5: Follow click + Comment bubble + DM arrive chime!
        {"type": "click_mouse", "t": round(t_cta + 0.62, 3), "event": "follow_click", "gain_db": -12.0},
        {"type": "boing_pop", "t": round(t_sfx_kw, 3), "event": "comment_pop", "gain_db": -11.5},
        {"type": "chime", "t": round(min(total_dur - 0.55, t_dm_sent), 3), "event": "dm_sent_chime", "gain_db": -9.5},
    ]

    # Drop any cue falling outside valid range & prevent tight double-peaks confusing avsync
    cues = [c for c in cues if 0.03 <= float(c["t"]) <= total_dur - 0.25]
    cues.sort(key=lambda x: float(x["t"]))

    # Surgical silence vacuums (music drops -30 dB for dramatic air like llm_top & bruno_sound!)
    silence_windows: list[tuple[float, float, float]] = [
        (round(max(0.0, t_zero_flip - 0.28), 3), round(t_zero_flip - 0.02, 3), -28.0),
        (round(max(0.0, t_pad_whoosh - 0.30), 3), round(t_pad_bell + 0.30, 3), -24.0),
        (round(max(0.0, t_lufs_lock - 0.26), 3), round(t_lufs_lock - 0.02, 3), -28.0),
    ]
    return events, cues, silence_windows


def _chunk_captions(all_words: list[dict[str, Any]], max_words: int = 4) -> list[dict[str, Any]]:
    """Build crisp 3–4 word caption phrases respecting beat & punctuation boundaries."""
    chunks: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = []
    for i, w in enumerate(all_words):
        if cur and (cur[-1]["beat"] != w["beat"] or len(cur) >= max_words):
            chunks.append({
                "start": cur[0]["start"],
                "end": cur[-1]["end"],
                "beat": cur[0]["beat"],
                "words": cur,
            })
            cur = []
        cur.append(w)
        txt = str(w["text"])
        if len(cur) >= 2 and txt.endswith((".", "!", "?", "—", ":")):
            chunks.append({
                "start": cur[0]["start"],
                "end": cur[-1]["end"],
                "beat": cur[0]["beat"],
                "words": cur,
            })
            cur = []
    if cur:
        chunks.append({
            "start": cur[0]["start"],
            "end": cur[-1]["end"],
            "beat": cur[0]["beat"],
            "words": cur,
        })
    # Extend each chunk's display slightly across micro-gaps until next chunk starts (never blank mid-phrase!)
    for i in range(len(chunks) - 1):
        gap = chunks[i + 1]["start"] - chunks[i]["end"]
        if 0 < gap <= 0.48:
            chunks[i]["end"] = chunks[i + 1]["start"]
    return chunks


def _build_html_v2(
    spec: dict[str, Any],
    beats: list[dict[str, Any]],
    all_words: list[dict[str, Any]],
    events: dict[str, Any],
    audio_env: dict[str, Any],
    duration: float,
) -> str:
    # Compact audio envelope (3 decimal precision keeps scene.html nimble & fast to parse!)
    env_compact = {
        "fps": int(audio_env.get("fps", 30)),
        "rms": [round(float(x), 3) for x in (audio_env.get("rms") or [])],
        "peak": [round(float(x), 3) for x in (audio_env.get("peak") or [])],
        "bands": [[round(float(v), 3) for v in row] for row in (audio_env.get("bands") or [])],
    }
    cap_chunks = _chunk_captions(all_words, max_words=3)
    payload = json.dumps({
        "id": spec.get("id", "clab_01"),
        "watermark": spec.get("watermark", "@your_handle"),
        "repo_label": spec.get("repo_label", "sfx_engine.py · MIT + CC0"),
        "cta_keyword": str(spec.get("cta_keyword") or "SFX").upper(),
        "dm_reply_preview": str(spec.get("dm_reply_preview") or "sfx_engine.py + 40 real SFX + CC0 setup"),
        "accent": spec.get("accent", "#D9FF3F"),
        "accent2": spec.get("accent2", "#38BDF8"),
        "duration": float(duration),
        "beats": beats,
        "chunks": cap_chunks,
        "events": events,
        "files": REAL_SFX_CATALOG,
        "audio_env": env_compact,
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
<title>ContentLab Editorial Motion v2</title>
<style>
  @font-face {{ font-family: 'ClashDisplayV2'; src: url('./fonts/ClashDisplay-Variable.ttf') format('truetype'); font-weight: 400 700; font-display: block; }}
  @font-face {{ font-family: 'SatoshiV2'; src: url('./fonts/Satoshi-Variable.ttf') format('truetype'); font-weight: 400 900; font-display: block; }}
  @font-face {{ font-family: 'InterTightV2'; src: url('./fonts/InterTight.ttf') format('truetype'); font-weight: 400 900; font-display: block; }}
  @font-face {{ font-family: 'JetBrainsMonoV2'; src: url('./fonts/JetBrainsMono-Variable.ttf') format('truetype'); font-weight: 400 700; font-display: block; }}

  :root {{
    --accent: #D9FF3F;
    --accent2: #38BDF8;
    --emerald: #22C55E;
    --danger: #FF3B5C;
    --gold: #FACC15;
    --bg0: #070A11;
    --bg1: #0E1525;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: var(--bg0); color: #F8FAFC;
    font-family: 'SatoshiV2', 'InterTightV2', sans-serif;
    -webkit-font-smoothing: antialiased;
  }}

  #viewport {{
    position: relative; width: 1080px; height: 1920px; overflow: hidden;
    perspective: 1600px;
    background: linear-gradient(168deg, #090D16 0%, #06090F 56%, #0B1220 100%);
  }}

  /* Shifting volumetric studio backdrop */
  #bg-glow-a, #bg-glow-b {{
    position: absolute; border-radius: 50%; pointer-events: none; will-change: transform, background;
  }}
  #bg-glow-a {{ width: 920px; height: 760px; left: 80px; top: 180px; opacity: 0.42; }}
  #bg-glow-b {{ width: 880px; height: 680px; left: 100px; top: 960px; opacity: 0.30; }}

  /* Parallax architectural dot/line grid (dark vignette overlay instead of costly mask-image!) */
  #back-grid {{
    position: absolute; inset: -140px; pointer-events: none;
    background-image:
      linear-gradient(rgba(255,255,255,0.052) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.052) 1px, transparent 1px);
    background-size: 76px 76px;
  }}

  /* Continuously Z-scrolling perspective studio floor (fade overlay avoids software mask-image!) */
  #floor-wrap {{
    position: absolute; left: -240px; right: -240px; bottom: -60px; height: 520px;
    perspective: 540px; overflow: hidden; pointer-events: none;
  }}
  #floor-wrap::after {{
    content: ''; position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(to bottom, #070A11 0%, rgba(7,10,17,0.10) 46%, rgba(7,10,17,0.85) 100%);
  }}
  #floor-grid {{
    width: 100%; height: 220%;
    background-image:
      linear-gradient(rgba(56,189,248,0.24) 1.5px, transparent 1.5px),
      linear-gradient(90deg, rgba(217,255,63,0.18) 1.5px, transparent 1.5px);
    background-size: 88px 66px;
    transform: rotateX(66deg);
    transform-origin: center top;
  }}

  #motes {{ position: absolute; inset: 0; pointer-events: none; overflow: hidden; }}
  .mote {{
    position: absolute; border-radius: 50%;
    background: radial-gradient(circle, rgba(255,255,255,0.92), rgba(217,255,63,0.0) 72%);
  }}

  /* Global handheld camera rig (2D GPU-friendly layer; 3D perspective lives on hero cards!) */
  #cam {{
    position: absolute; inset: 0;
    will-change: transform;
  }}

  /* Subtle vignette + lightweight 12fps grain canvas (NO costly mix-blend-mode: overlay!) + flash */
  #vignette {{
    position: absolute; inset: 0; pointer-events: none;
    background: radial-gradient(ellipse 76% 72% at 50% 48%, transparent 48%, rgba(2,4,8,0.68) 100%);
  }}
  #grain {{
    position: absolute; inset: 0; width: 1080px; height: 1920px;
    opacity: 0.032; pointer-events: none;
  }}
  #flash {{
    position: absolute; inset: 0; pointer-events: none; opacity: 0;
    background: #FFFFFF;
  }}

  /* Top Chrome Bar (safe below IG notch) */
  .topbar {{
    position: absolute; top: 68px; left: 56px; right: 56px;
    display: flex; align-items: center; justify-content: space-between; z-index: 40;
  }}
  .handle-pill {{
    display: inline-flex; align-items: center; gap: 11px;
    padding: 10px 20px; border-radius: 999px;
    background: rgba(14,19,32,0.82); border: 1px solid rgba(255,255,255,0.16);
    font-family: 'JetBrainsMonoV2', monospace; font-size: 20px; font-weight: 600; color: #E2E8F0;
    box-shadow: 0 12px 28px rgba(0,0,0,0.42);
  }}
  .live-dot {{
    width: 11px; height: 11px; border-radius: 50%;
    background: var(--accent); box-shadow: 0 0 14px var(--accent);
  }}
  .step-pills {{ display: flex; gap: 8px; align-items: center; }}
  .sp {{
    height: 10px; width: 18px; border-radius: 999px;
    background: rgba(255,255,255,0.18);
  }}
  .sp.done {{ background: var(--emerald); }}
  .sp.active {{ width: 48px; background: var(--accent); box-shadow: 0 0 16px rgba(217,255,63,0.55); }}
  .cost-tag {{
    padding: 9px 18px; border-radius: 10px;
    background: rgba(217,255,63,0.14); border: 1.5px solid var(--accent);
    color: var(--accent); font-family: 'JetBrainsMonoV2', monospace; font-weight: 700; font-size: 19px;
  }}

  /* 2-Line Editorial ALL-CAPS Kicker (updates per scene!) */
  #kicker {{
    position: absolute; top: 146px; left: 56px; right: 56px; text-align: left; z-index: 38;
  }}
  .k-top {{
    font-family: 'ClashDisplayV2', sans-serif; font-weight: 700;
    font-size: 46px; line-height: 1.02; letter-spacing: 0.02em; color: #FFFFFF;
    text-shadow: 0 6px 24px rgba(0,0,0,0.55);
  }}
  .k-acc {{
    font-family: 'ClashDisplayV2', sans-serif; font-weight: 700;
    font-size: 68px; line-height: 0.98; letter-spacing: -0.01em; color: var(--accent);
    text-shadow: 0 8px 34px rgba(217,255,63,0.28); margin-top: 4px;
  }}

  /* Scene Container + Echo Ghosts for Multi-Echo Whip-Pans */
  #scene-host {{
    position: absolute; top: 300px; left: 0; width: 1080px; height: 1040px;
    perspective: 1600px;
  }}
  .scene {{
    position: absolute; inset: 0; display: none;
    align-items: center; justify-content: center;
    transform-style: preserve-3d;
    will-change: transform, opacity, filter;
  }}
  #whip-streak {{
    position: absolute; inset: 0; pointer-events: none; opacity: 0; z-index: 50;
    background: linear-gradient(90deg, transparent 0%, rgba(217,255,63,0.18) 38%, rgba(56,189,248,0.22) 60%, transparent 100%);
  }}

  /* Shared glass sheen sweep */
  .sheen {{
    position: absolute; top: -40%; left: -40%; width: 42%; height: 180%;
    background: linear-gradient(105deg, transparent 0%, rgba(255,255,255,0.28) 50%, transparent 100%);
    transform: rotate(18deg); pointer-events: none;
  }}

  /* ========== SCENE 1: HOOK ($30/MO SLASH -> 3D FLIP TO $0 PRO STACK) ========== */
  .price-ghost-bg {{
    position: absolute; inset: 0; overflow: hidden; pointer-events: none;
  }}
  .pg-tag {{
    position: absolute; padding: 14px 26px; border-radius: 16px;
    background: rgba(255,59,92,0.08); border: 1px solid rgba(255,59,92,0.22);
    font-family: 'JetBrainsMonoV2', monospace; font-size: 26px; font-weight: 700;
    color: rgba(255,120,140,0.48); white-space: nowrap;
  }}
  .s1-pulse-ring {{
    position: absolute; width: 680px; height: 680px; border-radius: 50%;
    border: 3px solid rgba(217,255,63,0.52);
    box-shadow: 0 0 80px rgba(217,255,63,0.24), inset 0 0 60px rgba(217,255,63,0.12);
    pointer-events: none;
  }}
  .s1-card-3d {{
    position: relative; width: 880px; height: 690px;
    transform-style: preserve-3d;
  }}
  .s1-face {{
    position: absolute; inset: 0; border-radius: 38px; overflow: hidden;
    backface-visibility: hidden; -webkit-backface-visibility: hidden;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 50px 54px;
  }}
  .s1-front {{
    background: linear-gradient(155deg, #1E131B 0%, #100B12 62%, #190D14 100%);
    border: 2.5px solid rgba(255,59,92,0.55);
    box-shadow: 0 46px 110px rgba(0,0,0,0.72), 0 0 70px rgba(255,59,92,0.22);
  }}
  .s1-back {{
    transform: rotateY(180deg);
    background: linear-gradient(155deg, #0E231D 0%, #091318 55%, #122414 100%);
    border: 3px solid var(--accent);
    box-shadow: 0 46px 110px rgba(0,0,0,0.75), 0 0 88px rgba(217,255,63,0.28);
  }}
  .s1-eyebrow {{
    font-family: 'JetBrainsMonoV2', monospace; font-size: 22px; font-weight: 700;
    letter-spacing: 0.12em; display: inline-flex; align-items: center; gap: 12px;
  }}
  .s1-price {{
    font-family: 'ClashDisplayV2', sans-serif; font-weight: 700;
    font-size: 162px; line-height: 0.94; letter-spacing: -0.04em;
  }}
  .s1-perks {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .s1-perk {{
    padding: 18px 22px; border-radius: 18px;
    background: rgba(255,255,255,0.055); border: 1px solid rgba(255,255,255,0.12);
    font-family: 'JetBrainsMonoV2', monospace; font-size: 22px; font-weight: 600;
  }}
  #s1-slash-svg {{
    position: absolute; inset: -30px; width: 940px; height: 750px; pointer-events: none; z-index: 12;
  }}
  #s1-free-stamp {{
    position: absolute; right: 42px; top: 48px; z-index: 14;
    padding: 12px 30px; border-radius: 16px;
    border: 6px solid var(--accent); color: var(--accent);
    background: rgba(7,14,10,0.92);
    font-family: 'ClashDisplayV2', sans-serif; font-weight: 700; font-size: 46px;
    letter-spacing: 0.06em; box-shadow: 0 14px 36px rgba(217,255,63,0.34);
    transform-origin: center;
  }}

  /* ========== SCENE 2: LAYER 1 (HARDWARE SAMPLER + REAL 8-BAND FFT + LIVE PADS) ========== */
  .file-wall {{
    position: absolute; inset: 0; overflow: hidden; opacity: 0.34; pointer-events: none;
  }}
  .fw-row {{
    position: absolute; left: -120px; display: flex; gap: 18px; white-space: nowrap;
  }}
  .fw-chip {{
    padding: 11px 22px; border-radius: 12px;
    background: rgba(255,255,255,0.06); border: 1px solid rgba(56,189,248,0.28);
    font-family: 'JetBrainsMonoV2', monospace; font-size: 21px; color: #94A3B8;
  }}
  .sampler {{
    position: relative; width: 948px; padding: 36px 38px 40px; border-radius: 36px;
    background: linear-gradient(160deg, #1E2534 0%, #0F141F 60%, #141B29 100%);
    border: 2px solid rgba(255,255,255,0.20);
    box-shadow: 0 50px 100px rgba(0,0,0,0.78), 0 10px 0 #07090F, inset 0 2px 0 rgba(255,255,255,0.16);
  }}
  .screw {{
    position: absolute; width: 16px; height: 16px; border-radius: 50%;
    background: radial-gradient(circle at 32% 32%, #94A3B8, #334155 68%, #0F172A);
    box-shadow: inset 0 1px 2px rgba(0,0,0,0.7);
  }}
  .oled {{
    position: relative; border-radius: 22px; padding: 26px 28px 22px; overflow: hidden;
    background: linear-gradient(180deg, #050911 0%, #08121E 100%);
    border: 2px solid rgba(56,189,248,0.42);
    box-shadow: inset 0 6px 24px rgba(0,0,0,0.8), 0 0 36px rgba(56,189,248,0.16);
    margin-bottom: 30px;
  }}
  .oled-top {{
    display: flex; justify-content: space-between; align-items: center;
    font-family: 'JetBrainsMonoV2', monospace; font-size: 20px; color: var(--accent2);
    margin-bottom: 18px;
  }}
  .fft-bars {{
    display: flex; align-items: flex-end; justify-content: space-between;
    height: 158px; gap: 10px;
  }}
  .fbar {{
    flex: 1; border-radius: 8px 8px 3px 3px; min-height: 10px;
    background: linear-gradient(180deg, var(--accent) 0%, var(--accent2) 60%, #1D4ED8 100%);
    box-shadow: 0 0 18px rgba(56,189,248,0.34);
  }}
  .pad-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; margin-bottom: 28px; }}
  .pad-wrap {{ position: relative; }}
  .pad-ring {{
    position: absolute; inset: -16px; border-radius: 30px; pointer-events: none; opacity: 0;
    border: 4px solid var(--accent);
  }}
  .pad-badge {{
    position: absolute; left: 50%; top: -22px; transform: translateX(-50%);
    padding: 7px 16px; border-radius: 999px; font-family: 'ClashDisplayV2', sans-serif;
    font-weight: 700; font-size: 22px; color: #050806; white-space: nowrap; opacity: 0;
    z-index: 8; pointer-events: none; border: 2px solid #070A11;
    box-shadow: 0 8px 20px rgba(0,0,0,0.6);
  }}
  .pad-btn {{
    height: 230px; border-radius: 26px; padding: 22px;
    display: flex; flex-direction: column; justify-content: space-between;
    background: linear-gradient(165deg, #283245, #182030);
    border: 3px solid rgba(255,255,255,0.22);
    box-shadow: 0 14px 0 #0A0E17, 0 22px 40px rgba(0,0,0,0.55);
  }}
  .pad-led {{ width: 58px; height: 10px; border-radius: 999px; background: rgba(255,255,255,0.16); }}
  .pad-num {{ font-family: 'JetBrainsMonoV2', monospace; font-size: 20px; color: #94A3B8; }}
  .pad-lbl {{ font-family: 'ClashDisplayV2', sans-serif; font-size: 38px; font-weight: 700; color: #F1F5F9; letter-spacing: 0.02em; }}
  .pad-sub {{ font-family: 'JetBrainsMonoV2', monospace; font-size: 17px; color: #64748B; }}
  .s2-chips {{ display: flex; justify-content: space-between; gap: 16px; }}
  .s2-chip {{
    flex: 1; text-align: center; padding: 15px 14px; border-radius: 16px;
    background: rgba(255,255,255,0.055); border: 1.5px solid rgba(255,255,255,0.14);
    font-family: 'JetBrainsMonoV2', monospace; font-size: 20px; font-weight: 700; color: #E2E8F0;
  }}

  /* ========== SCENE 3: LAYER 2 (FREESOUND CC0 WALL + TYPING SEARCH + ODOMETER + STAMP) ========== */
  .cc0-wall {{
    position: absolute; inset: 0; overflow: hidden; pointer-events: none;
  }}
  .clip-card {{
    position: absolute; width: 280px; padding: 16px 18px; border-radius: 18px;
    font-family: 'JetBrainsMonoV2', monospace; font-size: 18px;
    box-shadow: 0 22px 48px rgba(0,0,0,0.55);
  }}
  .clip-card.muted {{
    background: rgba(28,34,46,0.68); border: 1px solid rgba(148,163,184,0.22); color: #64748B;
  }}
  .clip-card.hero {{
    background: linear-gradient(155deg, rgba(16,44,32,0.94), rgba(10,24,22,0.96));
    border: 2px solid #22C55E; color: #ECFDF5;
    box-shadow: 0 22px 52px rgba(34,197,94,0.28);
  }}
  .s3-core {{
    position: relative; width: 920px; padding: 36px 40px; border-radius: 36px;
    background: linear-gradient(160deg, rgba(11,18,30,0.94), rgba(7,12,20,0.96));
    border: 2px solid rgba(56,189,248,0.36);
    box-shadow: 0 46px 110px rgba(0,0,0,0.82);
    z-index: 6;
  }}
  .search-pill {{
    display: flex; align-items: center; gap: 16px;
    padding: 20px 26px; border-radius: 22px;
    background: rgba(255,255,255,0.08); border: 2px solid rgba(255,255,255,0.22);
    font-family: 'JetBrainsMonoV2', monospace; font-size: 32px; font-weight: 700; color: #FFFFFF;
    margin-bottom: 20px;
  }}
  .caret {{ display: inline-block; width: 4px; height: 34px; background: var(--accent); margin-left: 3px; vertical-align: middle; }}
  .filter-pills {{ display: flex; gap: 14px; margin-bottom: 28px; }}
  .fpill {{
    padding: 12px 22px; border-radius: 999px;
    font-family: 'JetBrainsMonoV2', monospace; font-size: 21px; font-weight: 700;
    background: rgba(255,255,255,0.06); border: 1.5px solid rgba(255,255,255,0.16); color: #94A3B8;
  }}
  .fpill.on {{
    background: rgba(34,197,94,0.20); border-color: #22C55E; color: #4ADE80;
    box-shadow: 0 0 24px rgba(34,197,94,0.32);
  }}
  .odo-stage {{
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 24px; gap: 20px;
  }}
  .odo-num {{
    font-family: 'ClashDisplayV2', sans-serif; font-weight: 700;
    font-size: 112px; line-height: 0.94; letter-spacing: -0.04em;
    font-variant-numeric: tabular-nums; color: var(--accent);
    text-shadow: 0 0 38px rgba(217,255,63,0.30);
  }}
  .odo-sub {{ font-family: 'JetBrainsMonoV2', monospace; font-size: 22px; color: #CBD5E1; margin-top: 8px; }}
  .src-bars {{ display: flex; flex-direction: column; gap: 15px; }}
  .sb-row {{ display: flex; align-items: center; gap: 16px; font-family: 'JetBrainsMonoV2', monospace; font-size: 21px; }}
  .sb-lbl {{ width: 225px; font-weight: 700; }}
  .sb-track {{ flex: 1; height: 28px; border-radius: 10px; background: rgba(255,255,255,0.08); overflow: hidden; }}
  .sb-fill {{ height: 100%; border-radius: 10px; }}
  #s3-stamp {{
    position: absolute; right: 24px; top: 20px; z-index: 12;
    padding: 12px 26px; border-radius: 16px;
    border: 5px solid #22C55E; color: #4ADE80;
    background: rgba(6,22,12,0.96);
    font-family: 'ClashDisplayV2', sans-serif; font-weight: 700; font-size: 38px;
    box-shadow: 0 18px 44px rgba(34,197,94,0.38);
  }}

  /* ========== SCENE 4: LAYER 3 (MINIATURE DAW TIMELINE + RACING -14.0 LUFS METER) ========== */
  .daw {{
    position: relative; width: 952px; padding: 34px 36px 38px; border-radius: 36px;
    background: linear-gradient(162deg, #151C2B 0%, #0A0E17 65%, #111827 100%);
    border: 2px solid rgba(255,255,255,0.18);
    box-shadow: 0 48px 108px rgba(0,0,0,0.80);
  }}
  .daw-top {{
    display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 22px; font-family: 'JetBrainsMonoV2', monospace; font-size: 20px; color: #CBD5E1;
  }}
  .lock-badge {{
    padding: 10px 20px; border-radius: 12px;
    background: rgba(34,197,94,0.18); border: 2px solid #22C55E;
    color: #4ADE80; font-weight: 700; font-size: 22px;
  }}
  .tracks {{
    position: relative; border-radius: 22px; padding: 20px 18px;
    background: #06090F; border: 1.5px solid rgba(255,255,255,0.12);
    margin-bottom: 28px; overflow: hidden;
  }}
  .t-row {{
    display: flex; align-items: center; height: 92px; margin-bottom: 12px; position: relative;
  }}
  .t-row:last-child {{ margin-bottom: 0; }}
  .t-hdr {{
    width: 112px; flex-shrink: 0; font-family: 'JetBrainsMonoV2', monospace; font-size: 19px; font-weight: 700;
    color: #94A3B8; padding-right: 12px; border-right: 1px solid rgba(255,255,255,0.12);
  }}
  .t-lane {{ position: relative; flex: 1; height: 100%; margin-left: 14px; display: flex; align-items: center; }}
  .v-blk {{
    position: absolute; top: 14px; bottom: 14px; border-radius: 12px;
    display: flex; align-items: center; justify-content: center;
    font-family: 'JetBrainsMonoV2', monospace; font-size: 18px; font-weight: 700;
    background: rgba(56,189,248,0.20); border: 1.5px solid rgba(56,189,248,0.58); color: #BAE6FD;
  }}
  .sfx-blk {{
    position: absolute; top: 18px; bottom: 18px; width: 108px; border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    font-family: 'JetBrainsMonoV2', monospace; font-size: 16px; font-weight: 700;
    background: var(--accent); color: #090C05;
    box-shadow: 0 6px 20px rgba(217,255,63,0.34);
  }}
  .sync-line {{
    position: absolute; top: 0; bottom: 0; width: 2px;
    background: rgba(250,204,21,0.38); pointer-events: none;
  }}
  #playhead {{
    position: absolute; top: 0; bottom: 0; width: 4px; left: 144px;
    background: #FFFFFF; box-shadow: 0 0 18px #FFFFFF, 0 0 36px var(--accent);
    z-index: 10; pointer-events: none;
  }}
  #playhead::before {{
    content: ''; position: absolute; top: -6px; left: -9px;
    border-left: 11px solid transparent; border-right: 11px solid transparent;
    border-top: 14px solid var(--accent);
  }}
  .lufs-box {{
    padding: 26px 28px; border-radius: 22px;
    background: rgba(255,255,255,0.045); border: 1.5px solid rgba(255,255,255,0.14);
  }}
  .lufs-hdr {{
    display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 14px;
  }}
  .lufs-read {{
    font-family: 'ClashDisplayV2', sans-serif; font-size: 74px; font-weight: 700; line-height: 1;
    font-variant-numeric: tabular-nums;
  }}
  .lufs-track {{
    position: relative; height: 42px; border-radius: 14px;
    background: rgba(0,0,0,0.52); border: 1.5px solid rgba(255,255,255,0.14); overflow: hidden;
    margin-bottom: 18px;
  }}
  .lufs-fill {{
    height: 100%; border-radius: 12px;
    background: linear-gradient(90deg, #22C55E 0%, #D9FF3F 72%, #FACC15 86%, #FF3B5C 100%);
  }}
  .lufs-target {{
    position: absolute; top: 0; bottom: 0; left: 74%; width: 5px;
    background: #FFFFFF; box-shadow: 0 0 16px #FFFFFF;
  }}
  .stereo-row {{ display: flex; align-items: center; gap: 14px; font-family: 'JetBrainsMonoV2', monospace; font-size: 18px; color: #94A3B8; margin-top: 8px; }}
  .st-bar {{ flex: 1; height: 14px; border-radius: 7px; background: rgba(255,255,255,0.08); overflow: hidden; }}
  .st-fill {{ height: 100%; border-radius: 7px; background: linear-gradient(90deg, #22C55E, #38BDF8, #D9FF3F); }}

  /* ========== SCENE 5: CTA (3-LAYER SUMMARY + LIVE DM FUNNEL) ========== */
  .s5-wrap {{
    position: relative; width: 924px; display: flex; flex-direction: column; gap: 22px;
  }}
  .s5-stack {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
  .s5-mini {{
    padding: 20px 18px; border-radius: 22px; text-align: center;
    background: rgba(17,24,39,0.92); border: 1.5px solid rgba(255,255,255,0.16);
    box-shadow: 0 20px 44px rgba(0,0,0,0.52);
  }}
  .s5-mini b {{ display: block; font-family: 'ClashDisplayV2', sans-serif; font-size: 36px; color: var(--accent); }}
  .s5-mini span {{ font-family: 'JetBrainsMonoV2', monospace; font-size: 17px; color: #CBD5E1; }}
  .dm-card {{
    position: relative; padding: 34px 36px; border-radius: 34px;
    background: linear-gradient(160deg, #131B2D 0%, #0A0F1A 100%);
    border: 2px solid rgba(255,255,255,0.18);
    box-shadow: 0 46px 100px rgba(0,0,0,0.78);
    display: flex; flex-direction: column; gap: 20px;
  }}
  .dm-profile {{
    display: flex; align-items: center; justify-content: space-between;
    padding-bottom: 18px; border-bottom: 1px solid rgba(255,255,255,0.12);
  }}
  .dm-ava {{
    width: 68px; height: 68px; border-radius: 50%;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #070A06; display: flex; align-items: center; justify-content: center;
    font-family: 'ClashDisplayV2', sans-serif; font-weight: 700; font-size: 28px;
  }}
  .dm-follow {{
    padding: 14px 30px; border-radius: 14px;
    font-family: 'SatoshiV2', sans-serif; font-weight: 900; font-size: 24px;
    background: #2563EB; color: #FFFFFF;
  }}
  .dm-follow.following {{
    background: var(--accent); color: #090C05;
    box-shadow: 0 0 26px rgba(217,255,63,0.44);
  }}
  .dm-comment-bar {{
    display: flex; align-items: center; justify-content: space-between;
    padding: 20px 24px; border-radius: 20px;
    background: rgba(255,255,255,0.06); border: 2px solid rgba(255,255,255,0.16);
    font-family: 'JetBrainsMonoV2', monospace; font-size: 28px; font-weight: 700;
  }}
  .dm-send-chip {{
    padding: 10px 20px; border-radius: 12px;
    background: rgba(217,255,63,0.18); color: var(--accent); font-size: 20px;
  }}
  .dm-typing-pill {{
    align-self: flex-start; padding: 14px 28px; border-radius: 24px 24px 24px 6px;
    background: rgba(255,255,255,0.11); font-size: 32px; letter-spacing: 8px; color: #E2E8F0;
    display: none;
  }}
  .dm-reply-bubble {{
    padding: 24px 28px; border-radius: 24px 24px 24px 6px;
    background: linear-gradient(135deg, #2563EB 0%, #0EA5E9 100%);
    box-shadow: 0 18px 46px rgba(37,99,235,0.45);
    display: none;
  }}
  .dm-reply-title {{ font-family: 'ClashDisplayV2', sans-serif; font-size: 30px; font-weight: 700; color: #FFFFFF; margin-bottom: 6px; }}
  .dm-reply-sub {{ font-family: 'JetBrainsMonoV2', monospace; font-size: 20px; color: #E0F2FE; }}
  .dm-sent-row {{ display: flex; justify-content: flex-end; }}
  .dm-sent-badge {{
    padding: 12px 26px; border-radius: 999px;
    background: rgba(34,197,94,0.20); border: 2px solid #22C55E;
    color: #4ADE80; font-family: 'JetBrainsMonoV2', monospace; font-size: 22px; font-weight: 700;
    display: none;
  }}

  /* Animated Vector Pointer Cursor */
  #cursor {{
    position: absolute; width: 46px; height: 46px; z-index: 60; pointer-events: none;
    filter: drop-shadow(0 8px 18px rgba(0,0,0,0.75));
    opacity: 0;
  }}

  /* ========== SIGNATURE FIGMA/AE SELECTION-BOX KARAOKE CAPTIONS (ALL 5 SCENES!) ========== */
  #cap-zone {{
    position: absolute; top: 1380px; left: 52px; right: 52px; height: 140px;
    display: flex; align-items: center; justify-content: center; z-index: 70;
    pointer-events: none;
  }}
  .cap-line {{
    display: inline-flex; flex-wrap: nowrap; white-space: nowrap; align-items: center; justify-content: center;
    gap: 12px 16px; padding: 12px 26px; border-radius: 22px;
    background: rgba(7,10,17,0.82); border: 1px solid rgba(255,255,255,0.12);
    box-shadow: 0 18px 46px rgba(0,0,0,0.58); max-width: 980px;
  }}
  .cw {{
    position: relative; display: inline-block;
    font-family: 'SatoshiV2', 'InterTightV2', sans-serif;
    font-weight: 900; font-size: 40px; line-height: 1.08; letter-spacing: -0.02em;
    color: rgba(255,255,255,0.78); padding: 4px 10px;
    text-shadow: 0 4px 18px rgba(0,0,0,0.85);
  }}
  .cw.past {{ color: #FFFFFF; }}
  .cw.active {{
    color: #FFFFFF;
    background: rgba(217,255,63,0.16);
    border: 3px solid var(--accent);
    border-radius: 10px;
    box-shadow: 0 0 28px rgba(217,255,63,0.34);
  }}
  .cw.active .node {{
    position: absolute; width: 10px; height: 10px; border-radius: 50%;
    background: var(--accent); border: 2px solid #070A11;
  }}
  .n-tl {{ top: -6px; left: -6px; }}
  .n-tr {{ top: -6px; right: -6px; }}
  .n-bl {{ bottom: -6px; left: -6px; }}
  .n-br {{ bottom: -6px; right: -6px; }}

  /* Safe Studio Footer (chapter bar + real stereo L/R bars) */
  .footer {{
    position: absolute; top: 1554px; left: 72px; right: 72px; z-index: 35;
  }}
  .scrub-track {{ height: 7px; border-radius: 999px; background: rgba(255,255,255,0.14); overflow: hidden; }}
  .scrub-fill {{ height: 100%; width: 0%; border-radius: 999px; background: linear-gradient(90deg, var(--accent2), var(--accent)); }}
  .scrub-meta {{
    display: flex; justify-content: space-between; margin-top: 12px;
    font-family: 'JetBrainsMonoV2', monospace; font-size: 17px; color: #94A3B8;
  }}
  .mini-vu {{
    margin-top: 22px; display: flex; gap: 18px; align-items: center;
    font-family: 'JetBrainsMonoV2', monospace; font-size: 15px; color: #64748B;
  }}
  .mvu-track {{ flex: 1; height: 10px; border-radius: 5px; background: rgba(255,255,255,0.08); overflow: hidden; }}
  .mvu-fill {{ height: 100%; border-radius: 5px; background: linear-gradient(90deg, #22C55E, #38BDF8, #D9FF3F); }}
</style>
</head>
<body>
<div id="viewport">
  <div id="bg-glow-a"></div>
  <div id="bg-glow-b"></div>
  <div id="back-grid"></div>
  <div id="floor-wrap"><div id="floor-grid"></div></div>
  <div id="motes"></div>

  <div id="cam">
    <div class="topbar">
      <div class="handle-pill"><span class="live-dot" id="liveDot"></span><span id="wm"></span></div>
      <div class="step-pills" id="stepPills"></div>
      <div class="cost-tag">$0 · CC0</div>
    </div>

    <div id="kicker">
      <div class="k-top" id="kTop"></div>
      <div class="k-acc" id="kAcc"></div>
    </div>

    <div id="scene-host">
      <!-- SCENE 1: HOOK -->
      <div class="scene" id="sc-0">
        <div class="price-ghost-bg" id="pgBg"></div>
        <div class="s1-pulse-ring" id="s1Ring"></div>
        <div class="s1-card-3d" id="s1Card3d">
          <div class="s1-face s1-front">
            <div class="s1-eyebrow" style="color:#FF6B81;">
              <span>●</span><span>SFX SUBSCRIPTION</span>
            </div>
            <div>
              <div class="s1-price" style="color:#FFFFFF;">$30<span style="font-size:66px;color:#FF6B81;">/mo</span></div>
              <div style="font-family:JetBrainsMonoV2,monospace;font-size:28px;color:#94A3B8;margin-top:12px;">$360 / year · credits expire monthly</div>
            </div>
            <div class="s1-perks">
              <div class="s1-perk" style="color:#FCA5A5;">✕ Monthly paywall</div>
              <div class="s1-perk" style="color:#FCA5A5;">✕ License lock-in</div>
              <div class="s1-perk" style="color:#FCA5A5;">✕ Manual sync lag</div>
              <div class="s1-perk" style="color:#FCA5A5;">✕ Loudness drift</div>
            </div>
            <svg id="s1-slash-svg" viewBox="0 0 940 750">
              <path id="slash1" d="M 80 120 L 860 630" stroke="#FF3B5C" stroke-width="26" stroke-linecap="round" fill="none" />
              <path id="slash2" d="M 860 120 L 80 630" stroke="#FF3B5C" stroke-width="20" stroke-linecap="round" fill="none" />
            </svg>
          </div>
          <div class="s1-face s1-back">
            <div class="sheen" id="s1Sheen"></div>
            <div class="s1-eyebrow" style="color:var(--accent);">
              <span>●</span><span>LOCAL PYTHON + CC0</span>
            </div>
            <div>
              <div class="s1-price" style="color:var(--accent);">$0<span style="font-size:52px;color:#FFFFFF;margin-left:18px;letter-spacing:0.01em;">PRO STACK</span></div>
              <div style="font-family:JetBrainsMonoV2,monospace;font-size:27px;color:#CBD5E1;margin-top:14px;">sfx_engine.py · MIT + CC0 · forever free</div>
            </div>
            <div class="s1-perks">
              <div class="s1-perk" style="color:#86EFAC;border-color:rgba(34,197,94,0.38);">✓ 40 studio files</div>
              <div class="s1-perk" style="color:#86EFAC;border-color:rgba(34,197,94,0.38);">✓ 591K+ CC0 clips</div>
              <div class="s1-perk" style="color:#86EFAC;border-color:rgba(34,197,94,0.38);">✓ ±4ms peak sync</div>
              <div class="s1-perk" style="color:#86EFAC;border-color:rgba(34,197,94,0.38);">✓ -14.0 LUFS lock</div>
            </div>
            <div id="s1-free-stamp">FREE</div>
          </div>
        </div>
      </div>

      <!-- SCENE 2: LAYER 1 (HARDWARE SAMPLER + REAL 8-BAND FFT + LIVE PADS) -->
      <div class="scene" id="sc-1">
        <div class="file-wall" id="fileWall"></div>
        <div class="sampler" id="samplerCard">
          <div class="screw" style="top:16px;left:16px;"></div>
          <div class="screw" style="top:16px;right:16px;"></div>
          <div class="screw" style="bottom:16px;left:16px;"></div>
          <div class="screw" style="bottom:16px;right:16px;"></div>
          <div class="oled">
            <div class="oled-top">
              <span>● 40 REAL FILES ON DISK · 48kHz STEREO</span>
              <span id="oledDb">-14.0 dB</span>
            </div>
            <div class="fft-bars" id="fftBars"></div>
          </div>
          <div class="pad-grid">
            <div class="pad-wrap">
              <div class="pad-ring" id="pr-0"></div>
              <div class="pad-badge" id="pb-0" style="background:#38BDF8;">WHOOSH!</div>
              <div class="pad-btn" id="pad-0">
                <div class="pad-led" id="pl-0"></div>
                <div>
                  <div class="pad-num">PAD 01 · LIVE</div>
                  <div class="pad-lbl">WHOOSH</div>
                  <div class="pad-sub">flip_quick.mp3</div>
                </div>
              </div>
            </div>
            <div class="pad-wrap">
              <div class="pad-ring" id="pr-1"></div>
              <div class="pad-badge" id="pb-1" style="background:#FF5A36;color:#FFFFFF;">BOOM!</div>
              <div class="pad-btn" id="pad-1">
                <div class="pad-led" id="pl-1"></div>
                <div>
                  <div class="pad-num">PAD 02 · LIVE</div>
                  <div class="pad-lbl">IMPACT</div>
                  <div class="pad-sub">boom_drop.mp3</div>
                </div>
              </div>
            </div>
            <div class="pad-wrap">
              <div class="pad-ring" id="pr-2"></div>
              <div class="pad-badge" id="pb-2" style="background:#D9FF3F;">DING!</div>
              <div class="pad-btn" id="pad-2">
                <div class="pad-led" id="pl-2"></div>
                <div>
                  <div class="pad-num">PAD 03 · LIVE</div>
                  <div class="pad-lbl">BELL</div>
                  <div class="pad-sub">bell_triumph.mp3</div>
                </div>
              </div>
            </div>
          </div>
          <div class="s2-chips">
            <div class="s2-chip" id="s2c-0" style="color:var(--accent);">20 STUDIO MP3</div>
            <div class="s2-chip" id="s2c-1" style="color:var(--accent2);">13 CC0 FOLEY</div>
            <div class="s2-chip" id="s2c-2" style="color:#4ADE80;">7 UI / KENNEY</div>
          </div>
        </div>
      </div>

      <!-- SCENE 3: LAYER 2 (FREESOUND CC0 WALL + TYPING + ODOMETER + STAMP) -->
      <div class="scene" id="sc-2">
        <div class="cc0-wall" id="cc0Wall"></div>
        <div class="s3-core" id="s3Core">
          <div class="search-pill">
            <span style="color:var(--accent2);">⌕</span>
            <span><span id="searchTxt"></span><span class="caret" id="searchCaret"></span></span>
          </div>
          <div class="filter-pills">
            <div class="fpill" id="fp1">&amp;source=freesound</div>
            <div class="fpill" id="fp2">&amp;license=cc0</div>
          </div>
          <div class="odo-stage">
            <div>
              <div class="odo-num" id="odoNum">0</div>
              <div class="odo-sub">PUBLIC-DOMAIN CC0 SOUNDS</div>
            </div>
            <svg width="260" height="130" viewBox="0 0 260 130">
              <path d="M 10 118 L 250 118" stroke="rgba(255,255,255,0.16)" stroke-width="2" />
              <path id="odoSpline" d="M 10 112 C 70 108, 120 92, 165 56 C 200 28, 224 18, 248 12" fill="none" stroke="#D9FF3F" stroke-width="6" stroke-linecap="round" />
              <circle id="odoTip" cx="10" cy="112" r="9" fill="#D9FF3F" stroke="#070A11" stroke-width="3" />
            </svg>
          </div>
          <div class="src-bars">
            <div class="sb-row">
              <span class="sb-lbl" style="color:#94A3B8;">Wikimedia · 4.01M</span>
              <div class="sb-track"><div class="sb-fill" id="sb0" style="width:0%;background:#475569;"></div></div>
            </div>
            <div class="sb-row">
              <span class="sb-lbl" style="color:#94A3B8;">Jamendo · 644K</span>
              <div class="sb-track"><div class="sb-fill" id="sb1" style="width:0%;background:#64748B;"></div></div>
            </div>
            <div class="sb-row">
              <span class="sb-lbl" style="color:#4ADE80;">Freesound · 591K</span>
              <div class="sb-track"><div class="sb-fill" id="sb2" style="width:0%;background:linear-gradient(90deg,#22C55E,#D9FF3F);"></div></div>
            </div>
          </div>
          <div id="s3-stamp">CC0 SAFE ✓</div>
        </div>
      </div>

      <!-- SCENE 4: LAYER 3 (MINIATURE DAW TIMELINE + RACING -14.0 LUFS METER) -->
      <div class="scene" id="sc-3">
        <div class="daw" id="dawCard">
          <div class="daw-top">
            <span id="dawTitle">sfx_engine.py · AV-SYNC &amp; LOUDNORM MASTER</span>
            <span class="lock-badge" id="lockBadge">±4ms LOCKED ✓</span>
          </div>
          <div class="tracks" id="dawTracks">
            <div id="playhead"></div>
            <div class="t-row">
              <div class="t-hdr">V1 VIDEO</div>
              <div class="t-lane">
                <div class="v-blk" style="left:0%;width:24%;">HOOK</div>
                <div class="v-blk" style="left:25%;width:24%;">PADS</div>
                <div class="v-blk" style="left:50%;width:24%;">CC0</div>
                <div class="v-blk" style="left:75%;width:24%;">LOCK</div>
              </div>
            </div>
            <div class="t-row">
              <div class="t-hdr">A1 VOICE</div>
              <div class="t-lane">
                <svg id="dawWaveSvg" width="100%" height="78" viewBox="0 0 760 78" preserveAspectRatio="none">
                  <path id="dawWavePath" fill="rgba(56,189,248,0.28)" stroke="#38BDF8" stroke-width="2.5" d="" />
                </svg>
              </div>
            </div>
            <div class="t-row">
              <div class="t-hdr">A2 SFX</div>
              <div class="t-lane" id="sfxLane">
                <div class="sync-line" style="left:9%;"></div>
                <div class="sync-line" style="left:33%;"></div>
                <div class="sync-line" style="left:57%;"></div>
                <div class="sync-line" style="left:81%;"></div>
                <div class="sfx-blk" id="sblk-0" style="left:2%;">whoosh</div>
                <div class="sfx-blk" id="sblk-1" style="left:26%;">impact</div>
                <div class="sfx-blk" id="sblk-2" style="left:50%;">bell</div>
                <div class="sfx-blk" id="sblk-3" style="left:74%;">stamp</div>
              </div>
            </div>
          </div>
          <div class="lufs-box">
            <div class="lufs-hdr">
              <div>
                <div style="font-family:JetBrainsMonoV2,monospace;font-size:19px;color:#94A3B8;margin-bottom:6px;">INTEGRATED LOUDNESS (2-PASS FFMPEG)</div>
                <div class="lufs-read" id="lufsRead" style="color:var(--accent);">-24.0 LUFS</div>
              </div>
              <div id="inRangePill" style="padding:12px 24px;border-radius:14px;background:rgba(34,197,94,0.18);border:2px solid #22C55E;color:#4ADE80;font-family:JetBrainsMonoV2,monospace;font-size:21px;font-weight:700;">IN RANGE ✓</div>
            </div>
            <div class="lufs-track">
              <div class="lufs-fill" id="lufsFill" style="width:12%;"></div>
              <div class="lufs-target"></div>
            </div>
            <div style="display:flex;justify-content:space-between;font-family:JetBrainsMonoV2,monospace;font-size:18px;color:#94A3B8;margin-bottom:10px;">
              <span>-30</span><span>-24</span><span>-18</span><span style="color:#FFFFFF;font-weight:700;">-14.0 TARGET</span><span>0 dBTP</span>
            </div>
            <div class="stereo-row"><span style="width:24px;">L</span><div class="st-bar"><div class="st-fill" id="dVuL"></div></div><span style="width:110px;text-align:right;" id="dTpTxt">-1.8 dBTP</span></div>
            <div class="stereo-row"><span style="width:24px;">R</span><div class="st-bar"><div class="st-fill" id="dVuR"></div></div><span style="width:110px;text-align:right;">48 kHz</span></div>
          </div>
        </div>
      </div>

      <!-- SCENE 5: CTA DM FUNNEL -->
      <div class="scene" id="sc-4">
        <div class="s5-wrap" id="s5Wrap">
          <div class="s5-stack">
            <div class="s5-mini" id="sm0"><b>40</b><span>Studio &amp; CC0 Files</span></div>
            <div class="s5-mini" id="sm1"><b>591K+</b><span>CC0 Freesound</span></div>
            <div class="s5-mini" id="sm2"><b>-14.0</b><span>LUFS Master</span></div>
          </div>
          <div class="dm-card">
            <div class="dm-profile">
              <div style="display:flex;align-items:center;gap:18px;">
                <div class="dm-ava">CN</div>
                <div>
                  <div style="font-size:29px;font-weight:800;" id="dmHandle"></div>
                  <div style="font-family:JetBrainsMonoV2,monospace;font-size:19px;color:#94A3B8;">Daily code-rendered motion reels</div>
                </div>
              </div>
              <div class="dm-follow" id="dmFollow">Follow</div>
            </div>
            <div class="dm-comment-bar">
              <span><span style="color:#94A3B8;">Comment </span><span style="color:var(--accent);" id="dmTyped"></span><span class="caret" id="dmCaret" style="height:28px;"></span></span>
              <span class="dm-send-chip" id="dmSendChip">SEND</span>
            </div>
            <div class="dm-typing-pill" id="dmTyping">• • •</div>
            <div class="dm-reply-bubble" id="dmReply">
              <div class="dm-reply-title">Here's the $0 SFX stack</div>
              <div class="dm-reply-sub" id="dmReplySub"></div>
            </div>
            <div class="dm-sent-row">
              <div class="dm-sent-badge" id="dmSentBadge">Repo Sent! ✓</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div id="whip-streak"></div>

    <!-- Animated Pointer Cursor -->
    <svg id="cursor" viewBox="0 0 46 46">
      <path d="M8 5 L38 22 L24 26 L18 40 Z" fill="#FFFFFF" stroke="#070A11" stroke-width="3.2" stroke-linejoin="round" />
    </svg>

    <!-- Persistent Signature Figma/AE Yellow-Corner Selection-Box Captions (ALL 5 SCENES!) -->
    <div id="cap-zone"><div class="cap-line" id="capLine"></div></div>

    <div class="footer">
      <div class="scrub-track"><div class="scrub-fill" id="scrubFill"></div></div>
      <div class="scrub-meta">
        <span id="scrubCh">01 / 05 · HOOK</span>
        <span id="timeCode">0:00 / 0:00</span>
      </div>
      <div class="mini-vu">
        <span>L</span><div class="mvu-track"><div class="mvu-fill" id="fVuL"></div></div>
        <span>R</span><div class="mvu-track"><div class="mvu-fill" id="fVuR"></div></div>
        <span style="color:#94A3B8;">TARGET -14</span>
      </div>
    </div>
  </div>

  <div id="vignette"></div>
  <canvas id="grain" width="180" height="320"></canvas>
  <div id="flash"></div>
</div>

<script>
const CFG = {payload};
const EV = CFG.events;
const DUR = Math.max(1, CFG.duration);
const POP = [0.36, 0.80, 1.09, 0.95, 1.03, 0.985, 1.01, 1.0];

// Math & motion primitives (harvested from vendor_skills vox/cinetic/graph)
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, x) => {{ const u = clamp((x - a) / Math.max(1e-5, b - a)); return u * u * (3 - 2 * u); }};
const smoother = (a, b, x) => {{ const u = clamp((x - a) / Math.max(1e-5, b - a)); return u * u * u * (10 + u * (6 * u - 15)); }};
const popScale = (dt, span = 0.34) => {{
  if (dt <= 0) return 0;
  const f = clamp(dt / span) * (POP.length - 1);
  const i = Math.floor(f), k = f - i;
  return lerp(POP[i], POP[Math.min(POP.length - 1, i + 1)], k);
}};
const onTwos = (t) => Math.floor(t * 12 + 1e-4) / 12;
const fmtTime = (s) => `${{Math.floor(s / 60)}}:${{String(Math.floor(s % 60)).padStart(2, '0')}}`;

// Real 30fps audio envelope sampler (ZERO fake Math.sin bars!)
function audioAt(t) {{
  const env = CFG.audio_env;
  if (!env || !env.rms || !env.rms.length) return {{ rms: 0.25, peak: 0.3, bands: [0.3,0.3,0.3,0.3,0.3,0.3,0.3,0.3] }};
  const idx = clamp(Math.round(t * (env.fps || 30)), 0, env.rms.length - 1);
  return {{
    rms: env.rms[idx] || 0,
    peak: env.peak ? (env.peak[idx] || 0) : (env.rms[idx] || 0),
    bands: env.bands && env.bands[idx] ? env.bands[idx] : [0,0,0,0,0,0,0,0],
  }};
}}

// Initialize static DOM elements
document.getElementById('wm').textContent = CFG.watermark;
document.getElementById('dmHandle').textContent = CFG.watermark;
document.getElementById('dmReplySub').textContent = `✓ ${{CFG.dm_reply_preview}}`;

const stepPills = document.getElementById('stepPills');
for (let i = 0; i < 5; i++) {{
  const d = document.createElement('div'); d.className = 'sp'; d.id = 'sp-' + i; stepPills.appendChild(d);
}}

// Floating bokeh dust motes (deterministic seeded)
const motesHost = document.getElementById('motes');
const MOTES = [];
for (let i = 0; i < 28; i++) {{
  const el = document.createElement('div'); el.className = 'mote';
  const sz = 6 + ((i * 17) % 24);
  el.style.width = sz + 'px'; el.style.height = sz + 'px';
  motesHost.appendChild(el);
  MOTES.push({{ el, bx: (i * 197.3) % 1080, by: (i * 283.7) % 1920, sp: 18 + (i % 5) * 12, ph: i * 1.13, dep: 0.35 + (i % 3) * 0.25 }});
}}

// Scene 1 background price shock ghost tags
const pgBg = document.getElementById('pgBg');
const GHOST_PRICES = ['$29/mo', '$49/mo', '$199/yr', '$39/mo', '$99/yr', '$24/mo', '$149/yr', '$19/mo', '$79/yr', '$59/mo'];
const PG_TAGS = [];
for (let i = 0; i < 10; i++) {{
  const el = document.createElement('div'); el.className = 'pg-tag'; el.textContent = GHOST_PRICES[i];
  pgBg.appendChild(el);
  PG_TAGS.push({{ el, row: i % 5, bx: (i * 290) % 1180 - 80, dir: i % 2 ? 1 : -1, y: 80 + (i % 5) * 185 }});
}}

// Scene 2 scrolling 40-file wall
const fileWall = document.getElementById('fileWall');
const FW_ROWS = [];
for (let r = 0; r < 6; r++) {{
  const row = document.createElement('div'); row.className = 'fw-row';
  row.style.top = (25 + r * 168) + 'px';
  for (let c = 0; c < 10; c++) {{
    const chip = document.createElement('div'); chip.className = 'fw-chip';
    chip.textContent = CFG.files[(r * 4 + c) % CFG.files.length];
    row.appendChild(chip);
  }}
  fileWall.appendChild(row);
  FW_ROWS.push({{ el: row, dir: r % 2 === 0 ? -1 : 1, sp: 64 + (r % 3) * 26 }});
}}

// Scene 2 16-bar OLED FFT visualizer (driven by interpolated real 8-band FFT JSON!)
const fftHost = document.getElementById('fftBars');
const FFT_ELS = [];
for (let i = 0; i < 16; i++) {{
  const b = document.createElement('div'); b.className = 'fbar';
  fftHost.appendChild(b);
  FFT_ELS.push(b);
}}

// Scene 3 cascading 3D clip wall
const cc0Wall = document.getElementById('cc0Wall');
const CC0_CARDS = [];
const CC0_LABELS = [
  ['wiki_speech_04.ogg', false], ['jamendo_loop_12.mp3', false], ['bell_ring_cc0.wav', true],
  ['wiki_bird_99.ogg', false], ['whoosh_air_cc0.wav', true], ['jamendo_beat_03.mp3', false],
  ['impact_sub_cc0.wav', true], ['wiki_lecture_18.ogg', false], ['click_snap_cc0.wav', true],
  ['jamendo_pad_07.mp3', false], ['wood_thud_cc0.wav', true], ['wiki_noise_77.ogg', false],
];
for (let i = 0; i < CC0_LABELS.length; i++) {{
  const [name, hero] = CC0_LABELS[i];
  const el = document.createElement('div');
  el.className = 'clip-card ' + (hero ? 'hero' : 'muted');
  el.innerHTML = `<div style="font-weight:700;margin-bottom:4px;">${{name}}</div><div style="font-size:15px;opacity:0.82;">${{hero ? 'FREESOUND · CC0 ✓' : 'SKIP · NON-SFX'}}</div>`;
  cc0Wall.appendChild(el);
  const col = i % 3;
  CC0_CARDS.push({{ el, x: [30, 405, 760][col] + (i % 2 ? 16 : -14), baseY: (i * 220) % 1080, sp: hero ? 145 : 88, hero }});
}}

// Scene 4 static real A1 Voice RMS waveform path (from mix_master.wav!)
(function buildDawWave() {{
  const p = document.getElementById('dawWavePath');
  const env = CFG.audio_env && CFG.audio_env.rms ? CFG.audio_env.rms : [];
  const N = 96;
  let top = [], bot = [];
  for (let i = 0; i < N; i++) {{
    const x = (i / (N - 1)) * 760;
    const idx = env.length ? Math.min(env.length - 1, Math.floor((i / N) * env.length)) : 0;
    const amp = env.length ? (6 + env[idx] * 30) : 12;
    top.push(`${{x.toFixed(1)}},${{(39 - amp).toFixed(1)}}`);
    bot.unshift(`${{x.toFixed(1)}},${{(39 + amp).toFixed(1)}}`);
  }}
  p.setAttribute('d', `M ${{top.join(' L ')}} L ${{bot.join(' L ')}} Z`);
}})();

// Prep SVG path lengths for crisp stroke-dashoffset animations
const slash1 = document.getElementById('slash1');
const slash2 = document.getElementById('slash2');
const SL1 = slash1.getTotalLength();
const SL2 = slash2.getTotalLength();
slash1.style.strokeDasharray = SL1;
slash2.style.strokeDasharray = SL2;
const odoSpline = document.getElementById('odoSpline');
const OSPL = odoSpline.getTotalLength();
odoSpline.style.strokeDasharray = OSPL;

// Pre-seeded deterministic 12fps film grain generator (fast canvas pixel noise!)
const grainCv = document.getElementById('grain');
const gCtx = grainCv.getContext('2d');
const gImg = gCtx.createImageData(180, 320);
let lastGrainStep = -1;
function updateGrain(t) {{
  const step = Math.floor(t * 12);
  if (step === lastGrainStep) return;
  lastGrainStep = step;
  const d = gImg.data;
  let s = (step + 1) * 1664525 + 1013904223;
  for (let i = 0; i < d.length; i += 4) {{
    s = (s * 1664525 + 1013904223) | 0;
    const v = (s >>> 24) & 255;
    d[i] = v; d[i+1] = v; d[i+2] = v; d[i+3] = 255;
  }}
  gCtx.putImageData(gImg, 0, 0);
}}

// Scene color palettes
const SCENE_PAL = [
  {{ a: 'radial-gradient(circle, rgba(255,59,92,0.42), transparent 68%)', b: 'radial-gradient(circle, rgba(217,255,63,0.34), transparent 70%)', acc: '#D9FF3F' }},
  {{ a: 'radial-gradient(circle, rgba(217,255,63,0.30), transparent 68%)', b: 'radial-gradient(circle, rgba(56,189,248,0.36), transparent 70%)', acc: '#38BDF8' }},
  {{ a: 'radial-gradient(circle, rgba(34,197,94,0.34), transparent 68%)', b: 'radial-gradient(circle, rgba(56,189,248,0.32), transparent 70%)', acc: '#4ADE80' }},
  {{ a: 'radial-gradient(circle, rgba(250,204,21,0.30), transparent 68%)', b: 'radial-gradient(circle, rgba(56,189,248,0.32), transparent 70%)', acc: '#D9FF3F' }},
  {{ a: 'radial-gradient(circle, rgba(37,99,235,0.38), transparent 68%)', b: 'radial-gradient(circle, rgba(34,197,94,0.34), transparent 70%)', acc: '#38BDF8' }},
];

function renderAt(t) {{
  t = clamp(t, 0, DUR);
  const a = audioAt(t);
  updateGrain(t);

  // Active scene lookup
  let sIdx = 0;
  for (let i = 0; i < CFG.beats.length; i++) {{
    if (t >= CFG.beats[i].scene_start && t <= CFG.beats[i].scene_end) {{ sIdx = i; break; }}
    if (t > CFG.beats[i].scene_end) sIdx = i;
  }}
  const beat = CFG.beats[sIdx] || CFG.beats[0];
  const sp = clamp((t - beat.scene_start) / Math.max(0.4, beat.scene_end - beat.scene_start));

  // Backdrop volumetric glow + Z-scrolling perspective studio floor + motes
  const pal = SCENE_PAL[sIdx] || SCENE_PAL[0];
  const ga = document.getElementById('bg-glow-a');
  const gb = document.getElementById('bg-glow-b');
  ga.style.background = pal.a;
  gb.style.background = pal.b;
  ga.style.transform = `translate3d(${{(Math.sin(t * 0.65) * 95).toFixed(1)}}px, ${{(Math.cos(t * 0.5) * 58).toFixed(1)}}px, 0) scale(${{(1 + a.rms * 0.16).toFixed(3)}})`;
  gb.style.transform = `translate3d(${{(Math.cos(t * 0.52) * 110).toFixed(1)}}px, ${{(Math.sin(t * 0.44) * 50).toFixed(1)}}px, 0) scale(${{(1 + a.peak * 0.18).toFixed(3)}})`;

  // Continuous scrolling grid & studio floor (keeps frame alive at broadcast cadence!)
  document.getElementById('back-grid').style.backgroundPosition = `${{(t * 28).toFixed(1)}}px ${{(t * 18).toFixed(1)}}px`;
  document.getElementById('floor-grid').style.backgroundPosition = `0px ${{(t * 145).toFixed(1)}}px`;

  for (let i = 0; i < MOTES.length; i++) {{
    const m = MOTES[i];
    const y = (m.by - t * m.sp * 1.45 + 19200) % 1920;
    const x = m.bx + Math.sin(t * 0.9 + m.ph) * 42 * m.dep;
    m.el.style.transform = `translate3d(${{x.toFixed(1)}}px, ${{y.toFixed(1)}}px, 0)`;
    m.el.style.opacity = (0.14 + 0.34 * a.rms * m.dep).toFixed(3);
  }}

  // Continuous gentle handheld camera breathing + damped impact shake!
  let sx = 0, sy = 0;
  for (const sh of (EV.shakes || [])) {{
    const dt = t - sh.t;
    if (dt >= 0 && dt < 0.36) {{
      const dec = Math.exp(-dt * 11.5) * sh.amp;
      sx += Math.sin(dt * 95) * dec;
      sy += Math.cos(dt * 78) * dec * 0.72;
    }}
  }}
  const camX = Math.sin(t * 0.85) * 10 + sx;
  const camY = Math.cos(t * 0.62) * 8 + sy;
  const camRot = Math.sin(t * 0.55) * 0.55;
  const camSc = 1.0 + Math.sin(t * 0.42) * 0.012 + a.rms * 0.008;
  document.getElementById('cam').style.transform = `translate3d(${{camX.toFixed(1)}}px, ${{camY.toFixed(1)}}px, 0) rotate(${{camRot.toFixed(2)}}deg) scale(${{camSc.toFixed(4)}})`;

  // Impact white/accent flash overlay
  const fl = document.getElementById('flash');
  let maxFl = 0, flCol = '#FFFFFF';
  for (const f of (EV.flashes || [])) {{
    const dt = t - f.t;
    if (dt >= 0 && dt < 0.16) {{
      const v = Math.exp(-dt * 24) * f.alpha;
      if (v > maxFl) {{ maxFl = v; flCol = f.color; }}
    }}
  }}
  fl.style.opacity = maxFl.toFixed(3);
  fl.style.background = flCol;

  // Top progress pills + pulsing live dot
  document.getElementById('liveDot').style.transform = `scale(${{(0.88 + a.rms * 0.52).toFixed(2)}})`;
  for (let i = 0; i < 5; i++) {{
    const spEl = document.getElementById('sp-' + i);
    spEl.className = 'sp' + (i < sIdx ? ' done' : (i === sIdx ? ' active' : ''));
  }}

  // Dynamic 2-line ALL-CAPS editorial kicker with blur-rise transition
  const kIn = smoother(0, 0.28, t - beat.scene_start);
  document.getElementById('kTop').textContent = beat.kicker_top || '';
  const kAcc = document.getElementById('kAcc');
  kAcc.textContent = beat.kicker_accent || '';
  kAcc.style.color = pal.acc;
  document.getElementById('kicker').style.transform = `translate3d(0, ${{(1 - kIn) * 26}}px, 0)`;
  document.getElementById('kicker').style.opacity = (0.25 + 0.75 * kIn).toFixed(3);

  // Multi-echo horizontal whip-pan blur ONLY during short cut windows (~0.24s)
  let streakAlpha = 0;
  for (let i = 0; i < CFG.beats.length; i++) {{
    const el = document.getElementById('sc-' + i);
    const bs = CFG.beats[i].scene_start, be = CFG.beats[i].scene_end;
    const isLast = i === CFG.beats.length - 1;
    const inStart = i === 0 ? -1 : bs - 0.16;
    const outEnd = isLast ? DUR + 1 : be + 0.16;
    if (t < inStart || t > outEnd) {{
      el.style.display = 'none';
      continue;
    }}
    el.style.display = 'flex';
    let tx = 0, blurPx = 0, op = 1;
    if (i > 0 && t < bs + 0.20) {{
      const uIn = smoother(bs - 0.14, bs + 0.20, t);
      tx = (1 - uIn) * 1080;
      blurPx = (1 - uIn) * 22;
      op = Math.min(1, uIn * 1.4);
      streakAlpha = Math.max(streakAlpha, (1 - Math.abs(uIn - 0.5) * 2) * 0.72);
    }}
    if (!isLast && t > be - 0.14) {{
      const uOut = smoother(be - 0.14, be + 0.14, t);
      tx -= uOut * 1120;
      blurPx = Math.max(blurPx, uOut * 22);
      op = Math.min(op, 1 - uOut * 0.9);
      streakAlpha = Math.max(streakAlpha, (1 - Math.abs(uOut - 0.5) * 2) * 0.72);
    }}
    el.style.transform = `translate3d(${{tx.toFixed(1)}}px, 0, 0)`;
    el.style.filter = blurPx > 0.6 ? `blur(${{blurPx.toFixed(1)}}px)` : 'none';
    el.style.opacity = op.toFixed(3);
  }}
  document.getElementById('whip-streak').style.opacity = streakAlpha.toFixed(3);

  // Default hide pointer cursor unless Scene 3/5 drives it
  const cursor = document.getElementById('cursor');
  cursor.style.opacity = '0';

  // ---- SCENE 1: HOOK ----
  if (document.getElementById('sc-0').style.display !== 'none') {{
    for (const pg of PG_TAGS) {{
      const px = ((pg.bx + t * 115 * pg.dir) % 1300 + 1300) % 1300 - 140;
      pg.el.style.transform = `translate3d(${{px.toFixed(1)}}px, ${{pg.y}}px, 0)`;
    }}
    const hk = EV.hook;
    const flipP = smoother(hk.flip - 0.04, hk.flip + 0.44, t);
    const ry = flipP * 180 + Math.sin(t * 1.9) * 8;
    const rx = Math.cos(t * 1.4) * 5;
    const entrySc = t < 0.32 ? popScale(t, 0.32) : 1.0;
    const cardSc = entrySc * (1 + (t >= hk.flip ? a.rms * 0.045 : 0));
    document.getElementById('s1Card3d').style.transform = `scale(${{cardSc.toFixed(3)}}) rotateY(${{ry.toFixed(2)}}deg) rotateX(${{rx.toFixed(2)}}deg)`;

    const ringSc = 0.88 + a.rms * 0.36 + Math.sin(t * 2.2) * 0.04;
    const ringEl = document.getElementById('s1Ring');
    ringEl.style.transform = `scale(${{ringSc.toFixed(3)}})`;
    ringEl.style.borderColor = t >= hk.flip ? 'rgba(217,255,63,0.62)' : 'rgba(255,59,92,0.44)';

    // Diagonal laser slash X
    const sl1p = smoother(hk.slash - 0.04, hk.slash + 0.16, t);
    const sl2p = smoother(hk.slash + 0.06, hk.slash + 0.24, t);
    slash1.style.strokeDashoffset = ((1 - sl1p) * SL1).toFixed(1);
    slash2.style.strokeDashoffset = ((1 - sl2p) * SL2).toFixed(1);

    // Glass sheen sweep on $0 back card
    const shX = lerp(-40, 145, smoother(hk.flip + 0.24, hk.flip + 0.95, t));
    document.getElementById('s1Sheen').style.left = shX.toFixed(1) + '%';

    // FREE rubber stamp slam
    const stDt = t - hk.stamp;
    const stEl = document.getElementById('s1-free-stamp');
    if (stDt >= 0) {{
      const sc = popScale(stDt, 0.28);
      stEl.style.opacity = '1';
      stEl.style.transform = `rotate(9deg) scale(${{(lerp(2.2, 1.0, clamp(stDt / 0.12)) * sc).toFixed(3)}})`;
    }} else {{
      stEl.style.opacity = '0';
    }}
  }}

  // ---- SCENE 2: LAYER 1 (HARDWARE SAMPLER + REAL FFT + LIVE PADS!) ----
  if (document.getElementById('sc-1').style.display !== 'none') {{
    for (const row of FW_ROWS) {{
      const off = ((t * row.sp * row.dir) % 680);
      row.el.style.transform = `translate3d(${{off.toFixed(1)}}px, 0, 0)`;
    }}
    const tiltY = Math.sin(t * 1.45) * 7.5;
    const tiltX = 4 + Math.cos(t * 1.2) * 3.5;
    document.getElementById('samplerCard').style.transform = `rotateY(${{tiltY.toFixed(2)}}deg) rotateX(${{tiltX.toFixed(2)}}deg)`;

    // REAL 8-band FFT interpolated cleanly across 16 bars!
    const bands = a.bands || [0,0,0,0,0,0,0,0];
    for (let i = 0; i < 16; i++) {{
      const bi = Math.floor(i / 2);
      const bn = Math.min(7, bi + 1);
      const v = i % 2 === 0 ? bands[bi] : (bands[bi] * 0.55 + bands[bn] * 0.45);
      const boost = clamp(v * 0.92 + a.rms * 0.28, 0.05, 1.0);
      FFT_ELS[i].style.height = (14 + boost * 142).toFixed(1) + 'px';
    }}
    const dbEst = (-42 + a.rms * 32).toFixed(1);
    document.getElementById('oledDb').textContent = `${{dbEst}} dB LIVE`;

    // 3 live pads synced EXACTLY to live real SFX triggers!
    const padTimes = [EV.layer1.pad_whoosh, EV.layer1.pad_impact, EV.layer1.pad_bell];
    const padCols = ['#38BDF8', '#FF5A36', '#D9FF3F'];
    for (let k = 0; k < 3; k++) {{
      const dt = t - padTimes[k];
      const btn = document.getElementById('pad-' + k);
      const led = document.getElementById('pl-' + k);
      const ring = document.getElementById('pr-' + k);
      const badge = document.getElementById('pb-' + k);
      if (dt >= -0.02 && dt < 0.72) {{
        const press = dt >= 0 ? Math.exp(-dt * 9.0) : 0;
        const glow = clamp(1 - Math.abs(dt - 0.06) / 0.66);
        btn.style.transform = `translateY(${{(press * 11).toFixed(1)}}px) scale(${{(1 - press * 0.05).toFixed(3)}})`;
        btn.style.borderColor = padCols[k];
        btn.style.boxShadow = `0 ${{(14 - press * 10).toFixed(0)}}px 0 #0A0E17, 0 0 ${{(glow * 56).toFixed(0)}}px ${{padCols[k]}}`;
        led.style.background = padCols[k];
        led.style.boxShadow = `0 0 22px ${{padCols[k]}}`;
        const rP = clamp(dt / 0.56);
        ring.style.borderColor = padCols[k];
        ring.style.opacity = dt >= 0 ? (1 - rP).toFixed(3) : '0';
        ring.style.transform = `scale(${{(0.95 + rP * 0.42).toFixed(3)}})`;
        badge.style.opacity = dt >= 0 ? (1 - Math.pow(clamp(dt / 0.68), 2)).toFixed(3) : '0';
        badge.style.transform = `translateX(-50%) translateY(${{(-rP * 20).toFixed(1)}}px) scale(${{popScale(Math.max(0.01, dt), 0.22).toFixed(2)}})`;
      }} else {{
        btn.style.transform = 'none';
        btn.style.borderColor = 'rgba(255,255,255,0.22)';
        btn.style.boxShadow = '0 14px 0 #0A0E17, 0 22px 40px rgba(0,0,0,0.55)';
        led.style.background = 'rgba(255,255,255,0.16)';
        led.style.boxShadow = 'none';
        ring.style.opacity = '0';
        badge.style.opacity = '0';
      }}
      const chip = document.getElementById('s2c-' + k);
      const cp = smoother(CFG.beats[1].scene_start + 0.3 + k * 0.22, CFG.beats[1].scene_start + 0.65 + k * 0.22, t);
      chip.style.opacity = (0.3 + 0.7 * cp).toFixed(2);
      chip.style.transform = `translateY(${{((1 - cp) * 18).toFixed(1)}}px)`;
    }}
  }}

  // ---- SCENE 3: LAYER 2 (FREESOUND CC0 WALL + TYPING + ODOMETER + STAMP) ----
  if (document.getElementById('sc-2').style.display !== 'none') {{
    const l2 = EV.layer2;
    for (const c of CC0_CARDS) {{
      const y = ((c.baseY - (t - CFG.beats[2].scene_start) * c.sp) % 1160 + 1160) % 1160 - 60;
      const rx = c.hero ? -4 : 6;
      c.el.style.transform = `translate3d(${{c.x}}px, ${{y.toFixed(1)}}px, ${{c.hero ? 40 : -30}}px) rotateX(${{rx}}deg)`;
      c.el.style.opacity = c.hero ? '0.84' : '0.32';
    }}
    const s3t = Math.sin(t * 1.25) * 4.5;
    document.getElementById('s3Core').style.transform = `rotateY(${{s3t.toFixed(2)}}deg)`;

    const query = 'freesound cc0';
    const tp = clamp((t - l2.type_start) / l2.type_dur);
    document.getElementById('searchTxt').textContent = query.slice(0, Math.round(tp * query.length));
    document.getElementById('searchCaret').style.opacity = (Math.floor(t * 4) % 2 === 0 || tp < 1) ? '1' : '0.15';

    document.getElementById('fp1').className = 'fpill' + (t >= l2.filter_1 ? ' on' : '');
    document.getElementById('fp2').className = 'fpill' + (t >= l2.filter_2 ? ' on' : '');

    // Cursor glides over & clicks filter pills
    const cP = smoother(l2.filter_1 - 0.35, l2.filter_2 + 0.15, t);
    if (t >= l2.filter_1 - 0.4 && t <= l2.filter_2 + 0.45) {{
      cursor.style.opacity = '1';
      const cx = lerp(190, 460, cP);
      const cy = lerp(475, 535, Math.sin(cP * Math.PI));
      const clk = (Math.abs(t - l2.filter_1) < 0.08 || Math.abs(t - l2.filter_2) < 0.08) ? 0.82 : 1.0;
      cursor.style.transform = `translate3d(${{cx.toFixed(0)}}px, ${{cy.toFixed(0)}}px, 0) scale(${{clk}})`;
    }}

    // Tip-synced spline + odometer (0 -> 591,899+)
    const oP = smoother(l2.odo_start - 0.2, l2.odo_end, t);
    const val = Math.round(oP * 591899);
    document.getElementById('odoNum').textContent = val.toLocaleString('en-US') + (oP >= 0.98 ? '+' : '');
    odoSpline.style.strokeDashoffset = ((1 - oP) * OSPL).toFixed(1);
    const pt = odoSpline.getPointAtLength(Math.max(0.01, oP * OSPL));
    document.getElementById('odoTip').setAttribute('cx', pt.x.toFixed(1));
    document.getElementById('odoTip').setAttribute('cy', pt.y.toFixed(1));

    // Stacked comparison bars
    const bp3 = smoother(CFG.beats[2].scene_start + 0.5, l2.odo_end, t);
    document.getElementById('sb0').style.width = (bp3 * 92).toFixed(1) + '%';
    document.getElementById('sb1').style.width = (bp3 * 36).toFixed(1) + '%';
    document.getElementById('sb2').style.width = (bp3 * 54).toFixed(1) + '%';

    // CC0 SAFE rubber stamp slam
    const stDt = t - l2.stamp;
    const stEl = document.getElementById('s3-stamp');
    if (stDt >= 0) {{
      const sc = popScale(stDt, 0.28);
      stEl.style.opacity = '1';
      stEl.style.transform = `rotate(-8deg) scale(${{(lerp(2.1, 1.0, clamp(stDt / 0.12)) * sc).toFixed(3)}})`;
    }} else {{
      stEl.style.opacity = '0';
    }}
  }}

  // ---- SCENE 4: LAYER 3 (MINIATURE DAW TIMELINE + RACING -14.0 LUFS METER!) ----
  if (document.getElementById('sc-3').style.display !== 'none') {{
    const l3 = EV.layer3;
    const b3 = CFG.beats[3];
    const dRotY = Math.sin(t * 1.35) * 5.2;
    document.getElementById('dawCard').style.transform = `rotateY(${{dRotY.toFixed(2)}}deg) rotateX(2.5deg)`;

    const phP = clamp((t - b3.scene_start) / Math.max(1.0, b3.scene_end - b3.scene_start - 0.15));
    const laneLeft = 144, laneRight = 856;
    document.getElementById('playhead').style.left = lerp(laneLeft, laneRight, phP).toFixed(1) + 'px';

    for (let k = 0; k < 4; k++) {{
      const sEl = document.getElementById('sblk-' + k);
      const snapDt = t - l3.snaps[k];
      if (snapDt < 0) {{
        sEl.style.opacity = '0.22';
        sEl.style.transform = 'translateY(-28px) scale(0.88)';
      }} else {{
        const sc = popScale(snapDt, 0.24);
        sEl.style.opacity = '1';
        sEl.style.transform = `translateY(0) scale(${{sc.toFixed(3)}})`;
      }}
    }}

    // Racing LUFS gauge climbing during real riser_1s -> slams -14.0 LUFS on impact_boom_drop!
    const riseP = smoother(l3.riser_start - 0.35, l3.lufs_lock, t);
    const lufsNow = lerp(-24.0, -14.0, riseP);
    const locked = t >= l3.lufs_lock;
    document.getElementById('lufsRead').textContent = (locked ? '-14.0' : lufsNow.toFixed(1)) + ' LUFS';
    document.getElementById('lufsRead').style.color = locked ? '#4ADE80' : '#D9FF3F';
    document.getElementById('lufsFill').style.width = lerp(18, 74, riseP).toFixed(1) + '%';
    const irp = document.getElementById('inRangePill');
    irp.style.opacity = locked ? '1' : '0.25';
    irp.style.transform = locked ? `scale(${{popScale(t - l3.lufs_lock, 0.28).toFixed(3)}})` : 'scale(0.92)';
    const lb = document.getElementById('lockBadge');
    lb.style.opacity = (t >= l3.snaps[2]) ? '1' : '0.35';
    lb.style.transform = (t >= l3.snaps[2]) ? `scale(${{popScale(t - l3.snaps[2], 0.25).toFixed(3)}})` : 'scale(0.95)';

    // REAL audio-driven stereo L/R meters
    document.getElementById('dVuL').style.width = clamp(12 + a.rms * 82, 8, 96).toFixed(1) + '%';
    document.getElementById('dVuR').style.width = clamp(10 + a.peak * 78, 8, 96).toFixed(1) + '%';
  }}

  // ---- SCENE 5: CTA DM FUNNEL (CAPTIONS STAY ON!) ----
  if (document.getElementById('sc-4').style.display !== 'none') {{
    const cta = EV.cta;
    const b4 = CFG.beats[4];
    const s5t = Math.sin(t * 1.3) * 4.0;
    document.getElementById('s5Wrap').style.transform = `rotateY(${{s5t.toFixed(2)}}deg)`;

    for (let k = 0; k < 3; k++) {{
      const mp = smoother(b4.scene_start + k * 0.14, b4.scene_start + 0.42 + k * 0.14, t);
      const el = document.getElementById('sm' + k);
      el.style.opacity = mp.toFixed(3);
      el.style.transform = `translateY(${{((1 - mp) * 24).toFixed(1)}}px)`;
    }}

    const followed = t >= cta.follow_click;
    const fBtn = document.getElementById('dmFollow');
    fBtn.textContent = followed ? 'Following ✓' : 'Follow';
    fBtn.className = 'dm-follow' + (followed ? ' following' : '');
    if (followed) {{
      fBtn.style.transform = `scale(${{popScale(t - cta.follow_click, 0.24).toFixed(3)}})`;
    }} else fBtn.style.transform = 'none';

    if (t >= cta.follow_click - 0.42 && t <= cta.follow_click + 0.35) {{
      cursor.style.opacity = '1';
      const uC = smoother(cta.follow_click - 0.42, cta.follow_click, t);
      const clk = Math.abs(t - cta.follow_click) < 0.08 ? 0.80 : 1.0;
      cursor.style.transform = `translate3d(${{lerp(660, 865, uC).toFixed(0)}}px, ${{lerp(820, 620, uC).toFixed(0)}}px, 0) scale(${{clk}})`;
    }}

    const kw = CFG.cta_keyword;
    const kP = clamp((t - cta.comment_type) / 0.42);
    document.getElementById('dmTyped').textContent = kw.slice(0, Math.round(kP * kw.length));
    document.getElementById('dmCaret').style.opacity = (kP > 0 && kP < 1) || Math.floor(t * 4) % 2 === 0 ? '1' : '0.15';

    const showTyping = t >= cta.typing_dots && t < cta.dm_sent;
    const typEl = document.getElementById('dmTyping');
    typEl.style.display = showTyping ? 'block' : 'none';
    if (showTyping) typEl.textContent = '• '.repeat(1 + (Math.floor(t * 7) % 3)).trim();

    const showReply = t >= cta.dm_sent - 0.08;
    const repEl = document.getElementById('dmReply');
    repEl.style.display = showReply ? 'block' : 'none';
    if (showReply) repEl.style.transform = `scale(${{popScale(t - (cta.dm_sent - 0.08), 0.26).toFixed(3)}})`;

    const badgeEl = document.getElementById('dmSentBadge');
    badgeEl.style.display = t >= cta.dm_sent ? 'block' : 'none';
    if (t >= cta.dm_sent) badgeEl.style.transform = `scale(${{popScale(t - cta.dm_sent, 0.25).toFixed(3)}})`;
  }}

  // ---- SIGNATURE YELLOW-CORNER SELECTION-BOX CAPTIONS (ON FOR ALL 5 SCENES!) ----
  const capLine = document.getElementById('capLine');
  let activeChunk = CFG.chunks[0] || null;
  for (const ch of CFG.chunks) {{
    if (t >= ch.start - 0.04 && t <= ch.end + 0.20) {{ activeChunk = ch; break; }}
    if (t > ch.end) activeChunk = ch;
  }}
  if (activeChunk && activeChunk.words.length) {{
    let activeW = 0;
    for (let i = 0; i < activeChunk.words.length; i++) {{
      if (t >= activeChunk.words[i].start - 0.015) activeW = i;
    }}
    const wDt = Math.max(0, t - activeChunk.words[activeW].start);
    const wPop = 1 + (popScale(wDt, 0.18) - 1) * 0.45;
    capLine.innerHTML = activeChunk.words.map((w, i) => {{
      const esc = String(w.text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      if (i === activeW) {{
        return `<span class="cw active" style="transform:scale(${{wPop.toFixed(3)}})">${{esc}}<i class="node n-tl"></i><i class="node n-tr"></i><i class="node n-bl"></i><i class="node n-br"></i></span>`;
      }}
      return `<span class="cw${{i < activeW ? ' past' : ''}}">${{esc}}</span>`;
    }}).join('');
  }}

  // ---- SAFE STUDIO FOOTER (real audio VU + chapter progress) ----
  document.getElementById('scrubFill').style.width = (clamp(t / DUR) * 100).toFixed(2) + '%';
  const chLabels = ['HOOK', 'FOLEY PADS', 'CC0 SEARCH', 'DAW MASTER', 'GET REPO'];
  document.getElementById('scrubCh').textContent = `0${{sIdx + 1}} / 05 · ${{chLabels[sIdx] || 'STUDIO'}}`;
  document.getElementById('timeCode').textContent = `${{fmtTime(t)}} / ${{fmtTime(DUR)}}`;
  document.getElementById('fVuL').style.width = clamp(8 + a.rms * 88, 6, 98).toFixed(1) + '%';
  document.getElementById('fVuR').style.width = clamp(6 + a.peak * 84, 6, 98).toFixed(1) + '%';
}}

window.__seek = async (t) => {{ renderAt(t); return true; }};
window.__glRenderer = 'html-contentlab-editorial-v2';

(async () => {{
  try {{
    await document.fonts.ready;
    renderAt(0.18);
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
    if not path or not path.exists():
        raise FileNotFoundError(f"Spec/queue file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        if script_id:
            for item in data:
                if item.get("id") == script_id:
                    return item
            raise KeyError(f"Script ID not found in {path}: {script_id}")
        return data[0]
    return data


def _copy_fonts(work_dir: Path) -> None:
    dst = work_dir / "fonts"
    dst.mkdir(exist_ok=True)
    for fn in FONT_FILES:
        src = FONTS_SRC / fn
        if src.exists():
            shutil.copy2(src, dst / fn)


def render_contentlab(
    spec: dict[str, Any],
    probe: bool = False,
    out_dir: Path | None = None,
    *,
    reuse_vo: bool = False,
    keep_vo: bool = False,
) -> dict[str, Any]:
    spec = _apply_v2_spec_defaults(spec)
    rid = str(spec.get("id") or "clab_01_zero_dollar_sfx_stack")
    work_dir = out_dir or (OUT_ROOT / rid)
    work_dir.mkdir(parents=True, exist_ok=True)
    _copy_fonts(work_dir)

    cap_path = work_dir / "caption.txt"
    cap_lines = spec.get("caption_lines") or [str(spec.get("title") or rid)]
    cap_path.write_text("\n".join(str(x) for x in cap_lines) + "\n", encoding="utf-8")

    qa_path = work_dir / "qa_strip.jpg"
    html_path = work_dir / "scene.html"
    node_bin = _resolve_node()

    if probe:
        beats, all_words, duration = _build_probe_timings(spec)
        events, _, _ = _build_timeline_events_and_cues(beats, all_words, duration)
        fake_env = {
            "fps": 30,
            "rms": [0.35 + 0.35 * abs(math.sin(i * 0.25)) for i in range(int(duration * 30) + 5)],
            "peak": [0.45 + 0.45 * abs(math.sin(i * 0.33)) for i in range(int(duration * 30) + 5)],
            "bands": [[0.25 + 0.65 * abs(math.sin(i * 0.22 + b * 0.8)) for b in range(8)] for i in range(int(duration * 30) + 5)],
        }
        html_path.write_text(_build_html_v2(spec, beats, all_words, events, fake_env, duration), encoding="utf-8")
        # Probe across ALL 5 scenes + live pad + flip + stamp + lock + CTA!
        probe_times = [
            0.35,
            events["hook"]["flip"] + 0.55,
            events["layer1"]["pad_impact"] + 0.08,
            events["layer2"]["odo_end"] + 0.10,
            events["layer2"]["stamp"] + 0.20,
            events["layer3"]["snaps"][3] + 0.20,
            events["layer3"]["lufs_lock"] + 0.18,
            events["cta"]["dm_sent"] + 0.15,
        ]
        cmd = [
            node_bin, str(RENDER_MJS),
            "--html", str(html_path), "--root", str(work_dir),
            "--duration", str(duration), "--fps", "30",
            "--probe", "--times", ",".join(f"{x:.2f}" for x in probe_times),
            "--qa", str(qa_path),
            "--angle", "auto",
        ]
        subprocess.run(cmd, check=True)
        return {"id": rid, "mode": "probe", "duration": duration, "html": str(html_path), "qa_strip": str(qa_path)}

    # 1. Synthesize VO via tts.py v3 synthesize_timeline() (strict faster_whisper gate!)
    vo_path, beats, all_words, duration, vo_meta, temp_files = _synthesize_vo_v2(spec, work_dir, reuse_vo=reuse_vo)

    # 2. Compute exact word-synced events, 24+ real SFX cues & silence vacuums
    events, cues, silence_windows = _build_timeline_events_and_cues(beats, all_words, duration)

    # 3. Master broadcast audio via sfx_engine.py v2 (tighten_dead_air=False + real RMS/FFT JSON!)
    wav_path = work_dir / "mix_master.wav"
    rms_json = work_dir / "audio_rms.json"
    audio_rep = master_reel_audio(
        vo_path=vo_path,
        cues=cues,
        out_wav=wav_path,
        duration=duration,
        music_mood=str(spec.get("music_mood") or "editorial_pulse"),
        tighten_dead_air=False,
        vo_duck_db=-14.0,
        silence_windows=silence_windows,
        climax_at=events["layer3"]["lufs_lock"],
        tail_fade_s=0.65,
        audio_rms_path=rms_json,
        pitch_variation=True,
    )
    audio_env = json.loads(rms_json.read_text(encoding="utf-8"))

    # 4. Write scene.html WITH real audio envelope embedded & render MP4 straight via ffmpeg pipe
    html_path.write_text(_build_html_v2(spec, beats, all_words, events, audio_env, duration), encoding="utf-8")
    out_mp4 = work_dir / "final_reel.mp4"
    cmd = [
        node_bin, str(RENDER_MJS),
        "--html", str(html_path), "--root", str(work_dir),
        "--duration", str(duration), "--fps", "30",
        "--audio", str(wav_path),
        "--out", str(out_mp4),
        "--qa", str(qa_path),
        "--angle", "auto",
    ]
    subprocess.run(cmd, check=True)

    # 5. Disk hygiene: delete intermediate _vo_*.wav files after muxing!
    if not keep_vo:
        for tf in temp_files:
            try:
                tf.unlink(missing_ok=True)
            except Exception:
                pass
    # Also remove any stray older _vo_* wav chunks if present
    if not keep_vo:
        for stray in work_dir.glob("_vo_*.wav"):
            try:
                stray.unlink(missing_ok=True)
            except Exception:
                pass

    meta_out = {
        "id": rid,
        "mode": "render",
        "mp4": str(out_mp4),
        "qa_strip": str(qa_path),
        "caption": str(cap_path),
        "duration_s": duration,
        "vo": vo_meta,
        "audio": {
            "music_source": audio_rep["music_source"],
            "lufs": audio_rep["lufs"],
            "true_peak_db": audio_rep["true_peak_db"],
            "crest_db": audio_rep["crest_db"],
            "crest_med_db": audio_rep["crest_med_db"],
            "rms_db": audio_rep["rms_db"],
            "dr_db": audio_rep["dr_db"],
            "silence_pct": audio_rep["silence_pct"],
            "avsync_max_lag_ms": audio_rep["avsync_max_lag_ms"],
            "avsync_passed": audio_rep["avsync_passed"],
            "cues_count": len(audio_rep["cues_placed"]),
        },
        "events": events,
    }
    (work_dir / "render_report.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
    return meta_out


def main() -> None:
    ap = argparse.ArgumentParser(description="Render ContentLab Editorial Motion Reel v2")
    ap.add_argument("--spec", type=Path, default=None)
    ap.add_argument("--queue", type=Path, default=ROOT / "queue" / "scripts_pack_100k_wave2.json")
    ap.add_argument("--id", default="clab_01_zero_dollar_sfx_stack")
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--reuse-vo", action="store_true")
    ap.add_argument("--keep-vo", action="store_true")
    args = ap.parse_args()

    spec = _load_spec(args.spec, args.queue, args.id)
    res = render_contentlab(spec, probe=args.probe, out_dir=args.out_dir, reuse_vo=args.reuse_vo, keep_vo=args.keep_vo)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
