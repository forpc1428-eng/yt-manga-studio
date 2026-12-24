"""Safe Google Drive -> YouTube Studio uploader & scheduler.

- Reads Drive MP4 + matching *_meta.json using GDRIVE_TOKEN_JSON
- Authenticates YouTube strictly with YT_TOKEN_JSON and verifies EXPECTED_CHANNEL_ID (never uploads to wrong channel!)
- Checks existing channel videos first so it NEVER double-uploads the same title
- Uploads with full researched SEO: title, description, hashtags, tags, categoryId (27=Education, 17=Sports),
  defaultLanguage='en', selfDeclaredMadeForKids=False, and privacyStatus='private' + publishAt (scheduled!)
- Defaults to --dry-run unless explicitly invoked with --live
"""
import argparse
import io
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from drive_uploader import FOLDER_MIME, build_drive_client, ensure_folder, ensure_folder_path

ROOT_NAME = "Manga_Studio_Outputs"
CATEGORY_MAP = {"Education": "27", "Sports": "17", "Howto & Style": "26", "Entertainment": "24"}


def build_yt_client():
    token_raw = os.environ.get("YT_TOKEN_JSON", "").strip()
    if not token_raw:
        print("[yt] ERROR: YT_TOKEN_JSON secret is not set (refusing to use GDRIVE_TOKEN_JSON to protect other channels).")
        return None
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def list_files(drive, folder_id: str) -> list[dict]:
    out, tok = [], None
    while True:
        res = drive.files().list(
            q=f"'{folder_id}' in parents and mimeType != '{FOLDER_MIME}' and trashed = false",
            fields="nextPageToken, files(id, name, size, createdTime)",
            orderBy="createdTime desc",
            pageSize=200,
            pageToken=tok,
        ).execute()
        out.extend(res.get("files", []))
        tok = res.get("nextPageToken")
        if not tok:
            break
    return out


def download_json(drive, file_id: str) -> dict:
    from googleapiclient.http import MediaIoBaseDownload

    buf = io.BytesIO()
    req = drive.files().get_media(fileId=file_id)
    dl = MediaIoBaseDownload(buf, req)
    done = False
    while not done:
        _, done = dl.next_chunk()
    return json.loads(buf.getvalue().decode("utf-8"))


def download_file(drive, file_id: str, dst_path: str):
    from googleapiclient.http import MediaIoBaseDownload

    with open(dst_path, "wb") as f:
        req = drive.files().get_media(fileId=file_id)
        dl = MediaIoBaseDownload(f, req, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _, done = dl.next_chunk()


def get_existing_yt_titles(yt) -> set[str]:
    titles = set()
    ch = yt.channels().list(part="contentDetails,snippet", mine=True).execute().get("items", [])
    if not ch:
        return titles
    ch_id = ch[0]["id"]
    ch_title = ch[0]["snippet"].get("title")
    print(f"[yt] Connected channel: {ch_title} ({ch_id})")
    expected = os.environ.get("EXPECTED_YT_CHANNEL_ID", "UCA5-FqNEfWM2MCZUNDMa_qw").strip()
    if expected and ch_id != expected:
        raise RuntimeError(f"SAFETY ABORT: YT_TOKEN_JSON points to {ch_title} ({ch_id}), expected {expected}!")
    uploads_id = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    tok = None
    while True:
        pl = yt.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=50, pageToken=tok).execute()
        for it in pl.get("items", []):
            t = (it.get("snippet", {}).get("title") or "").strip().lower()
            if t:
                titles.add(t)
        tok = pl.get("nextPageToken")
        if not tok:
            break
    return titles


def future_iso(iso_str: str, fallback_days: int, hour_utc: int, min_utc: int) -> str:
    now = datetime.now(timezone.utc) + timedelta(minutes=20)
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt > now:
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        pass
    dt = (now + timedelta(days=fallback_days)).replace(hour=hour_utc, minute=min_utc, second=0, microsecond=0)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def collect_candidates(drive, root_id: str, sub: str, kind: str) -> list[dict]:
    fid = ensure_folder_path(drive, root_id, sub)
    files = list_files(drive, fid)
    by_name = {f["name"]: f for f in files}
    items = []
    min_created = os.environ.get("MIN_DRIVE_CREATED_UTC", "2026-12-23T20:10:00Z").strip()
    for f in files:
        if not f["name"].endswith("_meta.json"):
            continue
        # Fast filter: only scan new timestamped slug files (YYYY-MM-DD_HH-MM_*) so we skip 140+ legacy files
        if not f["name"][:4].isdigit():
            continue
        # Skip pre-v6 renders (e.g., deleted old Shorts with radial bursts / chunky arrows)
        if min_created and (f.get("createdTime") or "") < min_created:
            continue
        mp4_name = f["name"].replace("_meta.json", ".mp4")
        if mp4_name not in by_name:
            continue
        meta = download_json(drive, f["id"])
        seo = meta.get("yt_seo") or {}
        if not seo.get("yt_title"):
            continue  # only auto-schedule researched v3+ videos with full SEO block
        items.append({
            "kind": kind,
            "mp4": by_name[mp4_name],
            "meta_name": f["name"],
            "seo": seo,
            "created": f.get("createdTime", ""),
        })
    items.sort(key=lambda x: x["seo"].get("yt_schedule_utc", x["created"]))
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["all", "shorts", "longs"], default="all")
    ap.add_argument("--max-upload", type=int, default=6)
    ap.add_argument("--live", action="store_true", help="Actually upload & schedule (omit for safe dry-run)")
    args = ap.parse_args()

    drive = build_drive_client()
    yt = build_yt_client()
    if drive is None or yt is None:
        print("[yt] GDRIVE_TOKEN_JSON missing!")
        sys.exit(1)

    root_id = os.environ.get("DRIVE_FOLDER_ID", "").strip() or ensure_folder(drive, ROOT_NAME)
    existing = get_existing_yt_titles(yt)
    print(f"[yt] Existing uploads on channel: {len(existing)}")

    queue = []
    if args.kind in ("all", "shorts"):
        queue.extend(collect_candidates(drive, root_id, "01_Videos/Shorts", "short"))
    if args.kind in ("all", "longs"):
        queue.extend(collect_candidates(drive, root_id, "01_Videos/Long_2K", "long"))

    fresh = [q for q in queue if q["seo"]["yt_title"].strip().lower() not in existing]
    print(f"[yt] SEO-ready Drive candidates: {len(queue)} | New un-uploaded: {len(fresh)}")

    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    uploaded = 0
    limit_hit = False
    s_day, l_day = 1, 1
    for item in fresh[: args.max_upload]:
        seo = item["seo"]
        title = seo["yt_title"].strip()[:95]
        desc = seo.get("yt_description", "").strip()
        tags = [t.strip() for t in seo.get("yt_tags", []) if t.strip()][:15]
        cat_id = CATEGORY_MAP.get(seo.get("yt_category", "Education"), "27")
        if item["kind"] == "short":
            pub_at = future_iso(seo.get("yt_schedule_utc", ""), s_day, 13, 30)
            s_day += 1
        else:
            pub_at = future_iso(seo.get("yt_schedule_utc", ""), l_day * 3, 11, 0)
            l_day += 1

        print(f"[plan] ({item['kind']}) '{title}' | cat={cat_id} | schedule={pub_at} | file={item['mp4']['name']}")
        if not args.live:
            continue

        try:
            with tempfile.TemporaryDirectory() as td:
                local_mp4 = os.path.join(td, item["mp4"]["name"])
                download_file(drive, item["mp4"]["id"], local_mp4)
                body = {
                    "snippet": {
                        "title": title,
                        "description": desc,
                        "tags": tags,
                        "categoryId": cat_id,
                        "defaultLanguage": "en",
                        "defaultAudioLanguage": "en",
                    },
                    "status": {
                        "privacyStatus": "private",
                        "publishAt": pub_at,
                        "selfDeclaredMadeForKids": False,
                    },
                }
                media = MediaFileUpload(local_mp4, mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
                req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
                resp = None
                while resp is None:
                    _, resp = req.next_chunk()
                vid = resp.get("id", "")
                print(f"[uploaded] https://youtu.be/{vid} (scheduled {pub_at})")
                uploaded += 1
        except HttpError as exc:
            err_txt = str(exc)
            if "uploadLimitExceeded" in err_txt or "quotaExceeded" in err_txt:
                remaining = len(fresh) - uploaded
                print(f"[yt] WAIT: YouTube rolling upload/quota limit reached after {uploaded} upload(s). {remaining} video(s) remain queued in Drive — will auto-resume cleanly on the next scheduled run.")
                limit_hit = True
                break
            raise

    remaining_after = len(fresh) - uploaded
    print(f"[yt] DONE | mode={'LIVE' if args.live else 'DRY_RUN'} | uploaded={uploaded} | remaining={remaining_after} | limit_hit={limit_hit}")


if __name__ == "__main__":
    main()
