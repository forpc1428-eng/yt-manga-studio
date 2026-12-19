---
name: yt-manga-studio
description: Autonomous ultra-minimalist manga-style YouTube Shorts (2/day, 9:16, 30-40s) and Long-form (every 2 days, 16:9, ~4 min) generator running on GitHub Actions with customizable BG videos, green-screen chroma overlays, Gemini AI script/panel generation, Edge-TTS word-synced captions, and one-click YouTube/Drive OAuth setup.
---

# YT Manga Studio — Agent Skill

Use this skill whenever a user asks you to **set up, customize, run, or extend** this repository on **their own GitHub account**.

## Core Rules (Zero Hardcoded Identity)
1. **Never hardcode** any personal GitHub username, email, token, channel name, or API key into committed files.
2. Always read/write secrets strictly through **GitHub Repository Secrets** (`GEMINI_KEYS`, `YOUTUBE_TOKEN_JSON`, `GDRIVE_TOKEN_JSON`, optional `GROQ_KEYS`, `OPENROUTER_KEYS`, `OPENAI_KEYS`, `DISCORD_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).
3. Keep the visual aesthetic **ultra-minimalist**:
   - Background: `#06060A` with subtle `#1B0B2E` radial vignette (or user's looping `assets/backgrounds/*.mp4`).
   - Typography: clean crisp white (`#F8FAFC`), crimson (`#E11D48`) ONLY for target muscles / errors, emerald (`#10B981`) ONLY for correct cues / reps / tempo.
   - Spacing: wide caption word gaps so active scaled words never collide.
   - Zero clutter, zero empty black frames, zero slow fades to black.

## One-Click Setup Flow (When a User Says "Set Up This Repo for Me")
1. Ensure GitHub CLI (`gh`) is installed and authenticated with `repo` + `workflow` scopes (`gh auth login --scopes repo,workflow`).
2. Fork or clone via **"Use this template"** into the **user's own GitHub account** (`gh repo create <name> --template <source> --public --clone`).
3. Enable GitHub Actions permissions (`Settings → Actions → General → Read and write permissions`).
4. Enable GitHub Pages (`Settings → Pages → Branch: main, Folder: /docs`) so the user gets their live zero-laptop Control Center at `https://<username>.github.io/<repo>/`.
5. Run `./setup.sh` (macOS/Linux) or `.\setup_github.ps1` (Windows) — OR open the Control Center URL in a browser to:
   - Paste & encrypt `GEMINI_KEYS` (optional; falls back cleanly to built-in 100 gym topics).
   - Connect YouTube OAuth (`YOUTUBE_TOKEN_JSON`) & optional Google Drive backup (`GDRIVE_TOKEN_JSON`).
   - Customize voice, colors, BG video, green-screen chroma key, privacy, and topic niche in `config/studio.json` / `config/topics.json`.
6. Trigger a safe dry-run via `gh workflow run daily-shorts.yml -f test_mode=true` before going live.

## Customizing Assets (All Optional — Clean Defaults Built In)
- **Background video:** Put `.mp4`/`.webm` in `assets/backgrounds/` and set `assets.background_video` in `config/studio.json` (e.g., `"assets/backgrounds/loop.mp4"`).
- **Green-screen overlay:** Put `.mp4`/`.png` in `assets/greenscreen/` and set `assets.green_screen_overlay` in `config/studio.json`. Tune `green_screen_color` (`0x00FF00`), `green_screen_similarity` (`0.28`), and `green_screen_blend` (`0.08`). `cloud/media_prep.py` auto-keys it cleanly with FFmpeg.
- **Custom manga panels:** Put `.png`/`.jpg` files in `assets/panels/` named after template keys (`back_lats.png`, `pullup.png`, `row.png`, `towel_pull.png`, `pushup.png`, `squat.png`, `core.png`, `shoulder.png`, `arms.png`, `cardio.png`) or enable `assets.use_gemini_panels: true` with `GEMINI_KEYS`.
- **Custom audio:** Drop `beat.wav`/`beat.mp3` or SFX files into `assets/audio/`.
- **Custom topics / niches:** Edit `config/topics.json` or use the **Control Center UI → Niches & Topics** tab.

## Schedules (GitHub Actions — Zero Laptop Needed)
- `.github/workflows/daily-shorts.yml` → **2×/day** (`05:30` & `12:30` UTC = `11:00 AM` & `6:00 PM IST`) → `1080×1920` Shorts (`30–40s`).
- `.github/workflows/bi-daily-long.yml` → **Every 2 days** (`07:00` UTC = `12:30 PM IST`) → `1920×1080` Long video (`~4 min`) with chapters + summary blueprint card.
- `.github/workflows/test-models.yml` → Weekly model health check.

## Quality Checklist Before Pushing Changes
- Every rendered MP4 must have valid H.264 video + AAC stereo audio streams.
- Shorts duration target: `30–42s`. Long video target: `210–270s` (`~3.5–4.5 min`).
- Run `python cloud/qa_verify.py <path-to-mp4>` to verify resolution, duration, audio, and brightness.
- Confirm no secrets or personal tokens appear in `git status` or `git diff`.
