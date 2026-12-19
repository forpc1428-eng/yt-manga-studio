import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

export type SilkyScene = {
  start: number;
  end: number;
  label?: string;
  sublabel?: string;
  accent?: 'white' | 'red' | 'green';
  panel: string;
};

export type SilkyJob = {
  mode: 'short' | 'long';
  title: string;
  duration: number;
  audioFile: string;
  bgVideo?: string;
  gsOverlay?: string;
  style?: {
    bg_primary?: string;
    bg_glow?: string;
    text_primary?: string;
    accent_target?: string;
    accent_cue?: string;
    dissolve_sec?: number;
    show_minimal_titles?: boolean;
  };
  video?: {
    fps?: number;
    ambient_volume?: number;
    whoosh_volume?: number;
  };
  scenes: SilkyScene[];
};

/**
 * Approved silky ultra-minimal renderer:
 * - Zero click-click SFX (warm ambient pad + subtle air whoosh)
 * - Zero camera wobble / zero floating bob (locked rock-solid cinema dolly)
 * - Silky 0.72s cross-dissolves (zero choppy hard cuts)
 * - Occasional minimal breathing milestone titles only (no spammy captions, no red screen spots)
 */
export const SilkyMinimalVideo: React.FC<{ job: SilkyJob; orientation: 'vertical' | 'horizontal' }> = ({
  job,
  orientation,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const isV = orientation === 'vertical';
  const dur = job.duration || 30;
  const dissolve = job.style?.dissolve_sec ?? 0.72;
  const bgPrimary = job.style?.bg_primary || '#05000B';
  const bgGlow = job.style?.bg_glow || '#3E106C';
  const red = job.style?.accent_target || '#E11D48';
  const green = job.style?.accent_cue || '#10B981';
  const showTitles = job.style?.show_minimal_titles !== false;

  return (
    <AbsoluteFill style={{ backgroundColor: bgPrimary, overflow: 'hidden' }}>
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 48%, ${bgGlow} 0%, rgba(20,4,38,0.95) 52%, ${bgPrimary} 88%)`,
          opacity: 0.85,
        }}
      />

      {job.bgVideo ? (
        <AbsoluteFill style={{ opacity: 0.32 }}>
          <Loop durationInFrames={fps * 15}>
            <OffthreadVideo src={staticFile(job.bgVideo)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} muted />
          </Loop>
        </AbsoluteFill>
      ) : null}

      {job.scenes.map((sc, idx) => {
        const enterStart = idx === 0 ? 0 : sc.start - dissolve * 0.5;
        const exitEnd = idx === job.scenes.length - 1 ? dur + 2 : sc.end + dissolve * 0.5;
        if (t < enterStart - 0.1 || t > exitEnd + 0.1) return null;

        const fadeIn =
          idx === 0
            ? interpolate(t, [0, 0.55], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) })
            : interpolate(t, [enterStart, sc.start + dissolve * 0.5], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic) });
        const fadeOut =
          idx === job.scenes.length - 1
            ? 1
            : interpolate(t, [sc.end - dissolve * 0.5, exitEnd], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic) });
        const opacity = Math.min(fadeIn, fadeOut);

        const prog = interpolate(t, [enterStart, exitEnd], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
          easing: Easing.inOut(Easing.quad),
        });
        const zoom = idx % 2 === 0 ? interpolate(prog, [0, 1], [1.0, 1.05]) : interpolate(prog, [0, 1], [1.045, 1.0]);

        const textIn = interpolate(t, [sc.start + 0.18, sc.start + 0.85], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) });
        const textOut = idx === job.scenes.length - 1 ? 1 : interpolate(t, [sc.end - 0.6, sc.end], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
        const accentHex = sc.accent === 'red' ? red : sc.accent === 'green' ? green : '#F8FAFC';

        return (
          <AbsoluteFill key={idx} style={{ opacity, pointerEvents: 'none' }}>
            <AbsoluteFill
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                padding: isV ? '170px 44px 100px' : '120px 140px 80px',
              }}
            >
              <Img
                src={staticFile(sc.panel)}
                style={{
                  maxWidth: '100%',
                  maxHeight: '100%',
                  objectFit: 'contain',
                  transform: `scale(${zoom})`,
                  WebkitMaskImage: sc.panel.endsWith('.svg') ? undefined : 'linear-gradient(to bottom, black 0%, black 90%, transparent 100%)',
                  maskImage: sc.panel.endsWith('.svg') ? undefined : 'linear-gradient(to bottom, black 0%, black 90%, transparent 100%)',
                }}
              />
            </AbsoluteFill>

            {showTitles && sc.label ? (
              <div
                style={{
                  position: 'absolute',
                  top: isV ? 148 : 66,
                  left: 64,
                  right: 64,
                  textAlign: isV ? 'center' : 'left',
                  opacity: Math.min(textIn, textOut),
                }}
              >
                <div
                  style={{
                    fontFamily: 'Impact, "Arial Black", sans-serif',
                    fontSize: isV ? 74 : 58,
                    letterSpacing: 3,
                    color: '#F8FAFC',
                    lineHeight: 1.0,
                    textShadow: '0 6px 24px rgba(0,0,0,0.85)',
                  }}
                >
                  {sc.label}
                </div>
                {sc.sublabel ? (
                  <div
                    style={{
                      marginTop: 8,
                      fontFamily: 'monospace',
                      fontSize: isV ? 20 : 17,
                      letterSpacing: 4,
                      color: accentHex,
                      fontWeight: 700,
                    }}
                  >
                    {sc.sublabel}
                  </div>
                ) : null}
              </div>
            ) : null}
          </AbsoluteFill>
        );
      })}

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

      {job.audioFile ? <Audio src={staticFile(job.audioFile)} volume={1.0} /> : null}
      <Loop durationInFrames={fps * 66}>
        <Audio src={staticFile('audio/ambient_bed.wav')} volume={job.video?.ambient_volume ?? 0.26} />
      </Loop>
      {job.scenes.map((sc, idx) =>
        idx > 0 ? (
          <Sequence key={idx} from={Math.max(0, Math.round((sc.start - 0.25) * fps))} durationInFrames={22}>
            <Audio src={staticFile('audio/soft_whoosh.wav')} volume={job.video?.whoosh_volume ?? 0.3} />
          </Sequence>
        ) : null
      )}
    </AbsoluteFill>
  );
};
