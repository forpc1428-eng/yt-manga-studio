"""End-to-end cloud pipeline: Topic -> AI/Default Script -> Edge-TTS -> Asset Prep -> Remotion Render -> QA -> Optional YT/Drive."""
import argparse
import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import edge_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from image_gen import generate_unique_panel
from media_prep import prepare_public_assets
from qa_verify import verify_mp4
from router import generate_json
from uploader import upload_to_youtube
from drive_uploader import backup_to_drive


def load_json(rel_path: str, default):
    p = os.path.join(ROOT, rel_path)
    if not os.path.isfile(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_json(rel_path: str, data):
    p = os.path.join(ROOT, rel_path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def pick_topic(topics: dict, history: dict, mode: str, custom_topic: str = ""):
    if custom_topic.strip():
        return {"id": f"custom_{int(datetime.now().timestamp())}", "category": "custom", "template": "back_lats", "title": custom_topic.strip()}
    if mode == "short":
        featured = load_json("config/featured_shorts.json", {}).get("shorts", [])
        used_s = set(history.get("used_shorts", []))
        for item in featured:
            if item["id"] not in used_s:
                return item
    key = "shorts" if mode == "short" else "longs"
    used_key = "used_shorts" if mode == "short" else "used_longs"
    used = set(history.get(used_key, []))
    pool = topics.get(key, [])
    for item in pool:
        if item["id"] not in used:
            return item
    # Recycle cleanly when all topics are complete
    history[used_key] = []
    return pool[0]


def fallback_script(topic: dict, mode: str) -> dict:
    title = topic["title"]
    tpl = topic.get("template", "back_lats")
    if mode == "short":
        return {
            "title": title,
            "kicker": topic.get("category", "FITNESS").upper(),
            "description": f"{title} — Clean minimalist home fitness breakdown. No gym needed.\n#shorts #calisthenics #homeworkout #fitness",
            "tags": ["fitness", "calisthenics", "home workout", "gym tips", topic.get("category", "workout")],
            "scenes": [
                {"headline": "STOP DOING IT WRONG", "headlineColor": "red", "template": tpl, "narration": f"{title}. Most people rush this movement and miss the muscle completely.", "badge": "FIX THIS"},
                {"headline": "SLOW THE CONTROL", "headlineColor": "green", "template": tpl, "narration": "Start clean, brace your core like a plank, and control the lowering phase for three full seconds.", "badge": "3s CONTROL", "timer": 3},
                {"headline": "FULL RANGE MATTERS", "headlineColor": "green", "template": tpl, "narration": "Pause one full second at peak tension before stretching all the way back out. No swinging, no ego reps.", "badge": "1s PAUSE", "timer": 1},
                {"headline": "SAVE THIS CUE", "headlineColor": "white", "template": "mindset", "narration": "Three sets, two to three times a week. Add one clean rep each session. Consistency beats intensity.", "badge": "2–3× / WEEK"},
            ],
        }
    return {
        "title": title,
        "kicker": f"{topic.get('category', 'GUIDE').upper()}  ·  FULL GUIDE",
        "description": f"{title}\n\n0:00 Hook & Core Problem\n0:35 Exercise 1: Activation & Setup\n1:30 Exercise 2: Primary Strength Cue\n2:25 Exercise 3: Full Stretch & Tempo\n3:15 Complete Weekly Blueprint\n\n#homeworkout #calisthenics #fitness",
        "tags": ["home workout", "calisthenics", "fitness guide", "bodyweight training", topic.get("category", "gym")],
        "scenes": [
            {"headline": "THE REAL PROBLEM", "headlineColor": "red", "template": tpl, "narration": f"{title}. Most beginners train for months without feeling the exact muscle they want to grow. Today we simplify everything so every single rep hits the target cleanly with zero gym machines.", "badge": "INTRO"},
            {"headline": "STEP 1: ACTIVATE FIRST", "headlineColor": "green", "template": "towel_pull", "narration": "Before jumping into hard working sets, take two minutes to wake up the mind muscle connection. Keep your neck neutral, brace your torso, and squeeze for three full seconds on every activation rep. Slow tension teaches your brain exactly which fibers should fire when fatigue sets in. Perform two calm sets of eight to twelve controlled reps and stop immediately if your lower back takes over.", "badge": "2×10 · 3s HOLD", "timer": 3},
            {"headline": "STEP 2: PRIMARY CUE", "headlineColor": "green", "template": tpl, "narration": "Now move into your main strength movement. Grip width and elbow path decide whether the target muscle works or smaller joints steal the load. Set your shoulder blades down and back before bending your elbows at all. Drive smoothly through the full range of motion, stop cleanly at the top without shrugging, and fight gravity down for three full seconds. If you cannot perform full reps yet, use controlled negatives until you build your first strict set.", "badge": "3×FAIL · 3s↓", "timer": 3},
            {"headline": "STEP 3: THICKNESS & STRETCH", "headlineColor": "green", "template": "row", "narration": "Next, pair your primary lift with a stable horizontal angle to build full thickness and joint resilience. Keep your entire body locked in one rigid straight line from head to heels. Never let your hips sag. Pull smoothly, hold the contracted squeeze for one solid second, and lower all the way into a complete stretch at the bottom. Three sets of ten clean reps creates serious volume without crushing your recovery.", "badge": "3×10 · 1s HOLD", "timer": 1},
            {"headline": "WEEKLY BLUEPRINT", "headlineColor": "green", "template": "mindset", "narration": "Here is your complete minimalist weekly blueprint. Run this sequence two to three times per week with at least one rest day between sessions. Focus on adding just one extra clean rep or one extra second of tempo control every workout. Track your numbers, sleep eight hours, hit your daily protein target, and stay patient. Consistency always outperforms random intensity. Screenshot this blueprint and get to work.", "badge": "2–3× / WEEK", "blueprint": True},
        ],
    }


def build_script_with_ai(topic: dict, mode: str, studio: dict) -> dict:
    # Flagship featured Lats Shorts carry full curated scenes, prompts & overlays
    if isinstance(topic.get("scenes"), list) and len(topic["scenes"]) >= 3:
        print(f"[script] Using featured flagship script: {topic['id']} ({len(topic['scenes'])} scenes)")
        return topic
    model = studio.get("ai", {}).get("gemini_model", "gemini-2.5-flash")
    if mode == "short":
        prompt = f"""Create a punchy 32-38 second minimalist manga-style fitness YouTube Short script for: "{topic['title']}".
Return ONLY strict JSON matching:
{{
  "title": "short punchy title (max 70 chars)",
  "kicker": "2 word uppercase label",
  "description": "2 concise lines + 5 hashtags",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "scenes": [
    {{
      "headline": "2-4 WORD UPPERCASE HOOK",
      "headlineColor": "red" | "green" | "white",
      "template": "back_lats|pullup|row|towel_pull|pushup|shoulder|arms|core|legs|posture|nutrition|mindset",
      "overlay": "none|blades_down|elbows_pockets|plank_line|elbows_45|red_x_flash|grip_check|lower_back_warn|timer_3s|timer_1s",
      "imagePrompt": "specific visual manga ink illustration description for this scene (no text)",
      "narration": "concise spoken coaching sentence (~18-24 words)",
      "badge": "optional short stat like 3s LOWER or 3x10",
      "timer": 0 | 1 | 3
    }}
  ]
}}
Include exactly 4 scenes totaling ~85-98 spoken words. Focus on concrete form cues, zero fluff."""
    else:
        prompt = f"""Create a crisp ~4 minute (580-660 words) minimalist manga-style fitness YouTube video script for: "{topic['title']}".
Return ONLY strict JSON matching:
{{
  "title": "clean SEO title (max 75 chars)",
  "kicker": "SHORT UPPERCASE LABEL",
  "description": "short summary + timestamps + 5 hashtags",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "scenes": [
    {{
      "headline": "2-4 WORD UPPERCASE SECTION",
      "headlineColor": "red" | "green" | "white",
      "template": "back_lats|pullup|row|towel_pull|pushup|shoulder|arms|core|legs|posture|nutrition|mindset",
      "overlay": "none|blades_down|elbows_pockets|plank_line|elbows_45|red_x_flash|grip_check|lower_back_warn|timer_3s|timer_1s",
      "imagePrompt": "specific visual manga ink illustration description for this scene (no text)",
      "narration": "rich, rhythmic coaching paragraph (~85-115 words)",
      "badge": "short stat like 3x10 or 2-3x/WEEK",
      "timer": 0 | 1 | 3,
      "blueprint": false
    }}
  ]
}}
Include 6 scenes (Hook, Common Mistake, Step 1, Step 2, Step 3, Weekly Blueprint with "blueprint": true on the last scene)."""

    res = generate_json(prompt, gemini_model=model)
    if res and isinstance(res.get("scenes"), list) and len(res["scenes"]) >= 3:
        print(f"[ai] Generated script with {len(res['scenes'])} scenes")
        return res
    print("[ai] No API key / failed — using clean built-in script template")
    return fallback_script(topic, mode)


async def synthesize_voice(text: str, out_mp3: str, voice_cfg: dict, mode: str) -> list:
    voice = voice_cfg.get("voice_name", "en-US-AndrewNeural")
    rate = voice_cfg.get("rate_short" if mode == "short" else "rate_long", "+4%")
    pitch = voice_cfg.get("pitch", "-4Hz")

    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    words = []
    audio = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            s = chunk["offset"] / 10_000_000.0
            d = chunk["duration"] / 10_000_000.0
            words.append({"text": chunk["text"], "start": round(s, 3), "end": round(s + d, 3)})
    os.makedirs(os.path.dirname(out_mp3), exist_ok=True)
    with open(out_mp3, "wb") as f:
        f.write(audio)
    return words


def map_scenes_to_word_times(scenes: list, words: list, total_dur: float, panels: dict, studio: dict, topic_title: str, mode: str) -> list:
    out = []
    cursor = 0
    pub_assets_dir = os.path.join(ROOT, "engine", "public", "assets")
    img_hist_path = os.path.join(ROOT, "state", "image_history.json")
    orientation = "vertical" if mode == "short" else "horizontal"
    assets_cfg = studio.get("assets", {})

    for idx, sc in enumerate(scenes):
        count = max(1, len(sc.get("narration", "").split()))
        start_w = words[min(cursor, len(words) - 1)] if words else {"start": 0.0}
        end_idx = min(len(words) - 1, cursor + count - 1) if words else 0
        start_t = 0.0 if idx == 0 else start_w["start"]
        cursor = min(len(words), cursor + count)
        end_t = total_dur if idx == len(scenes) - 1 else (words[end_idx]["end"] + 0.18 if words else total_dur)
        if end_t <= start_t:
            end_t = start_t + 3.0
        tpl = sc.get("template", "back_lats")
        fallback_panel = panels.get(tpl) or panels.get("back_lats") or "assets/back_lats.svg"
        # Generate a fresh unique AI manga panel for every non-blueprint scene (never repeats!)
        if sc.get("blueprint"):
            chosen_panel = fallback_panel
        else:
            chosen_panel = generate_unique_panel(
                ROOT, sc, idx, topic_title, orientation, assets_cfg, pub_assets_dir, fallback_panel, img_hist_path
            )
        out.append({
            "start": round(start_t, 3),
            "end": round(end_t, 3),
            "headline": sc.get("headline", ""),
            "headlineColor": sc.get("headlineColor", "white"),
            "panel": chosen_panel,
            "overlay": sc.get("overlay", "none"),
            "badge": sc.get("badge", ""),
            "timer": int(sc.get("timer", 0) or 0),
            "blueprint": bool(sc.get("blueprint", False)),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["short", "long"], default="short")
    ap.add_argument("--topic", default="")
    ap.add_argument("--privacy", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    studio = load_json("config/studio.json", {})
    topics = load_json("config/topics.json", {"shorts": [], "longs": []})
    history = load_json("state/history.json", {"used_shorts": [], "used_longs": [], "uploads": []})

    topic = pick_topic(topics, history, args.mode, args.topic)
    print(f"[autopilot] mode={args.mode} topic={topic['id']} | {topic['title']}")

    script = build_script_with_ai(topic, args.mode, studio)
    if args.dry_run:
        print(json.dumps(script, indent=2))
        print("[autopilot] Dry run completed OK.")
        return

    media = prepare_public_assets(ROOT, studio)
    full_text = " ".join(s.get("narration", "").strip() for s in script["scenes"])
    vo_rel = "audio/active_vo.mp3"
    vo_abs = os.path.join(ROOT, "engine", "public", vo_rel)

    words = asyncio.run(synthesize_voice(full_text, vo_abs, studio.get("voice", {}), args.mode))
    total_dur = round((words[-1]["end"] + 0.8) if words else 32.0, 3)
    mapped_scenes = map_scenes_to_word_times(script["scenes"], words, total_dur, media["panels"], studio, script.get("title", topic["title"]), args.mode)

    job = {
        "mode": args.mode,
        "id": topic["id"],
        "title": script.get("title", topic["title"]),
        "kicker": script.get("kicker", "FITNESS"),
        "duration": total_dur,
        "audioFile": vo_rel,
        "bgVideo": media["bg_video"],
        "bgVideoOpacity": studio.get("assets", {}).get("background_video_opacity", 0.35),
        "gsOverlay": media["gs_overlay"],
        "style": studio.get("style", {}),
        "video": studio.get("video", {}),
        "words": words,
        "scenes": mapped_scenes,
    }
    save_json("engine/src/data/active_job.json", job)

    comp_id = "ShortVideo" if args.mode == "short" else "LongVideo"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = os.path.join(ROOT, "work", f"{args.mode}_{stamp}")
    os.makedirs(out_dir, exist_ok=True)
    out_mp4 = os.path.join(out_dir, "final.mp4")

    # Render via Remotion
    npx = "npx.cmd" if os.name == "nt" else "npx"
    cmd = [
        npx, "remotion", "render", "src/index.ts", comp_id, out_mp4,
        "--codec=h264", f"--crf={studio.get('video', {}).get('crf', 20)}",
        "--audio-codec=aac", "--log=warn",
    ]
    print(f"[render] {' '.join(cmd)}")
    subprocess.run(cmd, cwd=os.path.join(ROOT, "engine"), check=True)

    # QA verification
    qa = verify_mp4(out_mp4, min_dur=10.0 if args.mode == "short" else 60.0)

    # Save metadata + log
    meta = {"topic": topic, "script": script, "qa": qa, "rendered_at": stamp}
    with open(os.path.join(out_dir, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    privacy = args.privacy or os.environ.get("YOUTUBE_PRIVACY") or studio.get("channel", {}).get("privacy", "private")
    yt_id = upload_to_youtube(out_mp4, script["title"], script.get("description", ""), script.get("tags", []), privacy)
    drive_id = backup_to_drive(out_mp4)

    # Update history & log
    used_key = "used_shorts" if args.mode == "short" else "used_longs"
    if not topic["id"].startswith("custom_") and topic["id"] not in history.get(used_key, []):
        history.setdefault(used_key, []).append(topic["id"])
    history.setdefault("uploads", []).append({
        "id": topic["id"], "mode": args.mode, "title": script["title"],
        "youtube_id": yt_id, "drive_id": drive_id, "timestamp": stamp, "duration_s": qa["duration_s"],
    })
    save_json("state/history.json", history)

    log_path = os.path.join(ROOT, "logs", f"{stamp}_{args.mode}.md")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"# {args.mode.upper()} Run — {script['title']}\n\n")
        f.write(f"- Topic ID: `{topic['id']}`\n- Duration: `{qa['duration_s']}s`\n- Resolution: `{qa['resolution']}`\n- YouTube ID: `{yt_id or 'artifact-only'}`\n")
    print(f"[autopilot] DONE -> {out_mp4}")


if __name__ == "__main__":
    main()
