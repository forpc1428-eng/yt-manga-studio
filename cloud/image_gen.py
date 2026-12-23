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
    "(1) Hair: EXTRA CURLY AND VERY WAVY thick voluminous white-grey anime hair with abundant tight spirals and heavy curly bangs. "
    "(2) Eyes: COMPLETELY HIDDEN inside thick curly bangs AND a bold crosshatched solid pitch-black ink shadow across the upper face (ZERO visible eyes, ZERO pupils). "
    "(3) Body: well-built dense muscular athletic shirtless young man (balanced aesthetic fighter physique matching ref_00_bulky_master.jpg — moderately broad rounded shoulders, firm sloping traps, strong neck, solid full square pecs, wide V-taper lats, sculpted athletic arms & forearms, clearly defined 6-pack abs & serratus, tight waist — athletic and dense, NOT skinny and NOT overly huge bodybuilder), bold variable-weight black ink outlines & crisp parallel hatching, CLEAN DRY MATTE WHITE SKIN (ZERO sweat drops, ZERO water droplets). "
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
    keys = split_keys("GEMINI_IMG_KEYS", "GEMINI_KEYS", "GEMINI_API_KEY")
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
                    print(f"[img] gemini/{model} k{ki+1} HTTP {resp.status_code}: {resp.text[:140]}")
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


# Curated Chest_Simplified_30s-identical transparent manga poses + NEW 2K balanced athletic pack + pixel-locked *_red.png pairs!
CHAR_LIBRARY_BEATS = {
    # --- NEW 2K BALANCED ATHLETIC-MUSCULAR FLAGSHIP PACK (PREFERRED!) ---
    "ath_hero": {
        "panel": "char_pack/ath_chest_hero_stance.png",
        "panelHighlight": "char_pack/ath_chest_hero_stance_red.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 30, "featherEdge": True,
    },
    "ath_side_chest": {
        "panel": "char_pack/ath_side_chest_flex.png",
        "panelHighlight": "char_pack/ath_side_chest_flex_red.png",
        "scale": 0.88, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 30, "featherEdge": True,
    },
    "ath_front_bicep": {
        "panel": "char_pack/ath_front_double_bicep.png",
        "panelHighlight": "char_pack/ath_front_double_bicep_red.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 28, "featherEdge": True,
    },
    "ath_rear_bicep": {
        "panel": "char_pack/ath_rear_double_bicep.png",
        "panelHighlight": "char_pack/ath_rear_double_bicep_red.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 28, "featherEdge": True,
    },
    "ath_most_muscular": {
        "panel": "char_pack/ath_chest_most_muscular.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 28, "featherEdge": True,
    },
    "ath2_pushup": {
        "panel": "char_pack/ath2_pushup_top.png",
        "panelAlt": "char_pack/ath2_pushup_bottom.png",
        "repSec": 2.2,
        "repDropPx": 18,
        "moveDir": "down",
        "scale": 0.95, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24,
        "arrows": [{"fromX": 78, "fromY": 28, "toX": 62, "toY": 44, "rotate": 0, "size": 120, "x": 62, "y": 44, "bob": True}],
        "elements": [{"file": "elements/angle_45_good.png", "x": 22, "y": 28, "size": 175, "delay": 0.25}],
    },
    "ath2_pushup_bottom": {
        "panel": "char_pack/ath2_pushup_bottom.png",
        "scale": 0.92, "zoomFrom": 0.96, "zoomTo": 1.04, "yOffset": 20,
    },
    "ath3_wide_pushup": {
        "panel": "char_pack/ath3_wide_pushup_top.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22,
    },
    "ath3_archer_pushup": {
        "panel": "char_pack/ath3_archer_pushup_left.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22,
    },
    "ath3_decline_pushup": {
        "panel": "char_pack/ath3_decline_pushup_top.png",
        "scale": 0.95, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24,
    },
    "ath3_one_arm_pushup": {
        "panel": "char_pack/ath3_one_arm_pushup.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22,
    },
    "ath2_diamond_pushup": {
        "panel": "char_pack/ath2_diamond_pushup_top.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22,
    },
    "ath2_chest_dip": {
        "panel": "char_pack/ath2_chest_dip_bottom.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
    },
    "ath2_pullup": {
        "panel": "char_pack/ath2_pullup_deadhang.png",
        "panelAlt": "char_pack/ath2_pullup_top.png",
        "repSec": 2.4,
        "repDropPx": -20,
        "moveDir": "up",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 20, "featherEdge": True,
        "arrows": [
            {"fromX": 18, "fromY": 38, "toX": 26, "toY": 52, "x": 26, "y": 52, "rotate": 0, "size": 100, "bob": True},
            {"fromX": 82, "fromY": 38, "toX": 74, "toY": 52, "x": 74, "y": 52, "rotate": 0, "size": 100, "bob": True},
        ],
    },
    "ath2_rear_lat_spread": {
        "panel": "char_pack/ath2_rear_lat_spread.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "ath2_ohp": {
        "panel": "char_pack/ath2_ohp_barbell_top.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
    },
    "ath2_lateral_raise": {
        "panel": "char_pack/ath2_lateral_raise_peak.png",
        "panelHighlight": "char_pack/ath2_lateral_raise_peak_red.png",
        "moveDir": "push",
        "scale": 0.96, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 20, "featherEdge": True,
        "arrows": [
            {"fromX": 26, "fromY": 33, "toX": 12, "toY": 33, "x": 12, "y": 33, "rotate": 0, "size": 100, "bob": True},
            {"fromX": 74, "fromY": 33, "toX": 88, "toY": 33, "x": 88, "y": 33, "rotate": 0, "size": 100, "bob": True},
        ],
    },
    "ath2_bicep_curl": {
        "panel": "char_pack/ath2_bicep_curl_peak.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "ath2_side_tricep": {
        "panel": "char_pack/ath2_side_tricep_flex.png",
        "panelHighlight": "char_pack/ath2_side_tricep_flex_red.png",
        "moveDir": "push",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 26, "featherEdge": True,
        "arrows": [{"fromX": 80, "fromY": 38, "toX": 66, "toY": 40, "x": 66, "y": 40, "rotate": 0, "size": 100, "bob": True}],
    },
    "ath2_deadlift": {
        "panel": "char_pack/ath2_deadlift_lockout.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "ath2_row": {
        "panel": "char_pack/ath2_bent_over_row_pull.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "ath2_squat": {
        "panel": "char_pack/ath2_deep_squat.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "ath2_split_squat": {
        "panel": "char_pack/ath2_bulgarian_split_squat.png",
        "panelHighlight": "char_pack/ath2_bulgarian_split_squat_red.png",
        "moveDir": "down",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
        "arrows": [{"fromX": 22, "fromY": 48, "toX": 30, "toY": 59, "x": 30, "y": 59, "rotate": 0, "size": 100, "bob": True}],
    },
    "ath2_plank": {
        "panel": "char_pack/ath2_plank_rigid.png",
        "panelHighlight": "char_pack/ath2_plank_rigid_red.png",
        "moveDir": "push",
        "scale": 0.95, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22,
    },
    "ath2_leg_raise": {
        "panel": "char_pack/ath2_hanging_leg_raise.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 18, "featherEdge": True,
    },
    "ath2_handstand": {
        "panel": "char_pack/ath2_handstand_hold.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 18, "featherEdge": True,
    },
    "ath2_l_sit": {
        "panel": "char_pack/ath2_l_sit_parallette.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
    },
    "ath2_incline_db": {
        "panel": "char_pack/ath2_incline_db_press_top.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
    },
    "ath2_cable_fly": {
        "panel": "char_pack/ath2_cable_fly_squeeze.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "ath2_arms_crossed": {
        "panel": "char_pack/ath2_arms_crossed_stoic.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 30, "featherEdge": True,
    },
    "ath2_boxing_guard": {
        "panel": "char_pack/ath2_boxing_guard.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "ath2_boxing_jab": {
        "panel": "char_pack/ath2_boxing_jab.png",
        "moveDir": "left",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.09, "yOffset": 24, "featherEdge": True,
        "arrows": [{"fromX": 44, "fromY": 38, "toX": 14, "toY": 38, "x": 14, "y": 38, "rotate": 0, "size": 120, "bob": True}],
        "elements": [{"file": "elements/speed_lines_burst.png", "x": 45, "y": 42, "size": 980, "delay": 0.0, "behind": True, "spin": 18}],
    },
    "ath2_boxing_uppercut": {
        "panel": "char_pack/ath2_boxing_uppercut.png",
        "moveDir": "up",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.09, "yOffset": 24, "featherEdge": True,
        "arrows": [{"x": 76, "y": 34, "rotate": 0, "size": 180, "bob": True, "kind": "curved_up"}],
        "elements": [{"file": "elements/speed_lines_burst.png", "x": 52, "y": 42, "size": 980, "delay": 0.0, "behind": True, "spin": -20}],
    },
    # --- NEW 18 APPROVED 2K POSES (ath4_* — 0 credits Flow PRO) ---
    "ath4_pushup_flared_bad": {
        "panel": "char_pack/ath4_pushup_flared_bad.png",
        "moveDir": "push",
        "scale": 0.95, "zoomFrom": 1.02, "zoomTo": 1.10, "yOffset": 24,
        "elements": [
            {"file": "elements/angle_90_bad.png", "x": 20, "y": 28, "size": 185, "delay": 0.15},
            {"file": "elements/x_mark_red.png", "x": 82, "y": 26, "size": 135, "delay": 0.30},
        ],
    },
    "ath4_muscle_up_top": {
        "panel": "char_pack/ath4_muscle_up_top.png",
        "moveDir": "up",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.09, "yOffset": 20, "featherEdge": True,
        "arrows": [{"x": 24, "y": 36, "rotate": 0, "size": 170, "bob": True, "kind": "curved_up"}],
        "elements": [{"file": "elements/speed_lines_burst.png", "x": 50, "y": 40, "size": 960, "delay": 0.0, "behind": True, "spin": 16}],
    },
    "ath4_front_lever_hold": {
        "panel": "char_pack/ath4_front_lever_hold.png",
        "moveDir": "push",
        "scale": 0.95, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 20,
        "elements": [{"file": "elements/speed_lines_burst.png", "x": 50, "y": 44, "size": 940, "delay": 0.0, "behind": True, "spin": -10}],
    },
    "ath4_boxing_slip_low": {
        "panel": "char_pack/ath4_boxing_slip_low.png",
        "moveDir": "down",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 24, "featherEdge": True,
        "arrows": [{"x": 24, "y": 32, "rotate": 0, "size": 165, "bob": True, "kind": "curved_down"}],
    },
    "ath4_boxing_hook_left": {
        "panel": "char_pack/ath4_boxing_hook_left.png",
        "moveDir": "left",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.09, "yOffset": 24, "featherEdge": True,
        "arrows": [{"fromX": 62, "fromY": 38, "toX": 22, "toY": 34, "x": 22, "y": 34, "rotate": 0, "size": 120, "bob": True}],
        "elements": [{"file": "elements/speed_lines_burst.png", "x": 46, "y": 42, "size": 980, "delay": 0.0, "behind": True, "spin": 20}],
    },
    "ath4_boxing_cross_right": {
        "panel": "char_pack/ath4_boxing_cross_right.png",
        "moveDir": "right",
        "scale": 0.95, "zoomFrom": 1.0, "zoomTo": 1.09, "yOffset": 24, "featherEdge": True,
        "arrows": [{"fromX": 46, "fromY": 36, "toX": 88, "toY": 36, "x": 88, "y": 36, "rotate": 0, "size": 120, "bob": True}],
        "elements": [{"file": "elements/speed_lines_burst.png", "x": 54, "y": 42, "size": 980, "delay": 0.0, "behind": True, "spin": -18}],
    },
    "ath4_jump_rope_barefoot": {
        "panel": "char_pack/ath4_jump_rope_barefoot.png",
        "moveDir": "up",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 20, "featherEdge": True,
    },
    "ath4_pike_pushup_v": {
        "panel": "char_pack/ath4_pike_pushup_v.png",
        "moveDir": "down",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 22,
        "arrows": [{"x": 24, "y": 32, "rotate": 0, "size": 160, "bob": True, "kind": "curved_down"}],
    },
    "ath4_face_pull_rope": {
        "panel": "char_pack/ath4_face_pull_rope.png",
        "moveDir": "pull",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
        "arrows": [
            {"fromX": 18, "fromY": 32, "toX": 34, "toY": 32, "x": 34, "y": 32, "rotate": 0, "size": 100, "bob": True},
            {"fromX": 82, "fromY": 32, "toX": 66, "toY": 32, "x": 66, "y": 32, "rotate": 0, "size": 100, "bob": True},
        ],
    },
    "ath4_dead_hang_decompress": {
        "panel": "char_pack/ath4_dead_hang_decompress.png",
        "moveDir": "down",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 18, "featherEdge": True,
        "arrows": [{"fromX": 50, "fromY": 34, "toX": 50, "toY": 52, "x": 50, "y": 52, "rotate": 0, "size": 100, "bob": True}],
    },
    "ath4_towel_pullup": {
        "panel": "char_pack/ath4_towel_pullup.png",
        "moveDir": "up",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 18, "featherEdge": True,
    },
    "ath4_pistol_squat_left": {
        "panel": "char_pack/ath4_pistol_squat_left.png",
        "moveDir": "down",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
    },
    "ath4_rdl_hinge": {
        "panel": "char_pack/ath4_rdl_hinge.png",
        "moveDir": "down",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
        "arrows": [{"x": 76, "y": 38, "rotate": 0, "size": 160, "bob": True, "kind": "curved_down"}],
    },
    "ath4_calf_raise_peak": {
        "panel": "char_pack/ath4_calf_raise_peak.png",
        "moveDir": "up",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
    },
    "ath4_dragon_flag_hold": {
        "panel": "char_pack/ath4_dragon_flag_hold.png",
        "moveDir": "push",
        "scale": 0.95, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 22,
        "elements": [{"file": "elements/speed_lines_burst.png", "x": 50, "y": 46, "size": 900, "delay": 0.0, "behind": True, "spin": 12}],
    },
    "ath4_slumped_posture_before": {
        "panel": "char_pack/ath4_slumped_posture_before.png",
        "moveDir": "push",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 26, "featherEdge": True,
        "elements": [{"file": "elements/x_mark_red.png", "x": 78, "y": 28, "size": 130, "delay": 0.25}],
    },
    "ath4_chinup_underhand_top": {
        "panel": "char_pack/ath4_chinup_underhand_top.png",
        "moveDir": "up",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 18, "featherEdge": True,
    },
    "ath4_mirror_reflection_dark": {
        "panel": "char_pack/ath4_mirror_reflection_dark.png",
        "moveDir": "push",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
    },
    # --- NEW 8 EMOTIONAL STORY POSES (ath5_* — Director's Cut v5) ---
    "ath5_weak_skinny_slump": {
        "panel": "char_pack/ath5_weak_skinny_slump.png",
        "moveDir": "down",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 24, "featherEdge": True,
    },
    "ath5_seated_exhausted": {
        "panel": "char_pack/ath5_seated_exhausted.png",
        "moveDir": "push",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 26, "featherEdge": True,
    },
    "ath5_reaching_up_bar": {
        "panel": "char_pack/ath5_reaching_up_bar.png",
        "moveDir": "up",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 20, "featherEdge": True,
    },
    "ath5_fist_wrap_ready": {
        "panel": "char_pack/ath5_fist_wrap_ready.png",
        "moveDir": "push",
        "scale": 0.95, "zoomFrom": 1.02, "zoomTo": 1.10, "yOffset": 26, "featherEdge": True,
    },
    "ath5_eyes_shadow_closeup": {
        "panel": "char_pack/ath5_eyes_shadow_closeup.png",
        "moveDir": "push",
        "scale": 0.98, "zoomFrom": 1.02, "zoomTo": 1.12, "yOffset": 28, "featherEdge": True,
    },
    "ath5_exhausted_collapse": {
        "panel": "char_pack/ath5_exhausted_collapse.png",
        "moveDir": "down",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 26, "featherEdge": True,
    },
    "ath5_shadow_walk_back": {
        "panel": "char_pack/ath5_shadow_walk_back.png",
        "moveDir": "pull",
        "scale": 0.90, "zoomFrom": 1.08, "zoomTo": 0.99, "yOffset": 24, "featherEdge": True,
    },
    "ath5_towel_neck_calm": {
        "panel": "char_pack/ath5_towel_neck_calm.png",
        "moveDir": "push",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    # --- CLASSIC CURATED PACK (secondary variety & fallbacks) ---
    "hook_chest": {
        "panel": "char_pack/fatty_chest.png",
        "panelAlt": "char_pack/muscular_chest.png",
        "midSwap": True,
        "scale": 0.96, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 40, "featherEdge": True,
    },
    "mirror": {
        "panel": "char_pack/dream_mirror.png",
        "scale": 0.96, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 20, "featherEdge": True,
    },
    "coach": {
        "panel": "char_pack/coach_finger.png",
        "scale": 0.88, "zoomFrom": 1.02, "zoomTo": 1.09, "yOffset": 30, "featherEdge": True,
    },
    "pushup_front": {
        "panel": "char_pack/pushup_front_up.png",
        "panelAlt": "char_pack/pushup_front_down.png",
        "repSec": 2.2,
        "scale": 0.98, "zoomFrom": 1.02, "zoomTo": 1.07, "yOffset": 20,
        "arrows": [
            {"x": 32, "y": 58, "rotate": 18, "size": 125, "bob": True},
            {"x": 64, "y": 42, "rotate": 150, "size": 125, "bob": True},
        ],
    },
    "pushup_side": {
        "panel": "char_pack/pushup_side_up.png",
        "panelAlt": "char_pack/pushup_side_down.png",
        "repSec": 2.6,
        "scale": 0.96, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 30,
        "arrows": [{"x": 25, "y": 69, "rotate": -90, "size": 115, "bob": True}],
    },
    "incline": {
        "panel": "char_pack/incline_down.png",
        "panelAlt": "char_pack/incline_up.png",
        "repSec": 1.6,
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 20,
        "arrows": [{"x": 35, "y": 24, "rotate": -90, "size": 130, "bob": True}],
    },
    "cable": {
        "panel": "char_pack/cable_start.png",
        "panelAlt": "char_pack/cable_end.png",
        "repSec": 1.6,
        "scale": 0.98, "zoomFrom": 1.02, "zoomTo": 1.09, "yOffset": 10,
        "arrows": [
            {"x": 22, "y": 46, "rotate": 0, "size": 135, "bob": True},
            {"x": 69, "y": 45, "rotate": 180, "size": 135, "bob": True},
        ],
    },
    "hero": {
        "panel": "char_pack/muscular_chest.png",
        "panelHighlight": "char_pack/muscular_chest_red.png",
        "scale": 0.98, "zoomFrom": 1.0, "zoomTo": 1.08, "yOffset": 30, "featherEdge": True,
    },
    "hero_full": {
        "panel": "char_pack/day90_hero.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 20, "featherEdge": True,
    },
    "day1": {
        "panel": "char_pack/day1_exhausted.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 25, "featherEdge": True,
    },
    "decline": {
        "panel": "char_pack/decline_pushup.png",
        "scale": 0.96, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 20,
        "arrows": [{"x": 28, "y": 64, "rotate": -90, "size": 115, "bob": True}],
    },
    "recovery": {
        "panel": "char_pack/recovery_hourglass.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 20, "featherEdge": True,
    },
    "back_lats": {
        "panel": "char_pack/back_lats.png",
        "panelHighlight": "char_pack/back_lats_red.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 18, "featherEdge": True,
    },
    "delts_front": {
        "panel": "char_pack/delts_front.png",
        "panelHighlight": "char_pack/delts_front_red.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 18, "featherEdge": True,
    },
    "core": {
        "panel": "char_pack/flex_core.png",
        "panelHighlight": "char_pack/flex_core_red.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 25, "featherEdge": True,
    },
    "fatigue": {
        "panel": "char_pack/fatigue.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 25, "featherEdge": True,
    },
    "point": {
        "panel": "char_pack/you_point.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 25, "featherEdge": True,
    },
    "boxing_guard": {
        "panel": "char_pack/boxing_guard.png",
        "panelAlt": "char_pack/boxing_slip.png",
        "repSec": 1.6,
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 18, "featherEdge": True,
    },
    "boxing_jab": {
        "panel": "char_pack/boxing_jab.png",
        "scale": 0.98, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 20, "featherEdge": True,
        "arrows": [{"x": 14, "y": 32, "rotate": 180, "size": 125, "bob": True}],
    },
    "hero_front": {
        "panel": "char_pack/hero_front.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 24, "featherEdge": True,
    },
    "skinny_front": {
        "panel": "char_pack/skinny_front.png",
        "panelAlt": "char_pack/hero_front.png",
        "midSwap": True,
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 24, "featherEdge": True,
    },
    "skinny_side": {
        "panel": "char_pack/skinny_side.png",
        "scale": 0.90, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 24, "featherEdge": True,
    },
    "chill": {
        "panel": "char_pack/chill.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 22, "featherEdge": True,
    },
    "reasoning": {
        "panel": "char_pack/reasoning.png",
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.06, "yOffset": 22, "featherEdge": True,
    },
    "mirror_alt": {
        "panel": "char_pack/mirror.png",
        "scale": 0.94, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 20, "featherEdge": True,
    },
    "boxing_slip": {
        "panel": "char_pack/boxing_slip.png",
        "panelAlt": "char_pack/boxing_guard.png",
        "repSec": 1.4,
        "scale": 0.92, "zoomFrom": 1.0, "zoomTo": 1.07, "yOffset": 22, "featherEdge": True,
        "arrows": [{"x": 38, "y": 22, "rotate": 90, "size": 115, "bob": True}],
    },
}

DEFAULT_BEAT_SEQUENCE = ["ath_hero", "ath2_pushup", "ath_side_chest", "ath2_pullup", "ath_front_bicep", "ath_rear_bicep", "ath2_chest_dip", "ath2_arms_crossed"]
ALT_HOOKS = ["ath_hero", "ath_most_muscular", "ath_side_chest", "ath2_boxing_guard", "ath_front_bicep", "ath_rear_bicep"]
ALT_OUTROS = ["ath2_arms_crossed", "ath_hero", "ath_rear_bicep", "ath2_rear_lat_spread", "ath_most_muscular"]


def pick_curated_beat(scene: dict, scene_idx: int, total_scenes: int, available: set[str], used_keys: list[str], topic_seed: int = 0) -> dict:
    """Pick the EXACT matching transparent manga pose for the spoken line (NEVER show push-up/chest during boxing/legs/back!)."""
    tpl_exact = (scene.get("template") or "").strip().lower()
    nar = (scene.get("narration") or "").lower()
    lbl = (scene.get("label") or "").lower()
    pr = (scene.get("imagePrompt") or "").lower()
    text = f"{tpl_exact} {pr} {nar} {lbl}".strip()

    # 1. STRICT RULE: If the script explicitly assigned a valid template pose, ALWAYS lock to it FIRST!
    #    (Stops stray words like "push off your back foot" or "elbow" from hijacking boxing/back/leg shots!)
    exact_hit = None
    if tpl_exact in CHAR_LIBRARY_BEATS and CHAR_LIBRARY_BEATS[tpl_exact]["panel"] in available:
        exact_hit = tpl_exact

    # 2. Build domain-aware candidate list (strictly honoring boxing / legs / core / back / shoulders / chest)
    is_boxing_scene = any(k in text for k in ("boxing", "jab", "uppercut", "hook", "sparring", "punch", "slip", "guard", "shadowbox"))
    is_leg_scene = any(k in text for k in ("split squat", "squat", "quad", "glute", "hamstring", "calf", "calves", "leg day", "leg workout"))
    is_core_scene = any(k in text for k in ("l-sit", "l sit", "leg raise", "plank", "hollow body", "six-pack", "crunch", "abs "))
    is_back_scene = any(k in text for k in ("pull-up", "pullup", "lat ", "lats", "v-taper", "vtaper", "dead hang", "barbell row", "row ", "chin-up"))
    is_delt_scene = any(k in text for k in ("lateral raise", "side delt", "rear delt", "overhead press", "pike push", "capped", "3d delt"))

    candidates = []
    if exact_hit:
        candidates.append(exact_hit)

    if is_boxing_scene:
        if any(k in text for k in ("uppercut", "hook")):
            candidates.extend(["ath2_boxing_uppercut", "ath2_boxing_jab", "ath2_boxing_guard", "boxing_slip", "boxing_jab", "boxing_guard"])
        elif any(k in text for k in ("jab", "cross", "punch", "strike", "launch")):
            candidates.extend(["ath2_boxing_jab", "ath2_boxing_uppercut", "ath2_boxing_guard", "boxing_jab", "boxing_slip", "boxing_guard"])
        else:
            candidates.extend(["ath2_boxing_guard", "boxing_slip", "ath2_boxing_jab", "ath2_boxing_uppercut", "boxing_guard"])
    elif is_leg_scene:
        if "split" in text or "single-leg" in text or "lunge" in text:
            candidates.extend(["ath2_split_squat", "ath2_squat", "ath2_deadlift", "ath2_arms_crossed"])
        else:
            candidates.extend(["ath2_squat", "ath2_split_squat", "ath2_deadlift", "ath2_arms_crossed"])
    elif is_core_scene:
        if "l-sit" in text or "l sit" in text:
            candidates.extend(["ath2_l_sit", "ath2_leg_raise", "ath2_plank", "core"])
        elif "leg raise" in text or "hanging" in text:
            candidates.extend(["ath2_leg_raise", "ath2_l_sit", "ath2_plank", "core"])
        else:
            candidates.extend(["ath2_plank", "ath2_l_sit", "ath2_leg_raise", "core"])
    elif is_back_scene:
        if "row" in text:
            candidates.extend(["ath2_row", "ath2_rear_lat_spread", "ath_rear_bicep", "ath2_pullup", "back_lats"])
        elif "spread" in text or "wing" in text or "v-taper" in text:
            candidates.extend(["ath2_rear_lat_spread", "ath_rear_bicep", "ath2_pullup", "ath2_row", "back_lats"])
        else:
            candidates.extend(["ath2_pullup", "ath_rear_bicep", "ath2_rear_lat_spread", "ath2_row", "back_lats"])
    elif is_delt_scene:
        if "overhead" in text or "vertical" in text:
            candidates.extend(["ath2_ohp", "ath2_lateral_raise", "ath2_handstand", "delts_front"])
        else:
            candidates.extend(["ath2_lateral_raise", "ath2_ohp", "delts_front", "ath_hero"])
    elif scene_idx == 0 and not exact_hit:
        start_i = topic_seed % len(ALT_HOOKS)
        candidates.extend(ALT_HOOKS[start_i:] + ALT_HOOKS[:start_i])
    elif scene_idx == total_scenes - 1 and not exact_hit:
        end_i = topic_seed % len(ALT_OUTROS)
        candidates.extend(ALT_OUTROS[end_i:] + ALT_OUTROS[:end_i])
    else:
        if any(k in text for k in ("handstand", "upside")):
            candidates.extend(["ath2_handstand", "ath2_ohp", "ath2_l_sit"])
        elif "deadlift" in text or "hinge" in text:
            candidates.extend(["ath2_deadlift", "ath2_row", "ath2_squat"])
        elif "bicep" in text or "curl" in text:
            candidates.extend(["ath_front_bicep", "ath2_bicep_curl", "ath2_pullup"])
        elif "tricep" in text:
            candidates.extend(["ath2_side_tricep", "ath2_diamond_pushup", "ath2_chest_dip"])
        elif "one-arm" in text or "single-arm" in text:
            candidates.extend(["ath3_one_arm_pushup", "ath3_archer_pushup", "ath2_diamond_pushup"])
        elif "archer" in text:
            candidates.extend(["ath3_archer_pushup", "ath3_one_arm_pushup", "ath3_wide_pushup"])
        elif "decline" in text or "elevate" in text or "upper chest" in text:
            candidates.extend(["ath3_decline_pushup", "ath2_incline_db", "ath_side_chest"])
        elif "diamond" in text:
            candidates.extend(["ath2_diamond_pushup", "ath2_side_tricep", "ath2_pushup"])
        elif "dip" in text:
            candidates.extend(["ath2_chest_dip", "ath2_diamond_pushup", "ath_hero"])
        elif "fly" in text or "squeeze" in text:
            candidates.extend(["ath2_cable_fly", "ath_hero", "ath_side_chest"])
        elif "wide" in text and "push" in text:
            candidates.extend(["ath3_wide_pushup", "ath2_pushup", "ath_hero"])
        elif "push-up" in text or "pushup" in text:
            candidates.extend(["ath2_pushup", "ath2_pushup_bottom", "ath3_wide_pushup", "ath_side_chest"])
        elif any(k in text for k in ("chest", "pec", "sternum")):
            candidates.extend(["ath_hero", "ath_side_chest", "ath_most_muscular", "ath2_chest_dip"])
        elif any(k in text for k in ("mirror", "flat", "month", "reflection", "skinny")):
            candidates.extend(["mirror", "mirror_alt", "skinny_front", "day1", "fatigue"])
        elif any(k in text for k in ("discipline", "consistency", "mindset", "motivation", "minimum", "tomorrow")):
            candidates.extend(["ath2_arms_crossed", "ath_hero", "ath_rear_bicep"])
        else:
            seq_key = DEFAULT_BEAT_SEQUENCE[(scene_idx + topic_seed) % len(DEFAULT_BEAT_SEQUENCE)]
            candidates.extend([seq_key] + DEFAULT_BEAT_SEQUENCE)

    # Deduplicate candidate order preserving priority
    seen_c = set()
    ordered = []
    for k in candidates:
        if k not in seen_c and k in CHAR_LIBRARY_BEATS:
            seen_c.add(k)
            ordered.append(k)

    # ALWAYS honor exact_hit straight away (even if seen recently inside a focused single-exercise Short!)
    chosen_key = None
    if exact_hit:
        chosen_key = exact_hit
    else:
        for k in ordered:
            spec = CHAR_LIBRARY_BEATS[k]
            if spec["panel"] in available and k not in used_keys[-2:]:
                chosen_key = k
                break
        if not chosen_key:
            for k in ordered:
                if CHAR_LIBRARY_BEATS[k]["panel"] in available:
                    chosen_key = k
                    break
    if not chosen_key:
        for k in list(CHAR_LIBRARY_BEATS.keys()):
            if CHAR_LIBRARY_BEATS[k]["panel"] in available:
                chosen_key = k
                break
    if not chosen_key:
        return {}

    used_keys.append(chosen_key)
    spec = dict(CHAR_LIBRARY_BEATS[chosen_key])
    spec.pop("circle", None)  # Red dashed circle permanently banned!
    if spec.get("panelAlt") and spec["panelAlt"] not in available:
        spec.pop("panelAlt", None)
    if spec.get("panelHighlight") and spec["panelHighlight"] not in available:
        spec.pop("panelHighlight", None)
    if not spec.get("panelHighlight"):
        auto_red = spec["panel"].replace(".png", "_red.png")
        if auto_red in available:
            spec["panelHighlight"] = auto_red
    return spec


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
    char_pack: list[str] | None = None,
    used_char_keys: list[str] | None = None,
    total_scenes: int = 6,
) -> dict:
    """Return a rich scene visual dict matching Chest_Simplified_30s.mp4 quality (NEVER random anime girls or stick SVGs)."""
    available = set(char_pack or [])
    used_keys = used_char_keys if used_char_keys is not None else []
    topic_seed = int(hashlib.sha256(topic_title.encode("utf-8")).hexdigest()[:6], 16)
    curated = pick_curated_beat(scene, scene_idx, total_scenes, available, used_keys, topic_seed=topic_seed) if available else {}

    if not bool(assets_cfg.get("generate_new_images", True)):
        return curated or {"panel": fallback_panel}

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
    # Only use Pollinations if explicitly opted in (disabled by default — fails character lock)
    if not source and bool(assets_cfg.get("free_image_fallback", False)):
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

        # Auto-backup every newly generated AI PNG straight to Google Drive (Manga_Studio_Outputs/Generated_Images/)
        drive_img_link = ""
        if bool(assets_cfg.get("save_generated_images_to_drive", True)):
            try:
                from drive_uploader import backup_to_drive
                img_res = backup_to_drive(out_abs, folder_name="Manga_Studio_Outputs", subfolder="02_Characters/06_AI_Generated_New", mime_type="image/png")
                if isinstance(img_res, dict) and img_res.get("webViewLink"):
                    drive_img_link = img_res["webViewLink"]
                    print(f"[img] Backed up new AI image to Drive -> {drive_img_link}")
            except Exception as exc:
                print(f"[img] Drive image backup skipped safely: {exc}")

        out_obj = {
            "panel": f"assets/{out_name}",
            "scale": 0.96,
            "zoomFrom": 1.0,
            "zoomTo": 1.07,
            "yOffset": 24,
            "featherEdge": True,
        }
        if drive_img_link:
            out_obj["driveImageLink"] = drive_img_link
        return out_obj

    if curated:
        print(f"[img] Scene {scene_idx}: Gemini quota/unavailable -> curated transparent manga pose: {curated['panel']}" + (f" <-> {curated['panelAlt']}" if curated.get("panelAlt") else ""))
        return curated

    print(f"[img] Scene {scene_idx}: using safe fallback -> {fallback_panel}")
    return {"panel": fallback_panel}
