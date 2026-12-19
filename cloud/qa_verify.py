"""Lightweight QA check for rendered MP4s using bundled imageio-ffmpeg."""
import os
import re
import subprocess
import sys
import imageio_ffmpeg


def verify_mp4(path: str, min_dur: float = 15.0) -> dict:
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

    ok = has_video and has_audio and dur >= min_dur
    report = {"path": path, "resolution": res, "duration_s": round(dur, 2), "size_mb": size_mb, "video_h264": has_video, "audio_aac": has_audio, "ok": ok}
    print(f"[qa] {report}")
    if not ok:
        raise RuntimeError(f"QA check failed: {report}")
    return report


if __name__ == "__main__":
    verify_mp4(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 15.0)
