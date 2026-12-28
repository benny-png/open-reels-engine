# open-reels-engine

An open-source, **$0/month** autonomous short-form video engine for **YouTube Shorts, Instagram Reels, and TikTok**.

Built with **Headless Chromium + GSAP** (via [HyperFrames](https://hyperframes.dev) `0.8.127`), **Edge-TTS** word-boundary captions, **FFmpeg** two-pass `-14 LUFS` audio mastering, multi-source trend scouting (**`yt-dlp` + Google Trends RSS + TikTok Creative Center JSON import**), and self-hosted **Postiz** scheduling — plus an optional quota-aware **Antigravity CLI (`agy`)** refill loop you can steer straight from your phone.

> **Why no local 3D or PIL boxes?** Hand-coded 3D primitives look amateur, local Cycles CUDA renders take 60+ minutes per Reel on modest GPUs, and PIL/ASS subtitle boxes look cheap. Headless Chromium + GSAP renders sharp, magazine-grade **1080×1920 @ 30 fps** motion graphics in ~2 minutes on CPU.

---

## What's Inside

| Component | File | Purpose |
| :--- | :--- | :--- |
| **Multi-Source Trend Scout** | `scout_trends.py` | Pulls breakout outliers across Marvel, DC, Adult Swim/Rick & Morty, streamers (`IShowSpeed`), and AI/Tech channels via `yt-dlp`, merges live Google Trends RSS (`US`/`GB`), and supports `--tiktok-trends-json` imports from TikTok Creative Center. |
| **Legacy Outlier Scout** | `scout_outliers.py` | Lightweight channel-median outlier detector (`views / median`). |
| **20-Script Trending Pack** | `queue/scripts_pack_20.json` | 20 ready-to-render, schema-validated scripts spanning `clip_remix`, `vox_editorial`, `chat_drama`, and `versus_debate`. |
| **Universal 4-Format Renderer** | `render_trending.py` | Data-driven Chromium + GSAP renderer producing `1080×1920 @ 30 fps` H.264/AAC MP4 + `qa_strip.jpg`. Auto-detects Docker global `hyperframes` or local Node 22 `npx`. |
| **Standalone Format Builders** | `render_formats.py`, `render_reel.py` | Reference studio templates (Vox Editorial, Titanium Phone Chat Drama, Dark-Studio Explainer). |
| **TTS + Word Sync** | `tts.py` | Free Edge-TTS voiceover generator with exact `WordBoundary` timestamps and fallback voices. |
| **24/7 Factory Daemon** | `factory_daemon.py` + `run_factory.sh` | Pops pending scripts from the queue, renders inside Docker, verifies `ffprobe` resolution/audio, picks the next free UTC slot in Postiz, schedules YT/IG/TikTok, updates JSON state atomically, and emails digests/alerts. |
| **Quota-Aware AI Refill** | `agy_refill_queue.sh` | Checks `agy usage` before refilling: pauses cleanly at 0% quota and automatically resumes on the next cron cycle after reset. |
| **Phone Remote Control** | `connect_phone.sh` | One-command setup for `agy remote-control start` so you can prompt, check progress, and approve actions from Antigravity Mobile or `https://antigravity.google.com`. |
| **Comment Auto-Responder** | `comment_bot.py` | Replies to IG + YT keyword comments (`PIPELINE`, `REPO`, `STACK`, `AGENT`, etc.) every 5 minutes with deduplicated state. |
| **Email Alerts** | `notify_email.py` | Styled HTML/plain-text alerts over any SSL/STARTTLS SMTP mailbox. |
| **50-Recipe Cookbook** | `playbooks/sota_50_recipes_cookbook.md` | Researched short-form format catalog and post-mortem notes. |

---

## 4 Studio Formats (Zero PIL, Zero ASS Boxes)

1. **`clip_remix`** — Real fair-use video clip slice (`960×960` all-intraframe `-g 1` H.264) inside a rounded dark-studio cinema frame, dynamic punch-zoom, beat callout pills, progress bar, bold word-sync captions, and CTA chip. Gracefully falls back to `vox_editorial` if a clip file is missing.
2. **`vox_editorial`** — Warm newsprint grid, tilted clipping card with animated yellow highlighter sweeps and crimson stamp, itemized receipt with red strikethroughs, 2-bar comparison chart, 4-node flow diagram with SVG arrows, confetti slam closer.
3. **`chat_drama`** — Brushed-titanium iPhone frame (`.phone2`) with Dynamic Island, cascading lockscreen notifications, realistic DM thread, terminal/cron log screen, 3-card status view, stat strip, mechanical slide-down exit, hero closer.
4. **`versus_debate`** — High-contrast dark-arena split matchup (`VS` clash intro with flash & camera shake), 3 animated horizontal stat-bar comparison rounds with winner badges, verdict slam, and debate CTA pill.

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

## License & Fair Use Note

Code is released under the [MIT License](LICENSE). When using `clip_remix`, keep clips short, muted, and transformative with original commentary, and ensure compliance with platform terms and fair-use guidelines in your jurisdiction.
