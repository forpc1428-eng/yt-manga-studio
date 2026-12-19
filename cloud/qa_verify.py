"""Strict QA + Anti-Glitch frame scanner for rendered MP4s.

Checks:
- Valid H.264 video + AAC audio + resolution + minimum duration
- ZERO black/blank drop frames
- ZERO 1-8 frame stale-scene flashes (detects jump -> brief wrong scene -> jump right back!)
- ZERO clipped dark blink dips between cuts
"""
import os
import re
import subprocess
import sys
import cv2
import imageio_ffmpeg
import numpy as np


def scan_frame_glitches(path: str, max_flash_frames: int = 8) -> dict:
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames_small = []
    lumas = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        # Downsample heavily for super fast exact structural comparison (~2-4s for a 30s video)
        g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (96, 170), interpolation=cv2.INTER_AREA).astype(np.float32)
        frames_small.append(g)
        lumas.append(float(g.mean()))
    cap.release()

    n = len(frames_small)
    if n < 5:
        return {"frames": n, "black_frames": [], "flash_glitches": [], "dark_dips": []}

    black_frames = [i for i, l in enumerate(lumas) if l < 8.0]
    cuts = []
    for i in range(1, n):
        d = float(np.abs(frames_small[i] - frames_small[i - 1]).mean())
        if d >= 28.0:
            cuts.append((i, round(d, 2)))

    # A "flash glitch" = two big cuts within 1..max_flash_frames (brief wrong/stale frame inserted between two scenes!)
    flash_glitches = []
    for idx in range(len(cuts) - 1):
        f_a, d_a = cuts[idx]
        f_b, d_b = cuts[idx + 1]
        gap = f_b - f_a
        if 1 <= gap <= max_flash_frames:
            flash_glitches.append({
                "start_frame": f_a,
                "end_frame": f_b - 1,
                "len_frames": gap,
                "time_s": round(f_a / fps, 3),
                "diffs": [d_a, d_b],
            })

    # A "dark dip" = sudden >= 22 luma drop that bounces back >= 18 luma within 1..6 frames
    dark_dips = []
    for i in range(1, n - 6):
        drop = lumas[i - 1] - lumas[i]
        if drop >= 22.0:
            rec = max(lumas[i + 1 : i + 7]) - lumas[i]
            if rec >= 18.0:
                dark_dips.append({"frame": i, "time_s": round(i / fps, 3), "drop": round(drop, 1), "bounce": round(rec, 1)})

    return {
        "frames": n,
        "cuts_found": len(cuts),
        "black_frames": black_frames[:10],
        "flash_glitches": flash_glitches[:10],
        "dark_dips": dark_dips[:10],
    }


def verify_mp4(path: str, min_dur: float = 15.0, strict_glitch_check: bool = True) -> dict:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Missing MP4: {path}")
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.run([ff, "-i", path], capture_output=True, text=True)
    info = proc.stderr

    has_video = "Video: h264" in info
    has_audio = "Audio: aac" in info
    dm = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", info)
    dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3)) if dm else 0.0
    rm = re.search(r"(\d{3,4}x\d{3,4})", info)
    res = rm.group(1) if rm else "unknown"
    size_mb = round(os.path.getsize(path) / (1024 * 1024), 2)

    glitch = scan_frame_glitches(path)
    glitch_ok = (len(glitch["black_frames"]) == 0 and len(glitch["flash_glitches"]) == 0 and len(glitch["dark_dips"]) == 0)
    ok = has_video and has_audio and dur >= min_dur and (glitch_ok if strict_glitch_check else True)

    report = {
        "path": path,
        "resolution": res,
        "duration_s": round(dur, 2),
        "size_mb": size_mb,
        "video_h264": has_video,
        "audio_aac": has_audio,
        "frames": glitch["frames"],
        "cuts_found": glitch["cuts_found"],
        "black_frames": len(glitch["black_frames"]),
        "flash_glitches": glitch["flash_glitches"],
        "dark_dips": glitch["dark_dips"],
        "ok": ok,
    }
    print(f"[qa] {report}")
    if not ok:
        raise RuntimeError(f"QA check failed: {report}")
    return report


if __name__ == "__main__":
    verify_mp4(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 15.0)
