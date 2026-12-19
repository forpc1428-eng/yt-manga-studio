"""Drive-only resilient cloud/Colab autopilot (NO YouTube upload):
Topic -> Smart Auto-Switch AI Script -> Edge-TTS -> Unique Strict-Lock Chroma-Keyed Manga PNGs ->
Silky Cross-Dissolve Remotion Render (zero wobble, zero clicks) -> Optional 2K Lanczos -> QA -> Google Drive!
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import edge_tts
import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from drive_uploader import backup_to_drive
from image_gen import generate_unique_panel
from media_prep import prepare_public_assets
from qa_verify import verify_mp4
from router import generate_json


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
    is_long = mode.startswith("long")
    if not is_long:
        featured = load_json("config/featured_shorts.json", {}).get("shorts", [])
        used_s = set(history.get("used_shorts", []))
        for item in featured:
            if item["id"] not in used_s:
                return item
    pool = topics.get("longs" if is_long else "shorts", [])
    used_key = "used_longs" if is_long else "used_shorts"
    used = set(history.get(used_key, []))
    for item in pool:
        if item["id"] not in used:
            return item
    history[used_key] = []
    return pool[0]


def fallback_script(topic: dict, mode: str) -> dict:
    title = topic["title"]
    tpl = topic.get("template", "back_lats")
    if mode == "short_30s":
        return {
            "title": title,
            "scenes": [
                {"label": "STOP", "sublabel": "FIX THIS FIRST", "accent": "red", "template": tpl, "narration": f"{title}. Most beginners rush every rep and lose all tension.", "imagePrompt": f"Standing calm front-3/4 warning gesture for {title}"},
                {"label": "CONTROL", "sublabel": "3s LOWER", "accent": "green", "template": tpl, "narration": "Slow down. Brace your core hard, depress your shoulders, and control every single inch downward.", "imagePrompt": f"Strict controlled form exercise demonstration side profile for {title}"},
                {"label": "SQUEEZE", "sublabel": "FULL RANGE", "accent": "green", "template": tpl, "narration": "Pause at peak tension for one calm second before returning all the way straight.", "imagePrompt": f"Contracted peak tension athletic pose showing defined target muscle for {title}"},
                {"label": "REPEAT", "sublabel": "DISCIPLINE", "accent": "white", "template": "mindset", "narration": "Clean reps beat ego reps. Show up daily and let discipline compound.", "imagePrompt": "Heroic calm full-body front-3/4 standing stance showing sculpted athletic physique"},
            ],
        }
    if mode == "short_60s":
        return {
            "title": title,
            "scenes": [
                {"label": "THE TRUTH", "sublabel": "ZERO GYM", "accent": "white", "template": tpl, "narration": f"{title}. No machines, no hype. Just simple biomechanics you can feel today.", "imagePrompt": f"Dramatic opening silhouette contemplating {title}"},
                {"label": "DAY 1", "sublabel": "COMMON ERROR", "accent": "red", "template": tpl, "narration": "Most people rush through reps using momentum, straining joints while the target muscle barely activates.", "imagePrompt": f"Kneeling exhausted beginner showing poor form mistake on {title}"},
                {"label": "WEEK 1", "sublabel": "FORM TIGHTENS", "accent": "green", "template": tpl, "narration": "Slow the movement down. Keep one rigid straight line from head to heels and control the descent for three full seconds.", "imagePrompt": f"Crisp strict side profile demonstration of {title}"},
                {"label": "DAY 30", "sublabel": "ENDURANCE CLIMBS", "accent": "green", "template": tpl, "narration": "Within weeks your nervous system adapts, movement feels effortless, and early definition starts showing.", "imagePrompt": "Looking calmly at progress reflection in dark minimalist frame"},
                {"label": "DAY 60", "sublabel": "ADD OVERLOAD", "accent": "red", "template": tpl, "narration": "Here is the trap: repeating the same effortless reps stalls growth. Add tempo, pauses, or harder variations.", "imagePrompt": f"Harder advanced progressive overload variation of {title}"},
                {"label": "DISCIPLINE", "sublabel": "DAY 90+", "accent": "white", "template": "mindset", "narration": "Recovery, nutrition, and consistency build real armor. Keep improving tomorrow.", "imagePrompt": "Heroic confident barefoot standing stance in loose black bootcut track pants"},
            ],
        }
    return {
        "title": title,
        "scenes": [
            {"label": "01 · INTRO", "sublabel": title.upper()[:32], "accent": "white", "template": tpl, "narration": f"{title}. Most beginners train for months without feeling the exact muscle they want to grow. Today we simplify everything into calm, clear steps with zero gym machines required.", "imagePrompt": f"Dramatic monochrome manga hero stance for {title}"},
            {"label": "02 · MISTAKE", "sublabel": "FIX THIS FIRST", "accent": "red", "template": tpl, "narration": "Before adding volume, fix the common mistake killing your progress. When you rush reps with momentum, smaller joints and secondary muscles steal all the load while the primary muscle stays completely flat. Control changes everything.", "imagePrompt": f"Incorrect rushed exercise form mistake illustration for {title}"},
            {"label": "03 · ACTIVATE", "sublabel": "2×10 · 3s HOLD", "accent": "green", "template": "towel_pull", "narration": "Start with two minutes of calm activation work. Use slow isometric squeezes held for three full seconds to wake up the mind-muscle connection. Never rush these reps, keep your breathing steady, and stop immediately if your lower back compensates.", "imagePrompt": "Controlled isometric activation exercise pose side profile"},
            {"label": "04 · PRIMARY", "sublabel": "3×FAIL · 3s↓", "accent": "green", "template": tpl, "narration": "Now move into your primary strength movement. Set your joints cleanly before initiating the rep, brace your midsection like a rigid plank, and fight gravity down for three full controlled seconds. If full reps are too difficult yet, use strict slow negatives until your strength builds.", "imagePrompt": f"Textbook primary strength rep side view for {title}"},
            {"label": "05 · BALANCE", "sublabel": "3×10 · 1s PAUSE", "accent": "green", "template": "row", "narration": "Pair your main lift with a stable complementary angle to build balanced thickness and resilient joints. Pause cleanly for one full second at peak contraction and lower all the way into a deep stretch at the bottom of every repetition.", "imagePrompt": "Complementary horizontal pulling or pressing strict form side profile"},
            {"label": "06 · BLUEPRINT", "sublabel": "2–3× / WEEK", "accent": "white", "template": "mindset", "narration": "Run this simple sequence two to three times per week with full rest days between sessions. Add just one clean rep or one extra second of control each workout. Pair it with solid sleep, enough protein, and steady patience. Calm consistency always beats random intensity.", "imagePrompt": "Calm heroic full-body stance reflecting discipline and long-term progress"},
        ],
    }


def build_script(topic: dict, mode: str, studio: dict) -> dict:
    if isinstance(topic.get("scenes"), list) and len(topic["scenes"]) >= 3 and mode != "long_4min_2k":
        return {
            "title": topic["title"],
            "scenes": [
                {
                    "label": s.get("headline", ""),
                    "sublabel": s.get("badge", ""),
                    "accent": s.get("headlineColor", "white"),
                    "template": s.get("template", "back_lats"),
                    "imagePrompt": s.get("imagePrompt", ""),
                    "narration": s.get("narration", ""),
                }
                for s in topic["scenes"]
            ],
        }

    target_words = "72-85 words across 4 scenes" if mode == "short_30s" else "140-165 words across 6 scenes" if mode == "short_60s" else "580-660 words across 6-7 scenes"
    prompt = f"""Write a clean, calm, authoritative minimalist fitness video script for: "{topic['title']}".
Length: {target_words}.
Return ONLY strict JSON matching:
{{
  "title": "clean title",
  "scenes": [
    {{
      "label": "1-2 WORD MINIMAL MILESTONE (e.g. DAY 1, CONTROL, WEEK 2, DISCIPLINE)",
      "sublabel": "2-4 WORD UPPERCASE CUE",
      "accent": "white" | "red" | "green",
      "template": "back_lats|pullup|row|towel_pull|pushup|shoulder|arms|core|legs|posture|nutrition|mindset",
      "imagePrompt": "exact pose description for monochrome seinen manga illustration on pure green screen (NO text)",
      "narration": "calm crisp coaching voiceover"
    }}
  ]
}}"""
    res = generate_json(prompt, gemini_model=studio.get("ai", {}).get("gemini_model", "gemini-2.5-flash"))
    if res and isinstance(res.get("scenes"), list) and len(res["scenes"]) >= 3:
        print(f"[script] AI generated {len(res['scenes'])} scenes cleanly.")
        return res
    print("[script] Using safe built-in script fallback (zero crash).")
    return fallback_script(topic, mode)


async def synth_vo(text: str, out_mp3: str, voice_cfg: dict, mode: str) -> list:
    voice = voice_cfg.get("voice_name", "en-US-AndrewNeural")
    rate_key = "rate_long" if mode.startswith("long") else ("rate_short_30s" if mode == "short_30s" else "rate_short_60s")
    rate = voice_cfg.get(rate_key, "+0%")
    pitch = voice_cfg.get("pitch", "-4Hz")
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    words, audio = [], bytearray()
    async for ch in comm.stream():
        if ch["type"] == "audio":
            audio.extend(ch["data"])
        elif ch["type"] == "WordBoundary":
            s = ch["offset"] / 10_000_000.0
            d = ch["duration"] / 10_000_000.0
            words.append({"text": ch["text"], "start": round(s, 3), "end": round(s + d, 3)})
    os.makedirs(os.path.dirname(out_mp3), exist_ok=True)
    with open(out_mp3, "wb") as f:
        f.write(audio)
    return words


def upscale_to_2k(src_mp4: str, dst_mp4: str) -> str:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [ff, "-y", "-i", src_mp4, "-vf", "scale=2560:1440:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", dst_mp4],
        check=True,
    )
    return dst_mp4


def main():
    ap = argparse.ArgumentParser(description="Drive-only Manga Video Generator (NO YouTube upload)")
    ap.add_argument("--mode", choices=["short_30s", "short_60s", "long_4min_2k"], default="short_30s")
    ap.add_argument("--topic", default="")
    ap.add_argument("--output-dir", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    studio = load_json("config/studio.json", {})
    topics = load_json("config/topics.json", {"shorts": [], "longs": []})
    history = load_json("state/history.json", {"used_shorts": [], "used_longs": [], "outputs": []})

    topic = pick_topic(topics, history, args.mode, args.topic)
    print(f"[studio] mode={args.mode} | topic={topic['id']} | {topic['title']}")

    script = build_script(topic, args.mode, studio)
    if args.dry_run:
        print(json.dumps(script, indent=2))
        print("[studio] Dry-run OK (Drive-only mode, zero YouTube calls).")
        return

    media = prepare_public_assets(ROOT, studio)
    full_text = " ".join(s.get("narration", "").strip() for s in script["scenes"])
    vo_rel = "audio/active_vo.mp3"
    words = asyncio.run(synth_vo(full_text, os.path.join(ROOT, "engine", "public", vo_rel), studio.get("voice", {}), args.mode))
    total_dur = round((words[-1]["end"] + 1.2) if words else 30.0, 3)

    is_long = args.mode.startswith("long")
    orientation = "horizontal" if is_long else "vertical"
    pub_assets_dir = os.path.join(ROOT, "engine", "public", "assets")
    img_hist = os.path.join(ROOT, "state", "image_history.json")

    scenes = []
    cursor = 0
    for idx, sc in enumerate(script["scenes"]):
        cnt = max(1, len(sc.get("narration", "").split()))
        start_t = 0.0 if idx == 0 else words[min(cursor, len(words) - 1)]["start"]
        end_idx = min(len(words) - 1, cursor + cnt - 1)
        cursor = min(len(words), cursor + cnt)
        end_t = total_dur if idx == len(script["scenes"]) - 1 else words[end_idx]["end"] + 0.25
        tpl = sc.get("template", "back_lats")
        fallback = media["panels"].get(tpl) or media["panels"].get("back_lats") or "assets/back_lats.svg"
        chosen = generate_unique_panel(ROOT, sc, idx, script["title"], orientation, studio.get("assets", {}), pub_assets_dir, fallback, img_hist)
        scenes.append({
            "start": round(start_t, 3),
            "end": round(max(start_t + 2.5, end_t), 3),
            "label": sc.get("label", ""),
            "sublabel": sc.get("sublabel", ""),
            "accent": sc.get("accent", "white"),
            "panel": chosen,
        })

    job = {
        "mode": "long" if is_long else "short",
        "title": script["title"],
        "duration": total_dur,
        "audioFile": vo_rel,
        "bgVideo": media["bg_video"],
        "gsOverlay": media["gs_overlay"],
        "style": studio.get("style", {}),
        "video": studio.get("video", {}),
        "scenes": scenes,
    }
    save_json("engine/src/data/silky_job.json", job)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = args.output_dir or os.path.join(ROOT, "work", f"{args.mode}_{stamp}")
    os.makedirs(out_dir, exist_ok=True)
    raw_mp4 = os.path.join(out_dir, "render_base.mp4" if (is_long and studio.get("video", {}).get("long_upscale_2k", True)) else f"{args.mode}_{stamp}.mp4")

    npx = "npx.cmd" if os.name == "nt" else "npx"
    comp = "SilkyLong" if is_long else "SilkyShort"
    subprocess.run(
        [npx, "remotion", "render", "src/index.ts", comp, raw_mp4, "--codec=h264", f"--crf={studio.get('video', {}).get('crf', 18)}", "--audio-codec=aac", "--log=warn"],
        cwd=os.path.join(ROOT, "engine"),
        check=True,
    )

    final_mp4 = raw_mp4
    if is_long and studio.get("video", {}).get("long_upscale_2k", True):
        final_mp4 = os.path.join(out_dir, f"{args.mode}_{stamp}_2K.mp4")
        upscale_to_2k(raw_mp4, final_mp4)
        try:
            os.remove(raw_mp4)
        except OSError:
            pass

    qa = verify_mp4(final_mp4, min_dur=15.0 if not is_long else 90.0)
    meta_path = os.path.join(out_dir, f"{args.mode}_{stamp}_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"topic": topic, "script": script, "qa": qa, "created_utc": stamp}, f, indent=2)

    # Save cleanly to Google Drive ONLY (NO YouTube upload!)
    subfolder = "Long_2K" if is_long else "Shorts"
    folder_name = studio.get("channel", {}).get("drive_folder_name", "Manga_Studio_Outputs")
    drive_res = backup_to_drive(final_mp4, folder_name=folder_name, subfolder=subfolder, mime_type="video/mp4")
    meta_res = backup_to_drive(meta_path, folder_name=folder_name, subfolder=subfolder, mime_type="application/json")
    drive_info = drive_res if isinstance(drive_res, dict) else {}
    meta_info = meta_res if isinstance(meta_res, dict) else {}
    drive_link = drive_info.get("webViewLink", "")
    drive_folder_link = drive_info.get("folder_link", "")

    used_key = "used_longs" if is_long else "used_shorts"
    if not topic["id"].startswith("custom_") and topic["id"] not in history.get(used_key, []):
        history.setdefault(used_key, []).append(topic["id"])
    history.setdefault("outputs", []).append({
        "id": topic["id"],
        "mode": args.mode,
        "title": script["title"],
        "duration_s": qa["duration_s"],
        "resolution": qa["resolution"],
        "size_mb": qa["size_mb"],
        "drive_saved": bool(drive_res),
        "drive_file_id": drive_info.get("id", ""),
        "drive_link": drive_link,
        "drive_folder": drive_info.get("folder", f"{folder_name}/{subfolder}"),
        "drive_folder_link": drive_folder_link,
        "meta_link": meta_info.get("webViewLink", ""),
        "timestamp": stamp,
    })
    save_json("state/history.json", history)

    log_path = os.path.join(ROOT, "logs", f"{stamp}_{args.mode}.md")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(
            f"# {args.mode} — {script['title']}\n\n"
            f"- Resolution: `{qa['resolution']}`\n"
            f"- Duration: `{qa['duration_s']}s`\n"
            f"- Size: `{qa['size_mb']} MB`\n"
            f"- Saved to Drive: `{bool(drive_res)}`\n"
            f"- Drive Link: {drive_link or 'not uploaded'}\n"
            f"- Drive Folder: {drive_folder_link or 'n/a'}\n"
        )
    print(f"[studio] COMPLETE (Drive-only, no YT) -> {final_mp4} | Drive: {drive_link or 'NOT SAVED'}")


if __name__ == "__main__":
    main()
