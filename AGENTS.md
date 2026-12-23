# YT Manga Studio — STRICT AI Rules & Setup Instructions (AUTO-READ)

> **MANDATORY:** Every AI agent, workflow, and script operating this repo MUST follow the **Strict Visual Lock** (`Chest_Simplified_30s.mp4` exact match) and **Drive-Only (Zero YouTube)** policy below. Do NOT deviate.

## 1. Strict Delivery Policy (DRIVE ONLY — ZERO YOUTUBE)
- **NO YouTube uploads anywhere** in this repository (`generate-video.yml`, `cloud/autopilot.py`, `cloud/drive_uploader.py`).
- Deliver finished MP4 + `_meta.json` **strictly** to Google Drive (`Manga_Studio_Outputs/Shorts/` & `Long_2K/`), **auto-save every newly generated AI image PNG to `Manga_Studio_Outputs/Generated_Images/`**, + GitHub Actions Artifacts backup.
- Never commit secrets (`token.json`, `client_secret.json`, `keys.json`, `.env`, PATs, API keys). Use GitHub Repository Secrets (`GEMINI_KEYS`, `GDRIVE_TOKEN_JSON`, optional `DRIVE_FOLDER_ID`, `GROQ_KEYS`, `OPENROUTER_KEYS`, `OPENAI_KEYS`).

## 2. Strict Visual Lock (`Chest_Simplified_30s.mp4` — High-Rule Parameters)
Read `config/studio.json -> strict_visual_lock` before generating or editing ANY video or image:

- **Assets FIRST (Copy & Edit Only):**
  - Always reuse/copy/edit from the user's own provided library:
    - `assets/character_pack/` (25 transparent chroma-keyed seinen manga poses + 5 aligned moving rep pairs)
    - `assets/elements/` (hand-inked `red_arrow.png` & `red_circle.png`)
    - `assets/examples/` (`ref_00_bulky_master.jpg`, `ref_01_hero.jpg`, `ref_02_pushup.jpg` attached via `inlineData` for every Gemini Image edit/generation)
  - When making small pose/prop edits for a new topic or niche, **edit/condition directly from those exact reference assets** — never invent a new character, never generate photorealistic images, never generate colored anime characters.
- **Character Lock (Non-Negotiable — Match `ref_00_bulky_master.jpg` EXACTLY):**
  1. **Physique:** **Balanced dense muscular athletic** young man matching `ref_00_bulky_master.jpg` — moderately broad rounded shoulders, firm sloping traps, strong neck, solid full square pecs, wide V-taper lats, sculpted arms/forearms, clearly defined 6-pack abs & serratus, tight waist (**NOT skinny and NOT overly huge bodybuilder**).
  2. **Hair:** Extra curly & wavy thick white-grey/silver seinen manga hair.
  3. **Eyes:** Completely hidden inside curly bangs + **bold diagonal-hatched pitch-black shadow** (**zero visible eyes**).
  4. **Skin:** Clean dry matte skin (**zero sweat drops / zero water droplets**).
  5. **Pants:** Pure pitch-black (`#000000`) **bootcut track pants** flared slightly at the ankle (**never joggers**).
  6. **Feet:** **100% barefoot** (zero shoes, zero socks).
  7. **Ink:** High-contrast monochrome black-and-white ink crosshatching on pure `#00FF00` green screen (cleanly chroma-keyed & despilled).
- **Hard Bans (NEVER DO):**
  - ❌ **NO floating red dashed circles (`red_circle.png` PERMANENTLY BANNED!)**
  - ❌ **NO spiky radial triangle bursts (`speed_lines_burst.png` PERMANENTLY BANNED!)**
  - ❌ **NO chunky cartoon black-outlined arrows — use sleek thin glowing crimson hairline SVG vectors (`strokeWidth: 5`, `fromX/fromY → toX/toY`) ONLY!**
  - ❌ **NO blurry red screen blotches / fake glowing blobs** (`allow_red_screen_spots: false`)
  - ❌ **NO stick-figure SVGs** (`allow_stick_svg_fallback: false`)
  - ❌ **NO Pollinations / off-style random generators** (`free_image_fallback: false`)
  - ❌ **NO white border boxes / frames / watermarks / emojis**
  - ❌ **NO camera wobble / shake / harsh click-click SFX / white flash glitches**
  - ❌ **NO wrong-pose mismatches — explicit `scene["template"]` ALWAYS wins!**
- **Exact Composition & Motion (`engine/src/components/SilkyMinimalVideo.tsx`):**
  - Background: `radial-gradient(circle at 50% 48%, rgba(74, 16, 128, 0.85) 0%, rgba(28, 4, 50, 0.94) 48%, #05000C 86%)`
  - Character scale: `88–98%` width, `maxHeight: 86%`, `drop-shadow(0 28px 60px rgba(0,0,0,0.65))`, bottom edge feather on standing shots
  - **Anatomical Crimson Muscle Highlight (REQUIRED for muscle-focused videos):** generate paired `base.png` + `base_red.png` filling **STRICTLY** inside the exact target muscle outline (pecs, lats, delts, abs, triceps) in crisp `#DC143C` watercolor while preserving ALL black ink crosshatching lines underneath. Pulse smoothly via `opacity: 0.14 + 0.80 * (0.5 + 0.5 * Math.sin(t * 2.55))`.
  - Motion: `spring(damping:16, stiffness:210)` + slow zoom (`1.0 → 1.07`) + gentle breathing `floatY` (`sin(t * 2.1) * 7`) + **real aligned moving rep pairs** (`panel ↔ panelAlt`)
  - Pacing & Length: **7–9 dynamic visual beats/frames** per Short (`3–4.5s` each), **duration `32–42s`** (`~85–105 words` unique script, NEVER under 30s!)
  - Visual cues: **only** hand-inked `elements/red_arrow.png` (bobbing directional arrow) + anatomical `*_red.png` muscle highlight. Rare 1–3 word vibing `vibeText` allowed on select beats only.
  - Audio: Edge-TTS voiceover (`1.0`) + `bg_beat.wav` (`0.18`) + gentle `soft_whoosh.wav` (`0.16`)
- **Output Specs:** `1080×1920` (Shorts, 30–40s) / `2560×1440` Lanczos 2K (Longs), `30 fps`, H.264/AAC, `crf: 16`.

## 3. Setup & Workflows (Drive-Only)
1. Control Center: `https://<owner>.github.io/<repo>/` (one-click generate, live monitor, console log viewer, direct Drive links gallery, Magic Link cross-device sync).
2. Manual one-click cloud render: `gh workflow run generate-video.yml -f mode=short_30s -f topic="..."`
3. Live key & model health probe: `gh workflow run test-models.yml`
4. Google Colab notebook: `colab/Manga_Studio_Colab.ipynb` (mounts Google Drive directly).
5. Always verify every rendered MP4 with `python cloud/qa_verify.py <path>` **and** visually inspect extracted frames side-by-side against `Chest_Simplified_30s.mp4`.

See [`skills/SKILL.md`](skills/SKILL.md) for full details.
