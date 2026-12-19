"""All-in-one interactive setup wizard: GitHub repo + Pages + Gemini + YouTube + Drive + Dry-run test."""
import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/drive.file",
]


def run(cmd, check=True, capture=False, input_text=None):
    return subprocess.run(
        cmd,
        cwd=ROOT,
        check=check,
        text=True,
        capture_output=capture,
        input=input_text,
    )


def ensure_gh_auth():
    if not shutil.which("gh"):
        print("\n[!] GitHub CLI (gh) is not installed.")
        print("    Install it from https://cli.github.com/ and re-run this script.")
        sys.exit(1)
    res = run(["gh", "auth", "status"], check=False, capture=True)
    out = (res.stdout or "") + (res.stderr or "")
    if res.returncode != 0:
        print("\n[1/5] Logging into GitHub CLI (browser will open)...")
        run(["gh", "auth", "login", "--web", "--git-protocol", "https", "--scopes", "repo,workflow"])
    elif "workflow" not in out:
        print("\n[1/5] Adding 'workflow' scope to GitHub CLI...")
        run(["gh", "auth", "refresh", "-h", "github.com", "-s", "workflow"])
    else:
        print("[1/5] GitHub CLI authenticated OK.")
    who = run(["gh", "api", "user", "--jq", ".login"], capture=True).stdout.strip()
    return who


def ensure_user_repo(gh_user: str, repo_name: str, visibility: str):
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        run(["git", "init", "-b", "main"])
    origin_res = run(["git", "remote", "get-url", "origin"], check=False, capture=True)
    origin_url = (origin_res.stdout or "").strip() if origin_res.returncode == 0 else ""

    # If downloaded/cloned from someone else's repo, detach so we push to THIS user's account
    if origin_url and f"/{gh_user}/" not in origin_url and f":{gh_user}/" not in origin_url:
        print(f"[2/5] Detaching template origin ({origin_url}) so it pushes to YOUR account ({gh_user})...")
        run(["git", "remote", "remove", "origin"], check=False)
        origin_url = ""

    run(["git", "add", "."])
    st = run(["git", "status", "--porcelain"], capture=True).stdout.strip()
    if st:
        run(["git", "commit", "-m", "feat: initialize my yt-manga-studio"])

    if not origin_url:
        flag = "--public" if visibility == "public" else "--private"
        # Check if repo already exists under this user
        exists = run(["gh", "repo", "view", f"{gh_user}/{repo_name}"], check=False, capture=True)
        if exists.returncode == 0:
            run(["git", "remote", "add", "origin", f"https://github.com/{gh_user}/{repo_name}.git"])
            run(["git", "push", "-u", "origin", "main"])
        else:
            run(["gh", "repo", "create", repo_name, flag, "--source=.", "--remote=origin", "--push"])
        full_repo = f"{gh_user}/{repo_name}"
    else:
        run(["git", "push", "-u", "origin", "main"])
        full_repo = origin_url.split("github.com")[-1].lstrip("/:").removesuffix(".git")

    print(f"[2/5] Repo ready: https://github.com/{full_repo}")

    # Enable GitHub Pages (main /docs) for zero-laptop Control Center
    p = run(
        ["gh", "api", "-X", "POST", f"repos/{full_repo}/pages", "-f", "source[branch]=main", "-f", "source[path]=/docs"],
        check=False, capture=True,
    )
    owner, name = full_repo.split("/", 1)
    if p.returncode == 0 or "already" in (p.stderr or "").lower() or "already" in (p.stdout or "").lower():
        print(f"      Control Center URL: https://{owner}.github.io/{name}/")
    else:
        print(f"      Tip: Enable Pages manually (Settings -> Pages -> main /docs) for https://{owner}.github.io/{name}/")
    return full_repo


def save_secret(full_repo: str, name: str, value: str):
    run(["gh", "secret", "set", name, "--repo", full_repo], input_text=value.strip())
    print(f"      Saved GitHub Secret: {name}")


def setup_gemini(full_repo: str, gemini_key: str):
    if not gemini_key:
        try:
            gemini_key = input("\n[3/5] Optional GEMINI_API_KEY (free at aistudio.google.com/apikey, Enter to skip): ").strip()
        except EOFError:
            gemini_key = ""
    if gemini_key:
        save_secret(full_repo, "GEMINI_KEYS", gemini_key)
    else:
        print("[3/5] Skipped GEMINI_KEYS (built-in 100 gym topics + scripts work out of the box).")


def setup_google_oauth(full_repo: str, client_secret_path: str, skip: bool):
    if skip:
        print("[4/5] Skipped YouTube/Drive OAuth (--skip-oauth).")
        return
    path = client_secret_path or os.path.join(ROOT, "client_secret.json")
    if not os.path.isfile(path):
        print("\n[4/5] To connect YOUR YouTube channel + Google Drive:")
        print("      1. Open https://console.cloud.google.com/ -> create a free project")
        print("      2. Enable 'YouTube Data API v3' and 'Google Drive API'")
        print("      3. OAuth consent screen -> External -> add YOUR Gmail as Test User")
        print("      4. Credentials -> Create OAuth Client ID -> Desktop App -> download client_secret.json")
        print(f"      5. Save it to: {path}")
        try:
            entered = input("      Press Enter after saving client_secret.json (or type 's' to skip for now): ").strip().lower()
        except EOFError:
            entered = "s"
        if entered == "s" or not os.path.isfile(path):
            print("      Skipped OAuth for now. Re-run anytime: python cloud/connect_youtube.py client_secret.json")
            return

    from google_auth_oauthlib.flow import InstalledAppFlow

    print("      Opening browser for Google Sign-In (YouTube + Drive)...")
    flow = InstalledAppFlow.from_client_secrets_file(path, SCOPES)
    creds = flow.run_local_server(port=0)
    token_json = creds.to_json()
    save_secret(full_repo, "YOUTUBE_TOKEN_JSON", token_json)
    save_secret(full_repo, "GDRIVE_TOKEN_JSON", token_json)
    print("      YouTube & Google Drive connected! (You can now delete client_secret.json safely.)")


def verify_setup(full_repo: str):
    print("\n[5/5] Verifying setup...")
    run([sys.executable, os.path.join(ROOT, "cloud", "autopilot.py"), "--mode", "short", "--dry-run"])
    run(["gh", "workflow", "run", "daily-shorts.yml", "--repo", full_repo, "-f", "test_mode=true"], check=False)
    print("\nALL DONE!")
    print(f"  Repo:    https://github.com/{full_repo}")
    print(f"  Actions: https://github.com/{full_repo}/actions")
    print("  Schedule: 2 Shorts/day (11 AM & 6 PM IST) + 1 x 4-min Long every 2 days (12:30 PM IST)")
    print("  Next: Confirm Settings -> Actions -> General -> Workflow permissions -> Read and write.")


def main():
    ap = argparse.ArgumentParser(description="One-command setup for YT Manga Studio on YOUR GitHub + YouTube + Drive")
    ap.add_argument("--repo-name", default="yt-manga-studio")
    ap.add_argument("--visibility", choices=["public", "private"], default="public")
    ap.add_argument("--gemini-key", default="")
    ap.add_argument("--client-secret", default="")
    ap.add_argument("--skip-oauth", action="store_true")
    args = ap.parse_args()

    print("=== YT Manga Studio — One-Click Personal Setup ===")
    gh_user = ensure_gh_auth()
    full_repo = ensure_user_repo(gh_user, args.repo_name, args.visibility)
    setup_gemini(full_repo, args.gemini_key)
    setup_google_oauth(full_repo, args.client_secret, args.skip_oauth)
    verify_setup(full_repo)


if __name__ == "__main__":
    main()
