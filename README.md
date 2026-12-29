# open-reels-engine

An open-source, **$0/month** autonomous short-form video engine for **YouTube Shorts, Instagram Reels, and TikTok**.

Built with a **hybrid 3D WebGL2 + 2D HyperFrames studio engine**:
- **Hardware-GPU Three.js WebGL2 (`render_webgl.mjs`)** — Zero-dep Node 22 CDP renderer piping frames directly to FFmpeg (~165 ms/frame on Quadro P1000, auto SwiftShader fallback) for real sculpted CC0 3D animals (`engine_3d_animal.py`), "2D-in-3D" painted cartoon storytelling with world-only ink outlines (`engine_3d_cartoon.py`), and retro PS1/PS2 dithered cutscenes (`engine_3d_ps2.py`).
- **Headless Chromium + GSAP 2D Studio (`render_trending.py`)** — Magazine-grade `1080×1920 @ 30 fps` editorial collages, versus arenas, titanium iPhone chat dramas, obsidian stages, and paper roundups via [HyperFrames](https://hyperframes.dev) `0.8.127`.
- **Kokoro-ONNX + Edge-TTS** — Expressive local neural voices (`RTF = 0.91` on CPU) with `faster-whisper` word alignment and Edge-TTS fallback, mastered via **FFmpeg** two-pass `-14 LUFS` audio.
- **Free CC0 Asset Scout (`fetch_assets.py`)** — Searches & downloads CC0 GLBs, HDRIs, PBR textures, NASA public-domain media, and Wikimedia assets (`playbooks/free_ready_assets_catalog.md`) so you reuse ready-made assets instead of modeling from scratch.
- **4×/Day Bandit Scheduling + Remote MCP** — Multi-source trend scouting (`yt-dlp` + Google Trends RSS + TikTok import), self-hosted **Postiz** scheduling, and an optional quota-aware **Antigravity CLI (`agy`)** refill loop steerable from your phone.

> **Why hybrid WebGL2 + Chromium?** Local Cycles CUDA takes 45s/frame and PIL/ASS subtitle boxes look cheap. Three.js WebGL2 renders sculpted PBR/X-ray/FLIR/PSX 3D scenes at ~200× Blender speed while HyperFrames + GSAP renders razor-sharp 2D editorial motion graphics in ~2 minutes.

---

## What's Inside

| Component | File | Purpose |
| :--- | :--- | :--- |
| **Zero-Dep WebGL2 GPU Renderer** | `render_webgl.mjs` | Node 22 native WebSocket CDP -> Chrome WebGL2 (auto `gl`/`swiftshader` fallback, `--probe` 8-frame sheets) piped directly into FFmpeg H.264/AAC. |
| **3D Animal "Build-and-Fail" Engine** | `engine_3d_animal.py` | Reusable `@tuskanderrore`-style 3D engine (`cheetah`, `african-elephant`, `barn-owl`, `blue-shark`, `blue-ringed-octopus`, `australian-emu`) with `clay_proto` -> `natural_pbr` -> Fresnel cyan `xray_cutaway` -> FLIR Ironbow `thermal_ir` -> moonlit `crisis` shaders. |
| **3D Painted Cartoon Engine** | `engine_3d_cartoon.py` | `claude-animated-shorts`-style 3D valley & suspension bridge world with depth+normal world-only ink outlines (`NOINK` layer) and `600×1000` Canvas2D bean-head billboard cast. |
| **3D PS1/PS2 Cutscene Engine** | `engine_3d_ps2.py` | Retro deadpan low-poly cutscenes using MIT `threejs-psx-shader`, 384px internal res 5× integer-scaled, 4×4 GPU dithering, vertex snap, volumetric fog, and CRT scanlines. |
| **Free Asset Catalog & CLI** | `fetch_assets.py`, `playbooks/free_ready_assets_catalog.md` | Search & fetch CC0/PD assets from `mint.gg`, `3dassets.dev`, Poly Haven, NASA, and Wikimedia without modeling from scratch. |
| **Multi-Source Trend Scout** | `scout_trends.py` | Pulls breakout outliers across Marvel, DC, Adult Swim/Rick & Morty, streamers (`IShowSpeed`), and AI/Tech channels via `yt-dlp`, merges live Google Trends RSS (`US`/`GB`), and supports `--tiktok-trends-json` imports from TikTok Creative Center. |
| **Legacy Outlier Scout** | `scout_outliers.py` | Lightweight channel-median outlier detector (`views / median`). |
| **31-Script Trending Pack** | `queue/scripts_pack_20.json` | 31 ready-to-render, schema-validated scripts spanning `clip_remix`, `vox_editorial`, `chat_drama`, `versus_debate`, `obsidian_stage`, and `paper_roundup`. |
| **Universal Hybrid Renderer** | `render_trending.py` | Data-driven dispatcher routing 2D formats (`clip_remix`, `vox_editorial`, `chat_drama`, `versus_debate`, `obsidian_stage`, `paper_roundup`) to HyperFrames + GSAP and 3D formats (`animal_3d_build`, `ps2_cutscene_3d`, opted-in `cartoon_3d`) to `render_webgl.mjs`. |
| **Hook & AI-Slop Gate** | `score_scripts.py` | Scores Beat 0 hooks (26 formulas, tension, specificity, dealbreakers) and flags AI-slop clichés & typographic fingerprints before rendering. Uses `instagram-agent-skill` lexicons when cloned locally, with a built-in standalone fallback. |
| **OAuth 2.1 Remote MCP Server** | `mcp_server.py` + `run_mcp_jobs.sh` | Self-hosted Streamable HTTP MCP server (PKCE `S256` + DCR, zero `docker.sock` mount) so Gemini Web/Mobile or any MCP client can check queue/Postiz, read trends, add scripts, and trigger renders from your phone. |
| **Standalone Format Builders** | `render_formats.py`, `render_reel.py` | Reference studio templates (Vox Editorial, Titanium Phone Chat Drama, Dark-Studio Explainer). |
| **TTS + Word Sync** | `tts.py` | Free Edge-TTS voiceover generator with exact `WordBoundary` timestamps and fallback voices. |
| **24/7 Factory Daemon** | `factory_daemon.py` + `run_factory.sh` | Pops pending scripts from the queue, renders inside Docker, verifies `ffprobe` resolution/audio, picks the next free UTC slot in Postiz, schedules YT/IG/TikTok, updates JSON state atomically, and emails digests/alerts. |
| **Quota-Aware AI Refill** | `agy_refill_queue.sh` | Checks `agy usage` before refilling: pauses cleanly at 0% quota and automatically resumes on the next cron cycle after reset. |
| **Phone Remote Control** | `connect_phone.sh` | One-command setup for `agy remote-control start` so you can prompt, check progress, and approve actions from Antigravity Mobile or `https://antigravity.google.com`. |
| **Comment Auto-Responder** | `comment_bot.py` | Replies to IG + YT keyword comments (`PIPELINE`, `REPO`, `STACK`, `AGENT`, etc.) every 5 minutes with deduplicated state. |
| **Email Alerts** | `notify_email.py` | Styled HTML/plain-text alerts over any SSL/STARTTLS SMTP mailbox. |
| **50-Recipe Cookbook + 49/49 Playbook** | `playbooks/sota_50_recipes_cookbook.md`, `playbooks/reelsuniai_playbook.md`, `playbooks/reelsuniai_all49_matrix.json` | Researched short-form format catalog + complete 49/49 post teardown (588 inspected frames, 26 verified repos, 194 extracted recipes). |

---

## 6 Studio Formats (Zero PIL, Zero ASS Boxes)

1. **`clip_remix`** — Real fair-use video clip slice (`960×960` all-intraframe `-g 1` H.264) inside a rounded dark-studio cinema frame, dynamic punch-zoom, beat callout pills, progress bar, bold word-sync captions, and CTA chip. Gracefully falls back to `vox_editorial` if a clip file is missing.
2. **`vox_editorial`** — Warm newsprint grid, tilted clipping card with animated yellow highlighter sweeps and crimson stamp, itemized receipt with red strikethroughs, 2-bar comparison chart, 4-node flow diagram with SVG arrows, confetti slam closer.
3. **`chat_drama`** — Brushed-titanium iPhone frame (`.phone2`) with Dynamic Island, cascading lockscreen notifications, realistic DM thread, terminal/cron log screen, 3-card status view, stat strip, mechanical slide-down exit, hero closer.
4. **`versus_debate`** — High-contrast dark-arena split matchup (`VS` clash intro with flash & camera shake), 3 animated horizontal stat-bar comparison rounds with winner badges, verdict slam, and debate CTA pill.
5. **`obsidian_stage`** — Ribbed obsidian spotlight wall with glossy floor reflections, top-mounted floating word-timed captions (**zero pill box**, `Instrument Serif Italic` inside `#3B82F6` Figma selection boxes with 4 white corner handles), extruded 3D hook clash tiles, angled CSS-3D pricing/GitHub card, hero pedestal rings, 4-slot modular dock or animated SVG fiber-optic cable, macOS prompt bar + 6-tile gallery, and dark Instagram Comment/DM auto-reply drawer with animated cursor clicking `Following`.
6. **`paper_roundup`** — Warm cream textured paper with `// 01` monospace section breadcrumbs, live `0/4..4/4` step & GitHub star counters, tilted hook tape, and 4 Paid-to-OSS cards stamped `PAID` with animated cursor clicking `CANCEL` → revealing free GitHub repos + star badges.

---

## Quick Start

### 1. Local Render (5 minutes)

```bash
git clone https://github.com/benny-png/open-reels-engine.git
cd open-reels-engine
python3 -m venv .venv && .venv/bin/pip install edge-tts requests yt-dlp

# 1. Refresh live trends (YouTube + Google Trends RSS)
.venv/bin/python scout_trends.py --limit 8 --shorts

# 2. Render any script from the 20-script pack (downloads clip slice if clip_remix)
.venv/bin/python render_trending.py --id trend_vs_01_rick_thanos_doom --out out/vs_demo
.venv/bin/python render_trending.py --id trend_clip_02_speed_gta6 --allow-download --out out/clip_demo
```

Outputs: `out/<id>/final_reel.mp4` (`1080×1920`, `30 fps`, `-14 LUFS`), `out/<id>/qa_strip.jpg`, and `out/<id>/caption.txt`.

### 2. TikTok Creative Center Trend Import (No Scraping Blocks)

TikTok Creative Center's internal endpoints sit behind Akamai bot protection. Export trends as JSON (via browser or your own tool) and merge cleanly:

```bash
.venv/bin/python scout_trends.py --tiktok-trends-json my_tiktok_export.json
```

### 3. 24/7 Docker VPS Factory

```bash
cp .env.example .env && chmod 600 .env   # fill Postiz API key, integration IDs & SMTP
docker build -t open-reels-worker:latest .

# Test one render + schedule cycle (or pass --render-only)
DOCKER_IMAGE=open-reels-worker:latest ./run_factory.sh
```

Recommended crontab:

```cron
*/30 * * * * /path/to/open-reels-engine/run_factory.sh
15 */2 * * * /path/to/open-reels-engine/agy_refill_queue.sh
0 6 * * * /path/to/open-reels-engine/scout_trends.py --limit 10 --shorts
```

### 4. Steering From Your Phone (Antigravity Remote Control)

```bash
curl -fsSL https://antigravity.google/cli/install.sh | bash
AGY_NODE_NAME=my-reels-vps ./connect_phone.sh
```

Open **`https://antigravity.google.com`** on any phone browser (or the **Google Antigravity** mobile app on Android/iOS), sign in with the same Google account, and pick `my-reels-vps` from the device switcher to send prompts, watch progress, and approve actions remotely.

To keep the daemon running across SSH logouts and reboots on Linux:

```bash
sudo loginctl enable-linger "$USER"
```

---

## Recommended Companion Open-Source Skills (MIT / Apache-2.0)

Install locally into `vendor_skills/` to upgrade script scoring and motion craft (never required at runtime):

- [`Jakeschincariol/instagram-agent-skill`](https://github.com/Jakeschincariol/instagram-agent-skill) (MIT) — 13 IG skills, `hooks.json` (26 formulas), `slop.json` (154 AI-tell checks)
- [`greensock/gsap-skills`](https://github.com/greensock/gsap-skills) (MIT) — Official GreenSock GSAP easing, spring & timeline skills
- [`iart-ai/motion-skills`](https://github.com/iart-ai/motion-skills) (MIT) — 56 motion graphics templates for titles, charts & explainers
- [`pbakaus/impeccable`](https://github.com/pbakaus/impeccable) (Apache-2.0) — Anti-AI-slop design craft rules
- [`Jakeschincariol/youtube-agent-skill`](https://github.com/Jakeschincariol/youtube-agent-skill) (MIT) — 11 YT skills (21 hook formulas, packaging, dead-air cut list, retention)
- [`pedrambuilds/youtube-agent-skill`](https://github.com/pedrambuilds/youtube-agent-skill) (MIT) — 12 YT skills + Studio retention prompt
- [`Moh4696/cinematic-skill`](https://github.com/Moh4696/cinematic-skill) (MIT) — Archival documentary camera-move skill (Wikimedia Commons + `make_beats.py`)
- [`mromidev/claude-animated-shorts`](https://github.com/mromidev/claude-animated-shorts) (MIT) — 2D-characters-in-3D-world animated shorts skill

Fonts bundled in `assets/fonts/` include SIL OFL `Instrument Serif Italic`, `JetBrains Mono`, `Inter`, `Space Grotesk`, `Clash Display`, and `Satoshi`.

## License & Fair Use Note

Code is released under the [MIT License](LICENSE). When using `clip_remix`, keep clips short, muted, and transformative with original commentary, and ensure compliance with platform terms and fair-use guidelines in your jurisdiction.
