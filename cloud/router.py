"""Self-healing multi-key AI text & image health router.

Features:
- Accepts multiple GEMINI_KEYS (comma/newline/semicolon separated) plus optional GROQ/OPENROUTER/OPENAI fallbacks
- Tracks live healthy models + per-model cooldowns (429 RESOURCE_EXHAUSTED / 503 UNAVAILABLE / 404 retired)
- Persists state cleanly to `state/model_health.json` so subsequent runs skip exhausted models instantly
- Zero crashes when a key hits quota: auto-rotates to next key, then next model, then next provider
"""
import json
import os
import re
import time
from datetime import datetime, timezone
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEALTH_PATH = os.path.join(ROOT, "state", "model_health.json")

DEFAULT_TEXT_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-flash-latest",
]

DEFAULT_IMAGE_MODELS = [
    "gemini-2.5-flash-image",
    "gemini-3.1-flash-image-preview",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image-preview",
    "nano-banana-pro-preview",
]

COOLDOWN_429_SEC = 1800   # 30 min cooldown on quota hit
COOLDOWN_503_SEC = 300    # 5 min cooldown on capacity hit
COOLDOWN_404_SEC = 86400  # 24 h cooldown on retired model


def split_keys(*env_names: str) -> list[str]:
    out = []
    for en in env_names:
        raw = os.environ.get(en, "")
        for item in re.split(r"[\s,;]+", raw):
            k = item.strip()
            if k and k not in out:
                out.append(k)
    return out


def load_health() -> dict:
    if os.path.isfile(HEALTH_PATH):
        try:
            with open(HEALTH_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "last_checked": None,
        "healthy_text_models": [],
        "healthy_image_models": [],
        "cooldowns": {},
        "providers": {},
    }


def save_health(data: dict) -> None:
    os.makedirs(os.path.dirname(HEALTH_PATH), exist_ok=True)
    with open(HEALTH_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def is_in_cooldown(health: dict, key_id: str) -> bool:
    until = float(health.get("cooldowns", {}).get(key_id, 0) or 0)
    return time.time() < until


def mark_cooldown(health: dict, key_id: str, status_code: int, reason: str = "") -> None:
    dur = COOLDOWN_404_SEC if status_code == 404 else COOLDOWN_429_SEC if status_code == 429 else COOLDOWN_503_SEC
    health.setdefault("cooldowns", {})[key_id] = round(time.time() + dur, 1)
    print(f"[router] Cooldown {dur}s on {key_id} (HTTP {status_code}: {reason[:80]})")


def _extract_json(text: str):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text)
    except Exception:
        s, e = text.find("{"), text.rfind("}")
        if s != -1 and e > s:
            return json.loads(text[s : e + 1])
        raise


def call_gemini_text(prompt: str, key: str, model: str, timeout: int = 35) -> tuple[int, str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.65, "responseMimeType": "application/json"},
    }
    r = requests.post(url, json=payload, timeout=timeout)
    if r.status_code != 200:
        return r.status_code, r.text[:200]
    data = r.json()
    return 200, data["candidates"][0]["content"]["parts"][0]["text"]


def call_openai_compat(prompt: str, key: str, base_url: str, model: str, timeout: int = 35) -> tuple[int, str]:
    r = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0.65,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=timeout,
    )
    if r.status_code != 200:
        return r.status_code, r.text[:200]
    return 200, r.json()["choices"][0]["message"]["content"]


def ranked_text_models(health: dict, primary: str = "gemini-2.5-flash") -> list[str]:
    out = []
    for m in list(health.get("healthy_text_models") or []) + [primary] + DEFAULT_TEXT_MODELS:
        if m and m not in out:
            out.append(m)
    return out


def ranked_image_models(health: dict, extra: list[str] | None = None) -> list[str]:
    out = []
    for m in list(health.get("healthy_image_models") or []) + list(extra or []) + DEFAULT_IMAGE_MODELS:
        if m and m not in out:
            out.append(m)
    return out


def generate_json(prompt: str, gemini_model: str = "gemini-2.5-flash"):
    """Try every healthy Gemini key+model, auto-switch on 429/503/404, then fallback providers."""
    health = load_health()
    dirty = False

    gem_keys = split_keys("GEMINI_KEYS", "GEMINI_API_KEY")
    for model in ranked_text_models(health, gemini_model):
        for ki, key in enumerate(gem_keys):
            cid = f"gemini:{model}:k{ki}"
            if is_in_cooldown(health, cid):
                continue
            try:
                status, body = call_gemini_text(prompt, key, model)
                if status == 200:
                    parsed = _extract_json(body)
                    if model not in health.get("healthy_text_models", []):
                        health.setdefault("healthy_text_models", []).insert(0, model)
                        dirty = True
                    if dirty:
                        save_health(health)
                    print(f"[router] Script OK via gemini/{model} (key #{ki+1})")
                    return parsed
                if status in (404, 429, 503):
                    mark_cooldown(health, cid, status, body)
                    dirty = True
                else:
                    print(f"[router] gemini/{model} k{ki+1} HTTP {status}: {body[:100]}")
            except Exception as exc:
                print(f"[router] gemini/{model} k{ki+1} err: {str(exc)[:100]}")

    fallbacks = [
        ("groq", split_keys("GROQ_KEYS"), "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
        ("openrouter", split_keys("OPENROUTER_KEYS"), "https://openrouter.ai/api/v1", "google/gemini-2.5-flash"),
        ("openai", split_keys("OPENAI_KEYS"), "https://api.openai.com/v1", "gpt-4o-mini"),
    ]
    for pname, keys, base_url, model in fallbacks:
        for ki, key in enumerate(keys):
            cid = f"{pname}:{model}:k{ki}"
            if is_in_cooldown(health, cid):
                continue
            try:
                status, body = call_openai_compat(prompt, key, base_url, model)
                if status == 200:
                    if dirty:
                        save_health(health)
                    print(f"[router] Script OK via {pname}/{model} (key #{ki+1})")
                    return _extract_json(body)
                if status in (404, 429, 503):
                    mark_cooldown(health, cid, status, body)
                    dirty = True
            except Exception as exc:
                print(f"[router] {pname}/{model} err: {str(exc)[:100]}")

    if dirty:
        save_health(health)
    return None


def probe_all() -> dict:
    """Live healthcheck for both text and image Gemini models + optional fallback providers."""
    gem_keys = split_keys("GEMINI_KEYS", "GEMINI_API_KEY")
    health = {
        "last_checked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gemini_keys_count": len(gem_keys),
        "healthy_text_models": [],
        "healthy_image_models": [],
        "cooldowns": {},
        "providers": {},
        "model_details": [],
    }

    if gem_keys:
        # Probe text models
        for model in DEFAULT_TEXT_MODELS:
            ok, err, best_ms = False, "", None
            for ki, key in enumerate(gem_keys):
                t0 = time.monotonic()
                try:
                    st, body = call_gemini_text('Return {"ok":true}', key, model, timeout=15)
                    ms = int((time.monotonic() - t0) * 1000)
                    if st == 200:
                        ok, best_ms = True, ms
                        break
                    err = f"HTTP {st}"
                    if st in (404, 429, 503):
                        mark_cooldown(health, f"gemini:{model}:k{ki}", st, body)
                except Exception as exc:
                    err = str(exc)[:80]
            health["model_details"].append({"kind": "text", "model": model, "ok": ok, "ms": best_ms, "error": "" if ok else err})
            if ok:
                health["healthy_text_models"].append(model)

        # Lightly check image model availability (tiny 1-call metadata check via models list avoids burning image quota!)
        try:
            r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={gem_keys[0]}", timeout=15)
            if r.status_code == 200:
                names = {m.get("name", "").replace("models/", "") for m in r.json().get("models", [])}
                for im in DEFAULT_IMAGE_MODELS:
                    present = im in names
                    health["model_details"].append({"kind": "image", "model": im, "ok": present, "ms": None, "error": "" if present else "not listed"})
                    if present:
                        health["healthy_image_models"].append(im)
        except Exception as exc:
            print(f"[router] Image model list skipped: {exc}")

    # Optional fallback providers
    for pname, env_name, base_url, model in [
        ("groq", "GROQ_KEYS", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
        ("openrouter", "OPENROUTER_KEYS", "https://openrouter.ai/api/v1", "google/gemini-2.5-flash"),
        ("openai", "OPENAI_KEYS", "https://api.openai.com/v1", "gpt-4o-mini"),
    ]:
        keys = split_keys(env_name)
        if not keys:
            health["providers"][pname] = {"configured": False, "ok": False}
            continue
        ok, err = False, ""
        for k in keys:
            try:
                st, _ = call_openai_compat('Return {"ok":true}', k, base_url, model, timeout=15)
                if st == 200:
                    ok = True
                    break
                err = f"HTTP {st}"
            except Exception as exc:
                err = str(exc)[:80]
        health["providers"][pname] = {"configured": True, "count": len(keys), "ok": ok, "error": "" if ok else err}

    save_health(health)
    print(json.dumps(health, indent=2))
    return health


def probe_keys() -> dict:
    return probe_all()


if __name__ == "__main__":
    probe_all()
