import React, { useMemo } from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

export type WordItem = { text: string; start: number; end: number };
export type SceneItem = {
  start: number;
  end: number;
  headline: string;
  headlineColor: 'red' | 'green' | 'white';
  panel: string;
  overlay?: string;
  badge?: string;
  timer?: number;
  blueprint?: boolean;
};

export type JobData = {
  mode: 'short' | 'long';
  id: string;
  title: string;
  kicker: string;
  duration: number;
  audioFile: string;
  bgVideo?: string;
  bgVideoOpacity?: number;
  gsOverlay?: string;
  style?: {
    bg_primary?: string;
    bg_glow?: string;
    text_primary?: string;
    accent_target?: string;
    accent_cue?: string;
    accent_muted?: string;
  };
  video?: {
    fps?: number;
    bg_music_volume?: number;
    sfx_volume?: number;
  };
  words: WordItem[];
  scenes: SceneItem[];
};

const RED_WORDS = new Set(['stop', 'mistake', 'pain', 'sag', 'wide', 'wrong', 'ego', 'burn', 'flat', 'never', 'ruins', 'kill', 'kills', 'hurt', 'skip', 'lower']);
const GREEN_WORDS = new Set(['control', 'three', 'one', 'slow', 'full', 'stretch', 'pause', 'squeeze', 'rigid', 'plank', 'brace', 'lats', 'wings', 'consistency', 'save', 'reps', 'sets', 'clean']);

const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9]/g, '');

export const MinimalMangaVideo: React.FC<{ job: JobData; orientation: 'vertical' | 'horizontal' }> = ({
  job,
  orientation,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;
  const isV = orientation === 'vertical';

  const bgPrimary = job.style?.bg_primary || '#06060A';
  const bgGlow = job.style?.bg_glow || '#1B0B2E';
  const textPrimary = job.style?.text_primary || '#F8FAFC';
  const accentRed = job.style?.accent_target || '#E11D48';
  const accentGreen = job.style?.accent_cue || '#10B981';
  const accentMuted = job.style?.accent_muted || '#94A3B8';

  const sceneIdx = job.scenes.findIndex((s, i) => (i === job.scenes.length - 1 ? t >= s.start : t >= s.start && t < s.end));
  const scene = job.scenes[Math.max(0, sceneIdx)] || job.scenes[0];
  const sStartF = Math.round((scene?.start || 0) * fps);
  const sEndF = Math.round((scene?.end || 5) * fps);
  const sDurF = Math.max(1, sEndF - sStartF);
  const sFrame = Math.max(0, frame - sStartF);
  const sProg = interpolate(sFrame, [0, sDurF], [0, 1], { extrapolateRight: 'clamp' });

  const enter = spring({ frame: sFrame, fps, config: { damping: 16, stiffness: 210 } });
  const scale = interpolate(sProg, [0, 1], [1.0, 1.06]);
  const progressPct = (frame / Math.max(1, durationInFrames - 1)) * 100;

  // Group words into wide-spaced minimalist chunks
  const chunks = useMemo(() => {
    const out: { words: WordItem[]; start: number; end: number }[] = [];
    let cur: WordItem[] = [];
    const maxW = isV ? 3 : 5;
    for (const w of job.words || []) {
      const prev = cur[cur.length - 1];
      const pause = prev ? w.start - prev.end : 0;
      if (cur.length > 0 && (cur.length >= maxW || pause > 0.28)) {
        out.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end + 0.16 });
        cur = [];
      }
      cur.push(w);
    }
    if (cur.length) out.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end + 0.35 });
    return out;
  }, [job.words, isV]);

  const activeChunk = chunks.find((c, i) => {
    const nextStart = chunks[i + 1]?.start ?? c.end + 0.3;
    return t >= c.start - 0.04 && t < Math.min(c.end + 0.22, nextStart);
  });

  const headColor =
    scene?.headlineColor === 'red' ? accentRed : scene?.headlineColor === 'green' ? accentGreen : textPrimary;

  return (
    <AbsoluteFill style={{ backgroundColor: bgPrimary, overflow: 'hidden' }}>
      {/* Ultra-minimal obsidian radial vignette */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 48%, ${bgGlow} 0%, ${bgPrimary} 76%)`,
        }}
      />

      {/* Optional User Looping Background Video */}
      {job.bgVideo ? (
        <AbsoluteFill style={{ opacity: job.bgVideoOpacity ?? 0.35 }}>
          <Loop durationInFrames={fps * 15}>
            <OffthreadVideo src={staticFile(job.bgVideo)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} muted />
          </Loop>
        </AbsoluteFill>
      ) : null}

      {/* Subtle hairline grid texture for minimal aesthetic */}
      <AbsoluteFill
        style={{
          backgroundImage: 'linear-gradient(rgba(248,250,252,0.025) 1px, transparent 1px), linear-gradient(90deg, rgba(248,250,252,0.025) 1px, transparent 1px)',
          backgroundSize: '84px 84px',
        }}
      />

      {/* Main Layout: Vertical (9:16) vs Horizontal (16:9) */}
      <AbsoluteFill
        style={{
          display: 'flex',
          flexDirection: isV ? 'column' : 'row',
          alignItems: 'center',
          justifyContent: 'center',
          padding: isV ? '150px 64px 290px' : '90px 110px 160px',
          gap: isV ? 42 : 72,
        }}
      >
        {/* Minimalist Art Stage */}
        {!scene?.blueprint ? (
          <div
            style={{
              width: isV ? 740 : 620,
              height: isV ? 740 : 620,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              position: 'relative',
              transform: `scale(${0.95 + 0.05 * enter})`,
              opacity: enter,
            }}
          >
            <Img
              src={staticFile(scene.panel)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'contain',
                transform: `scale(${scale})`,
                borderRadius: scene.panel.endsWith('.svg') ? 0 : 20,
                WebkitMaskImage: scene.panel.endsWith('.svg')
                  ? undefined
                  : 'radial-gradient(ellipse at center, black 64%, transparent 100%)',
                maskImage: scene.panel.endsWith('.svg')
                  ? undefined
                  : 'radial-gradient(ellipse at center, black 64%, transparent 100%)',
              }}
            />

            {/* Rich Minimal Biomechanical Overlays */}
            {scene.overlay === 'blades_down' ? (
              <svg width="100%" height="100%" viewBox="0 0 800 800" style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
                {[215, 585].map((cx, i) => (
                  <g key={i} transform={`translate(${cx}, ${370 + Math.sin(sFrame * 0.18) * 18})`}>
                    <line x1="0" y1="-44" x2="0" y2="42" stroke={accentGreen} strokeWidth="14" strokeLinecap="round" />
                    <polygon points="-26,28 26,28 0,72" fill={accentGreen} />
                  </g>
                ))}
              </svg>
            ) : null}

            {scene.overlay === 'elbows_pockets' ? (
              <svg width="100%" height="100%" viewBox="0 0 800 800" style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
                <path d="M210 310 Q150 470 290 590" fill="none" stroke={accentGreen} strokeWidth="12" strokeLinecap="round" strokeDasharray="380" strokeDashoffset={380 * (1 - Math.min(1, sProg * 1.8))} />
                <path d="M590 310 Q650 470 510 590" fill="none" stroke={accentGreen} strokeWidth="12" strokeLinecap="round" strokeDasharray="380" strokeDashoffset={380 * (1 - Math.min(1, sProg * 1.8))} />
              </svg>
            ) : null}

            {scene.overlay === 'plank_line' ? (
              <svg width="100%" height="100%" viewBox="0 0 800 800" style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
                <line x1="120" y1="590" x2={120 + 540 * Math.min(1, sProg * 2.2)} y2={590 - 210 * Math.min(1, sProg * 2.2)} stroke={accentGreen} strokeWidth="8" strokeDasharray="20 12" strokeLinecap="round" />
              </svg>
            ) : null}

            {scene.overlay === 'red_x_flash' ? (
              <svg width="360" height="360" viewBox="0 0 360 360" style={{ position: 'absolute', opacity: 0.65 + 0.25 * Math.sin(sFrame * 0.45), pointerEvents: 'none' }}>
                <line x1="65" y1="65" x2="295" y2="295" stroke={accentRed} strokeWidth="30" strokeLinecap="round" />
                <line x1="295" y1="65" x2="65" y2="295" stroke={accentRed} strokeWidth="30" strokeLinecap="round" />
              </svg>
            ) : null}

            {scene.overlay === 'elbows_45' ? (
              <div style={{ position: 'absolute', top: 24, left: 24, border: `2px solid ${accentGreen}`, background: 'rgba(6,6,10,0.88)', borderRadius: 16, padding: '10px 20px', fontFamily: 'Impact, sans-serif', fontSize: 42, color: accentGreen }}>
                45°
              </div>
            ) : null}

            {scene.overlay === 'grip_check' ? (
              <div style={{ position: 'absolute', bottom: 24, right: 24, border: `2px solid ${accentGreen}`, background: 'rgba(6,6,10,0.9)', borderRadius: 999, padding: '10px 22px', fontFamily: 'monospace', fontSize: 20, fontWeight: 700, color: accentGreen }}>
                ✓ THUMBS UNDER
              </div>
            ) : null}

            {scene.overlay === 'lower_back_warn' ? (
              <div style={{ position: 'absolute', top: 24, left: '50%', transform: 'translateX(-50%)', border: `2px solid ${accentRed}`, background: 'rgba(30,6,12,0.92)', borderRadius: 999, padding: '10px 24px', fontFamily: 'monospace', fontSize: 18, fontWeight: 700, color: accentRed, whiteSpace: 'nowrap' }}>
                ⚠ NO LOWER BACK ARCH
              </div>
            ) : null}

            {/* Optional Countdown Timer */}
            {scene.timer && scene.timer > 0 ? (
              <div
                style={{
                  position: 'absolute',
                  top: 24,
                  right: 24,
                  width: 108,
                  height: 108,
                  borderRadius: 999,
                  background: 'rgba(6,6,10,0.86)',
                  border: `2px solid ${accentGreen}`,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontFamily: 'Impact, "Arial Black", sans-serif',
                  fontSize: 44,
                  color: accentGreen,
                }}
              >
                {Math.max(1, Math.ceil((1 - sProg) * scene.timer))}s
              </div>
            ) : null}
          </div>
        ) : (
          /* Minimalist Screenshot-able Summary Blueprint Card */
          <div
            style={{
              width: isV ? '100%' : 860,
              background: 'rgba(12,12,20,0.92)',
              border: '1px solid rgba(248,250,252,0.16)',
              borderRadius: 24,
              padding: isV ? '44px 36px' : '40px 44px',
              transform: `scale(${0.95 + 0.05 * enter})`,
              opacity: enter,
            }}
          >
            <div style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 18, letterSpacing: 4, color: accentGreen, fontWeight: 700, marginBottom: 8 }}>
              SAVE THIS BLUEPRINT
            </div>
            <div style={{ fontFamily: 'Impact, "Arial Black", sans-serif', fontSize: isV ? 50 : 46, color: textPrimary, letterSpacing: 1.5, marginBottom: 28 }}>
              {job.title.toUpperCase()}
            </div>
            {job.scenes.filter((s) => !s.blueprint).slice(0, 4).map((s, idx) => (
              <div
                key={idx}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '18px 0',
                  borderTop: '1px solid rgba(248,250,252,0.1)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
                  <span style={{ fontFamily: 'monospace', fontSize: 22, color: accentGreen }}>0{idx + 1}</span>
                  <span style={{ fontFamily: 'Inter, system-ui, sans-serif', fontSize: 24, fontWeight: 700, color: textPrimary }}>
                    {s.headline}
                  </span>
                </div>
                {s.badge ? (
                  <span
                    style={{
                      fontFamily: 'monospace',
                      fontSize: 20,
                      color: s.headlineColor === 'red' ? accentRed : accentGreen,
                      border: `1px solid ${s.headlineColor === 'red' ? accentRed : accentGreen}`,
                      borderRadius: 999,
                      padding: '4px 14px',
                    }}
                  >
                    {s.badge}
                  </span>
                ) : null}
              </div>
            ))}
          </div>
        )}

        {/* Minimalist Text Column (Side-by-side on 16:9, stacked nicely on 9:16) */}
        {!isV && !scene?.blueprint ? (
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 20 }}>
            <div style={{ fontFamily: 'monospace', fontSize: 20, letterSpacing: 4, color: accentMuted }}>
              {job.kicker}
            </div>
            <div
              style={{
                fontFamily: 'Impact, "Arial Black", sans-serif',
                fontSize: 78,
                lineHeight: 1.0,
                color: headColor,
                letterSpacing: 1.5,
                transform: `translateY(${(1 - enter) * 18}px)`,
                opacity: enter,
              }}
            >
              {scene.headline}
            </div>
            {scene.badge ? (
              <div
                style={{
                  alignSelf: 'flex-start',
                  marginTop: 8,
                  padding: '10px 24px',
                  border: `1.5px solid ${headColor}`,
                  borderRadius: 999,
                  fontFamily: 'monospace',
                  fontSize: 24,
                  letterSpacing: 2,
                  color: headColor,
                }}
              >
                {scene.badge}
              </div>
            ) : null}
          </div>
        ) : null}
      </AbsoluteFill>

      {/* Optional Chroma-Keyed Green-Screen Overlay */}
      {job.gsOverlay ? (
        <AbsoluteFill style={{ pointerEvents: 'none', zIndex: 25 }}>
          {job.gsOverlay.endsWith('.png') ? (
            <Img src={staticFile(job.gsOverlay)} style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
          ) : (
            <Loop durationInFrames={fps * 15}>
              <OffthreadVideo src={staticFile(job.gsOverlay)} style={{ width: '100%', height: '100%', objectFit: 'contain' }} muted />
            </Loop>
          )}
        </AbsoluteFill>
      ) : null}

      {/* Minimal Top Header (9:16) */}
      {isV ? (
        <div
          style={{
            position: 'absolute',
            top: 96,
            left: 56,
            right: 56,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 14,
            textAlign: 'center',
            zIndex: 30,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <span style={{ fontFamily: 'monospace', fontSize: 20, letterSpacing: 4, color: accentMuted }}>
              {job.kicker}
            </span>
            {scene?.badge ? (
              <span
                style={{
                  fontFamily: 'monospace',
                  fontSize: 18,
                  letterSpacing: 1.5,
                  color: headColor,
                  border: `1px solid ${headColor}`,
                  borderRadius: 999,
                  padding: '3px 12px',
                }}
              >
                {scene.badge}
              </span>
            ) : null}
          </div>
          <div
            style={{
              fontFamily: 'Impact, "Arial Black", sans-serif',
              fontSize: 64,
              lineHeight: 1.0,
              color: headColor,
              letterSpacing: 2,
              transform: `translateY(${(1 - enter) * -12}px)`,
              opacity: enter,
            }}
          >
            {scene?.headline}
          </div>
        </div>
      ) : null}

      {/* Wide-Spaced Kinetic Captions (Zero Word Overlap) */}
      {activeChunk ? (
        <div
          style={{
            position: 'absolute',
            left: 60,
            right: 60,
            bottom: isV ? 210 : 72,
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            alignItems: 'center',
            gap: isV ? '12px 30px' : '8px 22px',
            zIndex: 40,
          }}
        >
          {activeChunk.words.map((w, i) => {
            const active = t >= w.start - 0.03 && t <= w.end + 0.08;
            const c = norm(w.text);
            const color = RED_WORDS.has(c) ? accentRed : GREEN_WORDS.has(c) ? accentGreen : textPrimary;
            return (
              <span
                key={`${w.start}-${i}`}
                style={{
                  fontFamily: 'Impact, "Arial Black", sans-serif',
                  fontSize: isV ? 68 : 48,
                  textTransform: 'uppercase',
                  letterSpacing: 2,
                  padding: '0 4px',
                  color,
                  opacity: active ? 1 : 0.78,
                  transform: active ? 'scale(1.09)' : 'scale(1)',
                  textShadow: '0 4px 18px rgba(0,0,0,0.9)',
                  display: 'inline-block',
                }}
              >
                {w.text}
              </span>
            );
          })}
        </div>
      ) : null}

      {/* Hairline Minimal Progress Bar */}
      <div
        style={{
          position: 'absolute',
          left: isV ? 56 : 80,
          right: isV ? 56 : 80,
          bottom: isV ? 88 : 34,
          height: 3,
          background: 'rgba(248,250,252,0.12)',
          overflow: 'hidden',
          zIndex: 45,
        }}
      >
        <div
          style={{
            width: `${progressPct}%`,
            height: '100%',
            background: accentGreen,
          }}
        />
      </div>

      {/* Audio Tracks */}
      {job.audioFile ? <Audio src={staticFile(job.audioFile)} volume={1.0} /> : null}
      <Loop durationInFrames={fps * 36}>
        <Audio src={staticFile('audio/bg_beat.wav')} volume={job.video?.bg_music_volume ?? 0.16} />
      </Loop>
      {job.scenes.map((s, idx) =>
        idx > 0 ? (
          <Sequence key={idx} from={Math.round(s.start * fps)} durationInFrames={20}>
            <Audio src={staticFile(s.headlineColor === 'red' ? 'audio/sfx_buzz.wav' : 'audio/sfx_snap.wav')} volume={job.video?.sfx_volume ?? 0.45} />
          </Sequence>
        ) : null
      )}
    </AbsoluteFill>
  );
};
