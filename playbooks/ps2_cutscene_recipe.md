# PS2 Cutscene AI Recipe (Companion Copy for `speedy-ai-reels`)

Canonical playbook lives in [ps2-cutscene-ai-playbook.md](file:///home/ai-beast/context/ps2-cutscene-ai-playbook.md).
Structured reusable prompts + 10 episode seeds live in [ps2_prompt_templates.json](file:///home/ai-beast/.gemini/antigravity/scratch/speedy-ai-reels/playbooks/ps2_prompt_templates.json).

## Quick Production Flow
1. Lock 2–3 original low-poly PS2 characters once (`character_lock_sheet_prompt`) — or lock a single portrait via **PuLID Flux / Flux Kontext** inside ComfyUI.
2. Pick a premise from `episode_ideas` (deadpan literal compliance, mystery betrayal, or absurd sci-fi glitch).
3. Generate shots (`cutscene_action_prompt` / `glitch_physics_prompt`) via:
   - **Open-source ComfyUI stack (no lock-in):** `Comfy-Org/ComfyUI` + `FLUX.1` (PS2/RenderWare LoRA @ `0.7–1.0` + PuLID/Kontext identity lock) → `Kijai/ComfyUI-WanVideoWrapper` (**Wan 2.1/2.2** 14B or 1.3B GGUF I2V) → `VHS_VideoCombine`.
   - **Open-source pure 3D (`$0` Blender):** `DreliasJackCarter/PSXifyBlender2.8`, `scurest/blender-ps1-shader`, `INU-ez/INU_Tools-GTA-Blender`, `Dryxio/gta-scout` (Geometry Nodes vertex quantization, affine UV warping, 15-bit Bayer dithering).
   - **Cloud API / daily credits:** `gemini-omni-1.2-flash` (3 ref images + `previous_interaction_id`, using Benny's own key) or free daily credits (Kling / Dreamina Seedance).
4. Finish in FFmpeg / HyperFrames using the `ffmpeg_retro_ps2_preset` (`270×480` → `1080×1920` nearest-neighbor/lanczos, 16-level `lutrgb`, `geq` scanlines, temporal `noise`, composite `eq`, zero PIL boxes, `-14.0 LUFS / -1.5 dBTP`).
5. Publish with the 3-part caption formula + 5 hashtags (`#ps2 #aivideo #3danimation #<char> #<theme>`) via Postiz (`postiz_client.py` / MCP).
6. Audit retention weekly (`weekly_loop.py` + `ig_reels_avg_watch_time` + `reels_skip_rate`): double down on hooks beating median views by `1.5×+`.
