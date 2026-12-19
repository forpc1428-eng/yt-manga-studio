"""Smart auto-switching manga-ink image generator + chroma-key PNG cutout engine.

- Enforces the user's STRICT character lock (extra curly/wavy hair covering both eyes in solid black shadow,
  pure pitch-black bootcut track pants, 100% barefoot, clean dry matte skin with zero sweat, solid #00FF00 background)
- Auto-rotates across ALL GEMINI_KEYS + ALL image models on 429/503/404 using state/model_health.json cooldowns
- Cleanly chroma-keys & despills every generated green-screen JPG/PNG -> razor-sharp transparent RGBA PNG
- Falls back safely: Gemini Image -> optional free Pollinations Flux -> user assets/panels -> built-in clean SVG
"""
import base64
import hashlib
import io
import json
import os
import random
import urllib.parse
import cv2
import numpy as np
import requests
from PIL import Image

from router import (
    is_in_cooldown,
    load_health,
    mark_cooldown,
    ranked_image_models,
    save_health,
    split_keys,
)

DEFAULT_CHARACTER_LOCK = (
    "Ultra-crisp high-contrast monochrome black-and-white seinen manga ink illustration on a PURE SOLID BRIGHT GREEN (#00FF00) background "
    "for clean chroma-keying. STRICT CHARACTER LOCK: "
    "(1) Hair: EXTRA CURLY AND VERY WAVY thick voluminous white-grey anime hair with abundant tight spirals and flowing curls. "
    "(2) Eyes: COMPLETELY HIDDEN inside thick curly bangs AND deep solid pitch-black ink shadow across the upper face (ZERO visible eyes, ZERO pupils). "
    "(3) Body: shirtless lean shredded athletic young man, sharp black ink crosshatching, CLEAN DRY MATTE SKIN (ZERO sweat drops, ZERO water droplets). "
    "(4) Pants: long PURE SOLID PITCH-BLACK (#000000) BOOTCUT TRACK PANTS flared slightly over the ankles (NOT joggers, NOT tight cuffs). "
    "(5) Feet: 100% BAREFOOT (ZERO shoes, ZERO socks). "
    "Generous bright green margins on ALL 4 sides. ZERO text, ZERO letters, ZERO numbers, ZERO watermarks, ZERO borders, ZERO floor shadows."
)

CAMERA_ANGLES = [
    "clean side profile orthographic view",
    "front 3/4 dynamic angle",
    "dramatic rear 3/4 view",
    "low-angle heroic full-body view",
]


def key_green_to_rgba(bgr: np.ndarray) -> np.ndarray:
    """Remove solid green screen + despill fringe + clean far-corner sparkle -> crisp transparent RGBA PNG."""
    h, w = bgr.shape[:2]
    corner = np.median(bgr[16:64, 16:64].reshape(-1, 3), axis=0).astype(np.uint8)
    bgr[int(h * 0.935):, int(w * 0.935):] = corner

    b, g, r = cv2.split(bgr.astype(np.float32))
    max_rb = np.maximum(r, b)
    green_excess = g - max_rb
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    hue, sat, val = cv2.split(hsv)
    is_green = (hue >= 34) & (hue <= 90) & (sat >= 42) & (val >= 48)

    raw_bg = np.where(is_green & (green_excess > 18), 1.0, 0.0).astype(np.float32)
    soft_bg = np.clip((green_excess - 12.0) / 34.0, 0.0, 1.0)
    bg_mask = np.maximum(raw_bg, np.where(is_green, soft_bg, 0.0))

    alpha = (1.0 - bg_mask) * 255.0
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    alpha = np.where(alpha < 20, 0, np.where(alpha > 235, 255, alpha)).astype(np.uint8)

    spill = np.maximum(0.0, g - max_rb)
    g_clean = np.where(is_green | (spill > 10), np.minimum(g, max_rb + 6), g)
    out = cv2.merge([b, g_clean, r]).clip(0, 255).astype(np.uint8)
    rgba = cv2.cvtColor(out, cv2.COLOR_BGR2BGRA)
    rgba[:, :, 3] = alpha
    rgba[alpha == 0, :3] = 0

    ys, xs = np.where(alpha > 20)
    if len(ys) > 0:
        pad = 22
        y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad)
        x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad)
        rgba = rgba[y0:y1, x0:x1]
    return rgba


def _save_keyed_png(raw_bytes: bytes, out_path: str, max_w: int = 1280) -> bool:
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        return False
    # Only chroma-key if corners look green
    c = bgr[10, 10]
    if int(c[1]) > max(int(c[0]), int(c[2])) + 28:
        rgba = key_green_to_rgba(bgr)
        h, w = rgba.shape[:2]
        if w > max_w:
            s = max_w / w
            rgba = cv2.resize(rgba, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(out_path, rgba)
    else:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            im = im.convert("RGB")
            if im.width > max_w:
                im.thumbnail((max_w, max_w * 2))
            im.save(out_path, "PNG")
    return True


def _load_style_examples(root: str, max_refs: int = 2) -> list[dict]:
    ex_dir = os.path.join(root, "assets", "examples")
    if not os.path.isdir(ex_dir):
        return []
    refs = []
    for fname in sorted(os.listdir(ex_dir)):
        if not fname.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            continue
        try:
            with Image.open(os.path.join(ex_dir, fname)) as im:
                im = im.convert("RGB")
                im.thumbnail((640, 640))
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=85)
                refs.append({"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")})
            if len(refs) >= max_refs:
                break
        except Exception:
            continue
    return refs


def _try_gemini_images(prompt: str, refs: list[dict], out_path: str) -> str:
    """Auto-switch across every healthy Gemini key & image model. Returns winning model name or ''."""
    keys = split_keys("GEMINI_KEYS", "GEMINI_API_KEY")
    if not keys:
        return ""
    health = load_health()
    dirty = False

    for model in ranked_image_models(health):
        for ki, key in enumerate(keys):
            cid = f"img:{model}:k{ki}"
            if is_in_cooldown(health, cid):
                continue
            try:
                parts = [{"text": ("Match the exact hair curls, shadowed eyes, monochrome ink shading, and bootcut track pants of the attached reference image(s). " if refs else "") + prompt}]
                for r in refs:
                    parts.append({"inlineData": r})
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                payload = {
                    "contents": [{"parts": parts}],
                    "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
                }
                resp = requests.post(url, json=payload, timeout=75)
                if resp.status_code != 200:
                    if resp.status_code in (404, 429, 503):
                        mark_cooldown(health, cid, resp.status_code, resp.text[:140])
                        dirty = True
                    continue
                data = resp.json()
                for cand in data.get("candidates", []):
                    for part in cand.get("content", {}).get("parts", []):
                        inline = part.get("inlineData") or part.get("inline_data")
                        if inline and inline.get("data"):
                            raw = base64.b64decode(inline["data"])
                            if _save_keyed_png(raw, out_path):
                                if dirty:
                                    save_health(health)
                                return f"gemini/{model}"
            except Exception as exc:
                print(f"[img] gemini/{model} k{ki+1} err: {str(exc)[:100]}")

    if dirty:
        save_health(health)
    return ""


def _try_pollinations_flux(prompt: str, seed: int, orientation: str, out_path: str) -> str:
    w, h = (768, 1152) if orientation == "vertical" else (1152, 648)
    encoded = urllib.parse.quote(prompt[:900], safe="")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={w}&height={h}&seed={seed}&nologo=true&model=flux"
    try:
        r = requests.get(url, timeout=60, headers={"User-Agent": "yt-manga-studio/2.0"})
        if r.status_code == 200 and len(r.content) > 10000 and _save_keyed_png(r.content, out_path):
            return "pollinations/flux"
    except Exception as exc:
        print(f"[img] Pollinations Flux skipped: {str(exc)[:80]}")
    return ""


def generate_unique_panel(
    root: str,
    scene: dict,
    scene_idx: int,
    topic_title: str,
    orientation: str,
    assets_cfg: dict,
    pub_assets_dir: str,
    fallback_panel: str,
    history_path: str,
) -> str:
    """Return relative public asset path for a unique freshly generated & chroma-keyed PNG panel."""
    if not bool(assets_cfg.get("generate_new_images", True)):
        return fallback_panel

    hist = {"used_hashes": [], "generated": []}
    if os.path.isfile(history_path):
        try:
            with open(history_path, encoding="utf-8") as f:
                hist = json.load(f)
        except Exception:
            pass
    used = set(hist.get("used_hashes", []))

    char_lock = (assets_cfg.get("character_lock") or DEFAULT_CHARACTER_LOCK).strip()
    custom = (scene.get("imagePrompt") or "").strip()
    action = custom if custom else f"{topic_title} — {scene.get('label', '') or scene.get('headline', '')}"
    aspect = "vertical 9:16 framing" if orientation == "vertical" else "horizontal 16:9 widescreen framing"
    angle = CAMERA_ANGLES[(scene_idx + random.randint(0, 3)) % len(CAMERA_ANGLES)]
    seed = random.randint(100000, 99999999)
    sig = hashlib.sha256(f"{action}|{angle}|{seed}".encode("utf-8")).hexdigest()[:12]
    while sig in used:
        seed = random.randint(100000, 99999999)
        sig = hashlib.sha256(f"{action}|{angle}|{seed}".encode("utf-8")).hexdigest()[:12]

    prompt = f"{char_lock} Framing: {aspect}. Camera: {angle}. Pose/Scene: {action}."
    refs = _load_style_examples(root)
    out_name = f"gen_s{scene_idx}_{sig}.png"
    out_abs = os.path.join(pub_assets_dir, out_name)

    source = _try_gemini_images(prompt, refs, out_abs)
    if not source and bool(assets_cfg.get("free_image_fallback", True)):
        source = _try_pollinations_flux(prompt, seed, orientation, out_abs)

    if source:
        hist.setdefault("used_hashes", []).append(sig)
        hist.setdefault("generated", []).append({"hash": sig, "seed": seed, "source": source, "topic": topic_title, "scene": scene_idx})
        hist["used_hashes"] = hist["used_hashes"][-500:]
        hist["generated"] = hist["generated"][-200:]
        os.makedirs(os.path.dirname(history_path), exist_ok=True)
        with open(history_path, "w", encoding="utf-8") as f:
            json.dump(hist, f, indent=2)
        print(f"[img] Fresh keyed PNG ({source}) -> {out_name}")
        return f"assets/{out_name}"

    print(f"[img] Scene {scene_idx}: using safe fallback -> {fallback_panel}")
    return fallback_panel
