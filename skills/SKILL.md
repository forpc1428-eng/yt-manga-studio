---
name: yt-manga-studio
description: Drive-only, zero-YouTube, one-click monochrome seinen manga video generator locked strictly to the Chest_Simplified_30s.mp4 visual aesthetic (royal-purple spotlight, zero text, curated user asset pack + aligned rep pairs + red ink cues, GitHub Actions + Google Colab + Control Center).
---

# YT Manga Studio — Strict Agent Skill

Read [`AGENTS.md`](../AGENTS.md) and `config/studio.json -> strict_visual_lock` before doing **any** generation, editing, or rendering.

## Non-Negotiable Visual Rules (Exact `Chest_Simplified_30s.mp4` Match)
1. **Use the user's provided assets FIRST** — copy, combine, and lightly edit from:
   - `assets/character_pack/` (25 transparent chroma-keyed poses + 5 aligned rep pairs)
   - `assets/elements/` (`red_arrow.png`, `red_circle.png`)
   - `assets/examples/` (`ref_00_bulky_master.jpg`, `ref_01_hero.jpg`, `ref_02_pushup.jpg` attached via `inlineData` for every Gemini Image edit)
2. **Never** generate photorealistic photos, colored anime, random anime girls, stick-figure SVGs, or Pollinations Flux fallbacks.
3. **Character Lock (Match `ref_00_bulky_master.jpg` EXACTLY):** **Balanced dense muscular athletic** young man (moderately broad rounded shoulders, firm sloping traps, strong neck, solid full square pecs, wide V-taper lats, sculpted athletic arms/forearms, clearly defined 6-pack & serratus — NOT skinny and NOT overly huge bodybuilder), extra curly/wavy white-grey hair hiding both eyes in bold diagonal-hatched pitch-black shadow (zero visible eyes), clean dry matte skin (zero sweat), pure pitch-black bootcut track pants (never joggers), 100% barefoot, monochrome ink crosshatching on `#00FF00` green screen.
4. **STRICT BANS:** NO `red_circle.png`, NO `speed_lines_burst.png` spiky radial triangles/circles behind characters, NO chunky cartoon arrows (ONLY ultra-sleek glowing hairline crimson SVG arrows `strokeWidth: 5` pointing `fromX/fromY -> toX/toY` + minimal `45°`/`90°`/`✗`/`✓` guides), NO blurry red screen spots, NO white flash frames, NO click-click SFX, NO camera wobble, NO spammy captions (selective soft-fade red-accent Slackey phrases only).
5. **Strict Exact Pose Match:** Every scene's `template` (`ath*`, `ath2*`, `ath3*`, `ath4*`, `ath5*`) MUST match the exact spoken movement (`STRICT_EXACT_MATCH_FAILS=0`).
6. **Anatomical Muscle Highlight (REQUIRED):** For muscle-focused clips, pair `base.png` + `base_red.png` filling **strictly** inside the exact black-ink muscle outline in `#DC143C` watercolor (all black crosshatching crisp underneath) with slow smooth sine flicker (`0.14 ↔ 0.94`).
7. **Pacing & Framing:** `6–9` dynamic visual beats per Short (`30–42s`), `8–11` chapters (`155–185s`, `>= 370w`) per 2K Long, royal-purple radial spotlight + soft crimson-purple aura, `88–98%` width, `drop-shadow(0 28px 60px rgba(0,0,0,0.65))`, closed payoff endings.
8. **Audio:** `en-US-BrianNeural` mastered voiceover + `cloud/cinema_audio.py` F-minor drone/heartbeat/sub-drop/silk-whoosh trailer bed.

## Delivery & Privacy Rules
- **Drive-only** (`Manga_Studio_Outputs/Shorts/` & `Long_2K/`) + GitHub Artifacts. **Zero YouTube uploads.**
- Never commit secrets (`token.json`, `client_secret.json`, `keys.json`, `.env`, PATs, API keys). Use GitHub Actions Secrets only.

## Commands
- Probe healthy AI models: `python cloud/router.py` (or `gh workflow run test-models.yml`)
- One-click cloud Short → Drive: `gh workflow run generate-video.yml -f mode=short_30s -f topic="Your Topic"`
- One-click local render: `python cloud/autopilot.py --mode short_30s --topic "Your Topic"`
- Verify MP4 QA: `python cloud/qa_verify.py <mp4-path>`
