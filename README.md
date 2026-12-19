# Manga Studio — One-Click GitHub + Google Colab (Drive Only, No YouTube)

Generate **ultra-minimalist silky cross-dissolve manga fitness videos** anytime with **one click** using **GitHub Actions** or **Google Colab**, saving cleanly straight to **Google Drive** (`Manga_Studio_Outputs/`). **Zero YouTube upload calls.**

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/forpc1428-eng/yt-manga-studio/blob/main/colab/Manga_Studio_Colab.ipynb)

---

## Core Design Rules (Baked In)
- **Zero camera wobble / zero floating bob** — locked smooth cinema dolly zoom only
- **Silky `0.72s` cross-dissolves** — zero choppy hard cuts
- **Zero click-click SFX** — warm calm `ambient_bed.wav` + subtle lowpassed `soft_whoosh.wav`
- **Minimal occasional titles only** — zero spammy captions, zero clutter, zero fake red spots
- **Strict Character Lock** (`config/studio.json` & `cloud/image_gen.py`): extra curly/wavy hair completely covering both eyes in solid black shadow, pure pitch-black bootcut track pants, barefoot, clean dry skin (zero sweat), chroma-keyed automatically from pure `#00FF00` green screen
- **Smart Auto-Switch AI Router** (`cloud/router.py` + `cloud/image_gen.py`): rotates across **multiple `GEMINI_KEYS` & models** (`2.5-flash`, `2.5-flash-lite`, `2.0-flash`, `2.5-flash-image`, `2.0-flash-exp-image-generation`, `3-pro-image-preview`, optional `GROQ/OPENROUTER/OPENAI`, optional free Flux, clean local/SVG fallback) with cooldown tracking in **`state/model_health.json`** so `429`/`503`/`404` errors **never crash a run**.

---

## One-Click Ways to Run

### Option 1 — Google Colab (Fastest, Zero Setup, Saves Straight to Drive)
1. Click the **`Open in Colab`** badge above.
2. Choose `MODE`: `short_30s`, `short_60s`, or `long_4min_2k` (+ optional custom `TOPIC`).
3. Paste one or more `GEMINI_KEYS` (or save them in **Colab Secrets**).
4. Click **Runtime → Run all** → approve Drive mount → MP4 lands in **`MyDrive/Manga_Studio_Outputs/`**.

### Option 2 — Control Center (Zero Laptop, GitHub Actions → Drive)
1. Open your GitHub Pages Control Center (`https://<your-username>.github.io/<your-repo>/`).
2. Paste your GitHub PAT (`repo` + `actions` + `secrets`).
3. Add **multiple `GEMINI_KEYS`** (encrypted client-side via NaCl SealedBox straight to GitHub Secrets) + click **`Test Keys & Models Live`**.
4. Add optional **`GDRIVE_TOKEN_JSON`** / **`DRIVE_FOLDER_ID`** (or download MP4 straight from GitHub Actions Artifacts).
5. Press **`▶ 30s Short → Drive`**, **`▶ 60s Short → Drive`**, or **`▶ 4-Min 2K Long → Drive`**.

*(All personal repos, forks, and templates auto-detect their own `owner/repo` — zero hardcoded accounts or secrets.)*

---

## Repo Structure
```text
colab/Manga_Studio_Colab.ipynb       One-click Colab runner (mounts Drive directly)
.github/workflows/
  generate-video.yml                 One-click manual dispatch -> Drive + Artifact
  test-models.yml                    Live Gemini/fallback health probe -> model_health.json
docs/                                Control Center UI (multi-key vault, health panel, Colab link)
cloud/
  router.py                          Self-healing multi-key/model router with cooldowns
  image_gen.py                       Strict-lock image gen + HSV chroma-key cutout engine
  drive_uploader.py                  Resilient Drive API + Colab mount uploader (no YouTube)
  autopilot.py                       End-to-end Short (30s/60s) & 4-min 2K pipeline
  qa_verify.py                       Resolution, duration, H.264/AAC verifier
engine/                              Remotion SilkyMinimalVideo (9:16 & 16:9)
assets/                              Clean default audio (ambient_bed, soft_whoosh), SVGs, examples/
config/                              studio.json, featured_shorts.json, topics.json (100+ topics)
state/                               history.json, image_history.json, model_health.json
```
