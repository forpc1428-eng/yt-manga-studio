"""Self-healing multi-key AI router (Gemini primary, optional Groq/OpenRouter/OpenAI fallback)."""
import json
import os
import re
import requests


def _split_keys(env_name: str):
    raw = os.environ.get(env_name, "")
    return [k.strip() for k in re.split(r"[\n,;]+", raw) if k.strip()]


def _extract_json(text: str):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text)
    except Exception:
        s = text.find("{")
        e = text.rfind("}")
        if s != -1 and e > s:
            return json.loads(text[s : e + 1])
        raise


def call_gemini(prompt: str, key: str, model: str = "gemini-2.5-flash") -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
    }
    r = requests.post(url, json=payload, timeout=45)
    r.raise_for_status()
    data = r.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def call_openai_compat(prompt: str, key: str, base_url: str, model: str) -> str:
    r = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0.7,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=45,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def generate_json(prompt: str, gemini_model: str = "gemini-2.5-flash"):
    """Try configured API keys in failover order; return parsed dict or None."""
    providers = [
        ("GEMINI_KEYS", lambda k: call_gemini(prompt, k, gemini_model)),
        ("GROQ_KEYS", lambda k: call_openai_compat(prompt, k, "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile")),
        ("OPENROUTER_KEYS", lambda k: call_openai_compat(prompt, k, "https://openrouter.ai/api/v1", "google/gemini-2.5-flash")),
        ("OPENAI_KEYS", lambda k: call_openai_compat(prompt, k, "https://api.openai.com/v1", "gpt-4o-mini")),
    ]
    for env_name, fn in providers:
        for key in _split_keys(env_name):
            try:
                raw = fn(key)
                return _extract_json(raw)
            except Exception as exc:
                print(f"[router] {env_name} attempt failed: {exc}")
    return None


def probe_keys():
    """Quick live health check for test-models.yml."""
    results = {}
    for env_name, fn in [
        ("gemini", lambda k: call_gemini('Return {"ok":true}', k)),
        ("groq", lambda k: call_openai_compat('Return {"ok":true}', k, "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile")),
        ("openrouter", lambda k: call_openai_compat('Return {"ok":true}', k, "https://openrouter.ai/api/v1", "google/gemini-2.5-flash")),
        ("openai", lambda k: call_openai_compat('Return {"ok":true}', k, "https://api.openai.com/v1", "gpt-4o-mini")),
    ]:
        keys = _split_keys(f"{env_name.upper()}_KEYS")
        if not keys:
            results[env_name] = {"configured": False, "ok": False}
            continue
        ok = False
        err = ""
        for k in keys:
            try:
                fn(k)
                ok = True
                break
            except Exception as e:
                err = str(e)[:120]
        results[env_name] = {"configured": True, "count": len(keys), "ok": ok, "error": err if not ok else ""}
    return results
