"""Resilient Google Drive-only uploader (supports nested folder paths, dedup skip, GDRIVE_TOKEN_JSON secret, OR Colab Drive mount)."""
import json
import os
import shutil
import time

FOLDER_MIME = "application/vnd.google-apps.folder"


def _split_subfolder(subfolder: str) -> list[str]:
    return [p.strip() for p in (subfolder or "").replace("\\", "/").split("/") if p.strip()]


def save_to_local_drive_dir(file_path: str, drive_dir: str, subfolder: str = "") -> dict:
    parts = _split_subfolder(subfolder)
    target_dir = os.path.join(drive_dir, *parts) if parts else drive_dir
    os.makedirs(target_dir, exist_ok=True)
    dst = os.path.join(target_dir, os.path.basename(file_path))
    shutil.copy2(file_path, dst)
    print(f"[drive] Saved directly to Drive path: {dst}")
    return {"name": os.path.basename(file_path), "local_path": dst, "folder": "/".join(parts)}


def build_drive_client():
    token_raw = os.environ.get("GDRIVE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def ensure_folder(drive, name: str, parent_id: str | None = None) -> str:
    safe = name.replace("\\", "\\\\").replace("'", "\\'")
    q = f"name = '{safe}' and mimeType = '{FOLDER_MIME}' and trashed = false"
    if parent_id:
        q = f"'{parent_id}' in parents and " + q
    res = drive.files().list(q=q, fields="files(id, name)", pageSize=5).execute()
    files = res.get("files", [])
    if files:
        return files[0]["id"]
    meta = {"name": name, "mimeType": FOLDER_MIME}
    if parent_id:
        meta["parents"] = [parent_id]
    return drive.files().create(body=meta, fields="id").execute()["id"]


def ensure_folder_path(drive, root_id: str, subfolder: str) -> str:
    cur = root_id
    for part in _split_subfolder(subfolder):
        cur = ensure_folder(drive, part, cur)
    return cur


def upload_to_drive_api(
    file_path: str,
    folder_name: str = "Manga_Studio_Outputs",
    subfolder: str = "",
    mime_type: str = "video/mp4",
    skip_if_exists: bool = True,
) -> dict | None:
    drive = build_drive_client()
    if drive is None:
        print("[drive] GDRIVE_TOKEN_JSON not set — skipping Drive API upload (file saved locally / as artifact).")
        return None

    from googleapiclient.http import MediaFileUpload

    root_id = os.environ.get("DRIVE_FOLDER_ID", "").strip() or ensure_folder(drive, folder_name)
    parts = _split_subfolder(subfolder)
    target_id = ensure_folder_path(drive, root_id, "/".join(parts)) if parts else root_id
    fname = os.path.basename(file_path)
    local_size = os.path.getsize(file_path)
    folder_label = f"{folder_name}/{'/'.join(parts)}" if parts else folder_name

    if skip_if_exists:
        safe = fname.replace("\\", "\\\\").replace("'", "\\'")
        q = f"'{target_id}' in parents and name = '{safe}' and trashed = false"
        existing = drive.files().list(q=q, fields="files(id,name,size,webViewLink)", pageSize=5).execute().get("files", [])
        for ef in existing:
            if str(ef.get("size", "")) == str(local_size):
                ef["folder"] = folder_label
                ef["folder_id"] = target_id
                ef["folder_link"] = f"https://drive.google.com/drive/folders/{target_id}"
                print(f"[drive] Already exists (skip): {fname} -> {ef.get('webViewLink')}")
                return ef

    for attempt in range(1, 4):
        try:
            meta = {"name": fname, "parents": [target_id]}
            media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True, chunksize=8 * 1024 * 1024)
            req = drive.files().create(body=meta, media_body=media, fields="id,name,webViewLink")
            resp = None
            while resp is None:
                _, resp = req.next_chunk()
            resp["folder"] = folder_label
            resp["folder_id"] = target_id
            resp["folder_link"] = f"https://drive.google.com/drive/folders/{target_id}"
            print(f"[drive] Uploaded cleanly -> {resp.get('webViewLink')} (folder: {resp['folder_link']})")
            return resp
        except Exception as exc:
            print(f"[drive] Upload attempt {attempt}/3 failed: {exc}")
            if attempt < 3:
                time.sleep(3 * attempt)
    return None


def backup_to_drive(video_path: str, folder_name: str = "Manga_Studio_Outputs", subfolder: str = "", mime_type: str = "video/mp4"):
    local_mount = os.environ.get("COLAB_DRIVE_DIR", "").strip()
    if local_mount:
        return save_to_local_drive_dir(video_path, local_mount, subfolder)
    return upload_to_drive_api(video_path, folder_name=folder_name, subfolder=subfolder, mime_type=mime_type)
