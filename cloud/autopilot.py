"""Drive-only resilient cloud/Colab autopilot (NO YouTube upload):
Topic -> Smart Auto-Switch AI Script -> Edge-TTS -> Unique Strict-Lock Chroma-Keyed Manga PNGs ->
Silky Cross-Dissolve Remotion Render (zero wobble, zero clicks) -> Optional 2K Lanczos -> QA -> Google Drive!
"""
import argparse
import asyncio
import json
import os
import re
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
    p = rel_path if os.path.isabs(rel_path) else os.path.join(ROOT, rel_path)
    if not os.path.isfile(p):
        return default
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        print(f"[warn] Could not parse {rel_path} ({exc}) — using safe default.")
        return default


def save_json(rel_path: str, data):
    p = rel_path if os.path.isabs(rel_path) else os.path.join(ROOT, rel_path)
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
                {"label": "", "sublabel": "", "accent": "red", "template": tpl, "narration": f"{title}. Most guys chase volume and wonder why their physique stays flat.", "imagePrompt": f"Front-3/4 shirtless muscular manga athlete showing target zone for {title}"},
                {"label": "", "sublabel": "", "accent": "white", "template": tpl, "narration": "Months of effort, same mirror reflection, zero real change.", "imagePrompt": "Athlete staring calmly into dark minimalist mirror reflection"},
                {"label": "", "sublabel": "", "accent": "red", "template": tpl, "narration": "Stop rushing your reps and flaring out with momentum.", "imagePrompt": f"Calm coach warning finger gesture correcting mistake on {title}"},
                {"label": "", "sublabel": "", "accent": "green", "template": tpl, "narration": "Tuck your elbows tight to forty-five degrees, pause cleanly, and squeeze.", "imagePrompt": f"Controlled front view exercise demonstration for {title}"},
                {"label": "", "sublabel": "", "accent": "green", "template": tpl, "narration": "Keep your body rigid from head to heels. Three full seconds down.", "imagePrompt": f"Strict side profile exercise form for {title}"},
                {"label": "", "sublabel": "", "accent": "white", "template": "mindset", "narration": "Simple form. Clean reps. Repeat it.", "imagePrompt": "Heroic calm sculpted monochrome manga physique outro"},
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
    # 1. Guaranteed 100% unique curated scripts first (ZERO repeats, ZERO rate-limit fallback!)
    lib_paths = (
        ["config/scripts_15_longs_v6.json", "config/scripts_5_longs_v5.json", "config/scripts_5_longs_v4.json", "config/scripts_10_longs_v3.json", "config/scripts_10_longs_v2.json", "config/scripts_10_longs.json"]
        if mode.startswith("long")
        else ["config/scripts_20_shorts_v6.json", "config/scripts_10_shorts_v5.json", "config/scripts_10_shorts_v4.json", "config/scripts_10_shorts_v3.json", "config/scripts_30_shorts_v2.json", "config/scripts_50_shorts.json"]
    )
    for lib_path in lib_paths:
        lib = load_json(lib_path, {})
        exact = lib.get(topic["title"])
        if exact and isinstance(exact.get("scenes"), list) and len(exact["scenes"]) >= 3:
            vibes = exact.get("vibe") or []
            print(f"[script] Loaded unique curated script from {lib_path} ({len(exact['scenes'])} scenes).")
            return {
                "title": topic["title"],
                "yt_seo": exact.get("yt_seo", {}),
                "scenes": [
                    {
                        "label": s.get("label", ""),
                        "sublabel": s.get("sublabel", ""),
                        "vibe": vibes[i] if i < len(vibes) else None,
                        "accent": s.get("accent", "white"),
                        "template": s.get("template", "back_lats"),
                        "layout": s.get("layout", ""),
                        "bgTemplate": s.get("bgTemplate", ""),
                        "splitRightTemplate": s.get("splitRightTemplate", ""),
                        "imagePrompt": s.get("imagePrompt", ""),
                        "narration": s.get("narration", ""),
                    }
                    for i, s in enumerate(exact["scenes"])
                ],
            }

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

    target_words = "75-88 words across 6 snappy visual beats (3-5 seconds per beat)" if mode == "short_30s" else "140-165 words across 7 scenes" if mode == "short_60s" else "580-660 words across 6-7 scenes"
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
    # Studio VO mastering pass (warm low-mid, crisp presence, gentle compression & limiter)
    try:
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        tmp_master = out_mp3 + ".master.mp3"
        subprocess.run(
            [
                ff, "-y", "-i", out_mp3,
                "-af", (
                    "highpass=f=70,"
                    "equalizer=f=160:width_type=o:width=1.4:g=2.5,"
                    "equalizer=f=3200:width_type=o:width=1.2:g=1.6,"
                    "acompressor=threshold=-18dB:ratio=3.0:attack=12:release=140:makeup=2.0,"
                    "alimiter=limit=0.92"
                ),
                "-b:a", "192k", tmp_master,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        os.replace(tmp_master, out_mp3)
    except Exception as exc:
        print(f"[vo] Studio mastering skipped safely: {exc}")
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
    ap.add_argument("--vibe-text", action="store_true", help="Add tasteful rare 1-3 word vibing text cues on select beats")
    ap.add_argument("--history-file", default="state/history.json", help="Isolated history JSON path (prevents parallel merge conflicts)")
    args = ap.parse_args()

    studio = load_json("config/studio.json", {})
    topics = load_json("config/topics.json", {"shorts": [], "longs": []})
    history = load_json(args.history_file, {"used_shorts": [], "used_longs": [], "outputs": []})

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

    # Subdivide long chapters into continuous ~5s visual clips (40+ crisp images for 4-min videos!)
    is_long = args.mode.startswith("long")
    orientation = "horizontal" if is_long else "vertical"
    pub_assets_dir = os.path.join(ROOT, "engine", "public", "assets")
    img_hist = os.path.join(ROOT, "state", "image_history.json")

    if words:
        target_clip_sec = 5.2 if is_long else 4.8
        # Build flat list of (word_obj, scene_meta) aligned 1:1 with script narration
        meta_per_word = []
        for s in script["scenes"]:
            cnt = max(1, len(s.get("narration", "").split()))
            for _ in range(cnt):
                meta_per_word.append(s)
        while len(meta_per_word) < len(words):
            meta_per_word.append(script["scenes"][-1])

        clips = []
        c_start_idx = 0
        for i in range(1, len(words)):
            cur_dur = words[i]["end"] - words[c_start_idx]["start"]
            # Prefer breaking right after a pause/sentence end once clip hits >= 4.0s
            prev_end = words[i - 1]["end"]
            pause = words[i]["start"] - prev_end
            at_chapter_switch = (meta_per_word[i] is not meta_per_word[i - 1])
            if (at_chapter_switch and cur_dur >= 3.2) or (cur_dur >= target_clip_sec and pause >= 0.12) or cur_dur >= target_clip_sec + 1.8:
                slice_words = words[c_start_idx:i]
                base_sc = meta_per_word[c_start_idx]
                clips.append({
                    "start": 0.0 if not clips else round(float(slice_words[0]["start"]), 3),
                    "narration": " ".join(w["text"] for w in slice_words),
                    "template": base_sc.get("template", "back_lats"),
                    "layout": base_sc.get("layout", ""),
                    "bgTemplate": base_sc.get("bgTemplate", ""),
                    "splitRightTemplate": base_sc.get("splitRightTemplate", ""),
                    "label": base_sc.get("label", ""),
                    "sublabel": base_sc.get("sublabel", ""),
                    "accent": base_sc.get("accent", "white"),
                    "imagePrompt": base_sc.get("imagePrompt", ""),
                })
                c_start_idx = i
        # Final clip
        tail_words = words[c_start_idx:]
        if tail_words:
            base_sc = meta_per_word[min(c_start_idx, len(meta_per_word) - 1)]
            if clips and (total_dur - tail_words[0]["start"]) < 2.2:
                clips[-1]["narration"] += " " + " ".join(w["text"] for w in tail_words)
            else:
                clips.append({
                    "start": 0.0 if not clips else round(float(tail_words[0]["start"]), 3),
                    "narration": " ".join(w["text"] for w in tail_words),
                    "template": base_sc.get("template", "back_lats"),
                    "layout": base_sc.get("layout", ""),
                    "bgTemplate": base_sc.get("bgTemplate", ""),
                    "splitRightTemplate": base_sc.get("splitRightTemplate", ""),
                    "label": base_sc.get("label", ""),
                    "sublabel": base_sc.get("sublabel", ""),
                    "accent": base_sc.get("accent", "white"),
                    "imagePrompt": base_sc.get("imagePrompt", ""),
                })
        print(f"[clips] Built {len(clips)} continuous visual beats (~{round(total_dur / max(1, len(clips)), 1)}s/clip) for {args.mode}!")
    else:
        clips = [{"start": 0.0, **s} for s in script["scenes"]]

    # Strictly contiguous zero-gap, zero-overlap beat timeline (impossible for any frame to flash Scene 0!)
    scenes = []
    used_char_keys = []
    total_scenes = len(clips)
    word_starts = [round(c["start"], 3) for c in clips]
    word_starts[0] = 0.0
    for i in range(1, len(word_starts)):
        word_starts[i] = max(round(word_starts[i - 1] + 1.8, 3), min(word_starts[i], round(total_dur - 1.5 * (len(word_starts) - i), 3)))

    for idx, sc in enumerate(clips):
        start_t = word_starts[idx]
        end_t = total_dur if idx == total_scenes - 1 else word_starts[idx + 1]
        tpl = sc.get("template", "back_lats")
        fallback = media["panels"].get(tpl) or media["panels"].get("back_lats") or "assets/back_lats.svg"
        visual = generate_unique_panel(
            ROOT, sc, idx, script["title"], orientation, studio.get("assets", {}),
            pub_assets_dir, fallback, img_hist,
            char_pack=media.get("char_pack", []),
            used_char_keys=used_char_keys,
            total_scenes=total_scenes,
        )
        scene_obj = {
            "start": round(start_t, 3),
            "end": round(end_t, 3),
            "label": sc.get("label", ""),
            "sublabel": sc.get("sublabel", ""),
            "accent": sc.get("accent", "white"),
            "panel": visual["panel"],
        }
        for opt_k in ("panelAlt", "panelHighlight", "repSec", "repDropPx", "midSwap", "moveDir", "scale", "zoomFrom", "zoomTo", "yOffset", "featherEdge", "arrows", "elements"):
            if opt_k in visual:
                scene_obj[opt_k] = visual[opt_k]

        # Wire Movie-Director multi-layer layouts (dual_depth_self, split_compare, anatomy_spotlight, dramatic_close_cut, impact_strike)
        from image_gen import CHAR_LIBRARY_BEATS
        lay = (sc.get("layout") or "").strip()
        if lay:
            scene_obj["layout"] = lay
        bg_tpl = (sc.get("bgTemplate") or "").strip()
        if bg_tpl and bg_tpl in CHAR_LIBRARY_BEATS:
            scene_obj["bgPanel"] = CHAR_LIBRARY_BEATS[bg_tpl]["panel"]
        sr_tpl = (sc.get("splitRightTemplate") or "").strip()
        if sr_tpl and sr_tpl in CHAR_LIBRARY_BEATS:
            scene_obj["splitRightPanel"] = CHAR_LIBRARY_BEATS[sr_tpl]["panel"]
        if not lay and scene_obj.get("panelHighlight"):
            scene_obj["layout"] = "anatomy_spotlight"

        scenes.append(scene_obj)

    # Hard assertion: zero gap and zero overlap across every adjacent beat
    for i in range(len(scenes) - 1):
        assert scenes[i]["end"] == scenes[i + 1]["start"], f"Beat gap/overlap at {i}: {scenes[i]['end']} != {scenes[i+1]['start']}"

    # Selective exact-millisecond WordBoundary Slackey lowercase phrases (NOT all text — tasteful key moments only!)
    # Highlights the key impact word inside each phrase in crimson red (#E11D48).
    IMPACT_WORDS = {
        "chest", "armor", "lats", "lat", "wings", "wing", "shoulders", "shoulder", "delts", "delt",
        "core", "abs", "plank", "hollow", "rigid", "three", "seconds", "pause", "squeeze", "stretch",
        "elbows", "elbow", "chin", "jab", "cross", "hook", "slip", "guard", "pivot", "range",
        "posture", "ankles", "calves", "squats", "squat", "grip", "hang", "forearms", "towel", "wrists",
        "sleep", "recovery", "rest", "discipline", "overload", "control", "breath", "barefoot",
        "balance", "consistency", "shadowboxing", "negatives", "decline", "incline", "archer",
        "focus", "plateau", "mirror", "protein", "water", "cold", "walk", "habit", "never", "years",
        "stop", "clean", "repeat", "width", "taper", "slow", "tension", "strong", "iron", "still",
    }
    text_cues = []
    if words:
        min_gap = 6.2 if is_long else 4.8
        last_cue_t = -min_gap
        for wi, w in enumerate(words):
            clean = "".join(ch for ch in w["text"] if ch.isalnum()).lower()
            if clean in IMPACT_WORDS and (w["start"] - last_cue_t) >= min_gap and w["start"] >= 0.9 and w["end"] <= total_dur - 1.0:
                # Build natural 3-word window centered around the spoken impact word
                i0 = max(0, wi - 1)
                i1 = min(len(words), wi + 2)
                slice_w = words[i0:i1]
                # Keep short & punchy (max ~22 chars)
                while len(slice_w) > 2 and sum(len(x["text"]) for x in slice_w) > 22:
                    if slice_w[-1] is w:
                        slice_w = slice_w[1:]
                    else:
                        slice_w = slice_w[:-1]
                phrase = " ".join(x["text"].strip(".,!?;:\"'") for x in slice_w).lower().strip()
                if not phrase:
                    continue
                c_start = round(float(slice_w[0]["start"]), 3)
                c_end = round(min(total_dur - 0.35, float(slice_w[-1]["end"]) + 0.72), 3)
                text_cues.append({
                    "start": c_start,
                    "end": c_end,
                    "text": phrase,
                    "accentWord": clean,
                })
                last_cue_t = w["start"]
        print(f"[cues] Built {len(text_cues)} selective soft-fade red-accent Slackey phrases!")

    # Build bespoke trailer-grade cinema F-minor sub-bass bed + silence holds + sub drops + airy whooshes!
    cinema_bed_rel = ""
    try:
        from cinema_audio import build_cinema_bed
        drops = [0.02]
        whooshes = []
        silences = []
        for idx, sc_o in enumerate(scenes):
            if idx > 0:
                whooshes.append(sc_o["start"])
            if sc_o.get("layout") in ("dual_depth_self", "impact_strike", "split_compare"):
                drops.append(sc_o["start"] + 0.02)
            if idx == max(2, len(scenes) // 2) and not is_long:
                silences.append((sc_o["start"], min(total_dur - 1.0, sc_o["start"] + 2.4)))
        bed_abs = os.path.join(ROOT, "engine", "public", "audio", "cinema_bed_active.wav")
        build_cinema_bed(total_dur + 0.5, bed_abs, drop_times=drops, whoosh_times=whooshes, silence_windows=silences)
        cinema_bed_rel = "audio/cinema_bed_active.wav"
        print(f"[audio] Built cinema sub-bass bed ({len(drops)} drops, {len(whooshes)} whooshes, {len(silences)} silence dips)!")
    except Exception as exc:
        print(f"[audio] Cinema bed fallback to loop: {exc}")

    job = {
        "mode": "long" if is_long else "short",
        "title": script["title"],
        "duration": total_dur,
        "audioFile": vo_rel,
        "cinemaBedFile": cinema_bed_rel,
        "bgVideo": media["bg_video"],
        "gsOverlay": media["gs_overlay"],
        "hasRedArrow": media.get("has_red_arrow", False),
        "hasRedCircle": False,
        "textCues": text_cues,
        "style": studio.get("style", {}),
        "video": studio.get("video", {}),
        "scenes": scenes,
    }
    save_json("engine/src/data/silky_job.json", job)

    stamp_file = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    slug = re.sub(r"[^a-z0-9]+", "-", script["title"].lower()).strip("-")[:48] or args.mode
    out_dir = args.output_dir or os.path.join(ROOT, "work", f"{args.mode}_{stamp}")
    os.makedirs(out_dir, exist_ok=True)
    base_name = f"{stamp_file}_{slug}" + ("_2K" if is_long else "")
    raw_mp4 = os.path.join(out_dir, "render_base.mp4" if (is_long and studio.get("video", {}).get("long_upscale_2k", True)) else f"{base_name}.mp4")

    npx = "npx.cmd" if os.name == "nt" else "npx"
    comp = "SilkyLong" if is_long else "SilkyShort"
    subprocess.run(
        [npx, "remotion", "render", "src/index.ts", comp, raw_mp4, "--codec=h264", f"--crf={studio.get('video', {}).get('crf', 18)}", "--audio-codec=aac", "--log=warn"],
        cwd=os.path.join(ROOT, "engine"),
        check=True,
    )

    final_mp4 = raw_mp4
    if is_long and studio.get("video", {}).get("long_upscale_2k", True):
        final_mp4 = os.path.join(out_dir, f"{base_name}.mp4")
        upscale_to_2k(raw_mp4, final_mp4)
        try:
            os.remove(raw_mp4)
        except OSError:
            pass

    qa = verify_mp4(final_mp4, min_dur=25.0 if not is_long else 135.0)
    meta_path = os.path.join(out_dir, f"{base_name}_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "topic": topic,
                "filename": os.path.basename(final_mp4),
                "yt_seo": script.get("yt_seo", {}),
                "script": script,
                "qa": qa,
                "created_utc": stamp,
            },
            f,
            indent=2,
        )

    # Save cleanly to Google Drive ONLY (NO YouTube upload!)
    subfolder = "01_Videos/Long_2K" if is_long else "01_Videos/Shorts"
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
    save_json(args.history_file, history)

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
