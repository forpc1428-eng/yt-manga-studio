# YT Manga Studio

Ultra-minimalist, **zero-laptop** YouTube automation studio built with **Remotion + Edge-TTS + GitHub Actions**.

- **2 × Shorts/day** (`9:16`, `1080×1920`, `30–40s`)
- **1 × Long video every 2 days** (`16:9`, `1920×1080`, `~4 min` with chapters & blueprint card)
- **100 built-in Gym / Calisthenics topics** (+ 25 4-min Long blueprints) in [`config/topics.json`](config/topics.json)
- **100% clean built-in defaults** — royalty-free audio/SFX + 12 minimal manga-ink SVG diagrams
- **Fully customizable** — plug in your own **background video (`.mp4`)**, **green-screen overlays (auto chroma-keyed via FFmpeg)**, custom manga panels, voice, colors, or **`GEMINI_KEYS`**
- **Shareable template & AI Skill** — zero hardcoded usernames, tokens, or emails anywhere.

---

## Share With a Friend (1-Prompt Setup)

Send your friend this repo link and tell them to paste this into their AI assistant (Antigravity / Claude / Cursor):

> "Read `skills/SKILL.md` in this repo and set up my own copy of **YT Manga Studio** on my GitHub account with GitHub Pages Control Center enabled, then run a dry-run test."

Or click **`Use this template`** at the top of GitHub!

---

## Quick Manual Setup (No Laptop Needed After This)

### Option A — One-Click Script
**Windows (PowerShell):**
```powershell
.\setup_github.ps1
```
**macOS / Linux:**
```bash
chmod +x setup.sh && ./setup.sh
```

### Option B — Browser Only (Phone Friendly)
1. Click **Use this template → Create a new repository** (under your own GitHub account).
2. Enable **Actions**: `Settings → Actions → General → Workflow permissions → Read and write`.
3. Enable **Control Center**: `Settings → Pages → Branch: main, Folder: /docs`.
4. Open `https://<your-username>.github.io/<your-repo>/` from any browser:
   - Connect your repo with a GitHub PAT
   - Save optional **`GEMINI_KEYS`** (encrypted client-side via NaCl SealedBox)
   - Click **Connect YouTube** (`YOUTUBE_TOKEN_JSON`)
   - Customize **BG video, green-screen overlay, voice, colors, privacy**
   - Press **▶ Run Short Now** or **▶ Run 4-Min Long** (or let the cron schedule run automatically).

---

## Default Assets & Customization

| Layer | Built-in Default | How to Override |
| :--- | :--- | :--- |
| **Background** | Minimal obsidian/purple radial gradient | Drop `.mp4` into `assets/backgrounds/` & set `assets.background_video` in `config/studio.json` |
| **Green Screen** | Off | Drop `.mp4`/`.png` into `assets/greenscreen/` & set `assets.green_screen_overlay` (auto chroma-keyed with FFmpeg `colorkey` + `despill`) |
| **Panels** | 12 minimal manga-ink SVGs (`assets/templates/`) | Drop PNGs into `assets/panels/` (matching names like `pullup.png`, `back_lats.png`, `row.png`, etc.) |
| **Audio / SFX** | Synthesized `100 BPM` loop + 5 SFX WAVs | Replace files inside `assets/audio/` |
| **Topics** | 100 Gym Shorts + 25 Longs | Edit `config/topics.json` |

---

## Repo Structure

```text
.github/workflows/   daily-shorts.yml, bi-daily-long.yml, test-models.yml
skills/SKILL.md      Portable AI agent skill for one-prompt setup & customization
config/              studio.json (theme/assets/voice), topics.json (100+ gym topics)
assets/              audio/, templates/ (SVGs), backgrounds/, greenscreen/, panels/
cloud/               autopilot.py, router.py, media_prep.py, uploader.py, drive_uploader.py, qa_verify.py
engine/              Ultra-minimal dual-format Remotion renderer (9:16 + 16:9)
docs/                Zero-laptop Control Center web UI (GitHub Pages)
state/               history.json, model_health.json
```

## Optional GitHub Secrets
| Secret | Required? | Purpose |
| :--- | :---: | :--- |
| `GEMINI_KEYS` | Optional | AI-written scripts (falls back to built-in templates without a key) |
| `YOUTUBE_TOKEN_JSON` | Optional | Auto-upload to YouTube (otherwise MP4s save safely to Actions Artifacts) |
| `GDRIVE_TOKEN_JSON` | Optional | Auto-backup MP4s to Google Drive |
| `GROQ_KEYS` / `OPENROUTER_KEYS` / `OPENAI_KEYS` | Optional | Automatic AI failover providers |

## Local Quick Test
```bash
python cloud/autopilot.py --mode short --dry-run
python cloud/autopilot.py --mode short
python cloud/autopilot.py --mode long
```

## License
MIT
