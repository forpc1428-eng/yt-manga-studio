"""One-shot safety-locked cleanup: deletes ALL uploaded/scheduled videos ONLY from @RoninStatic (UCA5-FqNEfWM2MCZUNDMa_qw)."""
import json
import os
import sys

EXPECTED_CHANNEL_ID = "UCA5-FqNEfWM2MCZUNDMa_qw"


def main():
    token_raw = os.environ.get("YT_TOKEN_JSON", "").strip()
    if not token_raw:
        print("[clean-yt] ERROR: YT_TOKEN_JSON not set!")
        sys.exit(1)

    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    ch = yt.channels().list(part="id,snippet,contentDetails", mine=True).execute().get("items", [])
    if not ch:
        print("[clean-yt] No channel found.")
        return
    ch_id = ch[0]["id"]
    ch_title = ch[0]["snippet"].get("title", "")
    print(f"[clean-yt] Connected channel: {ch_title} ({ch_id})")
    if ch_id != EXPECTED_CHANNEL_ID:
        raise RuntimeError(f"SAFETY ABORT: Expected {EXPECTED_CHANNEL_ID}, got {ch_id} ({ch_title})!")

    uploads_id = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    vid_ids = []
    tok = None
    while True:
        pl = yt.playlistItems().list(part="contentDetails,snippet", playlistId=uploads_id, maxResults=50, pageToken=tok).execute()
        for it in pl.get("items", []):
            vid_ids.append((it["contentDetails"]["videoId"], it["snippet"].get("title", "")))
        tok = pl.get("nextPageToken")
        if not tok:
            break

    print(f"[clean-yt] Found {len(vid_ids)} video(s) on {ch_title} to delete.")
    deleted = 0
    for vid, title in vid_ids:
        yt.videos().delete(id=vid).execute()
        deleted += 1
        print(f"[clean-yt] DELETED {vid} | {title}")
    print(f"[clean-yt] DONE deleted={deleted}/{len(vid_ids)}")


if __name__ == "__main__":
    main()
