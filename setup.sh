#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "=== YT Manga Studio - One-Click Setup ==="
command -v gh >/dev/null || { echo "Install GitHub CLI first: https://cli.github.com/"; exit 1; }

if ! gh auth status >/dev/null 2>&1; then
  gh auth login --web --git-protocol https --scopes "repo,workflow"
fi

[ -d .git ] || git init -b main
git add .
git diff --cached --quiet || git commit -m "feat: initialize yt-manga-studio"

if ! git remote get-url origin >/dev/null 2>&1; then
  read -r -p "Enter your GitHub repo name [yt-manga-studio]: " NAME
  NAME="${NAME:-yt-manga-studio}"
  gh repo create "$NAME" --public --source=. --remote=origin --push
else
  git push -u origin main
fi

read -r -p "Optional: Paste GEMINI_API_KEY (Enter to skip): " GKEY
if [ -n "${GKEY}" ]; then
  printf "%s" "$GKEY" | gh secret set GEMINI_KEYS
  echo "Saved GEMINI_KEYS secret."
fi

echo "Done! Enable GitHub Pages (Settings -> Pages -> main /docs) for your zero-laptop Control Center."
echo "Test run: gh workflow run daily-shorts.yml -f test_mode=true"
