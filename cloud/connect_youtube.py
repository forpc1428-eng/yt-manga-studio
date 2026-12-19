"""One-click YouTube OAuth helper: generates token JSON and optionally saves YOUTUBE_TOKEN_JSON via gh CLI."""
import json
import os
import subprocess
import sys

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/drive.file",
]


def main():
    client_secret = sys.argv[1] if len(sys.argv) > 1 else "client_secret.json"
    if not os.path.isfile(client_secret):
        print(f"Missing {client_secret}.")
        print("Download an OAuth Desktop Client JSON from Google Cloud Console (enable YouTube Data API v3), save it as client_secret.json, and re-run:")
        print("  python cloud/connect_youtube.py client_secret.json")
        sys.exit(1)

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(client_secret, SCOPES)
    creds = flow.run_local_server(port=0)
    token_json = creds.to_json()

    # Push straight into GitHub Secrets if gh CLI is available
    try:
        subprocess.run(["gh", "secret", "set", "YOUTUBE_TOKEN_JSON"], input=token_json, text=True, check=True)
        subprocess.run(["gh", "secret", "set", "GDRIVE_TOKEN_JSON"], input=token_json, text=True, check=True)
        print("Saved YOUTUBE_TOKEN_JSON and GDRIVE_TOKEN_JSON to your GitHub repo secrets!")
    except Exception:
        out = "token.json"
        with open(out, "w", encoding="utf-8") as f:
            f.write(token_json)
        print(f"Saved {out} locally. Paste its contents into your Control Center or GitHub Secret YOUTUBE_TOKEN_JSON.")


if __name__ == "__main__":
    main()
