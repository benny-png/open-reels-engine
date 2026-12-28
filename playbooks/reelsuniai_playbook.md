# `@reelsuniai` Teardown & Obsidian Stage Playbook

> **Source Study:** Scraped live from [`@reelsuniai`](https://www.instagram.com/reelsuniai/reels/) (49 posts, 38.6K followers, ~6M views / 30 days) on 2026-12-28. Top 20 Reels analyzed via metadata/captions; top 5 downloaded and visually dissected frame-by-frame (4×3 contact sheets + audio audit).

## Why `@reelsuniai` Hits 1.8M Views on Faceless AI Reels

`@reelsuniai` sells a paid `₹799` "1-Prompt Reels Engine", yet every single free tool he recommends is already open-source or already in our stack (`HyperFrames`, `FFmpeg`, `Edge-TTS`, `Antigravity`, `Gemini`) plus 4 missing MIT/Apache agent skill packs and 2 Google OFL fonts. Below is his exact formula — replicated natively in our Chromium + GSAP `obsidian_stage` template for **`$0`**.

---

## Top 20 Reels Teardown

| # | Views | Comments | Code | Hook / Topic | CTA Keyword |
|---:|---:|---:|---|---|---|
| 1 | **1.8M** | 18,140 | `Dg4-kguSmi9` | China just wiped out Higgsfield: Wan 2.2 free local AI video + Claude director | *(bio/comment)* |
| 2 | **982K** | 13,227 | `DhXvclLSBvj` | Gemini just killed Claude? Animated videos free even from your phone (HyperFrames/FFmpeg/Whisper) | `GEMINI` |
| 3 | **457K** | 6,046 | `DhCgPjEy7u_` | Claude just got 13 Instagram skills (`instagram-agent-skill`, MIT, 26 hook formulas) | `INSTAGRAM` |
| 4 | **366K** | 3,530 | `DhKaLtCSug9` | Google just knocked out Claude — Antigravity + 4 free tools (`HyperFrames`, `FFmpeg`, `Whisper`, `Edge TTS`) | `REELS` |
| 5 | **240K** | 13,362 | `DgWWKm1yvIK` | Unlimited "In This Town" videos in any style (one-chat skill) | `TOWN` |
| 6 | **221K** | 2,177 | `DhFIwAxyYUI` | Never ask Claude for a video without these 5 free tools (Gemini, GSAP Skills, Motion Skills, Claude Mem, Impeccable) | `TOOLS` |
| 7 | **194K** | 420 | `DhR0QqPyvq3` | Obscura — open-source browser for AI agents (51ms vs 500ms Chrome, MCP) | `BROWSER` |
| 8 | **187K** | 4,455 | `DgReJ9VywLT` | Don't pay for Higgsfield anymore — Open Generative AI (600+ models, 36K★) | `OPEN` |
| 9 | **184K** | 1,427 | `DhFScQEydQH` | Claude can now call your phone (Bland + one-line setup) | `PHONE` |
| 10 | **161K** | 4,465 | `Dfpe1dpSizS` | Free Opus Clip alternative — SupoClip (`FujiwaraChoki/supoclip`, AGPL-3.0, MCP) | `CLIPS` |
| 11 | **128K** | 465 | `DhYK5owysEv` | NVIDIA Nemotron 3 Ultra (1M context, free API via OpenCode) | `ULTRA` |
| 12 | **122K** | 695 | `DhGM7OtyySB` | NVIDIA dropped Nemotron 3 Ultra (1M context, open source) | `NVIDIA` |
| 13 | **115K** | 256 | `DhUbuspyLO7` | Echo Dot Assist — Claude inside an old Alexa Echo Dot | `ALEXA` |
| 14 | **113K** | 294 | `DhcMC0TtjZB` | Same race, same car, 6 Three.js realism prompts (instancing, PBR, planar reflections, bloom, volumetric light, grading) | `DRIVE` |
| 15 | **104K** | 992 | `DgjXXdOyJhZ` | Speed up your Wi-Fi free with one Claude Code prompt | `WI-FI` |
| 16 | **93K** | 4,334 | `DfkSMrXS0l7` | Freefield — open-source Higgsfield on ComfyUI (120 apps, `neuregex/freefield`) | `FREEFIELD` |
| 17 | **84K** | 1,660 | `Dg_70OgSYta` | `pedrambuilds/youtube-agent-skill` — 12 free YouTube skills + Chrome retention prompt | `CLAUDE` |
| 18 | **80K** | 320 | `DhbBrpTt6PH` | Same game, same bike, 6 Three.js realism prompts (Poly Haven + Khronos glTF) | `BIKE` |
| 19 | **77K** | 2,349 | `DfdySUsxaFu` | OpenMontage — one sentence to full YouTube video (`calesthio/OpenMontage`, AGPL-3.0) | `STUDIO` |
| 20 | **68K** | 638 | `DhPKZ2qymX5` | Google Antigravity edits your Reels in 4 steps (style-sheet rule trick) | `GOOGLE` |

*(Note: Instagram masks like counts on selected Reels when fetched without full engagement context; comments and views are the reliable velocity signals — e.g. `Dg4-kguSmi9` drew 18,140 comments on 1.8M views = **1.0% comment rate**; `DgWWKm1yvIK` drew 13,362 comments on 240K views = **5.5% comment rate** via single-word DM trigger!)*

---

## The 5 Visual & Pacing Rules (Dissected from Top 5 Contact Sheets)

1. **Tight 22–28s Runtime (~60–80 Words, Zero Intro):**
   - Top reel `Dg4-kguSmi9` (1.8M views) is **22.4s** total. Open on the David-vs-Goliath conflict at frame 0 (`"China just killed Higgsfield"` / `"Stop paying $129 a month"`), never a greeting or channel intro.
2. **Top-Mounted Floating Word-Timed Captions (Zero Pill Box!):**
   - Positioned around `top: 165px` in the clean upper negative space.
   - Dimmed lead words (`rgba(255,255,255,0.42)`), pure white active word (`#FFFFFF`), and an iconic **blue Figma selection bounding box** (`border: 2.5px solid #3B82F6; background: rgba(59,130,246,0.16)`) with **4 white square corner handles** around emphasis words.
   - Typography pairing: **`Instrument Serif Italic`** for editorial hook accents + **`Inter` / `Clash Display`** geometric sans for punch + **`JetBrains Mono`** for specs/metrics/code.
3. **Obsidian Ribbed Spotlight Stage + Glossy Floor Reflection:**
   - Dark ribbed vertical-fluted backdrop (`repeating-linear-gradient`) lit by a centered overhead radial spotlight pool fading into deep obsidian `#05070B`.
   - Every floating hero object sits above a glossy horizontal horizon with a **CSS mirrored reflection** (`scaleY(-1)` + gradient opacity mask + soft blur) so vector cards read like luxury hardware on a black studio stage.
4. **6 Rapid Visual Beat Archetypes (One Every 3–5 Seconds):**
   - **Beat 0 — `hook_clash`:** `Instrument Serif Italic` kicker + two extruded glossy 3D rounded-square app tiles slamming toward center with radial sparks.
   - **Beat 1 — `angled_card`:** CSS `perspective` 3D-tilted pricing or GitHub repo card (`$129/mo → $0`, animated red strikethrough, green free badge) + floor reflection.
   - **Beat 2 — `hero_tile`:** Glowing hero tool tile on a dark recessed pedestal surrounded by concentric pulse rings + floor reflection.
   - **Beat 3 — `cable_dock`:** Either two tiles linked by an animated glowing **SVG fiber-optic cable** (`stroke-dashoffset`) OR a **4-slot modular hardware dock (`01`–`04`)** lighting up sequentially.
   - **Beat 4 — `prompt_grid`:** Dark macOS-style prompt bar with animated typing cursor + `0 CREDITS | UNLIMITED` badge over a 6-tile stylized preview gallery.
   - **Beat 5 — `ig_dm_cta`:** Dark-mode Instagram Comment + DM Auto-Reply mockup with animated cursor clicking **`Following`** + big single-word CTA (`COMMENT "SKILLS"`).
5. **David-vs-Goliath Topic + Single-Word Comment Gate:**
   - Formula: *"[Challenger / Free Open-Source Repo] just replaced [Expensive Paid Tool ($X/mo)] → $0."*
   - End with one concrete uppercase keyword (`CLIPS`, `SKILLS`, `HOOKS`, `FACTORY`, `PROMPTS`, `STUDIO`) paired with `comment_bot.py` auto-replies.

---

## Verified Free Tools & Assets Installed Locally

### Fonts (SIL OFL, downloaded to `assets/fonts/`)
- `InstrumentSerif-Italic.ttf` — editorial serif italic accent for hooks and emphasis words
- `JetBrainsMono-Variable.ttf` — monospace for terminal/code/metric badges

### Open-Source Agent Skill Packs (`vendor_skills/`, shallow-cloned MIT/Apache-2.0)
| Repo | License | Why We Installed It |
|---|---|---|
| [`Jakeschincariol/instagram-agent-skill`](https://github.com/Jakeschincariol/instagram-agent-skill) | MIT | 13 IG skills including **`hooks.json`** (26 hook formulas), **`hookscore.py`**, **`slop.json`**, **`detect.py`**, `humanize.py`, `beats.py`, `swipe.py` |
| [`greensock/gsap-skills`](https://github.com/greensock/gsap-skills) | MIT | Official GreenSock GSAP timing, easing, timeline & performance skill pack |
| [`iart-ai/motion-skills`](https://github.com/iart-ai/motion-skills) | MIT | 56 reusable motion-graphics recipes for titles, explainers, charts & transitions |
| [`pbakaus/impeccable`](https://github.com/pbakaus/impeccable) | Apache-2.0 | Anti-AI-slop visual design & typography craft guidance |

### Reusable Prompt Formulas (Inspired by Top 20)
- **6-Term Realism Upgrade (Reels #14 & #18):** Never prompt `"make it realistic"`. Explicitly stack: `1. Procedural instancing`, `2. PBR textures`, `3. Planar reflections`, `4. Emissive bloom`, `5. Volumetric light`, `6. Color grading`.
- **Style-Rule Extraction (Reels #4 & #20):** Drop 2–3 viral reference Reels into a folder, extract contact sheets + palette + typography + beat cadence, save as a reusable template/rule (`obsidian_stage`), then feed one topic per render.
- **Retention Audit Prompt (Reel #17):** Inspect exact second viewers drop off in Studio, identify the missing promise/pacing stall, rewrite Beat 0 & Beat 1, and score with `score_scripts.py` before rendering.
- **Hook + Anti-Slop Gate (`score_scripts.py`):** Score every script's Beat 0 hook against 26 formulas + run AI-slop detection (`slop.json` + fingerprint/contraction/specificity checks) before it enters the render queue.
