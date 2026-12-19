"""Optional YouTube Data API v3 uploader (reads YOUTUBE_TOKEN_JSON from environment/GitHub Secrets)."""
import json
import os
from datetime import datetime, timedelta, timezone


def upload_to_youtube(video_path: str, title: str, description: str, tags: list, privacy: str = "private"):
    token_raw = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not token_raw:
        print("[youtube] YOUTUBE_TOKEN_JSON not set — skipping upload (artifact saved safely).")
        return None

    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    youtube = build("youtube", "v3", credentials=creds)
    status = {"privacyStatus": "private" if privacy == "scheduled" else privacy, "selfDeclaredMadeForKids": False}
    if privacy == "scheduled":
        publish_at = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(microsecond=0)
        status["publishAt"] = publish_at.isoformat().replace("+00:00", "Z")

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags[:15],
            "categoryId": "17",  # Sports / Fitness
        },
        "status": status,
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid_id = resp.get("id")
    print(f"[youtube] Uploaded successfully: https://youtu.be/{vid_id} ({status['privacyStatus']})")
    return vid_id
