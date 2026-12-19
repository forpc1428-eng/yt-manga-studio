"""Bulletproof overnight batch runner for GitHub Actions (Drive-only, ZERO YouTube).

Supports:
- short_30s, short_60s, or long_4min_2k batches sequentially in one fast runner
- Optional --vibe-text (or --vibe-every N) to add rare tasteful 1-3 word breathing text on selected videos
- Per-video retry (2 attempts) + strict Anti-Glitch QA Gate + Google Drive upload
- Separate status files + jittered git-push retries so parallel workflows NEVER conflict!
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def git_checkpoint(msg: str, status_rel: str) -> None:
    for attempt in range(1, 5):
        try:
            subprocess.run(["git", "config", "user.name", "manga-studio-bot"], cwd=ROOT, check=False)
            subprocess.run(["git", "config", "user.email", "actions@github.com"], cwd=ROOT, check=False)
            subprocess.run(["git", "add", "state/history.json", "state/image_history.json", "state/model_health.json", status_rel, "logs/latest_run.log"], cwd=ROOT, check=False)
            diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT)
            if diff.returncode == 0:
                return
            subprocess.run(["git", "commit", "-m", msg], cwd=ROOT, check=False)
            subprocess.run(["git", "pull", "--rebase", "--autostash", "origin", "main"], cwd=ROOT, check=False)
            push = subprocess.run(["git", "push"], cwd=ROOT, capture_output=True, text=True)
            if push.returncode == 0:
                return
            time.sleep(random.uniform(2.0, 6.0) * attempt)
        except Exception as exc:
            print(f"[batch] Checkpoint attempt {attempt}/4 skipped: {exc}")
            time.sleep(2.0 * attempt)


def write_status(lines: list[str], started: str, total: int, ok_n: int, fail_n: int, mode: str, status_rel: str) -> None:
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    header = [
        f"# Batch Progress — `{mode}` ({ok_n}/{total} OK · {fail_n} failed)",
        f"- Started UTC: `{started}`",
        f"- Updated UTC: `{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}`",
        "- Delivery: Drive-only (zero YouTube, Anti-Glitch QA Gate ON)",
        "",
    ]
    with open(os.path.join(ROOT, status_rel), "w", encoding="utf-8") as f:
        f.write("\n".join(header + lines) + "\n")
    with open(os.path.join(ROOT, "logs", "latest_run.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(header + lines[-40:]) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="config/overnight_36.json")
    ap.add_argument("--mode", choices=["short_30s", "short_60s", "long_4min_2k"], default="short_30s")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--vibe-text", action="store_true", help="Enable rare vibing 1-3 word text on ALL videos in batch")
    ap.add_argument("--vibe-every", type=int, default=0, help="Enable rare vibing text on every Nth video (e.g. 2 = half)")
    ap.add_argument("--checkpoint-every", type=int, default=2)
    ap.add_argument("--status-file", default="logs/batch_status.md")
    ap.add_argument("--no-git", action="store_true")
    args = ap.parse_args()

    with open(os.path.join(ROOT, args.manifest), encoding="utf-8") as f:
        topics = json.load(f).get("topics", [])
    if args.limit > 0:
        topics = topics[: args.limit]

    total = len(topics)
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[batch] Starting {total}x {args.mode} (dry_run={args.dry_run}) at {started}")
    ok_n = 0
    fail_n = 0
    results = []

    for idx, topic in enumerate(topics, 1):
        t0 = time.monotonic()
        use_vibe = args.vibe_text or (args.vibe_every > 0 and idx % args.vibe_every == 0)
        success = False
        last_err = ""
        for attempt in range(1, 3):
            cmd = [sys.executable, "-u", os.path.join(ROOT, "cloud", "autopilot.py"), "--mode", args.mode, "--topic", topic]
            if use_vibe:
                cmd.append("--vibe-text")
            if args.dry_run:
                cmd.append("--dry-run")
            print(f"\n[batch] ({idx}/{total}) mode={args.mode} vibe={use_vibe} attempt={attempt}/2 -> {topic}")
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-8:])
            if proc.returncode == 0:
                dt = round(time.monotonic() - t0, 1)
                drive_url = ""
                for ln in (proc.stdout or "").splitlines():
                    if "Uploaded cleanly -> https://drive.google.com/file/" in ln:
                        drive_url = ln.split("-> ")[1].split(" ")[0].strip()
                tag = " · text" if use_vibe else ""
                results.append(f"- ✅ `{idx:02d}/{total}` **{topic}** ({dt}s{tag})" + (f" — [Drive]({drive_url})" if drive_url else ""))
                print(f"[batch] OK ({idx}/{total}) in {dt}s | {drive_url or 'dry-run'}")
                ok_n += 1
                success = True
                break
            last_err = tail.replace("\n", " | ")[:220]
            print(f"[batch] Retry ({idx}/{total}) attempt {attempt} failed: {last_err}")
            time.sleep(5 * attempt)

        if not success:
            results.append(f"- ❌ `{idx:02d}/{total}` **{topic}** — `{last_err}`")
            fail_n += 1

        # Clean work/* after Drive upload so GitHub runner disk never fills up
        if not args.dry_run:
            work_dir = os.path.join(ROOT, "work")
            if os.path.isdir(work_dir):
                for entry in os.listdir(work_dir):
                    shutil.rmtree(os.path.join(work_dir, entry), ignore_errors=True)

        write_status(results, started, total, ok_n, fail_n, args.mode, args.status_file)
        if not args.no_git and not args.dry_run and (idx % args.checkpoint_every == 0 or idx == total):
            git_checkpoint(f"chore: {args.mode} batch {ok_n}/{total} [skip ci]", args.status_file)

    print(f"\n[batch] FINISHED: {ok_n}/{total} succeeded, {fail_n} failed.")
    if ok_n == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
