"""Optional Google Drive MP4 backup (reads GDRIVE_TOKEN_JSON from environment/GitHub Secrets)."""
import json
import os


def backup_to_drive(video_path: str, folder_name: str = "YT-Manga-Studio"):
    token_raw = os.environ.get("GDRIVE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None

    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials.from_authorized_user_info(json.loads(token_raw))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    drive = build("drive", "v3", credentials=creds)
    res = drive.files().list(
        q=f"name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false",
        fields="files(id, name)",
    ).execute()
    files = res.get("files", [])
    if files:
        folder_id = files[0]["id"]
    else:
        meta = {"name": folder_name, "mimeType": "application/vnd.google-apps.folder"}
        folder_id = drive.files().create(body=meta, fields="id").execute()["id"]

    file_meta = {"name": os.path.basename(video_path), "parents": [folder_id]}
    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    uploaded = drive.files().create(body=file_meta, media_body=media, fields="id,webViewLink").execute()
    print(f"[drive] Backed up: {uploaded.get('webViewLink')}")
    return uploaded.get("id")
