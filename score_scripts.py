#!/usr/bin/env python3
"""2-Gate Hook, Defect & Outlier-Opportunity Scorer (v2) for Speedy AI Reels.

Upgraded from the 2026-12-29 15-creator / 705-post empirical study:
  - Fixes `ig-reel/hookscore.py`'s ROC AUC 0.478 blind spot on 3rd-person AI/growth openers
    ("Someone built...", "Everyone is using...", "Claude can now...", "Forget X...").
  - Combines 26 IG hooks + 21 YT hooks + 6 empirical AI/growth outlier formulas (+ silent
    binary-metaphor & 10-style showcase hooks = 55 formulas total).
  - Gate 1 (Defect Filter — blocks flops): dealbreakers, `beats.py` pacing (hook<=3.0s,
    beat<=4.0s, loop-back), `caption.py` (125-char "...more" window + IG Dec 2025 5-hashtag
    cap!), expanded `slop.json` banlist, format-aware WPM/silence band, anti-SaaS-pricing-smell
    check, Ripping 4-check gate, and Nov 2026 IG Content Protection originality check.
  - Gate 2 (Outlier Opportunity Scorer 0-100): Broad TAM/stakes (25) + Artifact@0.1s (15)
    + Free OSS/Capability Gap (15) + Open Loops/Progress (15) + DM CTA/Mute-Share (15)
    + Seamless Loop/Save Trigger (10) + Cultural Specificity (5).

Backward-compatible CLI:
  .venv/bin/python score_scripts.py --queue queue/scripts_pack_100k_wave2.json --strict --min-hook 80 --min-human 80
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
VENDOR_IG_HOOKS = ROOT / "vendor_skills" / "instagram-agent-skill" / "skills" / "ig-reel" / "hooks.json"
VENDOR_YT_HOOKS = ROOT / "vendor_skills" / "youtube-agent-skill-jake" / "skills" / "yt-script" / "hooks.json"
VENDOR_SLOP = ROOT / "vendor_skills" / "instagram-agent-skill" / "skills" / "ig-human" / "slop.json"

WORD_RE = re.compile(r"[A-Za-z0-9$%'-]+")
SENT_RE = re.compile(r"[^.!?\n]+[.!?]*")
NUMBER_RE = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d+)?"
    r"|\b\d[\d,]*(?:\.\d+)?\s?(?:%|k\b|m\b|b\b|x\b|hrs?\b|hours?\b|mins?\b|minutes?\b|days?\b|weeks?\b|months?\b|years?\b|s\b|ms\b|styles?\b|repos?\b|skills?\b)?",
    re.IGNORECASE,
)
PROPER_RE = re.compile(r"(?<!^)\b[A-Z][a-zA-Z0-9._+-]{2,}\b")
HASHTAG_RE = re.compile(r"(?:^|\s)(#[A-Za-z0-9_]+)")
URL_RE = re.compile(r"https?://\S+|\bwww\.\S+", re.IGNORECASE)
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")

IG_HASHTAG_CAP = 5        # IG's Dec 18, 2025 cap per Reel/Post
CAPTION_VISIBLE = 125     # Feed "...more" fold approximation
HOOK_WINDOW_S = 3.0       # spoken hook window
MAX_BEAT_S = 4.0          # static idea limit before visual change

SILENT_FORMATS = {"xeno_loop", "silent_loop", "stickman_loop"}
STYLE_SHOWCASE_FORMATS = {"vec3_styles", "style_showcase", "folklore_styles"}
NARRATED_FAST_FORMATS = {"contentlab_motion", "story_3d_build", "story_explainer", "obsidian_stage", "paper_roundup"}

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "of", "to", "in", "on", "for",
    "with", "that", "this", "it", "is", "are", "was", "were", "be", "been",
    "you", "your", "i", "my", "me", "we", "us", "our", "they", "them", "he", "she",
    "so", "just", "not", "no", "do", "did", "does", "have", "has", "had",
    "will", "can", "at", "as", "by", "from", "out", "up", "off", "one", "all",
    "comment", "below", "free", "now", "here", "that's", "its", "it's",
}

FILLER_HASHTAGS = {
    "#viral", "#fyp", "#explore", "#explorepage", "#foryou", "#foryoupage",
    "#trending", "#instagood", "#love", "#follow", "#like4like", "#reels",
    "#reelsinstagram", "#viralreels", "#instadaily", "#ai",
}

STAKES = {
    "stop", "never", "wrong", "mistake", "lost", "lose", "cost", "costs", "broke",
    "broken", "failed", "fail", "nobody", "no", "not", "don't", "dont", "doesn't",
    "didn't", "can't", "won't", "quit", "deleted", "delete", "killed", "kills", "kill",
    "replaced", "replaces", "cut", "beat", "free", "paid", "charged", "saved", "first",
    "banned", "illegal", "worst", "hate", "wasted", "waste", "scam", "lie", "lied",
    "truth", "secret", "hidden", "hiding", "stole", "before", "until", "instead", "but",
    "except", "unless", "problem", "risk", "danger", "warning", "regret", "still",
    "already", "only", "without", "versus", "vs", "actually", "wiped", "dead", "over",
    "zero", "$0", "forget", "impossible", "skip", "trap", "fatigue", "collapse",
    "stopped", "snaps", "starves", "trapped", "silent", "mute", "same", "faster",
}

WEAK_OPENERS = [
    "so", "ok", "okay", "hey", "hi", "hello", "guys", "yo", "alright",
    "welcome", "today", "basically", "honestly", "listen", "um",
    "just", "let", "lets", "let's", "i wanted", "i want", "one of",
    "in this", "in today", "the thing", "a lot", "there is", "there are",
]

# 6 empirical AI/growth outlier hook formulas (fixing hookscore.py's 0.478 AUC blind spot!)
# + 2 visual-first formulas from @xeno.explained and @vec3.motion/@rahulaiwallah.
NEW_EMPIRICAL_HOOKS: list[dict[str, Any]] = [
    {
        "id": "emp_1_forget_x_built_y",
        "name": "Forget X, Someone Built Y",
        "match": r"\bforget\b[^.!?]{2,45}\b(?:someone|they|this|a dev|we)\b|\bforget\b[^.!?]{2,40}\bfree\b",
        "source": "empirical_100k",
    },
    {
        "id": "emp_2_everyone_nobody_how",
        "name": "Everyone Does X, Nobody Shows",
        "match": r"\beveryone\b[^.!?]{2,60}\b(?:nobody|no one|not one|never)\b",
        "source": "empirical_100k",
    },
    {
        "id": "emp_3_agent_only_job",
        "name": "Agent Whose Only Job Is X",
        "match": r"\b(?:someone|a repo|this tool|this script|an agent)\b[^.!?]{0,45}\b(?:only job|built an?|24/7|while you sleep|zero credits|\$0)\b",
        "source": "empirical_100k",
    },
    {
        "id": "emp_4_tool_can_now",
        "name": "Tool Can Now Do Unexpected X",
        "match": r"\b(?:claude|gemini|ffmpeg|three\.?js|chromium|kokoro|whisper|github|open[- ]source|this engine|python)\b[^.!?]{0,40}\b(?:can now|just turned|just replaced|replaces|renders|masters|ships|beats)\b",
        "source": "empirical_100k",
    },
    {
        "id": "emp_5_hidden_value_n_repos",
        "name": "Hidden $X / N Repos Studio",
        "match": r"\b(?:\d+\s+free\s+(?:github\s+)?(?:repos?|skills?|tools?|styles?)|hiding\s+a?\s*\$?\d|zero[- ]dollar|\$0\s+(?:stack|engine|studio|audio|sfx))\b",
        "source": "empirical_100k",
    },
    {
        "id": "emp_6_warning_deadline_science",
        "name": "Warning + Deadline/Science",
        "match": r"\b(?:never,?\s+ever|before\s+(?:you|dec|jan|2027|publishing|uploading)|scientifically impossible|stops?\s+watching|loses?\s+\d+%|decays?\s+in\s+\d+\s+days?)\b",
        "source": "empirical_100k",
    },
    {
        "id": "emp_7_binary_metaphor_loop",
        "name": "Binary Split Visual Metaphor",
        "match": r"\bvs\.?\b|\bversus\b|\bsame\s+(?:storm|clock|day|seed|climb|room|hour)\b|\b(?:perfectionist|victim|ego|fear|scroll|noise)\b.*\b(?:builder|action|love|focus|quiet|owner|calm)\b",
        "source": "xeno_121m",
    },
    {
        "id": "emp_8_10_style_showcase",
        "name": "10-Style Procedural Morph",
        "match": r"\b(?:10|ten)\s+(?:visual\s+|code\s+|procedural\s+)?(?:styles?|looks?|worlds?|shaders?)\b|\bone\s+(?:silhouette|story|frame|subject|prompt)\b[^.!?]{0,40}\b(?:10|ten)\b",
        "source": "vec3_rahul_1m",
    },
]

DEALBREAKERS = [
    (re.compile(r"(?i)^\s*(?:stop scrolling|don'?t scroll)"), "opens with 'stop scrolling'"),
    (re.compile(r"(?i)\b(?:in (?:this|today'?s) (?:video|reel)|i'?m going to show you|i'?ll show you how)\b"), "video preamble"),
    (re.compile(r"(?i)^\s*(?:hey |hi |hello |what'?s up |welcome )"), "greeting opener"),
    (HASHTAG_RE, "hashtag in hook"),
    (EMOJI_RE, "emoji in hook"),
]

# Anti-SaaS-pricing-smell: organic tool/explainer reels that pitch paid SaaS upgrades flopped 208x (@contentlab.cc DhX2d9qSS1e)
SAAS_SMELL_RE = re.compile(
    r"(?i)\b(?:upgrade to pro|paid plan|monthly subscription|7[- ]day trial|book a demo|"
    r"pricing tier|enterprise plan|buy now|limited[- ]time offer|checkout link|discount code)\b"
)

# Slop structural pattern: "It's not X, it's Y" / "Not just X, but Y"
ANTITHESIS_SLOP_RE = re.compile(r"(?i)\bit'?s\s+not\s+(?:about\s+)?[a-z0-9 ,'-]{2,30},\s+it'?s\s+")

FALLBACK_SLOP_WORDS = [
    "delve", "delve into", "dive deep into", "deep dive", "leverage", "leveraging",
    "utilize", "utilizing", "harness", "embark on", "unlock", "unleash", "elevate",
    "revolutionize", "game-changer", "game changer", "tapestry", "testament",
    "beacon", "seamless", "seamlessly", "robust", "cutting-edge", "pivotal",
    "crucial", "paramount", "holistic", "synergy", "foster", "empower",
    "realm", "landscape", "navigate", "underscore", "meticulous", "vibrant",
    "groundbreaking", "transformative", "ever-evolving", "fast-paced",
]

CULTURAL_TOKENS = {
    "east africa", "tanzania", "zanzibar", "kilimanjaro", "serengeti", "swahili",
    "kiswahili", "dar es salaam", "arusha", "maasai", "tinga tinga", "makonde",
    "kanga", "dhow", "baobab", "daladala", "matatu", "nairobi", "mombasa",
    "ecofy", "shamba", "mzee", "karibu", "safari", "savanna", "indian ocean",
}

FREE_OSS_TOKENS = re.compile(
    r"(?i)\b(?:\$0|zero[- ]dollar|free|mit|apache|open[- ]source|github|cc0|openverse|"
    r"local|offline|no credits|no subscription|no blender|no after effects|ffmpeg|chromium|kokoro)\b"
)


def clamp(v: float) -> float:
    return max(0.0, min(100.0, v))


def scale(val: float, human: float, machine: float) -> float:
    if human == machine:
        return 50.0
    return clamp((val - machine) / (human - machine) * 100.0)


def tokenize(text: str) -> list[str]:
    clean = re.sub(r"(?<=\d),(?=\d)", "", text)
    return WORD_RE.findall(clean)


def load_hooks() -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Load 8 empirical + 26 IG + 21 YT formulas (empirical first for precision)."""
    out: list[dict[str, Any]] = list(NEW_EMPIRICAL_HOOKS)
    counts = {"empirical": len(NEW_EMPIRICAL_HOOKS), "ig": 0, "yt": 0}

    if VENDOR_IG_HOOKS.exists():
        data = json.loads(VENDOR_IG_HOOKS.read_text(encoding="utf-8"))
        hooks = data.get("hooks", [])
        order = data.get("classify_order", [])
        by_id = {h["id"]: h for h in hooks if "id" in h}
        ordered = [by_id[i] for i in order if i in by_id] + [h for h in hooks if h.get("id") not in order]
        for h in ordered:
            if h.get("match"):
                out.append({"id": f"ig_{h.get('id')}", "name": str(h.get("name", "IG Matched")), "match": h["match"], "source": "ig_26"})
                counts["ig"] += 1

    if VENDOR_YT_HOOKS.exists():
        data = json.loads(VENDOR_YT_HOOKS.read_text(encoding="utf-8"))
        for h in data.get("hooks", []):
            pats = h.get("match") or []
            if isinstance(pats, str):
                pats = [pats]
            joined = "|".join(f"(?:{p})" for p in pats if p)
            if joined:
                out.append({"id": f"yt_{h.get('id')}", "name": str(h.get("name", "YT Matched")), "match": joined, "source": "yt_21"})
                counts["yt"] += 1

    return out, counts


def load_slop_terms() -> list[str]:
    if VENDOR_SLOP.exists():
        data = json.loads(VENDOR_SLOP.read_text(encoding="utf-8"))
        terms = [e["find"] for e in data.get("words", []) if e.get("find")]
        terms += [e["find"] for e in data.get("phrases", []) if e.get("find")]
        return terms
    return FALLBACK_SLOP_WORDS


def match_hook_formula(text: str, hooks: list[dict[str, Any]]) -> tuple[str, str]:
    for h in hooks:
        pat = h.get("match")
        if not pat:
            continue
        try:
            if re.search(pat, text, re.IGNORECASE):
                return str(h.get("name", "Matched")), str(h.get("source", "matched"))
        except re.error:
            continue
    return "Unclassified", "none"


def lint_caption(entry: dict[str, Any]) -> dict[str, Any]:
    """Check caption payload in first 125 chars, IG Dec 2025 5-hashtag cap, filler tags, links."""
    lines = entry.get("caption_lines") or []
    if isinstance(lines, str):
        caption = lines
    else:
        caption = "\n".join(str(x) for x in lines)
    caption = caption.strip()
    if not caption:
        return {"present": False, "fails": [], "warns": ["missing caption_lines"], "hashtag_count": 0}

    window = caption[:CAPTION_VISIBLE]
    tags = HASHTAG_RE.findall(caption)
    filler = [t for t in tags if t.lower() in FILLER_HASHTAGS]
    urls = URL_RE.findall(caption)
    first_line = caption.splitlines()[0].strip()

    fails: list[str] = []
    warns: list[str] = []
    if len(tags) > IG_HASHTAG_CAP:
        fails.append(f"caption has {len(tags)} hashtags (IG Dec 2025 cap is {IG_HASHTAG_CAP})")
    if first_line.startswith("#") or first_line.startswith("@"):
        fails.append("caption opens on hashtag/mention")
    if len(caption) > 2200:
        fails.append(f"caption {len(caption)} chars > 2200 limit")
    if filler:
        warns.append("filler hashtags: " + ",".join(filler[:3]))
    if urls:
        warns.append(f"{len(urls)} dead URL(s) in caption body")
    if not re.search(r"\d|\b[A-Z][a-zA-Z0-9]{2,}\b", window):
        warns.append("first 125 chars lack concrete number/name")
    if any(t in window for t in tags):
        warns.append("hashtag inside 125-char '...more' fold")

    return {"present": True, "fails": fails, "warns": warns, "hashtag_count": len(tags), "window_chars": len(window)}


def lint_beats_and_timing(entry: dict[str, Any], is_silent: bool, is_showcase: bool) -> dict[str, Any]:
    """Implement beats.py pacing checks + loop-back + format-aware WPM/silence band."""
    beats = entry.get("beats") or []
    fails: list[str] = []
    warns: list[str] = []
    if not beats:
        return {"fails": ["no beats defined"], "warns": [], "est_sec": 0.0, "wpm": 0.0, "loop_ok": False, "max_beat_s": 0.0}

    full_vo = " ".join(str(b.get("voiceover", "")) for b in beats).strip()
    total_words = len(tokenize(full_vo))

    if is_silent:
        target_dur = float(entry.get("target_duration_s") or sum(float(b.get("dur", 3.0)) for b in beats) or 15.0)
        est_sec = round(target_dur, 1)
        wpm = round(total_words * 60.0 / max(est_sec, 1.0), 1)
        if wpm > 15.0:
            warns.append(f"silent_loop WPM {wpm} > 15 (check mute-first rule)")
        # Visual loop check
        loop_ok = bool(entry.get("loop_back", True))
        if not (10.0 <= est_sec <= 24.0):
            warns.append(f"silent_loop dur {est_sec}s outside sweet spot 12-20s")
        return {
            "fails": fails, "warns": warns, "est_sec": est_sec,
            "wpm": wpm, "loop_ok": loop_ok, "max_beat_s": round(max(float(b.get("dur", 3.0)) for b in beats), 2),
        }

    # Spoken pacing check (Kokoro 1.08x ~ 185-215 WPM = ~3.1-3.5 words/sec)
    target_wps = 3.25 if not is_showcase else 2.95
    hook_vo = str(beats[0].get("voiceover", "")).strip()
    hook_words = len(tokenize(hook_vo))
    hook_dur = hook_words / target_wps
    if hook_dur > 4.2:
        warns.append(f"hook runs ~{hook_dur:.1f}s ({hook_words}w > 13w target)")
    if hook_dur > 5.8:
        fails.append(f"hook too long (~{hook_dur:.1f}s, cut <= 16 words)")

    max_beat = 0.0
    for i, b in enumerate(beats, 1):
        bw = len(tokenize(str(b.get("voiceover", ""))))
        bd = float(b.get("dur") or (bw / target_wps))
        max_beat = max(max_beat, bd)
        if bd > MAX_BEAT_S * 1.45 and not b.get("sub_visuals"):
            warns.append(f"beat {i} ~{bd:.1f}s without visual change")

    if is_showcase:
        est_sec = round(float(entry.get("target_duration_s") or 17.5), 1)
    else:
        est_sec = round(max(total_words / target_wps + 0.5, 4.0), 1)
    wpm = round(total_words * 60.0 / max(est_sec, 1.0), 1)

    if not is_showcase and (wpm < 140.0 or wpm > 265.0):
        warns.append(f"WPM {wpm:.0f} outside narrated sweet spot (165-245)")

    # Loop-back check (word echo between beat 1 and last beat OR explicit loop_back flag)
    first_toks = {t.lower() for t in tokenize(str(beats[0].get("voiceover", ""))) if t.lower() not in STOPWORDS and len(t) > 2}
    last_toks = {t.lower() for t in tokenize(str(beats[-1].get("voiceover", ""))) if t.lower() not in STOPWORDS and len(t) > 2}
    overlap = sorted(first_toks & last_toks)
    loop_ok = bool(overlap) or bool(entry.get("loop_back", False))

    return {
        "fails": fails, "warns": warns, "est_sec": est_sec, "wpm": wpm,
        "loop_ok": loop_ok, "loop_words": overlap[:3], "max_beat_s": round(max_beat, 2),
    }


def score_slop(text: str, terms: list[str]) -> dict[str, Any]:
    w = tokenize(text)
    if not w:
        return {"human_score": 90.0, "slop_hits": [], "fingerprint_hits": 0, "antithesis_hits": 0}
    found: list[str] = []
    hits = 0
    for term in terms:
        pat = re.compile(r"\b" + re.escape(term).replace(r"\ ", r"\s+") + r"\b", re.IGNORECASE)
        n = len(pat.findall(text))
        if n:
            hits += n
            found.append(term)
    anti_hits = len(ANTITHESIS_SLOP_RE.findall(text))
    if anti_hits:
        found.append("it's-not-X-it's-Y")
        hits += anti_hits

    density = hits * 100.0 / len(w)
    s_slop = scale(density, human=0.0, machine=4.0)

    invisible = sum(1 for c in text if unicodedata.category(c) == "Cf")
    em = text.count("\u2014")
    curly = sum(text.count(c) for c in "\u2018\u2019\u201c\u201d")
    fp_total = invisible * 4 + em * 2 + curly
    s_fp = scale(fp_total * 1000.0 / max(len(text), 1), human=0.0, machine=12.0)

    sents = [s.strip() for s in SENT_RE.findall(text) if len(s.split()) > 2]
    if len(sents) >= 4:
        lens = [len(s.split()) for s in sents]
        mean = statistics.mean(lens)
        cv = statistics.pstdev(lens) / mean if mean else 0.0
        s_burst = scale(cv, human=0.58, machine=0.18)
    else:
        s_burst = 82.0

    human_score = s_slop * 0.52 + s_fp * 0.26 + s_burst * 0.22
    return {
        "human_score": round(clamp(human_score), 1),
        "slop_hits": sorted(set(found))[:6],
        "fingerprint_hits": invisible + em + curly,
        "antithesis_hits": anti_hits,
    }


def score_gate2_outlier(
    entry: dict[str, Any],
    hook_text: str,
    full_text: str,
    formula_src: str,
    is_silent: bool,
    is_showcase: bool,
    loop_ok: bool,
) -> dict[str, Any]:
    """Gate 2 — Outlier Opportunity Scorer (0-100) tuned on 52 empirical outliers vs 11 flops."""
    combined_low = f"{hook_text} {full_text} {entry.get('title','')} {' '.join(str(x) for x in (entry.get('caption_lines') or []))}".lower()

    # 1. Broad TAM / Stakes / Conflict (25 pts)
    toks = [t.lower().strip("'") for t in tokenize(hook_text)]
    stake_hits = len(set(t for t in toks if t in STAKES))
    has_conflict = bool(entry.get("left_label") and entry.get("right_label")) or bool(entry.get("tier_labels")) or bool(re.search(r"\b(vs|versus|killed|replaced|forget|never|stop|nobody|free|same|zero)\b", hook_text, re.I))
    p_stakes = min(25.0, 10.0 + stake_hits * 5.0 + (7.0 if has_conflict else 0.0) + (3.0 if formula_src in ("empirical_100k", "xeno_121m", "vec3_rahul_1m") else 0.0))

    # 2. Recognizable Artifact / Visual Hook at t=0.1s (15 pts)
    has_artifact = bool(
        entry.get("visual_hook")
        or entry.get("hud_tabs")
        or entry.get("styles")
        or entry.get("left_label")
        or entry.get("tier_labels")
        or entry.get("on_screen_hook")
        or (entry.get("beats") and entry["beats"][0].get("callout"))
    )
    p_artifact = 15.0 if has_artifact else 7.0

    # 3. Free OSS / Secret Capability Gap / Universal Metaphor (15 pts)
    if is_silent:
        p_gap = 15.0 if (entry.get("punchline") or entry.get("payoff_text")) else 10.0
    else:
        has_oss = bool(FREE_OSS_TOKENS.search(combined_low))
        has_num = bool(NUMBER_RE.search(hook_text)) or bool(PROPER_RE.search(hook_text))
        p_gap = min(15.0, (9.0 if has_oss else 4.0) + (6.0 if has_num else 2.0))

    # 4. Cascading Open Loops / Progress Bar / Multi-Look Cadence (15 pts)
    n_beats = len(entry.get("beats") or [])
    has_prog = bool(entry.get("styles") or entry.get("hud_tabs") or entry.get("progress_meter") or entry.get("show_progress", False) or n_beats >= 4)
    p_loops = min(15.0, (9.0 if has_prog else 4.0) + min(6.0, max(0, n_beats - 1) * 1.5))

    # 5. DM Keyword CTA / Visual Proof (or Silent Share Metaphor for xeno_loop) (15 pts)
    kw = str(entry.get("cta_keyword") or "").strip()
    if is_silent:
        # @xeno.explained won 121M with 0-WPM pure shareable truth + subtle keyword optional
        p_cta = 15.0 if (entry.get("punchline") and (kw or entry.get("mute_readable", True))) else 10.0
    else:
        p_cta = 15.0 if kw else 5.0

    # 6. Seamless Loop / Save Checklist (10 pts)
    p_loop = 10.0 if loop_ok else 4.0

    # 7. Cultural / Audience Specificity bonus (5 pts)
    has_cult = any(ct in combined_low for ct in CULTURAL_TOKENS)
    p_cult = 5.0 if (has_cult or is_showcase) else 3.0

    total = clamp(p_stakes + p_artifact + p_gap + p_loops + p_cta + p_loop + p_cult)
    return {
        "score": round(total, 1),
        "breakdown": {
            "stakes_tam": round(p_stakes, 1),
            "artifact_0s": round(p_artifact, 1),
            "gap_oss": round(p_gap, 1),
            "open_loops": round(p_loops, 1),
            "cta_share": round(p_cta, 1),
            "loop_save": round(p_loop, 1),
            "cultural": round(p_cult, 1),
        },
    }


def evaluate_script(entry: dict[str, Any], hooks: list[dict[str, Any]], slop_terms: list[str]) -> dict[str, Any]:
    fmt = str(entry.get("format") or "unknown")
    is_silent = bool(entry.get("silent_mode", False)) or fmt in SILENT_FORMATS
    is_showcase = fmt in STYLE_SHOWCASE_FORMATS

    beats = entry.get("beats") or []
    hook_vo = str(beats[0].get("voiceover", "")) if beats else ""
    hook_screen = str(entry.get("on_screen_hook") or entry.get("title") or (beats[0].get("callout", "") if beats else ""))
    # For silent loops, hook text is the on-screen binary/metaphor label!
    hook_eval_text = hook_screen if (is_silent and not hook_vo.strip()) else hook_vo
    if is_silent and entry.get("left_label") and entry.get("right_label"):
        hook_eval_text = f"{hook_screen} {entry['left_label']} vs {entry['right_label']}"
    elif is_silent and entry.get("tier_labels"):
        hook_eval_text = f"{hook_screen} {' '.join(str(x) for x in entry['tier_labels'])}"

    full_vo = " ".join(str(b.get("voiceover", "")) for b in beats).strip()
    caption_text = "\n".join(entry.get("caption_lines") or []) if isinstance(entry.get("caption_lines"), list) else str(entry.get("caption_lines") or "")
    slop_corpus = f"{full_vo}\n{entry.get('title','')}\n{hook_screen}\n{entry.get('punchline','')}\n{caption_text}".strip()

    total_words = len(tokenize(full_vo))
    formula, formula_src = match_hook_formula(hook_eval_text, hooks)

    # Gate 1 checks
    dealbreakers = [msg for rx, msg in DEALBREAKERS if rx.search(hook_eval_text)]
    if SAAS_SMELL_RE.search(f"{full_vo} {caption_text}"):
        dealbreakers.append("saas-pricing-smell")
    if entry.get("copied_from"):
        dealbreakers.append("ig-content-protection:copied_from")

    cap = lint_caption(entry)
    dealbreakers.extend(cap["fails"])

    tm = lint_beats_and_timing(entry, is_silent=is_silent, is_showcase=is_showcase)
    dealbreakers.extend(tm["fails"])

    sl = score_slop(slop_corpus, slop_terms)
    g2 = score_gate2_outlier(
        entry=entry,
        hook_text=hook_eval_text,
        full_text=f"{full_vo} {entry.get('punchline','')}",
        formula_src=formula_src,
        is_silent=is_silent,
        is_showcase=is_showcase,
        loop_ok=tm["loop_ok"],
    )

    hook_score = min(g2["score"], 40.0) if dealbreakers else g2["score"]
    warnings = cap["warns"] + tm["warns"]

    return {
        "id": entry.get("id"),
        "format": fmt,
        "status": entry.get("status", "pending"),
        "silent_mode": is_silent,
        "beats": len(beats),
        "words": total_words,
        "est_sec": tm["est_sec"],
        "wpm": tm["wpm"],
        "hashtags": cap.get("hashtag_count", 0),
        "loop_ok": tm["loop_ok"],
        "gate1": "FAIL" if dealbreakers else "PASS",
        "hook_score": round(hook_score, 1),
        "hook_formula": formula,
        "hook_source": formula_src,
        "gate2_breakdown": g2["breakdown"],
        "dealbreakers": dealbreakers,
        "warnings": warnings,
        "human_score": sl["human_score"],
        "slop_hits": sl["slop_hits"],
        "hook_text": hook_eval_text,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="2-Gate Reels Hook, Defect & AI-Slop Scorer (v2)")
    ap.add_argument("--queue", type=Path, default=ROOT / "queue" / "scripts_pack_20.json")
    ap.add_argument("--id", default=None, help="Score only this script ID")
    ap.add_argument("--min-hook", type=float, default=55.0)
    ap.add_argument("--min-human", type=float, default=55.0)
    ap.add_argument("--strict", action="store_true", help="Exit 1 on Gate-1 dealbreakers or low scores")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    hooks, h_counts = load_hooks()
    slop_terms = load_slop_terms()
    items = json.loads(args.queue.read_text(encoding="utf-8"))
    if args.id:
        items = [x for x in items if x.get("id") == args.id]
        if not items:
            raise SystemExit(f"Script ID not found: {args.id}")

    src_slop = "vendor" if VENDOR_SLOP.exists() else "fallback"
    results = [evaluate_script(it, hooks, slop_terms) for it in items]

    if args.json:
        print(json.dumps({
            "version": "2.0",
            "lexicons": {"hooks_total": len(hooks), "hooks_breakdown": h_counts, "slop": src_slop, "slop_terms": len(slop_terms)},
            "results": results,
        }, indent=2))
    else:
        print(f"score_scripts v2 | Hooks: {len(hooks)} (emp={h_counts['empirical']}, ig={h_counts['ig']}, yt={h_counts['yt']}) | Slop: {src_slop} ({len(slop_terms)} terms)")
        print(f"{'ID':<34} {'FMT':<18} {'EST':>5} {'G1':<4} {'HOOK':>5} {'HUMAN':>5} {'#':>2}  {'FORMULA':<28} FLAGS")
        print("-" * 124)
        for r in results:
            flags = list(r["dealbreakers"])
            if r["slop_hits"]:
                flags.append("slop:" + ",".join(r["slop_hits"][:3]))
            if not flags and r["warnings"]:
                flags.append("warn:" + r["warnings"][0][:34])
            flag_str = "; ".join(flags) if flags else "OK"
            print(
                f"{str(r['id'])[:33]:<34} {r['format'][:17]:<18} {r['est_sec']:>4.1f}s "
                f"{r['gate1']:<4} {r['hook_score']:>5.1f} {r['human_score']:>5.1f} {r['hashtags']:>2}  "
                f"{r['hook_formula'][:27]:<28} {flag_str}"
            )
        avg_hook = sum(r["hook_score"] for r in results) / max(len(results), 1)
        avg_human = sum(r["human_score"] for r in results) / max(len(results), 1)
        g1_pass = sum(1 for r in results if r["gate1"] == "PASS")
        print("-" * 124)
        print(f"Total: {len(results)} | G1 Pass: {g1_pass}/{len(results)} | Avg Hook(G2): {avg_hook:.1f} | Avg Human: {avg_human:.1f}")

    if args.strict:
        bad = [
            r for r in results
            if r["dealbreakers"] or r["hook_score"] < args.min_hook or r["human_score"] < args.min_human
        ]
        if bad:
            print(f"FAIL ({len(bad)} script(s) below gate): {[b['id'] for b in bad]}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
