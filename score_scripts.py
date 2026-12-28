#!/usr/bin/env python3
"""Hook & AI-slop quality gate for open-reels-engine script queues.

Uses Jakeschincariol/instagram-agent-skill (MIT) lexicons when present at
`vendor_skills/instagram-agent-skill/skills/{ig-reel/hooks.json,ig-human/slop.json}`,
and falls back gracefully to a built-in subset when deployed standalone (e.g. VPS).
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
VENDOR_HOOKS = ROOT / "vendor_skills" / "instagram-agent-skill" / "skills" / "ig-reel" / "hooks.json"
VENDOR_SLOP = ROOT / "vendor_skills" / "instagram-agent-skill" / "skills" / "ig-human" / "slop.json"

WORD_RE = re.compile(r"[A-Za-z0-9$%'-]+")
SENT_RE = re.compile(r"[^.!?\n]+[.!?]*")
NUMBER_RE = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d+)?"
    r"|\b\d[\d,]*(?:\.\d+)?\s?(?:%|k\b|x\b|hrs?\b|hours?\b|mins?\b|minutes?\b|days?\b|weeks?\b|months?\b|years?\b|s\b|ms\b)?",
    re.IGNORECASE,
)
PROPER_RE = re.compile(r"(?<!^)\b[A-Z][a-zA-Z0-9]{2,}\b")
HASHTAG_RE = re.compile(r"(?:^|\s)#\w+")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
CONTRACTIONS_RE = re.compile(r"\b\w+'(?:s|t|re|ve|ll|d|m)\b", re.IGNORECASE)
PRONOUNS_RE = re.compile(r"\b(i|me|my|mine|we|us|our|you|your)\b", re.IGNORECASE)

SPOKEN_NUMBERS = {
    "zero", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "fifteen", "twenty", "thirty", "forty", "fifty",
    "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million", "billion",
    "twice", "triple", "half",
}
STAKES = {
    "stop", "never", "wrong", "mistake", "lost", "lose", "cost", "costs", "broke",
    "broken", "failed", "fail", "nobody", "no", "not", "don't", "dont", "doesn't",
    "didn't", "can't", "won't", "quit", "deleted", "delete", "killed", "kills", "kill",
    "replaced", "replaces", "cut", "beat", "free", "paid", "charged", "saved", "first",
    "banned", "illegal", "worst", "hate", "wasted", "waste", "scam", "lie", "lied",
    "truth", "secret", "hidden", "stole", "before", "until", "instead", "but", "except",
    "unless", "problem", "risk", "danger", "warning", "regret", "still", "already",
    "only", "without", "versus", "vs", "actually", "wiped", "dead", "over", "zero",
}
WEAK_OPENERS = [
    "so", "ok", "okay", "hey", "hi", "hello", "guys", "yo", "alright",
    "welcome", "today", "basically", "honestly", "listen", "um",
    "just", "let", "lets", "let's", "i wanted", "i want", "one of",
    "have you", "did you", "do you", "are you", "in this", "in today",
    "the thing", "a lot", "there is", "there are", "this is", "it is",
]
IMPERATIVES = {
    "stop", "steal", "copy", "delete", "try", "watch", "read", "save",
    "use", "build", "make", "write", "send", "take", "start", "quit",
    "never", "always", "don't", "dont", "forget", "run", "check", "drop",
}
DEALBREAKERS = [
    (re.compile(r"(?i)^\s*(?:stop scrolling|don'?t scroll)"), "opens with 'stop scrolling'"),
    (re.compile(r"(?i)\b(?:in (?:this|today'?s) (?:video|reel)|i'?m going to show you|i'?ll show you how)\b"), "video preamble"),
    (re.compile(r"(?i)^\s*(?:hey |hi |what'?s up |welcome )"), "greeting opener"),
    (HASHTAG_RE, "hashtag in hook"),
    (EMOJI_RE, "emoji in hook"),
]

FALLBACK_SLOP_WORDS = [
    "delve", "delve into", "dive deep into", "deep dive", "leverage", "leveraging",
    "utilize", "utilizing", "harness", "embark on", "unlock", "unleash", "elevate",
    "revolutionize", "game-changer", "game changer", "tapestry", "testament",
    "beacon", "seamless", "seamlessly", "robust", "cutting-edge", "pivotal",
    "crucial", "paramount", "holistic", "synergy", "foster", "empower",
    "realm", "landscape", "navigate", "underscore", "meticulous", "vibrant",
    "groundbreaking", "transformative", "ever-evolving", "fast-paced",
]
FALLBACK_HOOKS = [
    {"name": "The Replacement", "match": r"\breplaced?\b|\bwiped out\b|\bkilled\b|\binstead of paying\b"},
    {"name": "Negative Command", "match": r"^\s*(?:stop|quit|never|don'?t|forget)\b"},
    {"name": "Numbered With A Favourite", "match": r"\b\d+\s+\w+|\b(?:three|four|five|six|seven|thirteen)\s+\w+"},
    {"name": "Cost Confession", "match": r"\$\s?\d"},
    {"name": "The Steal", "match": r"^\s*steal\b|\bsteal (?:this|these)\b"},
]


def clamp(v: float) -> float:
    return max(0.0, min(100.0, v))


def scale(val: float, human: float, machine: float) -> float:
    if human == machine:
        return 50.0
    return clamp((val - machine) / (human - machine) * 100.0)


def tokenize(text: str) -> list[str]:
    clean = re.sub(r"(?<=\d),(?=\d)", "", text)
    return WORD_RE.findall(clean)


def load_hooks() -> list[dict[str, Any]]:
    if VENDOR_HOOKS.exists():
        data = json.loads(VENDOR_HOOKS.read_text(encoding="utf-8"))
        hooks = data.get("hooks", [])
        order = data.get("classify_order", [])
        if order:
            by_id = {h["id"]: h for h in hooks if "id" in h}
            ordered = [by_id[i] for i in order if i in by_id]
            ordered += [h for h in hooks if h.get("id") not in order]
            return ordered
        return hooks
    return FALLBACK_HOOKS


def load_slop_terms() -> list[str]:
    if VENDOR_SLOP.exists():
        data = json.loads(VENDOR_SLOP.read_text(encoding="utf-8"))
        terms = [e["find"] for e in data.get("words", []) if e.get("find")]
        terms += [e["find"] for e in data.get("phrases", []) if e.get("find")]
        return terms
    return FALLBACK_SLOP_WORDS


def match_hook_formula(text: str, hooks: list[dict[str, Any]]) -> str:
    for h in hooks:
        pat = h.get("match")
        if not pat:
            continue
        try:
            if re.search(pat, text, re.IGNORECASE):
                return str(h.get("name", "Matched"))
        except re.error:
            continue
    return "Unclassified"


def score_hook(text: str, hooks: list[dict[str, Any]]) -> dict[str, Any]:
    w = tokenize(text)
    n = len(w)
    low = [x.lower().strip("'") for x in w]

    # Length: ideal 5..15 spoken words (Reel openings ~2.5-4.5s at +7% TTS)
    if 5 <= n <= 14:
        s_len = 100.0
    elif n < 5:
        s_len = clamp(100.0 - (5 - n) * 18.0)
    else:
        s_len = clamp(100.0 - (n - 14) * 7.5)

    # Specificity
    nums = [x.strip() for x in NUMBER_RE.findall(text) if x.strip()]
    propers = set(PROPER_RE.findall(text))
    spoken = [x for x in low if x in SPOKEN_NUMBERS]
    spec_hits = len(nums) + len(propers) + len(spoken)
    s_spec = 20.0 if spec_hits == 0 else clamp(45.0 + spec_hits * 22.0)

    # Stakes / tension
    stake_hits = sorted(set(x for x in low if x in STAKES))
    if re.search(r"\$\s?\d", text):
        stake_hits.append("$price")
    s_stakes = {0: 25.0, 1: 72.0}.get(len(stake_hits), 100.0)

    # Front-loading (no weak opener, reward imperatives / numbers early)
    text_low = text.strip().lower()
    weak = any(text_low.startswith(op + " ") or text_low == op for op in WEAK_OPENERS)
    if weak:
        s_front = 35.0
    elif low and (low[0] in IMPERATIVES or re.match(r"^\$?\d", low[0])):
        s_front = 100.0
    else:
        s_front = 78.0

    # Audience / directness
    direct = bool(re.search(r"\b(you|your|you're|stop|comment|save|steal|forget)\b", text, re.IGNORECASE))
    s_aud = 92.0 if direct else 66.0

    dealbreakers = [msg for rx, msg in DEALBREAKERS if rx.search(text)]
    overall = (
        s_len * 0.24
        + s_spec * 0.24
        + s_stakes * 0.24
        + s_front * 0.16
        + s_aud * 0.12
    )
    if dealbreakers:
        overall = min(overall, 40.0)

    return {
        "score": round(overall, 1),
        "formula": match_hook_formula(text, hooks),
        "dealbreakers": dealbreakers,
        "words": n,
        "markers": {"spec": spec_hits, "stakes": stake_hits[:4]},
    }


def score_slop(text: str, terms: list[str]) -> dict[str, Any]:
    w = tokenize(text)
    if not w:
        return {"human_score": 50.0, "slop_hits": [], "fingerprint_hits": 0}
    found: list[str] = []
    hits = 0
    for term in terms:
        pat = re.compile(r"\b" + re.escape(term).replace(r"\ ", r"\s+") + r"\b", re.IGNORECASE)
        n = len(pat.findall(text))
        if n:
            hits += n
            found.append(term)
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
        s_burst = scale(cv, human=0.65, machine=0.20)
    else:
        s_burst = 65.0

    human_score = s_slop * 0.50 + s_fp * 0.25 + s_burst * 0.25
    return {
        "human_score": round(clamp(human_score), 1),
        "slop_hits": sorted(set(found))[:6],
        "fingerprint_hits": invisible + em + curly,
    }


def evaluate_script(entry: dict[str, Any], hooks: list[dict[str, Any]], slop_terms: list[str]) -> dict[str, Any]:
    beats = entry.get("beats") or []
    hook_vo = str(beats[0].get("voiceover", "")) if beats else ""
    full_vo = " ".join(str(b.get("voiceover", "")) for b in beats)
    total_words = len(tokenize(full_vo))
    est_sec = round(total_words / 2.95 + len(beats) * 0.20 + 0.99, 1)

    h = score_hook(hook_vo, hooks)
    sl = score_slop(full_vo, slop_terms)
    return {
        "id": entry.get("id"),
        "format": entry.get("format"),
        "status": entry.get("status", "pending"),
        "beats": len(beats),
        "words": total_words,
        "est_sec": est_sec,
        "hook_score": h["score"],
        "hook_formula": h["formula"],
        "dealbreakers": h["dealbreakers"],
        "human_score": sl["human_score"],
        "slop_hits": sl["slop_hits"],
        "hook_text": hook_vo,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Score Reels queue hooks & AI-slop density")
    ap.add_argument("--queue", type=Path, default=ROOT / "queue" / "scripts_pack_20.json")
    ap.add_argument("--id", default=None, help="Score only this script ID")
    ap.add_argument("--min-hook", type=float, default=55.0)
    ap.add_argument("--min-human", type=float, default=55.0)
    ap.add_argument("--strict", action="store_true", help="Exit 1 on dealbreakers or low scores")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    hooks = load_hooks()
    slop_terms = load_slop_terms()
    items = json.loads(args.queue.read_text(encoding="utf-8"))
    if args.id:
        items = [x for x in items if x.get("id") == args.id]
        if not items:
            raise SystemExit(f"Script ID not found: {args.id}")

    src_hooks = "vendor" if VENDOR_HOOKS.exists() else "fallback"
    src_slop = "vendor" if VENDOR_SLOP.exists() else "fallback"
    results = [evaluate_script(it, hooks, slop_terms) for it in items]

    if args.json:
        print(json.dumps({"lexicons": {"hooks": src_hooks, "slop": src_slop}, "results": results}, indent=2))
    else:
        print(f"Lexicons: hooks={src_hooks} ({len(hooks)}), slop={src_slop} ({len(slop_terms)})")
        print(f"{'ID':<34} {'FMT':<14} {'EST':>5} {'HOOK':>6} {'HUMAN':>6}  {'FORMULA':<24} FLAGS")
        print("-" * 112)
        for r in results:
            flags = list(r["dealbreakers"])
            if r["slop_hits"]:
                flags.append("slop:" + ",".join(r["slop_hits"][:3]))
            flag_str = "; ".join(flags) if flags else "OK"
            print(
                f"{r['id']:<34} {r['format']:<14} {r['est_sec']:>4.1f}s "
                f"{r['hook_score']:>6.1f} {r['human_score']:>6.1f}  {r['hook_formula']:<24} {flag_str}"
            )
        avg_hook = sum(r["hook_score"] for r in results) / max(len(results), 1)
        avg_human = sum(r["human_score"] for r in results) / max(len(results), 1)
        print("-" * 112)
        print(f"Total: {len(results)} scripts | Avg Hook: {avg_hook:.1f} | Avg Human: {avg_human:.1f}")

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
