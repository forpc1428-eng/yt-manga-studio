"""Smart any-count topic picker & runner for custom-cloud-batch.yml (Drive-only, zero YouTube).

Picks `count` UNUSED unique topics across ALL curated script libraries + topics.json
by checking every state/history*.json file so you never accidentally repeat a video!
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_json(rel_path: str, default):
    p = os.path.join(ROOT, rel_path)
    if not os.path.isfile(p):
        return default
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def already_used_titles(mode: str) -> set[str]:
    is_long = mode.startswith("long")
    used = set()
    state_dir = os.path.join(ROOT, "state")
    if os.path.isdir(state_dir):
        for fn in os.listdir(state_dir):
            if fn.startswith("history") and fn.endswith(".json"):
                h = load_json(f"state/{fn}", {})
                for item in h.get("outputs", []):
                    same_kind = (item.get("mode") == "long_4min_2k") if is_long else (item.get("mode") != "long_4min_2k")
                    if same_kind and item.get("drive_saved") and item.get("title"):
                        used.add(str(item["title"]).strip().lower())
    return used


def all_candidate_topics(mode: str) -> list[str]:
    is_long = mode.startswith("long")
    sources = (
        ["config/scripts_15_longs_v6.json", "config/scripts_5_longs_v5.json", "config/scripts_5_longs_v4.json", "config/scripts_10_longs_v3.json", "config/scripts_10_longs_v2.json", "config/scripts_10_longs.json"]
        if is_long
        else ["config/scripts_20_shorts_v6.json", "config/scripts_10_shorts_v5.json", "config/scripts_10_shorts_v4.json", "config/scripts_10_shorts_v3.json", "config/scripts_30_shorts_v2.json", "config/scripts_50_shorts.json"]
    )
    out = []
    seen = set()
    for src in sources:
        data = load_json(src, {})
        if isinstance(data, dict):
            for title in data.keys():
                key = title.strip().lower()
                if key and key not in seen:
                    seen.add(key)
                    out.append(title.strip())
    # Also include unused topics from config/topics.json (100 built-in topics)
    topics_pool = load_json("config/topics.json", {}).get("longs" if is_long else "shorts", [])
    for item in topics_pool:
        t = (item.get("title") if isinstance(item, dict) else str(item)).strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["short_30s", "short_60s", "long_4min_2k"], required=True)
    ap.add_argument("--count", type=int, required=True)
    ap.add_argument("--topic", default="")
    ap.add_argument("--status-file", required=True)
    ap.add_argument("--history-file", required=True)
    ap.add_argument("--checkpoint-every", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.count <= 0:
        print(f"[custom] count={args.count} -> nothing to do for {args.mode}.")
        return

    if args.topic.strip():
        picked = [args.topic.strip()]
    else:
        candidates = all_candidate_topics(args.mode)
        used = already_used_titles(args.mode)
        unused = [t for t in candidates if t.lower() not in used]
        print(f"[custom] {args.mode}: {len(candidates)} total pool | {len(used)} already in Drive | {len(unused)} fresh unused")
        if len(unused) >= args.count:
            picked = unused[: args.count]
        else:
            # Cycle remaining pool only after every unique title has been made once
            picked = (unused + [t for t in candidates if t not in unused])[: args.count]

    manifest_rel = f"work/custom_manifest_{args.mode}.json"
    manifest_abs = os.path.join(ROOT, manifest_rel)
    os.makedirs(os.path.dirname(manifest_abs), exist_ok=True)
    with open(manifest_abs, "w", encoding="utf-8") as f:
        json.dump({"topics": picked}, f, indent=2)

    print(f"[custom] Selected {len(picked)}x {args.mode}:")
    for i, t in enumerate(picked, 1):
        print(f"  {i:02d}. {t}")

    cmd = [
        sys.executable, "-u", os.path.join(ROOT, "cloud", "batch_run.py"),
        "--manifest", manifest_rel,
        "--mode", args.mode,
        "--checkpoint-every", str(args.checkpoint_every),
        "--status-file", args.status_file,
        "--history-file", args.history_file,
    ]
    if args.dry_run:
        cmd.append("--dry-run")
    res = subprocess.run(cmd, cwd=ROOT)
    sys.exit(res.returncode)


if __name__ == "__main__":
    main()
