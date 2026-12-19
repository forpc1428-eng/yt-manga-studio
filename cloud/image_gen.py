"""Unique per-scene manga-ink panel generator with anti-repeat seeds, asset overrides & style-reference support.

Priority order for each scene:
  1. Fresh AI image via GEMINI_KEYS (uses any images inside assets/examples/ as style reference!)
  2. Optional free Flux/Pollinations fallback if enabled and network allows (validated via PIL)
  3. User custom panel override inside assets/panels/ (only when AI generation is disabled/unavailable)
  4. Built-in ultra-minimal SVG template (guaranteed offline zero-failure fallback)
"""
import base64
import hashlib
import io
import json
import os
import random
import re
import urllib.parse
import requests
from PIL import Image

STYLE_BASE = (
    "Ultra-minimalist high-contrast monochrome black-and-white seinen manga ink illustration "
    "on a pure dark obsidian-purple radial background (#070010 edges fading gently to #1E0836 center). "
    "Sharp clean ink crosshatching, bold anatomical clarity, athletic figure with messy dark/silver wavy hair "
    "wearing minimal black athletic pants. Highlight ONLY the target muscle group in flat vivid crimson red (#E11D48) "
    "with crisp ink hatching. ZERO text, ZERO letters, ZERO numbers, ZERO watermarks, ZERO borders, ZERO speech bubbles."
)

CAMERA_ANGLES = [
    "dramatic rear 3/4 view",
    "clean side profile orthographic view",
    "low-angle heroic rear silhouette",
    "overhead bird's-eye top-down view",
    "crisp front 3/4 coaching close-up",
    "mid-motion anatomical diagram view",
]


def _split_keys(env_name: str):
    return [k.strip() for k in re.split(r"[\n,;]+", os.environ.get(env_name, "")) if k.strip()]


def _load_style_examples(root: str, max_refs: int = 2) -> list:
    """Load optional user reference images from assets/examples/ as base64 inline parts."""
    ex_dir = os.path.join(root, "assets", "examples")
    if not os.path.isdir(ex_dir):
        return []
    refs = []
    for fname in sorted(os.listdir(ex_dir)):
        if not fname.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            continue
        fpath = os.path.join(ex_dir, fname)
        try:
            with Image.open(fpath) as im:
                im = im.convert("RGB")
                im.thumbnail((768, 768))
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=85)
                refs.append({"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")})
            if len(refs) >= max_refs:
                break
        except Exception:
            continue
    return refs


def _build_unique_prompt(scene: dict, topic_title: str, orientation: str, used_hashes: set, scene_idx: int) -> tuple:
    custom = (scene.get("imagePrompt") or "").strip()
    action = custom if custom else f"{topic_title} — {scene.get('headline', '')} ({scene.get('template', 'back_lats').replace('_', ' ')})"
    aspect = "vertical 9:16 framing with clean empty margins top and bottom for captions" if orientation == "vertical" else "horizontal 16:9 widescreen framing, subject cleanly positioned left-of-center"

    # Pick an angle & seed that has never been used in state/image_history.json
    angle = CAMERA_ANGLES[(scene_idx + random.randint(0, len(CAMERA_ANGLES) - 1)) % len(CAMERA_ANGLES)]
    seed = random.randint(100000, 99999999)
    for _ in range(8):
        sig = hashlib.sha256(f"{action}|{angle}|{seed}".encode("utf-8")).hexdigest()[:12]
        if sig not in used_hashes:
            break
        angle = random.choice(CAMERA_ANGLES)
        seed = random.randint(100000, 99999999)
    else:
        sig = hashlib.sha256(f"{action}|{seed}".encode("utf-8")).hexdigest()[:12]

    cue_color = "vivid emerald green subtle directional energy cue" if scene.get("headlineColor") == "green" else "flat crimson red (#E11D48) warning muscle highlight"
    prompt = f"{STYLE_BASE} Framing: {aspect}. Camera: {angle}. Accent cue: {cue_color}. Scene subject: {action}."
    return prompt, seed, sig


def _try_gemini_image(prompt: str, refs: list, out_path: str) -> bool:
    keys = _split_keys("GEMINI_KEYS")
    if not keys:
        return False

    models = [
        "gemini-2.5-flash-image",
        "gemini-2.0-flash-exp-image-generation",
    ]
    for model in models:
        for key in keys:
            try:
                parts = [{"text": ("Match the exact ink linework, monochrome shading, and crimson highlight style of the attached reference image(s). " if refs else "") + prompt}]
                for r in refs:
                    parts.append({"inlineData": r})
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                payload = {
                    "contents": [{"parts": parts}],
                    "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
                }
                resp = requests.post(url, json=payload, timeout=75)
                if resp.status_code != 200:
                    continue
                data = resp.json()
                for cand in data.get("candidates", []):
                    for part in cand.get("content", {}).get("parts", []):
                        inline = part.get("inlineData") or part.get("inline_data")
                        if inline and inline.get("data"):
                            raw = base64.b64decode(inline["data"])
                            with Image.open(io.BytesIO(raw)) as im:
                                im.convert("RGB").save(out_path, "PNG")
                            return True
            except Exception as exc:
                print(f"[img] Gemini {model} failed: {exc}")
    return False


def _try_pollinations_flux(prompt: str, seed: int, orientation: str, out_path: str) -> bool:
    w, h = (768, 1024) if orientation == "vertical" else (1024, 576)
    encoded = urllib.parse.quote(prompt[:900], safe="")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={w}&height={h}&seed={seed}&nologo=true&model=flux"
    try:
        r = requests.get(url, timeout=60, headers={"User-Agent": "yt-manga-studio/1.0"})
        if r.status_code != 200 or len(r.content) < 8000:
            return False
        with Image.open(io.BytesIO(r.content)) as im:
            im.convert("RGB").save(out_path, "PNG")
        return True
    except Exception as exc:
        print(f"[img] Free Flux fallback skipped: {exc}")
        return False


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
    """Return relative public asset path (e.g., 'assets/gen_abc123.png') for a fresh unique panel."""
    use_ai = bool(assets_cfg.get("generate_new_images", True))
    use_free = bool(assets_cfg.get("free_image_fallback", True))

    hist = {"used_hashes": [], "generated": []}
    if os.path.isfile(history_path):
        try:
            with open(history_path, encoding="utf-8") as f:
                hist = json.load(f)
        except Exception:
            pass
    used_set = set(hist.get("used_hashes", []))

    if not use_ai:
        return fallback_panel

    refs = _load_style_examples(root)
    prompt, seed, sig = _build_unique_prompt(scene, topic_title, orientation, used_set, scene_idx)
    out_name = f"gen_s{scene_idx}_{sig}.png"
    out_abs = os.path.join(pub_assets_dir, out_name)

    ok = False
    source = "none"
    if _try_gemini_image(prompt, refs, out_abs):
        ok, source = True, "gemini"
    elif use_free and _try_pollinations_flux(prompt, seed, orientation, out_abs):
        ok, source = True, "pollinations_flux"

    if ok:
        hist.setdefault("used_hashes", []).append(sig)
        hist.setdefault("generated", []).append({"hash": sig, "seed": seed, "source": source, "topic": topic_title, "scene": scene_idx})
        # Keep history compact
        hist["used_hashes"] = hist["used_hashes"][-500:]
        hist["generated"] = hist["generated"][-200:]
        os.makedirs(os.path.dirname(history_path), exist_ok=True)
        with open(history_path, "w", encoding="utf-8") as f:
            json.dump(hist, f, indent=2)
        print(f"[img] Generated unique panel ({source}) -> {out_name} (refs={len(refs)})")
        return f"assets/{out_name}"

    print(f"[img] Scene {scene_idx}: AI image unavailable, using clean asset fallback -> {fallback_panel}")
    return fallback_panel
