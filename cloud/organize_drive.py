"""Reorganize Google Drive Manga_Studio_Outputs/ into a clean, labeled, Desktop-mirrored hierarchy.

SAFE:
- Never deletes user media files (only moves files to clean folders + removes EMPTY old stub folders).
- Preserves every Google Drive fileId and webViewLink so Control Center gallery links stay working!
- Deduplicates exact-name files already in the destination folder only by skipping moves that duplicate an existing identical-size file (leaves nothing lost).
"""
import mimetypes
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from drive_uploader import (
    FOLDER_MIME,
    build_drive_client,
    ensure_folder,
    ensure_folder_path,
    upload_to_drive_api,
)

ROOT_NAME = "Manga_Studio_Outputs"


def list_children(drive, parent_id: str) -> list[dict]:
    items = []
    token = None
    while True:
        res = drive.files().list(
            q=f"'{parent_id}' in parents and trashed = false",
            fields="nextPageToken, files(id, name, mimeType, size, parents)",
            pageSize=200,
            pageToken=token,
        ).execute()
        items.extend(res.get("files", []))
        token = res.get("nextPageToken")
        if not token:
            break
    return items


def classify_character_file(name: str) -> str:
    low = name.lower()
    if low.startswith(("ath2_", "ath3_")):
        return "02_Characters/01_Main_Balanced_2K"
    if low.startswith("ath_"):
        return "02_Characters/02_Main_Balanced_And_Red"
    if low.startswith("bulky_"):
        return "02_Characters/04_Heavy_Bulky_Set"
    if low.startswith("ref_"):
        return "02_Characters/05_Master_References"
    return "02_Characters/03_Classic_Original_Pack"


def classify_file(name: str, old_folder_label: str) -> str:
    low = name.lower()
    fl = (old_folder_label or "").lower()

    # Videos & metadata JSONs
    if low.endswith(".mp4") or low.endswith("_meta.json"):
        if "long" in fl or "2k" in low or "4min" in low or "4_min" in low:
            return "01_Videos/Long_2K"
        return "01_Videos/Shorts"

    # Master references
    if "examples" in fl or low.startswith("ref_"):
        return "02_Characters/05_Master_References"

    # Elements & Audio
    if "elements" in fl or low in ("red_arrow.png", "red_circle.png"):
        return "03_Elements_And_Audio/Elements"
    if low.endswith((".wav", ".mp3", ".ogg")):
        return "03_Elements_And_Audio/Audio"

    # Prompts & Scripts
    if low.endswith((".txt", ".json")) and any(k in low for k in ("prompt", "pose", "script")):
        return "04_Prompts_And_Scripts"

    # Backgrounds / Green-screen / Panels / Misc Uploads
    if any(k in fl for k in ("backgrounds", "greenscreen", "panels", "uploads")):
        return "05_Backgrounds_And_Uploads"

    # Character images
    if low.endswith((".png", ".jpg", ".jpeg", ".webp")):
        return classify_character_file(name)

    return "05_Backgrounds_And_Uploads"


def main():
    drive = build_drive_client()
    if drive is None:
        print("[organize] GDRIVE_TOKEN_JSON missing!")
        sys.exit(1)

    root_id = os.environ.get("DRIVE_FOLDER_ID", "").strip() or ensure_folder(drive, ROOT_NAME)
    print(f"[organize] Root: {ROOT_NAME} (https://drive.google.com/drive/folders/{root_id})")

    # 1. Create clean target hierarchy
    target_paths = [
        "01_Videos/Shorts",
        "01_Videos/Long_2K",
        "02_Characters/01_Main_Balanced_2K",
        "02_Characters/02_Main_Balanced_And_Red",
        "02_Characters/03_Classic_Original_Pack",
        "02_Characters/04_Heavy_Bulky_Set",
        "02_Characters/05_Master_References",
        "03_Elements_And_Audio/Elements",
        "03_Elements_And_Audio/Audio",
        "04_Prompts_And_Scripts",
        "05_Backgrounds_And_Uploads",
    ]
    target_ids = {p: ensure_folder_path(drive, root_id, p) for p in target_paths}
    protected_ids = set(target_ids.values())
    # Also protect the 5 top-level numbered folders
    for top in ("01_Videos", "02_Characters", "03_Elements_And_Audio", "04_Prompts_And_Scripts", "05_Backgrounds_And_Uploads"):
        protected_ids.add(ensure_folder(drive, top, root_id))

    # 2. Walk every OLD folder (and root-level loose files) and collect files to move
    all_old_folders = []
    files_to_move = []

    def walk(folder_id: str, label: str, depth: int = 0):
        children = list_children(drive, folder_id)
        for ch in children:
            if ch["mimeType"] == FOLDER_MIME:
                # Don't re-classify files already sitting inside our clean leaf folders
                if ch["id"] in target_ids.values():
                    continue
                sub_label = f"{label}/{ch['name']}" if label else ch["name"]
                if ch["id"] not in protected_ids:
                    all_old_folders.append((depth, ch["id"], sub_label))
                walk(ch["id"], sub_label, depth + 1)
            else:
                if folder_id in target_ids.values():
                    continue
                files_to_move.append((ch, folder_id, label))

    walk(root_id, "", 0)
    print(f"[organize] Found {len(files_to_move)} file(s) outside clean folders and {len(all_old_folders)} old folder(s).")

    # Index existing files in target folders by (folder_id, name, size) to avoid messy duplicates
    existing_index: dict[str, set[tuple[str, str]]] = {}
    for p, tid in target_ids.items():
        s = set()
        for ch in list_children(drive, tid):
            if ch["mimeType"] != FOLDER_MIME:
                s.add((ch["name"], str(ch.get("size", ""))))
        existing_index[tid] = s

    moved = 0
    skipped_dupes = 0
    for f, cur_parent, label in files_to_move:
        dest_path = classify_file(f["name"], label)
        dest_id = target_ids[dest_path]
        if dest_id == cur_parent:
            continue
        key = (f["name"], str(f.get("size", "")))
        if key in existing_index[dest_id]:
            skipped_dupes += 1
            print(f"[skip-dup] {label}/{f['name']} already in {dest_path}")
            continue
        drive.files().update(
            fileId=f["id"],
            addParents=dest_id,
            removeParents=cur_parent,
            fields="id,parents",
        ).execute()
        existing_index[dest_id].add(key)
        moved += 1
        print(f"[moved] {label or '(root)'}/{f['name']} -> {dest_path}")

    # 3. Upload latest prompt bible & scripts + missing assets from repo
    sync_groups = [
        ("prompts", "04_Prompts_And_Scripts", (".txt", ".json")),
        ("config", "04_Prompts_And_Scripts", (".json",)),
        ("assets/character_pack", None, (".png", ".jpg", ".jpeg", ".webp")),
        ("assets/examples", "02_Characters/05_Master_References", (".png", ".jpg", ".jpeg", ".webp")),
        ("assets/elements", "03_Elements_And_Audio/Elements", (".png", ".jpg", ".jpeg", ".webp")),
        ("assets/backgrounds", "05_Backgrounds_And_Uploads", (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm")),
        ("assets/greenscreen", "05_Backgrounds_And_Uploads", (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm")),
        ("assets/panels", "05_Backgrounds_And_Uploads", (".png", ".jpg", ".jpeg", ".webp")),
    ]
    for local_dir, fixed_sub, exts in sync_groups:
        if not os.path.isdir(local_dir):
            continue
        for fn in sorted(os.listdir(local_dir)):
            if not fn.lower().endswith(exts):
                continue
            if local_dir == "config" and not fn.startswith("scripts_"):
                continue
            fp = os.path.join(local_dir, fn)
            if not os.path.isfile(fp):
                continue
            sub = fixed_sub or classify_character_file(fn)
            mt, _ = mimetypes.guess_type(fp)
            upload_to_drive_api(fp, folder_name=ROOT_NAME, subfolder=sub, mime_type=mt or "application/octet-stream", skip_if_exists=True)

    # 4. Remove ONLY completely EMPTY old stub folders (deepest first)
    removed_empty = 0
    for depth, fid, label in sorted(all_old_folders, key=lambda x: x[0], reverse=True):
        if fid in protected_ids:
            continue
        rem = list_children(drive, fid)
        if not rem:
            drive.files().update(fileId=fid, body={"trashed": True}).execute()
            removed_empty += 1
            print(f"[trash-empty-folder] {label}")

    # 5. Print final clean Drive tree summary
    print("\n=== FINAL DRIVE STRUCTURE ===")
    for p, tid in target_ids.items():
        cnt = len([c for c in list_children(drive, tid) if c["mimeType"] != FOLDER_MIME])
        print(f"  {ROOT_NAME}/{p:<40} -> {cnt:>3} files  (https://drive.google.com/drive/folders/{tid})")
    print(f"\nSUMMARY: moved={moved}, skipped_exact_dups={skipped_dupes}, empty_folders_removed={removed_empty}")


if __name__ == "__main__":
    main()
