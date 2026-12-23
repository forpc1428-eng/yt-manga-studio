# Passcode-Only Short Link (Free Cloudflare Worker)

Lets you open **one short link** on any phone or PC, enter **only your passcode**, and control everything with **zero `ghp_...` token pasting** — while keeping your GitHub PAT 100% private server-side.

## 2-Minute Setup (Free Tier)
1. Sign in at https://dash.cloudflare.com/ → **Workers & Pages → Create Worker**.
2. Paste the contents of [`index.js`](index.js) and click **Deploy**.
3. Open **Settings → Variables and Secrets** and add **3 encrypted Secrets**:
   - `GITHUB_PAT` = your GitHub Personal Access Token (`repo` + `workflow`)
   - `APP_PASS` = your chosen unlock passcode *(8+ characters recommended)*
   - `ALLOWED_REPO` = `forpc1428-eng/yt-manga-studio` *(or your own `username/repo`)*
4. Copy your Worker URL (e.g. `https://manga-studio.yourname.workers.dev`).
5. Bookmark this **one short link** on every phone & PC:
   ```
   https://forpc1428-eng.github.io/yt-manga-studio/?api=https://manga-studio.yourname.workers.dev
   ```
Open it → enter your passcode **once** → everything auto-syncs forever on that device!
