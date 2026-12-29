# Free Ready-Made Assets Catalog ($0 / CC0 / MIT / Public Domain / Royalty-Free)

Verified catalog of zero-cost 3D `.glb` packs, 2D/B-roll APIs, vector/Lottie libraries, SFX/music sources, and open-source motion-graphics templates for `speedy-ai-reels` (`OpenReelsEngine/1.0`). All endpoints and repository layouts below were verified live against HTTP responses and repo manifests.

> **Disk & License Hygiene**
> - **CC0 / Public Domain** assets can be cached, modified, and bundled into renders without attribution.
> - **CC-BY 4.0** (e.g., Khronos `Fox`, `CesiumMan`) requires attribution if used in published output.
> - **Custom Royalty-Free** (Mixkit, Pexels, Pixabay, Sonniss, Mixamo, unDraw) permits video/reel output without royalties, but **prohibits standalone asset redistribution** (and Sonniss / unDraw / Pixabay restrict ML training).
> - Always enforce a per-file size cap (`<= 15 MB` default) and use `User-Agent: OpenReelsEngine/1.0` when calling Poly Haven, Wikimedia, or GitHub APIs.

---

## 1. Pre-Animated & Modular 3D `.glb` Packs

| Source / Pack | Direct URL / API Endpoint | License | Count / Coverage | Pre-Animated? | Notes & CLI Usage |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **mint.gg Free 3D Models** | Catalog JSON: `https://raw.githubusercontent.com/mintdotgg/free-3d-models/main/catalog.json`<br>Direct GLB: `https://mint.gg/free-3d-models/download/<slug>.glb?ref=github-free-3d-models`<br>MCP: `https://mcp.mint.gg/mcp/library` | **CC0-1.0** | **8,529** `.glb` models across props, animals, vehicles, architecture, sci-fi | Mostly static props/characters (check `glbBytes`, `triangles`, `dimensionsMeters` in `catalog.json`) | Keyless. Search via `python3 fetch_assets.py --search "shark" --source mint` and download via `--download-glb <slug>`. |
| **Quaternius GLB Mirror (`trebeljahr/quaternius-showcase`)** | `https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/main/public/glb/<pack>/<Model>.glb` | **CC0-1.0** (Dec 2022 CC0 snapshot; verified in `LICENSES.md`) | **33 packs** (`animals_pack`, `dinosaurs_pack`, `mech_pack`, `easy_enemies_pack`, `cute_fish_pack`, `fish_pack`, `modular_men`, `modular_women`, `nature_pack`, `cyberpunk_pack`, `spaceships_pack`, etc.) | **YES** (`animals_pack`: 12 anims/model; `dinosaurs_pack`: 6 anims; `mech_pack`: 20 anims; `cute_fish_pack`: 6 anims; `easy_enemies_pack`: 4 anims) | Note: newer releases on `quaternius.com` use QAL (no redistribution), whereas these 32/33 mirrored packs are confirmed CC0-1.0 upstream. |
| **Quaternius Universal Animation Library (`J-Ponzo/gltf-universal-animation-library`)** | `https://raw.githubusercontent.com/J-Ponzo/gltf-universal-animation-library/main/glTF/AnimationLibrary_Godot_Standard.gltf` (+ `.bin`) | **CC0-1.0** | Full UAL humanoid animation library (2.46 MB `.gltf` + 1.59 MB `.bin`) | **YES** (humanoid locomotion, idle, action clips) | Standard free UAL in glTF format for retargeting onto Quaternius / humanoid rigs. |
| **mintdotgg Low-Poly Bundle (Kenney + Quaternius)** | `https://raw.githubusercontent.com/mintdotgg/free-low-poly-models/main/models.json`<br>`https://raw.githubusercontent.com/mintdotgg/free-low-poly-models/main/glb/<slug>.glb` | **CC0-1.0** | **272** low-poly `.glb` models with triangle counts & bounding boxes | Static environment & prop kits | Lightweight (`~100 KB` typical); great for background staging. |
| **3dassets.dev API** | `https://3dassets.dev/api/v1/assets?q=<query>` | **CC0** (aggregated) | Multi-source CC0 3D asset search index | Mixed (check asset metadata) | Keyless JSON API (`{"data": [...]}`). Integrated in `fetch_assets.py --source 3dassets`. |
| **Poly Haven API** | Assets list: `https://api.polyhaven.com/assets?t=hdris\|textures\|models`<br>Files: `https://api.polyhaven.com/files/<slug>` | **CC0-1.0** | Thousands of 1K–24K HDRIs, PBR texture sets (`Diffuse`, `nor_gl`, `Rough`), and 3D models | Static props/environments + 1K/2K `.hdr` & PBR maps | Requires descriptive `User-Agent: OpenReelsEngine/1.0`. Integrated in `fetch_assets.py --download-hdri` and `--download-pbr`. |
| **Kenney 3D & 2D Kits** | Official: `https://kenney.nl/assets`<br>GitHub org: `https://github.com/KenneyNL` (e.g., `Starter-Kit-3D-Platformer`)<br>Mirror: `https://github.com/beep2bleep/FreeAssetsByKenneyNLandQuaternius` | **CC0-1.0** | 60,000+ modular 3D/2D/UI assets (City, Castle, Space, Nature, Dungeon) | Mostly modular static kits | `kenney.nl` download links sit behind an HTML popup; use `KenneyNL` starter kits or verified GitHub mirrors for scripted fetches. |
| **KayKit CC0 Packs (`KayKit-Game-Assets`)** | GitHub org: `https://github.com/KayKit-Game-Assets` (`KayKit-Character-Pack-Adventures-1.0`, `Skeletons`, `Dungeon-Remastered`, `City-Builder-Bits`, `Space-Base-Bits`, `Furniture-Bits`, etc.)<br>Animations: `https://kaylousberg.itch.io/` | **CC0-1.0** | 10+ modular `.gltf` packs + 160+ character animation clips (`Rig_Medium`, `Rig_Large`) | Characters & animation packs **YES**; environment Bits static | Unified single-atlas low-poly style; raw `.gltf` assets live under `addons/<pack>/Assets/gltf/`. |
| **Poly Pizza** | Web: `https://poly.pizza` (CC0 filter)<br>API: `https://api.poly.pizza/v1/search/<query>` | **CC0** / CC-BY (filterable) | Thousands of low-poly `.glb`/`.gltf` models | Mixed | API endpoint returns `401 Unauthorized` without a free Poly Pizza API key (`x-auth-token`). |
| **Sketchfab CC0 Search API** | `https://api.sketchfab.com/v3/models?downloadable=true&license=cc0&q=<query>` | **CC0** (via `license=cc0` filter) | Large catalog of user-uploaded CC0 models | Mixed (check `animationCount` in JSON) | Search is keyless! Actual GLB archive download (`/v3/models/<uid>/download`) requires a free Sketchfab API token (`Authorization: Token ...`). |
| **Khronos `glTF-Sample-Assets`** | Index: `https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/model-index.json` | **Mixed** (mostly **CC-BY 4.0**; check per-model README!) | **157** reference glTF 2.0 models (`Fox`, `CesiumMan`, `RiggedFigure`, `AnimatedMorphCube`, etc.) | **YES** (`Fox.glb`: 3 anims; `CesiumMan.glb`: 1 anim) | **Important:** `Fox`, `CesiumMan`, and `RiggedFigure` are **CC-BY 4.0** (not CC0), and `BrainStem` is Poser EULA. Great for engine testing; attribute if shipped. |
| **Mixamo (Adobe)** | Web: `https://www.mixamo.com` (free Adobe account) | **Adobe Royalty-Free** (end-product use OK; no standalone redistribution) | 100+ rigged characters + 2,500+ mocap animations | **YES** (`.fbx` T-pose + animations) | Convert FBX to GLB headless via `blender -b --python convert.py` and merge clips with `npx @gltf-transform/cli join base.glb walk.glb run.glb out.glb`. |
| **Ready Player Me / VRM** | RPM: **Discontinued (shut down Jan 31, 2026)**.<br>Alternative: **VRM** (`.vrm` glTF 2.0 extension) & **VRoid Hub** (`hub.vroid.com`) | Per-avatar creator license on VRoid Hub | Open humanoid avatar ecosystem | Rigged humanoid `.vrm` | Do not build pipelines on Ready Player Me; use VRM (`@pixiv/three-vrm`) or Quaternius/KayKit CC0 characters instead. |

---

## 2. Ready-Made 2D, Motion, B-Roll & Vector Overlays

| Source | Endpoint / URL | License | Auth / Limits | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **NASA Image & Video Library** | `https://images-api.nasa.gov/search?q=<query>` (plus `media_type=image\|video`) | **Public Domain** (NASA media guidelines) | **Zero auth**, no key required | Returns `items[].href` (`collection.json`) listing direct MP4/JPG URLs. Integrated in `fetch_assets.py --source nasa`. |
| **Internet Archive (Prelinger Archives)** | `https://archive.org/advancedsearch.php?q=collection:prelinger+AND+mediatype:movies&fl[]=identifier,title,licenseurl&rows=10&output=json` | **Public Domain** | **Zero auth** | Direct MP4s at `https://archive.org/download/<identifier>/<file>.mp4` (check `metadata/<identifier>` first to stay under file-size cap). |
| **Wikimedia Commons** | Opensearch: `https://commons.wikimedia.org/w/api.php?action=opensearch&search=File:<q>&limit=5&format=json`<br>Metadata: `...action=query&titles=File:...&prop=imageinfo&iiprop=url\|mime\|size\|extmetadata&format=json` | **Mixed** (`Public domain`, `CC0`, `CC-BY-SA` — inspect `extmetadata.LicenseShortName`) | **Zero auth** (requires descriptive `User-Agent`) | **Gotcha:** `list=search` frequently returns `cirrussearch-too-busy-error`; `action=opensearch` (`File:` prefix) + `prop=imageinfo` works reliably. Integrated in `fetch_assets.py --source wikimedia`. |
| **Pexels API** | `https://api.pexels.com/videos/search?query=<q>` / `https://api.pexels.com/v1/search?query=<q>` | **Pexels License** (free commercial, no attribution required) | Free API key (`Authorization: Bearer $PEXELS_API_KEY`); **200 req/hr, 20,000 req/mo** | Best vertical HD/4K stock B-roll (`orientation=portrait`). |
| **Pixabay API (Images/Vectors)** | `https://pixabay.com/api/?key=$PIXABAY_API_KEY&q=<q>&image_type=photo\|illustration\|vector` | **Pixabay License** (free commercial, no attribution; no standalone redistribution) | Free API key; **100 req/60s**; must cache responses **24h** | Video API also available (`pixabay.com/api/videos/`). No official SFX/audio API. |
| **OpenGameArt** | `https://opengameart.org/art-search-advanced?keys=<q>&field_art_licenses_tid[]=4` | **CC0** when filtered by `tid=4` | Web scrape / RSS; zero auth | Top source for CC0 2D pixel sprites, parallax backgrounds, and tilesets. |
| **Lucide / Tabler / Phosphor / Iconify** | Iconify search: `https://api.iconify.design/search?query=<q>`<br>Lucide: `https://unpkg.com/lucide-static@latest/icons/<name>.svg`<br>Tabler: `https://unpkg.com/@tabler/icons@latest/icons/outline/<name>.svg`<br>Phosphor: `https://unpkg.com/@phosphor-icons/core@latest/assets/regular/<name>.svg` | **ISC** (Lucide) / **MIT** (Tabler, Phosphor) | **Zero auth**, CDN-ready | Instant crisp inline SVGs for kinetic UI overlays and HyperFrames scenes. |
| **Open Doodles** | `https://opendoodles.com` / `https://github.com/lunahq/react-open-doodles` (MIT wrapper) | **CC0-1.0** | Zero auth | Editorial sketchy character illustrations safe for unrestricted commercial motion graphics. |
| **SVG Repo** | `https://www.svgrepo.com` | **Mixed** (CC0, MIT, SVG Repo License — verify per icon) | Web / icon tools | Check each icon's license badge before commercial distribution. |
| **LottieFiles** | `https://lottiefiles.com` + `https://github.com/LottieFiles/test-files` & `LottieFiles/awesome-lottie` | Per-asset creator license (player SDKs are **MIT**) | Free download; check asset license | Use lightweight `.json` / `.lottie` vector stickers inside HyperFrames/GSAP or Remotion. |
| **unDraw** | `https://undraw.co` | **Custom Free License** (no attribution; **NO bulk scraping**, **NO AI/ML training**) | Manual download only | Do NOT automate bulk scraping or feed into ML training pipelines. |

---

## 3. Free SFX & Ambient Music Beds

> Existing local SFX in `assets/sfx/` already cover: `click_002.ogg`, `confirmation_001.ogg`, `light-pop-whoosh.mp3`, `select_002.ogg`, `tick_001.ogg`, `whoosh-fast-transition.mp3`, `whoosh-impact.mp3`. Complement them with the **CC0** packs below rather than duplicating.

| Source | Direct URL / Repo | License | Count / Categories | Format & Notes |
| :--- | :--- | :--- | :--- | :--- |
| **`sat0oshi/free-sound-effects`** | `https://github.com/sat0oshi/free-sound-effects` (`raw.githubusercontent.com/sat0oshi/free-sound-effects/main/sfx/...`) | **CC0-1.0** | **500** SFX (`whooshes` 51, `risers` 23, `impacts` 49, `paper` 22, `clicks` 23, `ambience` 5, `cartoon`, `glitch`, `camera`) | Compact `.mp3` files (~2 KB – 130 KB each). Used for our 20-cue CC0 starter pack. |
| **`wyzowl/sfx-kit`** | `https://github.com/wyzowl/sfx-kit` (`raw.githubusercontent.com/wyzowl/sfx-kit/main/sounds/...`) | **CC0-1.0** | **320** original video/animation SFX (`booms-and-bass`, `risers-and-fallers`, `impacts`, `reverse-whooshes`, `foley`, `interface`, `pops`) | Lossless `.wav` files; slightly larger per file (~50 KB – 1.3 MB). |
| **Calinou Kenney Audio Mirrors** | `https://github.com/Calinou/kenney-ui-audio` (51 WAVs)<br>`https://github.com/Calinou/kenney-interface-sounds` (100 WAVs) | **CC0-1.0** | **151** UI/interface clicks, switches, taps, confirmation tones | Lossless `.wav` under `addons/kenney_*/`. Direct raw GitHub downloads. |
| **`facebookincubator/Meta-open-sound`** | `https://github.com/facebookincubator/Meta-open-sound` | **CC0-1.0** | Instrument samples & sound effects | Clean CC0 stems for procedural scoring/beds. |
| **Mixkit Sound Effects** | Category pages: `https://mixkit.co/free-sound-effects/<whoosh\|riser\|impact\|paper\|click\|ambient>/`<br>Direct CDN: `https://assets.mixkit.co/active_storage/sfx/<id>/<id>-preview.mp3` | **Mixkit Free License** (commercial/YouTube OK, no attribution, **no standalone redistribution**) | 100s of preview `.mp3` cues (20 whoosh, 36 impact, 36 transition, 30 paper, 7 riser, 5 ambient) | Great for direct video soundtracks; do not repackage raw files as a redistributable SFX pack. |
| **Freesound APIv2** | `https://freesound.org/apiv2/search/text/?query=<q>&filter=license:("Creative Commons 0")&token=$FREESOUND_KEY` | **CC0** (with `license:` filter) | Massive community library | API key gets preview MP3/OGG URLs; downloading original WAVs requires OAuth2. |
| **YouTube Audio Library** | YouTube Studio -> Audio Library | YouTube Royalty-Free (no standalone redistribution) | Thousands of music beds & SFX | No official public API; download curated beds manually for YouTube/Reels edits. |
| **Pixabay SFX** | `https://pixabay.com/sound-effects/` | Pixabay Content License | Large SFX & music catalog | **No official audio API** (images/videos only); manual download only. |
| **Sonniss GDC Game Audio** | `https://gdc.sonniss.com/` & `https://sonniss.com/gameaudiogdc` | **Sonniss Custom Free** (commercial OK, no attribution, **no AI/ML training**) | Multi-GB annual pro foley/SFX bundles (2015–2024+) | **Do not pull full archives locally** under tight disk budgets; selectively extract single cues on a spacious scratch disk. |

---

## 4. Open-Source Video / Reels & Motion-Graphics Templates

| Repository | URL | License | Stack | What You Get |
| :--- | :--- | :--- | :--- | :--- |
| **`nexu-io/html-video`** | `https://github.com/nexu-io/html-video` | **Apache-2.0** | HTML / CSS / HyperFrames | **21 templates**, pluggable render engines, programmatic HTML-to-MP4 pipeline. |
| **`iart-ai/motion-skills`** | `https://github.com/iart-ai/motion-skills` | **MIT** | GSAP / Three.js / Manim / WebGL | **56 motion skills / 19 installable packs** covering kinetic typography, data-viz, explainers, TikTok/Reels, and lower-thirds. |
| **`RenderComp/free-remotion-templates`** | `https://github.com/RenderComp/free-remotion-templates` | **MIT** | Remotion (React/TS) | **50+ templates** including 9:16 social reels, frosted-glass lower-thirds, and kinetic type. |
| **`reactvideoeditor/remotion-templates`** | `https://github.com/reactvideoeditor/remotion-templates` | Free open-source | Remotion (React/TS) | Standalone news lower-thirds, quote cards, title splits, countdown intros. |
| **`cgaravitoq/motion-shorts`** | `https://github.com/cgaravitoq/motion-shorts` | **MIT** | GSAP + 9:16 monorepo | Local-first vertical Shorts/Reels/TikTok motion-graphics templates driven by GSAP timelines. |
| **`motion-canvas/examples`** | `https://github.com/motion-canvas/examples` | **MIT** | Motion Canvas (TS) | Generator-driven vector animation, smooth layout transitions, code/diagram explainers. |
| **`@remotion/three`** | `https://www.remotion.dev/docs/three` | Remotion / MIT (`three`) | Three.js + React Three Fiber | Frame-accurate 3D `.glb` camera + lighting renders inside Remotion compositions. |

---

## 5. Quick CLI Commands (`fetch_assets.py`)

```bash
# Search across mint.gg, 3dassets.dev, Poly Haven, NASA, and Wikimedia Commons
python3 fetch_assets.py --search "shark" --source all
python3 fetch_assets.py --search "space" --source nasa
python3 fetch_assets.py --search "forest" --source polyhaven

# Download a CC0 .glb from mint.gg (size-capped)
python3 fetch_assets.py --download-glb blue-shark --out assets/ready_packs/models

# Download a 1k/2k CC0 HDRI from Poly Haven
python3 fetch_assets.py --download-hdri kloofendal_48d_partly_cloudy_puresky --out assets/ready_packs/hdri

# Download 1k CC0 PBR texture maps (Diffuse, nor_gl, Rough) from Poly Haven
python3 fetch_assets.py --download-pbr brown_mud_dry --out assets/ready_packs/tex

# Install the curated <= 35 MB starter pack (5 pre-animated CC0 GLBs + 20 CC0 SFX cues)
python3 fetch_assets.py --install-starter-pack
```
