"""Prepare default/custom assets (BG video, green-screen chroma key, panels, audio) for Remotion."""
import os
import shutil
import subprocess
import imageio_ffmpeg


def _copy_if_exists(src, dst):
    if os.path.isfile(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        return True
    return False


def chroma_key_overlay(src_path: str, dst_path: str, color: str = "0x00FF00", similarity: float = 0.28, blend: float = 0.08):
    """Apply FFmpeg colorkey + despill so user green-screen MP4/PNG overlays cleanly in Remotion."""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    ext = os.path.splitext(src_path)[1].lower()
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    vf = f"colorkey={color}:{similarity}:{blend},despill=type=green"

    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        cmd = [ff, "-y", "-i", src_path, "-vf", vf, dst_path]
    else:
        # VP9 WebM with alpha preserves transparency directly inside Chromium/Remotion!
        cmd = [
            ff, "-y", "-i", src_path,
            "-vf", vf,
            "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
            "-b:v", "2M", "-auto-alt-ref", "0", "-an",
            dst_path,
        ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst_path


def prepare_public_assets(root: str, studio: dict) -> dict:
    """Sync audio, templates, custom panels, optional BG video & keyed green screen into engine/public/."""
    pub = os.path.join(root, "engine", "public")
    pub_audio = os.path.join(pub, "audio")
    pub_assets = os.path.join(pub, "assets")
    os.makedirs(pub_audio, exist_ok=True)
    os.makedirs(pub_assets, exist_ok=True)

    # 1. Audio (user files in assets/audio/ override defaults by filename)
    src_audio = os.path.join(root, "assets", "audio")
    if os.path.isdir(src_audio):
        for fname in os.listdir(src_audio):
            if fname.lower().endswith((".wav", ".mp3", ".m4a")):
                shutil.copy2(os.path.join(src_audio, fname), os.path.join(pub_audio, fname))

    # 1b. Bundled fonts (Slackey.ttf -> exact chunky black-outlined lowercase caption match)
    src_fonts = os.path.join(root, "assets", "fonts")
    pub_fonts = os.path.join(pub, "fonts")
    if os.path.isdir(src_fonts):
        os.makedirs(pub_fonts, exist_ok=True)
        for fname in os.listdir(src_fonts):
            if fname.lower().endswith((".ttf", ".otf", ".woff2")):
                shutil.copy2(os.path.join(src_fonts, fname), os.path.join(pub_fonts, fname))

    # 2. Templates (SVG defaults)
    tpl_dir = os.path.join(root, "assets", "templates")
    panel_dir = os.path.join(root, "assets", "panels")
    resolved_panels = {}
    if os.path.isdir(tpl_dir):
        for fname in os.listdir(tpl_dir):
            if fname.lower().endswith(".svg"):
                key = os.path.splitext(fname)[0]
                shutil.copy2(os.path.join(tpl_dir, fname), os.path.join(pub_assets, fname))
                resolved_panels[key] = f"assets/{fname}"

    # 2b. Curated transparent seinen manga character library + hand-inked red arrows/circle
    char_pack_dir = os.path.join(root, "assets", "character_pack")
    pub_char_dir = os.path.join(pub, "char_pack")
    char_pack_files = []
    if os.path.isdir(char_pack_dir):
        os.makedirs(pub_char_dir, exist_ok=True)
        for fname in sorted(os.listdir(char_pack_dir)):
            if fname.lower().endswith((".png", ".webp")):
                shutil.copy2(os.path.join(char_pack_dir, fname), os.path.join(pub_char_dir, fname))
                char_pack_files.append(f"char_pack/{fname}")

    elem_dir = os.path.join(root, "assets", "elements")
    pub_elem_dir = os.path.join(pub, "elements")
    has_red_arrow = False
    has_red_circle = False
    if os.path.isdir(elem_dir):
        os.makedirs(pub_elem_dir, exist_ok=True)
        for fname in sorted(os.listdir(elem_dir)):
            if fname.lower().endswith(".png"):
                shutil.copy2(os.path.join(elem_dir, fname), os.path.join(pub_elem_dir, fname))
                if fname == "red_arrow.png":
                    has_red_arrow = True
                if fname == "red_circle.png":
                    has_red_circle = True

    # 3. Override with user custom panels if present (e.g., assets/panels/pullup.png)
    if os.path.isdir(panel_dir):
        for fname in os.listdir(panel_dir):
            if fname.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".svg")):
                key = os.path.splitext(fname)[0]
                shutil.copy2(os.path.join(panel_dir, fname), os.path.join(pub_assets, f"panel_{fname}"))
                resolved_panels[key] = f"assets/panel_{fname}"

    # 4. Optional user background video
    assets_cfg = studio.get("assets", {})
    bg_rel = (assets_cfg.get("background_video") or "").strip()
    bg_public = ""
    if bg_rel:
        bg_src = os.path.join(root, bg_rel)
        if os.path.isfile(bg_src):
            ext = os.path.splitext(bg_src)[1].lower()
            bg_dst = os.path.join(pub_assets, f"bg_video{ext}")
            shutil.copy2(bg_src, bg_dst)
            bg_public = f"assets/bg_video{ext}"

    # 5. Optional green-screen overlay (auto chroma-keyed via FFmpeg)
    gs_rel = (assets_cfg.get("green_screen_overlay") or "").strip()
    gs_public = ""
    if gs_rel:
        gs_src = os.path.join(root, gs_rel)
        if os.path.isfile(gs_src):
            ext = os.path.splitext(gs_src)[1].lower()
            is_img = ext in (".png", ".jpg", ".jpeg", ".webp")
            out_name = "gs_overlay.png" if is_img else "gs_overlay.webm"
            gs_dst = os.path.join(pub_assets, out_name)
            try:
                chroma_key_overlay(
                    gs_src,
                    gs_dst,
                    color=assets_cfg.get("green_screen_color", "0x00FF00"),
                    similarity=float(assets_cfg.get("green_screen_similarity", 0.28)),
                    blend=float(assets_cfg.get("green_screen_blend", 0.08)),
                )
                gs_public = f"assets/{out_name}"
                print(f"[media] Chroma-keyed green screen overlay -> {gs_public}")
            except Exception as exc:
                print(f"[media] Green-screen chroma key skipped: {exc}")

    return {
        "panels": resolved_panels,
        "char_pack": char_pack_files,
        "has_red_arrow": has_red_arrow,
        "has_red_circle": has_red_circle,
        "bg_video": bg_public,
        "gs_overlay": gs_public,
    }
