# YT Manga Studio — AI Setup Instructions (AUTO-READ)

> **If a user unzipped or cloned this folder and asked you to "set this up", "connect my YouTube / Drive / GitHub", or "make this mine": follow this checklist end-to-end.**

## Ground Rules
- Never ask for or store any other person's username, tokens, or keys — everything must be connected to **this user's own accounts**.
- Never commit secrets (`token.json`, `client_secret.json`, `keys.json`, `.env`, API keys) to git. Store them **only** in GitHub Repository Secrets via `gh secret set` (or the Control Center UI).
- Default mode is **ultra-minimalist** (`config/studio.json`) with **100 built-in Gym / Calisthenics topics** (`config/topics.json`). Ask the user if they want to keep it or customize their niche, voice, BG video, green-screen overlay, or colors.

## Complete Setup Checklist (Run Step by Step)

### Step 1 — Check Prerequisites
Run:
- `python --version` (or `python3`) and install Python deps: `pip install -r cloud/requirements.txt`
- `gh --version` and `gh auth status`
  - If not logged in (or missing `workflow` scope), tell the user and run `gh auth login --web --git-protocol https --scopes "repo,workflow"`.

### Step 2 — Create the User's Own GitHub Repo & Push
1. Check `git remote get-url origin`.
2. If there is no remote (or it points to the template/original owner's repo instead of **this user's** GitHub login):
   - Remove the old `origin` (if present): `git remote remove origin`
   - Ask the user for their preferred repo name (default: `yt-manga-studio`) and visibility (`public` recommended so GitHub Pages is free).
   - Create & push under **their** account:
     ```bash
     git init -b main   # if .git missing
     git add .
     git commit -m "feat: initialize my yt-manga-studio"
     gh repo create <name> --public --source=. --remote=origin --push
     ```
3. Enable GitHub Pages (`main /docs`) so their zero-laptop Control Center goes live:
   ```bash
   gh api -X POST repos/<owner>/<repo>/pages -f "source[branch]=main" -f "source[path]=/docs"
   ```
4. Remind the user to confirm `Settings → Actions → General → Workflow permissions → Read and write permissions`.

### Step 3 — Connect Gemini API Key (Optional)
- Ask the user if they have a free Gemini key from https://aistudio.google.com/apikey.
- If provided, save it via stdin (never echo/commit it):
  ```bash
  printf "%s" "<KEY>" | gh secret set GEMINI_KEYS
  ```
- Optional fallback keys supported: `GROQ_KEYS`, `OPENROUTER_KEYS`, `OPENAI_KEYS`.
- If they skip, videos still render using the 100 built-in topics + built-in scripts.

### Step 4 — Connect the User's Own YouTube & Google Drive (One OAuth Flow)
Guide the user briefly:
1. Open https://console.cloud.google.com/ → create a free project.
2. Enable **YouTube Data API v3** and **Google Drive API**.
3. **OAuth consent screen** → *External* → add their **own Gmail** as a Test User *(tip: publish to "In production" to prevent 7-day token expiry)*.
4. **Credentials → Create Credentials → OAuth Client ID → Desktop App** → download `client_secret.json` into this project folder.
5. Run:
   ```bash
   python cloud/connect_youtube.py client_secret.json
   ```
   A browser opens → user signs into Google and allows YouTube + Drive → the script automatically saves **`YOUTUBE_TOKEN_JSON`** and **`GDRIVE_TOKEN_JSON`** directly into **their** GitHub Repository Secrets!
6. Delete `client_secret.json` (and any local `token.json`) after confirming secrets are saved.

*(Or run the single all-in-one wizard: `python cloud/connect_all.py`.)*

### Step 5 — Customize Niche & Assets (Optional)
- **Niche / topics:** Edit `config/topics.json` (or generate 100 new topics for the user's chosen niche!).
- **Channel name, voice, colors, privacy:** Edit `config/studio.json` (or use their Control Center URL).
- **Custom BG video:** Drop `.mp4`/`.webm` into `assets/backgrounds/` and set `assets.background_video` in `config/studio.json`.
- **Green-screen overlay:** Drop `.mp4`/`.png` into `assets/greenscreen/` and set `assets.green_screen_overlay` (auto chroma-keyed via FFmpeg `colorkey` + `despill`).
- **Custom manga panels:** Drop `.png`/`.jpg` into `assets/panels/` named after template keys (`back_lats`, `pullup`, `row`, `towel_pull`, `pushup`, `shoulder`, `arms`, `core`, `legs`, `posture`, `nutrition`, `mindset`).
- **Custom audio:** Replace files inside `assets/audio/`.

### Step 6 — Verify Everything Works
1. Run local dry-run: `python cloud/autopilot.py --mode short --dry-run`
2. Trigger GitHub Actions dry-run: `gh workflow run daily-shorts.yml -f test_mode=true`
3. Report back to the user with:
   - Their own GitHub repo URL
   - Their live Control Center URL (`https://<owner>.github.io/<repo>/`)
   - Which secrets are configured (`GEMINI_KEYS`, `YOUTUBE_TOKEN_JSON`, `GDRIVE_TOKEN_JSON`) — **never print secret values!**
   - Schedule active: **2 Shorts/day** (`11:00 AM` & `6:00 PM IST`) + **1 × 4-min Long every 2 days** (`12:30 PM IST`).

See `skills/SKILL.md` for detailed rendering rules and customization options.
