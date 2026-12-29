# 50+ SOTA Open-Source Video Recipes Cookbook

> **Compiled from online SOTA research (2026-12-28).** No guessed reverse-engineering, no programmer-art primitive cubes, no PIL boxes. Every tool, model, and GitHub repo below is a verified open-source or open-weights building block.

> [!CAUTION]
> **Anti-Slop Rule (Lesson Learned from 0/10 Rejection):**
> NEVER hand-code primitive Blender/Three.js cubes or flat Python PIL rectangles to "fake" 3D explainers or overlays. Always use:
> - **Motion graphics & tech explainers:** Headless Chromium + GSAP (`HyperFrames` / `Remotion` / `Motion Canvas`) with real fonts and vector UI.
> - **Generative AI video & PS2 cutscenes:** Real open-weights diffusion video (`Wan 2.1/2.2`, `LTX-Video`, `HunyuanVideo`) + identity locking (`PuLID`, `Flux Kontext`, `IP-Adapter`).
> - **True 3D assets & animation:** Real image-to-3D meshes (`TRELLIS.2`, `Hunyuan3D-2`, `TripoSR`) + auto-rigging (`UniRig` / `Mixamo`) + retro shaders (`PSXifyBlender2.8`, `INU_Tools-GTA-Blender`).

---

## Master Catalog (55 Verified Open-Source Tools, Models & Repos)

### Category 1: Programmatic Motion Graphics & Tech Explainers (1–7)
| # | Tool / Repo | License / Stack | Best Use |
|---|---|---|---|
| 1 | [`HeyGen/HyperFrames`](https://github.com/heygen-com/hyperframes) (HyperFrames `0.8.127`) | Apache 2.0 · HTML/CSS/GSAP | Active Lane A engine; AI-agent-friendly, zero React baggage, Chromium + FFmpeg render |
| 2 | [`remotion-dev/remotion`](https://github.com/remotion-dev/remotion) | Custom/Free tier · React + Tailwind | Component-driven dynamic video templates, Lambda cloud rendering, `Remocn` ecosystem |
| 3 | [`motion-canvas/motion-canvas`](https://github.com/motion-canvas/motion-canvas) | MIT · TypeScript generators | Technical explainers with live visual preview desktop editor |
| 4 | [`redotvideo/revideo`](https://github.com/redotvideo/revideo) | MIT · TypeScript (headless) | Server-side headless fork of Motion Canvas for automated backend pipelines |
| 5 | [`ManimCommunity/manim`](https://github.com/ManimCommunity/manim) | MIT · Python | 3Blue1Brown-style math, LaTeX equations, linear algebra & physics animations |
| 6 | [`greensock/GSAP`](https://github.com/greensock/GSAP) | Standard Free · JS | Deterministic timeline easing, blur-rise typography, whip-pans, camera shake |
| 7 | [`FFmpeg`](https://ffmpeg.org/) | LGPL/GPL · CLI | Encoding, two-pass `-14 LUFS / -1.5 dBTP` mastering, 9:16 retro PS2/CRT filter chains |

### Category 2: Open-Source Generative Video Models & Orchestrators (8–15)
| # | Tool / Repo | License / VRAM | Best Use |
|---|---|---|---|
| 8 | [`Comfy-Org/ComfyUI`](https://github.com/Comfy-Org/ComfyUI) | GPL-3.0 · Node graph | Central VRAM-offloading orchestrator for video, image, LoRA, ControlNet & VFX graphs |
| 9 | [`Kijai/ComfyUI-WanVideoWrapper`](https://github.com/Kijai/ComfyUI-WanVideoWrapper) | Apache 2.0 (Wan 2.1/2.2) · 8–24GB+ | Flagship open-weights MoE T2V/I2V (1.3B lite or 14B/GGUF quantized), 720p 24fps |
| 10 | [`Lightricks/LTX-Video`](https://github.com/Lightricks/LTX-Video) | Open-weights · 8–16GB | Fast iteration & longer sequences (LTX-Video / LTX-2.5) on consumer GPUs |
| 11 | [`Tencent/HunyuanVideo`](https://github.com/Tencent/HunyuanVideo) | Open-weights · 24GB (or offload) | Cinematic realism, human physics & fluid motion (HunyuanVideo 1.5 ~8.3B–13B) |
| 12 | [`THUDM/CogVideo`](https://github.com/THUDM/CogVideo) | Apache 2.0 / Open · 16GB+ | CogVideoX (2B/5B/10B) strict prompt adherence & coherent multi-second narrative |
| 13 | [`SkyworkAI/SkyReels-V1`](https://github.com/SkyworkAI/SkyReels-V1) | Open-weights · ~24GB | Hunyuan fine-tune specialized for cinematic framing & storyboard-to-video |
| 14 | [`black-forest-labs/flux`](https://github.com/black-forest-labs/flux) | Open-weights (`schnell` Apache 2.0 / `dev`) | High-adherence hero keyframes + Flux Kontext in-context character/scene edits |
| 15 | **Mago Studio / FreeVideo** | Open-source wrappers | Multi-shot infinite-canvas UIs sitting on top of local Wan / MiniMax weights |

### Category 3: Character Consistency, Talking Heads & Lip-Sync (16–22)
| # | Tool / Repo | Core Capability | Best Use |
|---|---|---|---|
| 16 | [`ToTheBeginning/PuLID`](https://github.com/ToTheBeginning/PuLID) | PuLID Flux / PuLID Flux II | Strict facial ID lock from 1 photo with zero style pollution (locks face inside PS2 style!) |
| 17 | [`tencent-ailab/IP-Adapter`](https://github.com/tencent-ailab/IP-Adapter) | FaceID & style adapters | Lightweight reference image conditioning for SDXL / Flux workflows |
| 18 | [`KwaiVGI/LivePortrait`](https://github.com/KwaiVGI/LivePortrait) | Driving video/audio reenactment | Real-time micro-expressions & head-pose control on locked source character |
| 19 | [`TMElyralab/MuseTalk`](https://github.com/TMElyralab/MuseTalk) | Latent-space mouth inpainting | High-speed audio-driven lip-sync onto pre-existing video clips (100% locked identity) |
| 20 | [`bytedance/LatentSync`](https://github.com/bytedance/LatentSync) | Diffusion audio lip-sync | Clean dubbing/lip-sync preserving exact background & lighting |
| 21 | [`antgroup/echomimic`](https://github.com/antgroup/echomimic) | EchoMimic / V3 | Expressive upper-body movement + audio-driven portrait animation |
| 22 | [`fudan-generative-vision/hallo2`](https://github.com/fudan-generative-vision/hallo2) | DiT long-duration portraits | Temporally consistent hair/lip/head animation from 1 image + audio |

### Category 4: Open-Source 3D Asset Generation, Rigging & PS2/GTA Shaders (23–32)
| # | Tool / Repo | Core Capability | Best Use |
|---|---|---|---|
| 23 | [`microsoft/TRELLIS`](https://github.com/microsoft/TRELLIS) | TRELLIS.2 sparse-structure 3D | Single-image → textured `.glb` with full PBR channels (color/roughness/metalness) on 12–16GB VRAM |
| 24 | [`Tencent/Hunyuan3D-2`](https://github.com/Tencent/Hunyuan3D-2) | DiT geometry + 4K/8K Paint | Dual-stage watertight meshes + studio-grade texture synthesis |
| 25 | [`VAST-AI-Research/TripoSR`](https://github.com/VAST-AI-Research/TripoSR) | Feed-forward 3D | Sub-second image-to-3D prototyping for quick props |
| 26 | [`ahujasid/blender-mcp`](https://github.com/ahujasid/blender-mcp) | `BlenderMCP` bridge | Natural-language LLM orchestration of real Blender scenes, lighting & cameras |
| 27 | [`DreliasJackCarter/PSXifyBlender2.8`](https://github.com/DreliasJackCarter/PSXifyBlender2.8) | PS1/PS2 retro add-on | Camera-relative vertex snapping/jitter + affine texture warping |
| 28 | [`scurest/blender-ps1-shader`](https://github.com/scurest/blender-ps1-shader) | Blender node shader | Drop-in retro PlayStation shader node setup |
| 29 | [`INU-ez/INU_Tools-GTA-Blender`](https://github.com/INU-ez/INU_Tools-GTA-Blender) | GTA SA/VC/III round-trip | `IMG → Blender → DFF/TXD/COL`, prelight baking, skinned peds |
| 30 | [`Dryxio/gta-scout`](https://github.com/Dryxio/gta-scout) | GTA SA asset inspector | Study classic RenderWare geometry/lighting (publish 100% original characters!) |
| 31 | **UniRig** (open-source auto-rigging) | Skeleton & skinning | Automated rigging/skinning for AI-generated `.glb` meshes |
| 32 | **Motion Diffusion Model (MDM)** | Local text-to-motion | Generate BVH/FBX animations from text locally (offline Mixamo alternative) |

### Category 5: Long-to-Short Auto-Clipping, Face Tracking & Faceless Generators (33–41)
| # | Tool / Repo | Stack / License | Best Use |
|---|---|---|---|
| 33 | [`mutonby/openshorts`](https://github.com/mutonby/openshorts) | MIT · Docker + **MCP Server** | Self-hosted Opus Clip alternative; AI moment detection, face-track crop, dynamic subs, zero watermarks |
| 34 | [`Anil-matcha/AI-Youtube-Shorts-Generator`](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator) | MIT · Python (cloned locally) | YouTube URL → LLM highlight scoring → Whisper → vertical 9:16 clips |
| 35 | [`NaufalRizqullah/opensource-clipping`](https://github.com/NaufalRizqullah/opensource-clipping) | Whisper + Pyannote + MediaPipe | Auto-clipper with karaoke subs, contextual B-roll & multi-platform upload |
| 36 | [`Harry0703/MoneyPrinterTurbo`](https://github.com/Harry0703/MoneyPrinterTurbo) | Python · No GPU required | Topic → LLM script → TTS → Pexels/Coverr stock matching → burned subtitles |
| 37 | [`RayVentura/ShortGPT`](https://github.com/RayVentura/ShortGPT) | Python | Automated faceless Shorts editing framework with LLM + TTS + caption sync |
| 38 | [`m-bain/whisperX`](https://github.com/m-bain/whisperX) | Python · Forced alignment | Accurate word-level timestamps for karaoke / pop-on captions |
| 39 | [`pyannote/pyannote-audio`](https://github.com/pyannote/pyannote-audio) | Python | Multi-speaker diarization for podcast/interview/stream clipping |
| 40 | [`google-ai-edge/mediapipe`](https://github.com/google-ai-edge/mediapipe) | Apache 2.0 | Real-time face detection/mesh for dynamic 16:9 → 9:16 active-speaker panning |
| 41 | [`WyattBlue/auto-editor`](https://github.com/WyattBlue/auto-editor) | CLI · Python | Automatic silence/dead-air/breath jump-cut removal for retention pacing |

### Category 6: Open-Source TTS, Voice Cloning & Synchronized SFX/Foley (42–48)
| # | Tool / Repo | License / Strengths | Best Use |
|---|---|---|---|
| 42 | [`hexgrad/kokoro`](https://github.com/hexgrad/kokoro) | Apache 2.0 · 82M CPU-fast | Ultra-fast natural English/multilingual narration with zero GPU |
| 43 | [`resemble-ai/chatterbox`](https://github.com/resemble-ai/chatterbox) | MIT · ~5s ref clone | Commercial-safe zero-shot voice cloning with emotional control |
| 44 | [`SWivid/F5-TTS`](https://github.com/SWivid/F5-TTS) | CC-BY-NC · Diffusion flow | Expressive zero-shot cloning matching tone, rhythm & acoustic room |
| 45 | [`fishaudio/fish-speech`](https://github.com/fishaudio/fish-speech) | Dual / Research weights | Large-scale multilingual dubbing, singing & studio-grade cloning |
| 46 | [`FunAudioLLM/CosyVoice`](https://github.com/FunAudioLLM/CosyVoice) | Apache 2.0 | Cross-lingual cloning + instruction-driven emotion/style control |
| 47 | [`hkchengrex/MMAudio`](https://github.com/hkchengrex/MMAudio) | Open-weights | Synchronized video-to-SFX / Foley generation matching visual action |
| 48 | [`rany2/edge-tts`](https://github.com/rany2/edge-tts) | GPL-3.0 · Active in Lane A | Free ms-accurate `WordBoundary` sync narration with zero GPU |

### Category 7: VFX, Upscaling, Interpolation, Scheduling & Growth Loops (49–55)
| # | Tool / Repo | Role | Best Use |
|---|---|---|---|
| 49 | [`Kosinkadink/ComfyUI-VideoHelperSuite`](https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite) | Video I/O | Frame batch loading, FPS control, `VHS_VideoCombine` MP4 export with audio |
| 50 | [`xinntao/Real-ESRGAN`](https://github.com/xinntao/Real-ESRGAN) | Super-resolution | Artifact cleanup + 1080p/4K upscaling |
| 51 | [`Fannovel16/ComfyUI-Frame-Interpolation`](https://github.com/Fannovel16/ComfyUI-Frame-Interpolation) | RIFE optical flow | Turn 24fps AI clips into silky 60fps or clean slow-mo |
| 52 | [`neverbiasu/ComfyUI-SAM2`](https://github.com/neverbiasu/ComfyUI-SAM2) | Segment Anything 2 | Zero-shot temporal video rotoscoping, masking & object tracking |
| 53 | [`kijai/ComfyUI-DepthAnythingV2`](https://github.com/kijai/ComfyUI-DepthAnythingV2) / [`yuvraj108c/ComfyUI-Video-Depth-Anything`](https://github.com/yuvraj108c/ComfyUI-Video-Depth-Anything) | Temporal depth maps | Drive ControlNet depth, parallax camera moves & 3D compositing |
| 54 | [`gitroomhq/postiz-app`](https://github.com/gitroomhq/postiz-app) | Live at `https://postiz.ecofy.co.tz` | Self-hosted 24/7 social scheduler + analytics + MCP server |
| 55 | [`Jakeschincariol/youtube-agent-skill`](https://github.com/Jakeschincariol/youtube-agent-skill) + [`yt-dlp/yt-dlp`](https://github.com/yt-dlp/yt-dlp) | MIT · Installed locally | Hook/title scoring (`hookscore.py`, `title.py`) + zero-API-key outlier scouting |

*(Companion comedy structure cookbook: [justmates-51-episode-cookbook.md](file://$HOME/context/justmates-51-episode-cookbook.md) — empirically extracted from 51 viral episodes.)*

---

## 5 Ready-to-Run End-to-End SOTA Recipes

### Recipe 1 — Dark-Studio Tech / AI Explainer (`@speedy_devv` Lane A, `$0` Local/VPS)
1. **Scout:** `yt-dlp` (`scout_outliers.py`) grabs `1.5×+` outlier titles from target tech channels.
2. **Script & Hook Score:** Score hooks via `Jakeschincariol/youtube-agent-skill` (`hookscore.py`, `title.py`).
3. **Audio:** `edge-tts` (`WordBoundary` ms timestamps) or `Kokoro-82M` (Apache 2.0) → master `-14.0 LUFS / -1.5 dBTP`.
4. **Visuals:** `HyperFrames 0.8.127` + GSAP (`Satoshi`/`Clash Display`, Figma `#3B82F6` selection boxes, terminals, GitHub cards, charts — **zero PIL boxes, zero fake 3D cubes**).
5. **Publish & Loop:** `Postiz` (`postiz_client.py` / MCP) + weekly `weekly_loop.py` retention audit.

### Recipe 2 — PS2 / GTA Cutscene AI Series (Open-Source ComfyUI Stack)
1. **Identity Lock Keyframe:** `FLUX.1` (`dev`/`schnell`) + **PS2/RenderWare LoRA** (`strength 0.7–1.0` from Civitai/Hugging Face) + **PuLID Flux** (or **Flux Kontext**) locking a single reference face with zero style pollution.
2. **Animate:** Pass keyframe into `Kijai/ComfyUI-WanVideoWrapper` (**Wan 2.2** 14B/1.3B GGUF I2V) or `LTX-Video` with slow cutscene camera prompts.
3. **Voice & Foley:** `Chatterbox` (MIT) / `Kokoro` deadpan voice + `MMAudio` ambient street SFX + `LivePortrait`/`MuseTalk` if extra lip-sync is needed.
4. **Retro Finish:** Apply exact 9:16 FFmpeg filter preset from [ps2_prompt_templates.json](file://./playbooks/ps2_prompt_templates.json) (`270×480` → `1080×1920`, 16-level `lutrgb`, `geq` scanlines, temporal `noise`, composite `eq`).
5. **Story Structure:** Use [ps2-cutscene-ai-playbook.md](file://$HOME/context/ps2-cutscene-ai-playbook.md) (deadpan literal compliance + debate question CTA).

### Recipe 3 — True 3D Retro Glitch Series (`$0` Pure 3D, Real Meshes Only)
1. **Real 3D Assets:** Generate textured `.glb` character/props via `TRELLIS.2` or `Hunyuan3D-2` (NOT hand-coded primitive cubes!).
2. **Auto-Rig & Motion:** Rig via `UniRig` (or free `Mixamo`), animate stiff NPC cycles via `MDM` or Mixamo FBX.
3. **Retro Shader & Scene:** Assemble via `BlenderMCP` with `PSXifyBlender2.8` / `blender-ps1-shader` / `INU_Tools-GTA-Blender` (camera-relative vertex jitter, affine UV warping, `Closest` texture interpolation, 15-bit Bayer dithering).
4. **Finish:** Render Eevee `1080×1920 30fps` → `MMAudio` SFX → FFmpeg `-14 LUFS`.

### Recipe 4 — Stream / Podcast Viral Auto-Clipper (IShowSpeed / Interviews Lane B)
1. **Ingest:** `yt-dlp` pulls high-retention VOD segments flagged by `scout_outliers.py`.
2. **Transcribe & Diarize:** `WhisperX` (word-level forced alignment) + `pyannote-audio` (active speaker ID).
3. **Smart Cut & Crop:** `auto-editor` (strip dead air) + `MediaPipe` face tracking (smooth 9:16 speaker pan) wrapped in `mutonby/openshorts` (Docker + MCP) or `Anil-matcha/AI-Youtube-Shorts-Generator`.
4. **Finish & Upload:** Dynamic karaoke captions + `-14 LUFS` → Postiz scheduler.

### Recipe 5 — Fast Faceless Science / Math Visuals (Zero Primitive Cubes)
1. **Equations & Geometry:** Use `ManimCommunity/manim` (Python LaTeX/vectors) or `Motion Canvas` (TypeScript live editor) — NEVER boxy fake 3D scenes.
2. **Hybrid B-Roll:** Combine crisp vector/Manim plates with `Wan 2.2` / `LTX-Video` clips + `Real-ESRGAN` + `RIFE` 60fps polish.
3. **Voice & Music:** `Kokoro-82M` / `Chatterbox` + `MMAudio` foley → `HyperFrames` caption/HUD composite → Postiz.

---

## Why 3D Is Parked (Measured Lessons — 2026-12-28) & Winning 4-Format Roster

### Post-Mortem from `Continue From ChatGPT Context` (`ee3b261c-26ba-4a47-91e6-24ba4dc7eb3d`)
1. **Hand-coded Three.js primitives (`BoxGeometry` / `CylinderGeometry`) = `0/10`.** They look like 2004 geometry homework in a blank void — nowhere near *Speedy_devv*, *Fern*, *Zack D. Films*, or `@3ddamien.off`.
2. **Even real Blender Cycles CUDA on `$0` local hardware (4 GB Quadro P1000) is the wrong bottleneck:**
   - The CC0 Poly Haven + beveled Kenney pilot (`Ecofy-Hidden-Scale-3D-Pilot.mp4`, `1080×1920`, `31.83s`) took **`6.1–7.5 s/frame`** at `360×640, samples=6` — burning **15+ min just for `128` frames (`~4 fps`)** and **1+ hour for smooth `24 fps`**, while still needing heavy Gate-1 fixes (upstream black-face bug, decal creases, UV tiling, camera framing) and still losing to dedicated 3D studios or paid AI video generators.
3. **Decision:** **Park 3D for now** on `$0` local runs (only revisit 3D/PS2 cutscenes via **GPU diffusion video** like `Wan 2.1/2.2` + `PuLID` on Colab/cloud GPU, NOT CPU/4 GB Blender!).

### The 4 Winning `$0` Formats (Native `30 fps`, `< 2 min` Render in Chromium + GSAP)
| # | Format | Stack | Best Lanes | Why It Wins |
|---|---|---|---|---|
| **1** | **Vox / Johnny Harris Editorial 2D** | `HyperFrames 0.8.127` + GSAP + real photos/maps/receipts + `.hlbg` highlight sweeps + `Clash Display`/`Poppins` | Tech/AI news, Ecofy price-gap explainers, science breakdowns | Crisp magazine polish, zero amateur 3D look, renders 30s at 30 fps in `<2 min` |
| **2** | **Text / Chat / Terminal Drama Skit** | `HyperFrames` `.phone2` titanium mockup + animated chat/receipt/terminal conflicts + voiceover + sharp Kenney/Mixkit SFX | AI fails, broker-vs-farmer drama, sci-fi "glitch log" stories | Ultra-high retention (conflict in frame 1), trivially templatable daily |
| **3** | **Dark-Studio Tech/AI Explainers** | `@speedy_devv` dark grid + floating UI cards + animated diagrams + kinetic HTML captions + `countTo()` | AI tools, open-source builds, Rick & Morty / Marvel-style "what if" tech hooks | Already proven live on `bstar7` (`8spU0FlCCLg`) & `@your_handle` (`DhfkPaupAZt`) |
| **4** | **Viral Auto-Clipping + Native Captions** | `yt-dlp` outlier scout + `WhisperX` + `auto-editor` + `MediaPipe` 9:16 speaker pan + `AI-Youtube-Shorts-Generator` | IShowSpeed, podcast clips, trending IG/AI talks | Fastest path to daily volume and follower velocity at `$0` |

*(Optional bonus for PS2/GTA-glitch & monkey/sci-fi meme vibes without 3D render cost: **2D parallax cutouts + CRT scanline/VHS/Bayer-dither FFmpeg shader + PS2 HUD overlay + pitched TTS** — instant `<30s` renders, zero Blender!)*

---

## Recipe 6 — `@reelsuniai` 49/49 Master Insights: `obsidian_stage` & `paper_roundup` (Updated 2026-12-28)

Full **49/49** teardown (588 inspected frames, local Whisper transcripts, 194 extracted recipes): [reelsuniai_playbook.md](file://./playbooks/reelsuniai_playbook.md) + [reelsuniai_all49_matrix.json](file://./playbooks/reelsuniai_all49_matrix.json).

- **Era 4 — `obsidian_stage` (`#01–#21`, 80.1% of all views = `5.16M / 6.44M`, `113K` median):** Ribbed obsidian spotlight stage + glossy floor reflections + top floating word-timed captions (`Instrument Serif Italic` inside `#3B82F6` Figma selection box + 4 white handles) + 6 beats (`hook_clash` → `angled_card` → `hero_tile` → `cable_dock` → `prompt_grid` → `ig_dm_cta`).
- **Era 2 — `paper_roundup` (`#38–#45`, **`66.9K` median in `17.2s`**, `161K` max — `2.8×` better than Era 3 Blueprint Grid!):** Warm cream textured paper + `// 01 · section` monospace breadcrumbs + live `STARS` / `STEP X/4` counter + 4 stacked Paid-to-OSS cards stamped `PAID` with animated cursor clicking `CANCEL` → revealing free GitHub repo & verified star count.
- **8 Free MIT/Apache Skill Packs Installed Locally (`vendor_skills/`):**
  `Jakeschincariol/instagram-agent-skill` (14.7K★), `greensock/gsap-skills` (20.6K★), `iart-ai/motion-skills` (3.9K★), `pbakaus/impeccable` (132K★), `Jakeschincariol/youtube-agent-skill` (12.3K★), `pedrambuilds/youtube-agent-skill`, **`Moh4696/cinematic-skill`** (2.4K★, MIT documentary camera-move skill), **`mromidev/claude-animated-shorts`** (8.0K★, MIT 2D-in-3D shorts skill).
- **Additional Verified Open-Source Repos Added From Posts #01–#49:**
  `debpalash/VoiceStudio` (137K★, AGPL-3.0, local cloning + 646-lang dubbing + MCP), `harry0703/MoneyPrinterTurbo` (151K★, MIT), `anomalyco/opencode` (237K★, MIT), `thedotmack/claude-mem` (124K★, Apache-2.0), `calesthio/OpenMontage` (91.6K★, AGPL-3.0), `tashfeenahmed/freellmapi` (70.1K★, MIT, Docker free LLM aggregator), `Crosstalk-Solutions/project-nomad` (46.3K★, Apache-2.0), `h4ckf0r0day/obscura` (45.9K★, Apache-2.0, Rust/V8 MCP browser), `Anil-matcha/Open-Generative-AI` (40.5K★, MIT), `google/elephant-goldfish-model` (28.6K★, Apache-2.0), `magnitudedev/magnitude` (25.9K★, Apache-2.0), `ersinkoc/phonebox` (20.6K★, MIT), `mutonby/openshorts` (10.9K★, MIT), `codeWithNitish01/OpenUltron` (5.9K★, Apache-2.0), `FujiwaraChoki/supoclip` (4.7K★), `Gamer92000/echo-dot-assist` (4.4K★, MIT), `neuregex/freefield` (2.5K★, MIT).

---

## Update (2026-12-29): 11 YouTube Workflows + `@tuskanderrore` 386K-Like Formula + Kokoro ONNX `$0` Voice

- **Full dossiers:** `playbooks/youtube_11_workflows_master.md` (11/11 verbatim transcripts, 182K chars via YouTube UI + NotebookLM, incl. Hindi & Portuguese) and `playbooks/tuskanderrore_playbook.md` (5/5 Reels, **5,640 followers in 5 posts**, Elephant `DhcBIlyR6Ec` **385,772 likes in 3 days**).
- **Breakout Formula (`but -> so` Build-and-Fail Chain):** Naked clay/prototype -> physical failure every 4–5s -> visible fix -> diagnostic cutaway (X-ray / thermal / counter / sonar) -> crisis callback reusing an early fix -> signature closing reveal (*"You just built a [X]. Too bad, someone beat you to it."*).
- **Voice Realism (`$0` Unlimited):** Local **Kokoro-ONNX v1.0 int8** (`89 MB`, `intra_op_num_threads=4`, **`RTF 0.91`**, 54 voices) + optional `gemini-2.5-flash-preview-tts` Free Tier + `edge-tts` fallback, with `faster-whisper` word-level token alignment.
- **New Open-Source Skills (local reference):** `WinkLore/cartoon-shorts-kit` (MIT G-list), `kelano86/style-short` (MIT), `lferreira457/threejs-psx-shader` (MIT PS1/PS2 vertex-snap/affine-UV/dither), `JuneYaooo/rea-video`, `bradautomates/claude-video`, `CloudAI-X/threejs-skills`, `AustinZ21/cinematic-skills`, `99phx/RickClips-Style`.

---

## 15-Creator 100K Update (2026-12-29)

Full synthesis: `playbooks/ig_100k_creators_master_playbook.md` · Machine matrix: `playbooks/ig_100k_all_reels_matrix.json` (`1,065` unique records: `15` creators / `802` ranked reels + `263` Explore Search posts + `285` transcripts).

### New `$0` Production Recipes & Engines
- **`xeno_loop` (`engine_xeno_explainer.py`, `@xeno.explained` 121M views / 4,430 foll/post):** Pure code-rendered `1080×1920 @ 30fps` abyssal `#040406` void + glossy mirror floor reflection + 2-bone IK capsule stickmen + `binary_split` & `tier_flow` coin pipe + `#FFD43B` punchline slam + exact frame-0 seamless loop + `sfx_engine.py(silent_mode=True, music_mood="emotional_piano")`.
- **`vec3_styles` (`engine_vec3_code_anim.py`, `@vec3.motion` 1.6M + `@rahulaiwallah` 1.0M = `18.5×` localization lift!):** `obsidian_starfield` or `cream_editorial` theme + `LOOK 01/10` + 2-col themed pills + 10 distinct procedural Canvas styles (`Clay 3D, Needle Felt, Blueprint, Pixel 16-bit, Cyber Neon, Halftone, Tinga Cutout, Swahili Wash, ASCII Shell, Voxel`) + 6-strip fanned collage reveal. East-African localized silhouettes: `dhow`, `baobab`, `runner`, `robot`.
- **`contentlab_motion` (`engine_contentlab_motion.py`, `@contentlab.cc` 2.5M + `@ashutoshwithclaude` `81×` HUD + `@bruno.ai.made.easy` 125× SFX):** `#0A0D14` grid + top-62% interactive 3-tab macOS HUD + bottom-38% waveform anchor + chapter scrub bar + karaoke pill captions + fake dark-mode IG DM proof card (`Following ✓` + `Comment KEYWORD` + `✓ Sent`).

### 3-Layer `$0` SFX & Audio Mastering (`sfx_engine.py`)
- **Layer 1:** Pure NumPy/FFmpeg procedural SFX (`whoosh`, `swish`, `impact`, `pop`, `click`, `tick`, `stamp`, `chime`, `coin`, `riser`) + 4 continuous beds + local Kenney/Mixkit clips.
- **Layer 2:** Openverse CC0 Freesound client strictly filtered to `source=freesound&license=cc0` (591,899 commercial SFX; skips 4.04M Wikimedia + 645K Jamendo!), cached at `assets/sfx_cache/`.
- **Layer 3:** Dead-air tightening (`0.0%`), A2 sidechain ducking, transient `avsync` QA (**`0.0 ms` max lag <= 20ms gate!**), two-pass linear FFmpeg **`-14.0 LUFS / -1.5 dBTP`** (`-17.0` to `-17.4 dB` RMS empirical norm).

### New Verified MIT Skills Installed (`vendor_skills/`)
- **`artemnovitckii/claude-animation-skills`** (MIT — #0 direct fit: 16 vertical HyperFrames+Three.js+GSAP `1080×1920` skills: `/zach-3d-films`, `/stick-figure`, `/vox`, `/kurzgesagt`, `/dan-koe`, `/map-route`, `/breakdown`, `/ps2`, `/sims`, `/roblox`, `/low-poly`, `/minecraft`, `/graph`, `/minimalistic-graphics`, plus safe-area contact sheets!)
- **`m4bwav/sfxwright`** (MIT — zero-dep stdlib `sounds.json` + `avsync` ms-lag check)
- **`vincentsch/explainroo`** (MIT — 2-min Kokoro + Whisper + Canvas explainer)
- **`kajisho5/ffmpeg-skill`** (MIT — 40+ local FFmpeg tools)
- **`Leonxlnx/cinetic`** (MIT — code launch films & motion design)
- **`Leonxlnx/earshot`** (MIT — lean docs/src; skip 2.2GB `[listen]` weights on low disk!)
- **`doorlessai/stickman-video-director`** (MIT — lean docs/skills for 20+ Xeno-style stickman styles)
- **`petergpt/cpp-3d-styles`** (MIT — `AGENTS.md`, `styles.py`, catalog metadata; 630 styles, top 10 IDs: `4, 489, 535, 419, 279, 305, 594, 234, 341, 529`)

### Empirical Growth & Quality Gates (`score_scripts.py` v2 + `analyze_winners.py` v2)
- **2-Gate Scorer (`score_scripts.py` v2):** Fixes `hookscore.py`'s `0.478` AUC blind spot on 3rd-person hooks (`"Someone built..."`, `"Everyone is using..."`, `"Claude can now..."`). Loads **55 formulas** (8 empirical + 26 IG + 21 YT), enforces **IG Dec 2025 5-hashtag cap**, 125-char `"...more"` window, expanded `slop.json` banlist, anti-SaaS-pricing-smell check, and **Nov 2026 IG Content Protection** originality check.
- **16-Day Format Fatigue Law (`analyze_winners.py` v2):** Rotates format/hook once repeat drops `< 0.33×` peak outlier multiple; adds Trial Reels Day-1 vs Day-3 gate (`>= 44–63 saves/1K`), 6 `reel-rig` publish params, and `active_motion_pct` visual-activity metric alongside `cuts_per_min`.
---

## 2026-12-29 Micro-Detail Watch-and-Listen Overhaul (3/10 → 8.6–9.1/10)

> **Why v1 failed (Benny rated 3/10):** Previous audits only viewed 12-frame static JPEG contact sheets + flat transcripts — nobody actually watched an `.mp4` or listened to audio. Direct multimodal `read_file` playback on **9 flagship viral `.mp4`s** (`xeno_ceo`, `xeno_perfectionist`, `vec3_felt`, `rahul_jatayu`, `contentlab_top`, `llm_top`, `pedram_task`, `bruno_sound`, `elephant`) vs our v1 renders exposed every micro-craft gap.

### 1. Permanent Ban List (v1 3/10 Anti-Patterns — NEVER Repeat!)
- **NO NumPy sine-drone / MIDI marimba music beds:** `sfx_engine.py` v2 permanently bans procedural drones and loads real human-composed **CC0 music** from `assets/music_cc0/`.
- **NO static contact-sheet-only QA:** Every rendered reel MUST be watched & listened to directly via Gemini `read_file` on the final `.mp4` (never Claude for `.mp4` inspection; never skip audio listening).
- **NO `tighten_dead_air()` post-alignment cutting:** Caused a `3.6s` caption lag in `clab_01` v1 on top of linear Whisper fallback. Always run `tts.py` v3 `synthesize_timeline()` so `faster_whisper` runs ONCE on the final tightened VO stem (`align_method="faster_whisper"`, `word_dur_std > 0.025s`, `tighten_dead_air=False` in `master_reel_audio`).
- **NO fake `Math.sin()` waveform bars, NO dead rising tails, NO frozen 2D CSS-recolored cutouts, NO backwards rewind loops, NO silent SFX pads.**
- **NO `other-project/.env` (Project `<OTHER_PROJECT_ID>`) ever.** Optional `gemini-2.5-flash-preview-tts` uses ONLY Benny's workshop key (`path/to/GOOGLE_GEMINI_API_KEY.env`).

### 2. Micro-Craft Rules Extracted from Real Viral `.mp4`s
- **Crest factor & silence vacuums beat flat LUFS:** Viral reels hit `10.4–12.4 dB` median crest factor vs v1's flat `5.0 dB` drone. Drop music `-25 to -30 dB` for `200–350 ms` right before punchlines/climaxes (`xeno_ceo` `0:06.0`, `xeno_perfectionist` `0:15.0`, `llm_top` 4× drops, `xeno_01` v2 `9.15–9.40s`).
- **12.5–15 dB vocal-to-music ducking contrast (`vec3_felt`, `rahul_jatayu`):** 10-style showcases pair a dry close-mic deep baritone (`Fenrir`/`Charon`) speaking every style name dead-on each glowing vertical **split-wipe blade** over a sleek groove + ocean ambience.
- **Play the actual SFX live (`bruno_sound`):** When a script names `whoosh`, `impact`, or `bell`, fire the real recorded SFX live inside a clean spoken beat and hold its visual flash `>= 0.45–0.66s` before transitioning (`clab_01` v2 `pad_bell` `11.86–12.52s`).
- **Music track offset awareness:** Real CC0 tracks often fade in slowly (`emotional_piano.mp3` starts at `-41.3 dB` at `0s` and blooms at `14s`). Always set `music_offset_s` so `0:00.0–0:00.5` hits immediately on mobile scroll (`LRA ~2–8 LU`, NOT `15.9 LU`!).
- **Failure-with-compounding acting (`xeno_perfectionist`):** Solid black fill + crisp `2px` white rim stroke, 2-bone IK (`stick-figure/chars.js`), toolbelt/hammer, **3× falls with splinters + dust puffs**, glossy mirror floor reflection, glowing golden rungs leading into an amber volumetric portal, whip-pan down to 2-spirit-level slip-slam payoff, clean `0.22s` match-cut loop (NO rewind!).
- **Motion density & living end cards:** Target `near_static < 1%–15%`, `max_static_run <= 0.2s` inside content (`clab_01` v2: `0.0%` near-static, `med=3.28` vs v1 `0.86`). End cards MUST stay alive (e.g., `vec3_01` v2 tilted 2×5 wall replaying cached live animation frames continuously across all 10 shaders!).
- **Real CC0 Audio Library Installed (`4.55 MB` total, 40 real SFX / 58 cue keys):**
  - `assets/music_cc0/`: `emotional_piano.mp3` (`72 BPM`), `groove_beat.mp3` (`69.5 BPM`), `editorial_pulse.mp3` (`96 BPM`), `cinematic_tension.mp3` (`89 BPM`) — all CC0 verified & listened end-to-end.
  - `assets/sfx_cache/foley/`: 13 CC0 Freesound recordings (`hammer_wood`, `wood_thud`, `wood_creak`, `footstep_wood`, `pencil_scratch`, `bell_triumph`, `metal_clank`, `ocean_ambience`, `sail_flap`, `camera_shutter`, `error_buzz`, `type_key`, `boing_pop`) + 20 `assets/ready_packs/sfx/` + 7 `assets/sfx/`.
  - Note: `vendor_skills/earshot/earshot/` is a partial checkout (missing `make.py`/`forge/`); real Freesound CC0 + local studio packs replace it with `$0` disk bloat.

### 3. Verified v2 Showcase Metrics (Watched & Listened Directly via `read_file`)
| Reel | Engine v2 | Dur / Size | Loudness (`ebur128`) | Crest / Sync | Motion / Craft |
|---|---|---:|---|---|---|
| `xeno_01_ship_vs_perfect` | `engine_xeno_explainer.py` (2-bone IK, mirror floor, portal, 37 real foley cues, `music_offset_s=14.0`) | `15.00s` / `4.8 MB` | `I=-14.0 LUFS`, `TP=-3.8 dBFS`, `LRA=4.5 LU` | `crest_med=9.93 dB`, vacuum `9.15–9.40s` (`-7.1 dB`), `35/37 <=20ms` | Hook `-15.3 dB` at `0–0.5s` (was `-41.6 dB`!), 0% rewind |
| `vec3_01_zanzibar_dhow_10styles` | `engine_vec3_code_anim.py` (live Three.js GLSL dhow, 10 real shaders incl. `InstancedMesh` voxel + PS1 CRT + 90×66 ASCII, `Fenrir` baritone VO) | `16.00s` / `4.9 MB` | `I=-14.1 LUFS`, `TP=-1.4 dBFS` (WAV `-1.71`), `LRA=1.6 LU` | `crest_med=10.59–12.59 dB`, `avsync=0.0 ms` | Card `med=3.22`, living 2×5 wall `med=2.09 / 0.00s` freeze |
| `clab_01_zero_dollar_sfx_stack` | `engine_contentlab_motion.py` (`Puck` `gemini_tts`, `faster_whisper`, 32 live cues, real 30fps RMS/FFT bars, `0.66s` `DING!` flash hold) | `31.90s` / `18.9 MB` | `I=-14.0 LUFS`, `TP=-1.9 dBFS`, `LRA=2.2 LU` | `crest_med=12.53 dB`, **`avsync=0.1 ms` PASS**, `word_dur_std=0.1578s` | `med=3.28`, `0.0%` near-static, `0.00s` max run, `+0.69s` clean tail |

### 4. Mandatory v2 Pre-Publish Watch-and-Listen Gate
1. `ffprobe`: `1080×1920`, `30fps`, `h264/aac`.
2. `ebur128`: `I = -14.0 ± 0.8 LUFS`, `TP <= -1.5 dBTP` (WAV `<= -1.7`), `LRA <= 9.0 LU`, `0` unintended silences (`>= 1.0s`).
3. Narrated reels: `align_method == "faster_whisper"`, `word_dur_std > 0.025s`, `|reel_dur - vo_dur| <= 1.0s`, `avsync_max_lag_ms <= 20ms`.
4. Motion: check 10fps MAD (`near_static < 15%`, zero unintended freezes `> 0.6s`).
5. **Multimodal `read_file` sign-off:** Actually watch and listen to the final `.mp4` end-to-end on a Gemini model and verify `0:00–0:02` hook energy, voice emotion & pronunciation, live foley sync, caption lock, and living end card!
