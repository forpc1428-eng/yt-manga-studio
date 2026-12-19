"""Generate clean, royalty-free default audio, minimal manga-ink SVGs, and 100 gym topics."""
import json
import os
import wave
import numpy as np
from scipy.signal import butter, filtfilt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "assets", "audio")
TPL_DIR = os.path.join(ROOT, "assets", "templates")
CFG_DIR = os.path.join(ROOT, "config")
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(TPL_DIR, exist_ok=True)
os.makedirs(CFG_DIR, exist_ok=True)


def write_wav(path, samples, sr=44100):
    samples = np.clip(samples, -1.0, 1.0)
    pcm = (samples * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def lowpass(sig, cutoff, sr=44100, order=4):
    b, a = butter(order, cutoff / (sr / 2), btype="low")
    return filtfilt(b, a, sig)


def build_audio():
    sr = 44100
    rng = np.random.default_rng(7)

    # 1. Sub hit
    t = np.linspace(0, 0.45, int(sr * 0.45), endpoint=False)
    freq = 105 * np.exp(-t * 6.0) + 38
    hit = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 6.0) * 0.8
    hit += lowpass(rng.normal(0, 1, len(t)), 1800, sr) * np.exp(-t * 32) * 0.18
    write_wav(os.path.join(AUDIO_DIR, "sfx_hit.wav"), hit, sr)

    # 2. Clean whoosh
    t = np.linspace(0, 0.24, int(sr * 0.24), endpoint=False)
    env = np.sin(np.pi * t / 0.24) ** 2
    write_wav(os.path.join(AUDIO_DIR, "sfx_whoosh.wav"), lowpass(rng.normal(0, 1, len(t)), 1600, sr) * env * 0.5, sr)

    # 3. Crisp snap
    t = np.linspace(0, 0.09, int(sr * 0.09), endpoint=False)
    snap = (np.sin(2 * np.pi * 1200 * t) + 0.5 * np.sin(2 * np.pi * 2400 * t)) * np.exp(-t * 55) * 0.45
    write_wav(os.path.join(AUDIO_DIR, "sfx_snap.wav"), snap, sr)

    # 4. Warning buzz
    t = np.linspace(0, 0.24, int(sr * 0.24), endpoint=False)
    buzz = (np.sign(np.sin(2 * np.pi * 140 * t)) + np.sign(np.sin(2 * np.pi * 150 * t))) * 0.25
    write_wav(os.path.join(AUDIO_DIR, "sfx_buzz.wav"), lowpass(buzz, 800, sr) * np.exp(-t * 7.0) * 0.55, sr)

    # 5. Timer tick
    t = np.linspace(0, 0.05, int(sr * 0.05), endpoint=False)
    tick = np.sin(2 * np.pi * 1700 * t) * np.exp(-t * 70) * 0.35
    write_wav(os.path.join(AUDIO_DIR, "sfx_tick.wav"), tick, sr)

    # 6. Minimal obsidian pulse loop (36s @ 100 BPM)
    dur = 36.0
    n = int(sr * dur)
    bg = np.zeros(n)
    ta = np.linspace(0, dur, n, endpoint=False)
    drone = 0.09 * np.sin(2 * np.pi * 55.0 * ta) + 0.05 * np.sin(2 * np.pi * 82.41 * ta)
    drone *= 0.72 + 0.28 * np.sin(2 * np.pi * 0.25 * ta)
    bg += drone

    beat_len = 0.60
    kt = np.linspace(0, 0.22, int(sr * 0.22), endpoint=False)
    kick = np.sin(2 * np.pi * np.cumsum(98 * np.exp(-kt * 16) + 40) / sr) * np.exp(-kt * 12) * 0.28
    ht = np.linspace(0, 0.04, int(sr * 0.04), endpoint=False)
    hat = (rng.normal(0, 1, len(ht)) - lowpass(rng.normal(0, 1, len(ht)), 4200, sr)) * np.exp(-ht * 90) * 0.04
    idx, b = 0, 0
    while idx < n:
        p = int(idx)
        if b % 2 == 0:
            e = min(n, p + len(kick))
            bg[p:e] += kick[:e - p]
        e2 = min(n, p + len(hat))
        bg[p:e2] += hat[:e2 - p]
        idx += beat_len * sr
        b += 1
    write_wav(os.path.join(AUDIO_DIR, "bg_beat.wav"), lowpass(bg, 5800, sr) * 0.55, sr)
    print("Generated 6 clean default WAV files in assets/audio/")


def svg_wrap(body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800" fill="none">
  <defs>
    <filter id="glowR" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="glowG" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <pattern id="hatch" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
      <line x1="0" y1="0" x2="0" y2="12" stroke="#0B0B10" stroke-width="2.5" opacity="0.45"/>
    </pattern>
  </defs>
  {body}
</svg>
"""


def build_svgs():
    svgs = {
        "back_lats": """
          <circle cx="400" cy="145" r="56" stroke="#F8FAFC" stroke-width="8" fill="#14141F"/>
          <path d="M290 230 Q400 185 510 230 L565 295 L535 350 L495 310 L470 540 L330 540 L305 310 L265 350 L235 295 Z" fill="#111118" stroke="#F8FAFC" stroke-width="8" stroke-linejoin="round"/>
          <path d="M312 285 L388 380 L368 485 L330 430 Z" fill="#E11D48" stroke="#F8FAFC" stroke-width="4" filter="url(#glowR)"/>
          <path d="M488 285 L412 380 L432 485 L470 430 Z" fill="#E11D48" stroke="#F8FAFC" stroke-width="4" filter="url(#glowR)"/>
          <path d="M312 285 L388 380 L368 485 L330 430 Z" fill="url(#hatch)"/>
          <path d="M488 285 L412 380 L432 485 L470 430 Z" fill="url(#hatch)"/>
          <line x1="400" y1="215" x2="400" y2="540" stroke="#F8FAFC" stroke-width="5" stroke-dasharray="12 10" opacity="0.5"/>
          <path d="M235 295 L185 455 M565 295 L615 455" stroke="#F8FAFC" stroke-width="16" stroke-linecap="round"/>
          <rect x="318" y="540" width="164" height="140" rx="18" fill="#0B0B12" stroke="#F8FAFC" stroke-width="7"/>
        """,
        "pullup": """
          <line x1="90" y1="150" x2="710" y2="150" stroke="#F8FAFC" stroke-width="16" stroke-linecap="round"/>
          <line x1="120" y1="150" x2="120" y2="700" stroke="#475569" stroke-width="8"/>
          <line x1="680" y1="150" x2="680" y2="700" stroke="#475569" stroke-width="8"/>
          <circle cx="400" cy="275" r="46" fill="#14141F" stroke="#F8FAFC" stroke-width="7"/>
          <path d="M290 150 L290 250 L330 330 M510 150 L510 250 L470 330" stroke="#F8FAFC" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M330 330 L470 330 L448 505 L352 505 Z" fill="#111118" stroke="#F8FAFC" stroke-width="7" stroke-linejoin="round"/>
          <path d="M338 355 L392 420 L370 475 Z" fill="#E11D48" filter="url(#glowR)"/>
          <path d="M462 355 L408 420 L430 475 Z" fill="#E11D48" filter="url(#glowR)"/>
          <path d="M358 505 L380 650 M442 505 L410 650" stroke="#F8FAFC" stroke-width="20" stroke-linecap="round"/>
          <circle cx="290" cy="150" r="14" fill="#10B981" filter="url(#glowG)"/>
          <circle cx="510" cy="150" r="14" fill="#10B981" filter="url(#glowG)"/>
        """,
        "row": """
          <rect x="110" y="230" width="580" height="28" rx="6" fill="#F8FAFC"/>
          <rect x="135" y="258" width="22" height="390" fill="#94A3B8"/>
          <rect x="643" y="258" width="22" height="390" fill="#94A3B8"/>
          <line x1="165" y1="620" x2="585" y2="415" stroke="#10B981" stroke-width="7" stroke-dasharray="18 12" filter="url(#glowG)"/>
          <circle cx="575" cy="400" r="38" fill="#14141F" stroke="#F8FAFC" stroke-width="7"/>
          <line x1="535" y1="430" x2="180" y2="610" stroke="#F8FAFC" stroke-width="32" stroke-linecap="round"/>
          <line x1="485" y1="455" x2="485" y2="255" stroke="#F8FAFC" stroke-width="20" stroke-linecap="round"/>
          <ellipse cx="470" cy="470" rx="46" ry="22" transform="rotate(-26 470 470)" fill="#E11D48" filter="url(#glowR)"/>
          <circle cx="176" cy="618" r="20" stroke="#10B981" stroke-width="6" fill="none" filter="url(#glowG)"/>
        """,
        "towel_pull": """
          <rect x="140" y="340" width="22" height="120" rx="10" fill="#F8FAFC" filter="url(#glowG)"/>
          <line x1="162" y1="355" x2="310" y2="335" stroke="#F8FAFC" stroke-width="18" stroke-linecap="round"/>
          <line x1="162" y1="445" x2="310" y2="465" stroke="#F8FAFC" stroke-width="18" stroke-linecap="round"/>
          <circle cx="295" cy="400" r="42" fill="#14141F" stroke="#F8FAFC" stroke-width="7"/>
          <rect x="330" y="328" width="190" height="144" rx="40" fill="#111118" stroke="#F8FAFC" stroke-width="7"/>
          <path d="M350 348 L475 365 L455 390 L345 385 Z" fill="#E11D48" filter="url(#glowR)"/>
          <path d="M350 452 L475 435 L455 410 L345 415 Z" fill="#E11D48" filter="url(#glowR)"/>
          <line x1="520" y1="370" x2="680" y2="375" stroke="#F8FAFC" stroke-width="22" stroke-linecap="round"/>
          <line x1="520" y1="430" x2="680" y2="425" stroke="#F8FAFC" stroke-width="22" stroke-linecap="round"/>
          <path d="M190 295 L285 295" stroke="#10B981" stroke-width="8" stroke-linecap="round"/>
          <polygon points="285,278 320,295 285,312" fill="#10B981"/>
        """,
        "pushup": """
          <line x1="90" y1="590" x2="710" y2="590" stroke="#475569" stroke-width="6"/>
          <circle cx="565" cy="365" r="38" fill="#14141F" stroke="#F8FAFC" stroke-width="7"/>
          <line x1="530" y1="400" x2="185" y2="565" stroke="#F8FAFC" stroke-width="32" stroke-linecap="round"/>
          <line x1="510" y1="412" x2="520" y2="585" stroke="#F8FAFC" stroke-width="20" stroke-linecap="round"/>
          <ellipse cx="485" cy="430" rx="44" ry="20" transform="rotate(-24 485 430)" fill="#E11D48" filter="url(#glowR)"/>
          <line x1="185" y1="565" x2="540" y2="395" stroke="#10B981" stroke-width="6" stroke-dasharray="16 12"/>
        """,
        "shoulder": """
          <circle cx="400" cy="180" r="52" fill="#14141F" stroke="#F8FAFC" stroke-width="8"/>
          <path d="M275 295 Q400 245 525 295 L485 520 L315 520 Z" fill="#111118" stroke="#F8FAFC" stroke-width="8"/>
          <circle cx="275" cy="300" r="52" fill="#E11D48" stroke="#F8FAFC" stroke-width="6" filter="url(#glowR)"/>
          <circle cx="525" cy="300" r="52" fill="#E11D48" stroke="#F8FAFC" stroke-width="6" filter="url(#glowR)"/>
          <path d="M235 320 L135 280 M565 320 L665 280" stroke="#F8FAFC" stroke-width="18" stroke-linecap="round"/>
          <path d="M120 250 L150 220 M680 250 L650 220" stroke="#10B981" stroke-width="8" stroke-linecap="round"/>
        """,
        "arms": """
          <path d="M210 530 L210 340 L370 250 L500 320 L585 215" stroke="#F8FAFC" stroke-width="46" stroke-linecap="round" stroke-linejoin="round"/>
          <ellipse cx="430" cy="275" rx="68" ry="44" transform="rotate(-12 430 275)" fill="#E11D48" stroke="#F8FAFC" stroke-width="5" filter="url(#glowR)"/>
          <path d="M295 450 Q400 410 500 450" stroke="#10B981" stroke-width="8" stroke-dasharray="12 10"/>
          <circle cx="590" cy="210" r="34" fill="#F8FAFC"/>
        """,
        "core": """
          <line x1="90" y1="540" x2="710" y2="540" stroke="#475569" stroke-width="6"/>
          <circle cx="200" cy="365" r="36" fill="#14141F" stroke="#F8FAFC" stroke-width="7"/>
          <line x1="240" y1="395" x2="625" y2="495" stroke="#F8FAFC" stroke-width="34" stroke-linecap="round"/>
          <line x1="255" y1="405" x2="255" y2="532" stroke="#F8FAFC" stroke-width="20" stroke-linecap="round"/>
          <line x1="255" y1="532" x2="320" y2="532" stroke="#F8FAFC" stroke-width="18" stroke-linecap="round"/>
          <rect x="355" y="405" width="120" height="54" rx="14" transform="rotate(14 415 432)" fill="#E11D48" stroke="#F8FAFC" stroke-width="4" filter="url(#glowR)"/>
          <line x1="220" y1="345" x2="640" y2="455" stroke="#10B981" stroke-width="6" stroke-dasharray="16 10"/>
        """,
        "legs": """
          <line x1="120" y1="670" x2="680" y2="670" stroke="#475569" stroke-width="6"/>
          <circle cx="430" cy="185" r="42" fill="#14141F" stroke="#F8FAFC" stroke-width="7"/>
          <line x1="415" y1="230" x2="310" y2="415" stroke="#F8FAFC" stroke-width="30" stroke-linecap="round"/>
          <line x1="310" y1="415" x2="485" y2="435" stroke="#E11D48" stroke-width="36" stroke-linecap="round" filter="url(#glowR)"/>
          <line x1="485" y1="435" x2="435" y2="660" stroke="#F8FAFC" stroke-width="26" stroke-linecap="round"/>
          <line x1="415" y1="265" x2="545" y2="305" stroke="#F8FAFC" stroke-width="16" stroke-linecap="round"/>
        """,
        "posture": """
          <line x1="400" y1="120" x2="400" y2="680" stroke="#10B981" stroke-width="5" stroke-dasharray="16 12"/>
          <circle cx="400" cy="195" r="44" fill="#14141F" stroke="#F8FAFC" stroke-width="7"/>
          <rect x="348" y="255" width="104" height="225" rx="28" fill="#111118" stroke="#F8FAFC" stroke-width="7"/>
          <path d="M400 260 Q416 320 400 375 Q384 425 400 475" stroke="#E11D48" stroke-width="10" fill="none" stroke-linecap="round" filter="url(#glowR)"/>
          <line x1="378" y1="480" x2="378" y2="670" stroke="#F8FAFC" stroke-width="22" stroke-linecap="round"/>
          <line x1="422" y1="480" x2="422" y2="670" stroke="#F8FAFC" stroke-width="22" stroke-linecap="round"/>
        """,
        "nutrition": """
          <circle cx="400" cy="400" r="230" fill="#0E0E16" stroke="#F8FAFC" stroke-width="8"/>
          <path d="M400 400 L400 185 A215 215 0 0 1 615 400 Z" fill="#E11D48" opacity="0.92" filter="url(#glowR)"/>
          <path d="M400 400 L615 400 A215 215 0 0 1 250 555 Z" fill="#10B981" opacity="0.88" filter="url(#glowG)"/>
          <path d="M400 400 L250 555 A215 215 0 0 1 400 185 Z" fill="#1E293B" stroke="#F8FAFC" stroke-width="4"/>
          <circle cx="400" cy="400" r="52" fill="#06060A" stroke="#F8FAFC" stroke-width="6"/>
        """,
        "mindset": """
          <line x1="120" y1="620" x2="680" y2="620" stroke="#F8FAFC" stroke-width="6"/>
          <rect x="150" y="530" width="66" height="90" rx="8" fill="#1E293B" stroke="#F8FAFC" stroke-width="4"/>
          <rect x="255" y="455" width="66" height="165" rx="8" fill="#334155" stroke="#F8FAFC" stroke-width="4"/>
          <rect x="360" y="370" width="66" height="250" rx="8" fill="#475569" stroke="#F8FAFC" stroke-width="4"/>
          <rect x="465" y="275" width="66" height="345" rx="8" fill="#E11D48" stroke="#F8FAFC" stroke-width="4" filter="url(#glowR)"/>
          <rect x="570" y="170" width="66" height="450" rx="8" fill="#10B981" stroke="#F8FAFC" stroke-width="4" filter="url(#glowG)"/>
          <path d="M165 490 L300 405 L430 305 L600 125" stroke="#F8FAFC" stroke-width="8" stroke-linecap="round" fill="none"/>
          <polygon points="585,112 622,102 612,140" fill="#F8FAFC"/>
        """,
    }
    for name, body in svgs.items():
        with open(os.path.join(TPL_DIR, f"{name}.svg"), "w", encoding="utf-8") as f:
            f.write(svg_wrap(body))
    print(f"Generated {len(svgs)} clean minimal SVG templates in assets/templates/")


def build_topics():
    shorts = [
        # Lats & Back (1-12)
        ("lats", "back_lats", "Why Your Lats Never Grow From Rows"),
        ("lats", "pullup", "The 2-Second Scapular Rule Before Every Pull-Up"),
        ("lats", "row", "No Pull-Up Bar? Use Your Dining Table"),
        ("lats", "towel_pull", "The Towel Hack That Wakes Up Dead Lats"),
        ("lats", "back_lats", "3-Move Home Lat Blueprint (Zero Gym)"),
        ("lats", "pullup", "Drive Your Elbows Into Your Back Pockets"),
        ("lats", "row", "Inverted Row Mistake: Why Hip Sag Kills Gains"),
        ("lats", "back_lats", "Width vs Thickness: Train the Right Angle"),
        ("lats", "towel_pull", "Why Mind-Muscle Connection Fixes Flat Backs"),
        ("lats", "pullup", "Stop Flaring Elbows Out on Lat Pulldowns"),
        ("lats", "row", "45-Degree Elbows: The Sweet Spot for Mid-Back"),
        ("lats", "back_lats", "Dead Hang Decompression for Bigger Lats"),
        # Pull-Ups (13-22)
        ("pullups", "pullup", "Stop Doing Ultra-Wide Grip Pull-Ups"),
        ("pullups", "pullup", "Thumbs Over vs Thumbs Under on Pull-Ups"),
        ("pullups", "pullup", "Can't Do 1 Pull-Up? Do 3-Second Negatives"),
        ("pullups", "pullup", "Zero to 10 Pull-Ups: Exact Weekly Progression"),
        ("pullups", "pullup", "Why Swinging Legs Ruins Your Pull-Up Strength"),
        ("pullups", "pullup", "Chin-Ups vs Pull-Ups: Which Builds Bigger Lats"),
        ("pullups", "pullup", "Fix Dead-Hang Shoulder Pain in 10 Seconds"),
        ("pullups", "pullup", "Pause at the Top for 1 Second to Explode Growth"),
        ("pullups", "pullup", "Grease the Groove: Double Your Pull-Up Reps"),
        ("pullups", "pullup", "Why Partial Pull-Ups Beat Half-Rep Ego Pulling"),
        # Chest & Push-Ups (23-34)
        ("chest", "pushup", "Why Your Push-Ups Only Hurt Your Shoulders"),
        ("chest", "pushup", "Tuck Elbows to 45 Degrees for Instant Chest Activation"),
        ("chest", "pushup", "3-Second Negative Push-Ups Build Serious Mass"),
        ("chest", "pushup", "Decline Push-Ups Hit Upper Chest Without a Bench"),
        ("chest", "pushup", "Diamond Push-Ups: Triceps vs Inner Chest Truth"),
        ("chest", "pushup", "Stop Letting Your Lower Back Sag on Push-Ups"),
        ("chest", "pushup", "Hands Too Wide? Here Is the Real Chest Grip"),
        ("chest", "pushup", "Deficit Push-Ups: Add 30% More Stretch at Home"),
        ("chest", "pushup", "Slow Eccentric Push-Up Challenge (10 Reps Only)"),
        ("chest", "pushup", "Fix Wrist Pain During Push-Ups With 1 Grip Shift"),
        ("chest", "pushup", "Archer Push-Ups: Build One-Arm Strength at Home"),
        ("chest", "pushup", "Chest Squeeze Cue: Push Hands Together Without Moving"),
        # Shoulders (35-44)
        ("shoulders", "shoulder", "Build 3D Shoulders at Home With Pike Push-Ups"),
        ("shoulders", "shoulder", "Side Delt Fix: Stop Shrugging on Lateral Raises"),
        ("shoulders", "shoulder", "Why Rear Delts Create the Wide Aesthetic Look"),
        ("shoulders", "shoulder", "Backpack Lateral Raises for Capped Shoulders"),
        ("shoulders", "shoulder", "Handstand Wall Hold: 30 Seconds for Boulder Delts"),
        ("shoulders", "shoulder", "Fix Rounded Shoulders With 1 Daily Pull Exercise"),
        ("shoulders", "shoulder", "Lead With Your Pinky or Thumb on Side Raises?"),
        ("shoulders", "shoulder", "Front Delts Are Overtrained: Do More Rear Delts"),
        ("shoulders", "shoulder", "Shoulder Blade Mobility Warm-Up in 60 Seconds"),
        ("shoulders", "shoulder", "Towel Face Pulls Fix Desk Posture Fast"),
        # Arms (45-54)
        ("arms", "arms", "Why Triceps Are 2/3 of Your Arm Size"),
        ("arms", "arms", "Chair Dips Mistake That Destroys Your Rotator Cuff"),
        ("arms", "arms", "Towel Bicep Curls: Maximum Tension Zero Dumbbells"),
        ("arms", "arms", "Supinate Your Wrist for Peak Bicep Contraction"),
        ("arms", "arms", "Bodyweight Skullcrushers on Any Kitchen Counter"),
        ("arms", "arms", "Forearm Grip Trick: Hang 60 Seconds a Day"),
        ("arms", "arms", "Chin-Up Hold at 90 Degrees Blasts Biceps"),
        ("arms", "arms", "Stop Swinging Your Torso During Every Curl"),
        ("arms", "arms", "Full Elbow Extension Doubles Tricep Growth"),
        ("arms", "arms", "Simple 2-Move Arm Finisher After Every Workout"),
        # Core & Abs (55-64)
        ("core", "core", "Stop Doing 100 Crunches: Build Abs With Tension"),
        ("core", "core", "Hollow Body Hold: The Real 6-Pack Secret"),
        ("core", "core", "RKC Plank Beats a 5-Minute Boring Plank"),
        ("core", "core", "Hanging Knee Raises: Curl Your Pelvis Up First"),
        ("core", "core", "Dead Bug Exercise Fixes Lower Back Pain & Core"),
        ("core", "core", "Why Vacuum Holds Tighten Your Waistline"),
        ("core", "core", "Bicycle Crunch Mistake Everyone Makes With Their Neck"),
        ("core", "core", "Side Plank Dips for Crisp Oblique Lines"),
        ("core", "core", "Lower Abs Are Trained From the Bottom Up"),
        ("core", "core", "Brace Like You Are About to Take a Punch"),
        # Legs (65-74)
        ("legs", "legs", "Bulgarian Split Squats: Most Brutal Home Leg Move"),
        ("legs", "legs", "Deep Squat Stretch Beats Heavy Half-Reps"),
        ("legs", "legs", "Heel-Elevated Squats Target Quads Without Weights"),
        ("legs", "legs", "Single-Leg Calf Raise Pause Builds Actual Calves"),
        ("legs", "legs", "Glute Bridge Squeeze Fixes Weak Posterior Chain"),
        ("legs", "legs", "Pistol Squat Progression From Zero in 4 Steps"),
        ("legs", "legs", "Wall Sit Burner: 60 Seconds to Iron Quads"),
        ("legs", "legs", "Nordic Curl Setup Using Your Couch or Bed"),
        ("legs", "legs", "Why Skipping Legs Hurts Your Upper Body Hormones"),
        ("legs", "legs", "Tempo Squats (3s Down, 1s Pause) Torch Legs"),
        # Mobility & Posture (75-82)
        ("mobility", "posture", "Fix Nerd Neck in 2 Minutes a Day"),
        ("mobility", "posture", "Thoracic Spine Twist Unlocks Deeper Squats"),
        ("mobility", "posture", "Anterior Pelvic Tilt: Why Your Belly Sticks Out"),
        ("mobility", "posture", "Dead Hang 2 Minutes a Day: Real Spine Benefits"),
        ("mobility", "posture", "90/90 Hip Stretch Unlocks Tight Desk Hips"),
        ("mobility", "posture", "Tight Chest Pulls Shoulders Forward: Open It Fast"),
        ("mobility", "posture", "Ankle Mobility Test You Can Try Right Now"),
        ("mobility", "posture", "Best 3-Minute Morning Mobility Flow"),
        # Nutrition & Fat Loss Basics (83-90)
        ("nutrition", "nutrition", "Protein Math Simplified: How Much You Actually Need"),
        ("nutrition", "nutrition", "Why Drinking Calories Ruins Your Lean Cut"),
        ("nutrition", "nutrition", "10,000 Steps Beats Brutal 45-Minute Running"),
        ("nutrition", "nutrition", "Sleep 6 Hours vs 8 Hours for Muscle Growth"),
        ("nutrition", "nutrition", "Water Before Meals: Simple Fat Loss Habit"),
        ("nutrition", "nutrition", "High-Protein Budget Foods for Students"),
        ("nutrition", "nutrition", "You Cannot Spot-Reduce Belly Fat: Do This Instead"),
        ("nutrition", "nutrition", "Recomp vs Bulk vs Cut: Pick the Right One"),
        # Mindset & Consistency (91-100)
        ("mindset", "mindset", "Consistency Beats Intensity Every Single Time"),
        ("mindset", "mindset", "Progressive Overload Without Buying Heavier Weights"),
        ("mindset", "mindset", "The 2-Day Rule That Stops You From Quitting"),
        ("mindset", "mindset", "Why Training to Failure Every Set Kills Recovery"),
        ("mindset", "mindset", "Rest 2 Minutes Between Hard Sets for More Reps"),
        ("mindset", "mindset", "Track Your Reps or Stay the Same Forever"),
        ("mindset", "mindset", "Why 3 Days a Week Beats 6 Random Gym Days"),
        ("mindset", "mindset", "Your First 90 Days: Realistic Muscle Timeline"),
        ("mindset", "mindset", "Junk Volume Explained in 30 Seconds"),
        ("mindset", "mindset", "One Good Rep Beats Five Sloppy Ego Reps"),
    ]
    assert len(shorts) == 100, f"Expected 100 shorts, got {len(shorts)}"

    longs = [
        ("lats", "back_lats", "Lats Simplified at Home: Complete 3-Move V-Taper Guide"),
        ("pullups", "pullup", "From 0 to 10 Strict Pull-Ups: Full Home Roadmap"),
        ("chest", "pushup", "Build a Wide Chest at Home: Complete Push-Up Blueprint"),
        ("shoulders", "shoulder", "3D Shoulders With Zero Gym: Exact Form & Weekly Plan"),
        ("arms", "arms", "Bigger Arms at Home: Biceps, Triceps & Forearm System"),
        ("core", "core", "Visible Abs Simplified: Tension, Diet & 3-Move Routine"),
        ("legs", "legs", "Home Leg Day That Actually Builds Mass (No Barbell)"),
        ("mobility", "posture", "Fix Posture, Nerd Neck & Rounded Shoulders in 30 Days"),
        ("nutrition", "nutrition", "Lean Physique Nutrition Simplified for Beginners"),
        ("mindset", "mindset", "How to Progress Calisthenics Forever Without Weights"),
        ("lats", "row", "Back Thickness vs Width: Complete Biomechanics Guide"),
        ("chest", "pushup", "Upper, Mid & Lower Chest: Target Every Fiber at Home"),
        ("pullups", "pullup", "Top 7 Pull-Up Mistakes Killing Your Back Gains"),
        ("core", "core", "Why Your Lower Back Hurts & How to Bulletproof Your Core"),
        ("mindset", "mindset", "The Minimalist 3-Day Full-Body Home Workout Blueprint"),
        ("shoulders", "shoulder", "Fix Shoulder Pain While Training Push & Pull"),
        ("legs", "legs", "Knee-Friendly Home Leg Strengthening Complete Guide"),
        ("nutrition", "nutrition", "Body Recomposition Explained: Lose Fat & Build Muscle"),
        ("arms", "arms", "How to Break an Arm Growth Plateau Using Tempo"),
        ("mindset", "mindset", "Sleep, Recovery & Stress: The Hidden Half of Gains"),
        ("lats", "towel_pull", "Mind-Muscle Connection: Actually Feel Every Back Rep"),
        ("pullups", "pullup", "Weighted vs Tempo Pull-Ups: Which Builds More Wings"),
        ("chest", "pushup", "100 Push-Ups a Day Challenge: Real Truth & Better Plan"),
        ("mobility", "posture", "Ultimate 10-Minute Daily Mobility & Warm-Up Routine"),
        ("mindset", "mindset", "Your Complete 90-Day Home Physique Transformation Plan"),
    ]

    data = {
        "niche": "gym_calisthenics",
        "description": "100 default Gym / Calisthenics Shorts + 25 4-minute Long video blueprints. Edit freely or add custom niches in the Control Center.",
        "shorts": [
            {"id": f"s{i+1:03d}", "category": c, "template": t, "title": title}
            for i, (c, t, title) in enumerate(shorts)
        ],
        "longs": [
            {"id": f"l{i+1:03d}", "category": c, "template": t, "title": title}
            for i, (c, t, title) in enumerate(longs)
        ],
    }
    with open(os.path.join(CFG_DIR, "topics.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Generated config/topics.json ({len(shorts)} Shorts + {len(longs)} Longs)")


if __name__ == "__main__":
    build_audio()
    build_svgs()
    build_topics()
