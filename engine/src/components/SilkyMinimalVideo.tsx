import React from 'react';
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

export type ArrowSpec = {
  x: number; // % from left
  y: number; // % from top
  rotate: number; // deg (0 = pointing right)
  size: number; // px width
  bob?: boolean;
  // Exact vector targeting (draws smoothly tail -> tip, ALWAYS aims straight at target joint!)
  fromX?: number;
  fromY?: number;
  toX?: number;
  toY?: number;
  kind?: 'straight' | 'curved_down' | 'curved_up';
  color?: string;
};

export type ElementCue = {
  file: string; // e.g., 'elements/angle_45_good.png', 'elements/x_mark_red.png', 'elements/speed_lines_burst.png'
  x: number; // % center X
  y: number; // % center Y
  size: number; // px width
  delay?: number; // sec
  behind?: boolean; // render behind character (great for speed_lines_burst!)
  spin?: number; // subtle deg rotation speed
};

export type SilkyScene = {
  start: number;
  end: number;
  label?: string;
  sublabel?: string;
  vibeText?: string; // optional rare cinematic breathing whisper word (1-3 words max)
  accent?: 'white' | 'red' | 'green';
  panel: string;
  panelAlt?: string;
  panelHighlight?: string; // exact pixel-aligned anatomical crimson muscle version (slow sine flicker!)
  repSec?: number;
  repDropPx?: number; // subtle vertical travel matching down/up rep phase!
  midSwap?: boolean;
  moveDir?: 'push' | 'pull' | 'down' | 'up' | 'left' | 'right';
  scale?: number;
  zoomFrom?: number;
  zoomTo?: number;
  yOffset?: number;
  featherEdge?: boolean;
  arrows?: ArrowSpec[];
  elements?: ElementCue[];
  circle?: { x: number; y: number; size: number };
};

export type VoiceCue = {
  start: number;
  end: number;
  text: string;
  accentWord?: string;
};

export type SilkyJob = {
  mode: 'short' | 'long';
  title: string;
  duration: number;
  audioFile: string;
  bgVideo?: string;
  gsOverlay?: string;
  hasRedArrow?: boolean;
  hasRedCircle?: boolean;
  textCues?: VoiceCue[];
  style?: {
    bg_primary?: string;
    bg_glow?: string;
    bg_mid?: string;
    text_primary?: string;
    accent_target?: string;
    accent_cue?: string;
    dissolve_sec?: number;
    show_minimal_titles?: boolean;
  };
  video?: {
    fps?: number;
    bg_beat_volume?: number;
    ambient_volume?: number;
    whoosh_volume?: number;
  };
  scenes: SilkyScene[];
};

/**
 * Pixel-faithful renderer matching Chest_Simplified_30s.mp4:
 * - Deep royal-purple radial spotlight (#4a1080 -> #1c0432 -> #05000c)
 * - ZERO clutter text/captions by default (pure ultra-minimal manga storytelling)
 * - Full-scale transparent chroma-keyed character with drop-shadow + bottom feathering
 * - Spring entrance, slow zoom, subtle breathing floatY, and REAL aligned moving rep pairs
 * - Hand-inked rotating red dashed circle & bobbing red directional arrows
 * - Clean audio: voiceover + subtle dark beat + soft whoosh transitions (zero harsh clicks)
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
  const bgPrimary = job.style?.bg_primary || '#05000C';
  const bgGlow = job.style?.bg_glow || 'rgba(74, 16, 128, 0.85)';
  const bgMid = job.style?.bg_mid || 'rgba(28, 4, 50, 0.94)';
  const red = job.style?.accent_target || '#E11D48';
  const green = job.style?.accent_cue || '#10B981';
  const showTitles = job.style?.show_minimal_titles === true;
  const scenes = job.scenes || [];

  // Strictly contiguous integer-frame beat lookup — ZERO gaps, ZERO overlaps, ZERO Scene-0 flash ever!
  let bIdx = scenes.length - 1;
  let sStartF = 0;
  let sEndF = Math.max(1, Math.ceil(dur * fps));
  for (let i = 0; i < scenes.length; i++) {
    const startF = i === 0 ? 0 : Math.round(scenes[i].start * fps);
    const endF = i === scenes.length - 1 ? Math.max(startF + 1, Math.ceil(dur * fps) + 2) : Math.round(scenes[i + 1].start * fps);
    if (frame >= startF && frame < endF) {
      bIdx = i;
      sStartF = startF;
      sEndF = endF;
      break;
    }
  }
  const beat = scenes[bIdx];
  if (!beat) return <AbsoluteFill style={{ backgroundColor: bgPrimary }} />;

  const sFrame = Math.max(0, frame - sStartF);
  const sDurF = Math.max(1, sEndF - sStartF);
  const sProg = interpolate(sFrame, [0, sDurF], [0, 1], { extrapolateRight: 'clamp' });

  const enter = spring({ frame: sFrame, fps, config: { damping: 16, stiffness: 210 } });
  const zoom = interpolate(sProg, [0, 1], [beat.zoomFrom ?? 1.0, beat.zoomTo ?? 1.07]);

  // Choreographed smooth camera dolly/crane drift per shot (alive motion, ZERO wobble!)
  const dir = beat.moveDir || (['push', 'up', 'left', 'down', 'right'][bIdx % 5] as 'push' | 'up' | 'left' | 'down' | 'right');
  const camX =
    dir === 'left' ? interpolate(sProg, [0, 1], [18, -18]) :
    dir === 'right' ? interpolate(sProg, [0, 1], [-18, 18]) : 0;
  const camY =
    dir === 'down' ? interpolate(sProg, [0, 1], [-14, 16]) :
    dir === 'up' ? interpolate(sProg, [0, 1], [16, -14]) : 0;

  // Real aligned moving rep swap WITH smooth physical vertical motion coupling!
  let showAlt = false;
  let repShiftY = 0;
  if (beat.panelAlt) {
    if (beat.midSwap || bIdx === 0) {
      showAlt = sProg >= 0.5;
    } else {
      const p = beat.repSec || 2.2;
      const phase = ((sFrame / fps) % p) / p;
      showAlt = phase >= 0.48;
      // Smooth physical sine displacement matching down/up rep phase!
      const drop = beat.repDropPx ?? 14;
      repShiftY = Math.sin(phase * Math.PI * 2 - Math.PI / 2) * drop;
    }
  }
  const activePanel = showAlt && beat.panelAlt ? beat.panelAlt : beat.panel;
  const floatY = Math.sin((frame / fps) * 2.1) * 6.5;
  const voiceBreath = 1 + Math.sin((frame / fps) * 3.1) * 0.008;
  const accentHex = beat.accent === 'red' ? red : beat.accent === 'green' ? green : '#F8FAFC';

  return (
    <AbsoluteFill style={{ backgroundColor: bgPrimary, overflow: 'hidden' }}>
      <style>{`@font-face { font-family: 'SlackeyLocal'; src: url('${staticFile('fonts/Slackey.ttf')}') format('truetype'); font-weight: 400; font-style: normal; font-display: block; }`}</style>
      {/* Exact deep royal-purple radial spotlight */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 48%, ${bgGlow} 0%, ${bgMid} 48%, ${bgPrimary} 86%)`,
        }}
      />

      {/* Subtle drifting violet/crimson ambient motes (lightweight pure CSS, zero SVG lag!) */}
      <AbsoluteFill style={{ pointerEvents: 'none', overflow: 'hidden' }}>
        {Array.from({ length: 18 }).map((_, i) => {
          const s1 = Math.sin(i * 12.9898) * 43758.5453;
          const s2 = Math.sin(i * 78.233 + 1.1) * 43758.5453;
          const r1 = s1 - Math.floor(s1);
          const r2 = s2 - Math.floor(s2);
          const y = ((r2 * 100 - t * (2.6 + r1 * 3.8)) % 100 + 100) % 100;
          const x = 6 + r1 * 88 + Math.sin(t * 0.8 + i) * 1.4;
          const isCrim = i % 5 === 0;
          return (
            <div
              key={i}
              style={{
                position: 'absolute',
                left: `${x}%`,
                top: `${y}%`,
                width: 3 + (i % 3) * 1.5,
                height: 3 + (i % 3) * 1.5,
                borderRadius: '50%',
                background: isCrim ? '#FF4D6D' : '#C084FC',
                opacity: 0.1 + r2 * 0.2,
                boxShadow: isCrim ? '0 0 10px rgba(225,29,72,0.5)' : '0 0 8px rgba(192,132,252,0.4)',
              }}
            />
          );
        })}
      </AbsoluteFill>

      {job.bgVideo ? (
        <AbsoluteFill style={{ opacity: 0.28 }}>
          <Loop durationInFrames={fps * 15}>
            <OffthreadVideo src={staticFile(job.bgVideo)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} muted />
          </Loop>
        </AbsoluteFill>
      ) : null}

      {/* Selective exact-voice-synced Slackey lowercase captions:
          - Smooth soft fade-in/out + gentle lift (ZERO bouncy scale!)
          - NOT all spoken words shown (selective high-impact phrases only)
          - Crisp pure white (#FFFFFF) + key impact word in crimson red (#E11D48), thick black ink outline */}
      {(() => {
        const cues = job.textCues || [];
        const activeCue = cues.find((c) => t >= c.start - 0.08 && t <= c.end + 0.25);
        if (!activeCue) return null;
        const fadeIn = interpolate(t, [activeCue.start - 0.08, activeCue.start + 0.24], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
        const fadeOut = interpolate(t, [activeCue.end - 0.14, activeCue.end + 0.22], [1, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
        const softOp = Math.min(fadeIn, fadeOut);
        const softY = interpolate(fadeIn, [0, 1], [8, 0]);
        const words = activeCue.text.toLowerCase().trim().split(/\s+/);
        const accentNorm = (activeCue.accentWord || '').toLowerCase().replace(/[^a-z0-9]/g, '');
        return (
          <div
            style={{
              position: 'absolute',
              top: isV ? 104 : 46,
              left: 44,
              right: 44,
              textAlign: 'center',
              pointerEvents: 'none',
              opacity: softOp,
              transform: `translateY(${softY}px)`,
              zIndex: 20,
            }}
          >
            <span
              style={{
                fontFamily: '"SlackeyLocal", "Slackey", Impact, sans-serif',
                fontSize: isV ? 56 : 52,
                letterSpacing: 1,
                lineHeight: 1.15,
                textTransform: 'lowercase',
                WebkitTextStroke: isV ? '12px #000000' : '10px #000000',
                paintOrder: 'stroke fill',
                filter: 'drop-shadow(0 6px 0 rgba(0,0,0,0.85))',
              }}
            >
              {words.map((w, wi) => {
                const wNorm = w.replace(/[^a-z0-9]/g, '');
                const isRed = Boolean(accentNorm && wNorm === accentNorm);
                return (
                  <span
                    key={wi}
                    style={{
                      color: isRed ? '#E11D48' : '#FFFFFF',
                      marginRight: wi < words.length - 1 ? 14 : 0,
                    }}
                  >
                    {w}
                  </span>
                );
              })}
            </span>
          </div>
        );
      })()}

      {/* Behind-character animated elements (e.g. manga speed_lines_burst.png on boxing strikes!) */}
      {beat.elements?.filter((el) => el.behind).map((el, idx) => {
        const elT = Math.max(0, sFrame / fps - (el.delay || 0));
        if (sFrame / fps < (el.delay || 0)) return null;
        const burst = interpolate(elT, [0, 0.25], [0.78, 1.06], { extrapolateRight: 'clamp' });
        const fade = interpolate(elT, [0, 0.14], [0, 0.65], { extrapolateRight: 'clamp' });
        return (
          <Img
            key={`b-${idx}`}
            src={staticFile(el.file)}
            style={{
              position: 'absolute',
              left: `${el.x}%`,
              top: `${el.y}%`,
              width: el.size,
              height: 'auto',
              opacity: fade,
              transform: `translate(-50%, -50%) scale(${burst}) rotate(${(el.spin || 0) * elT}deg)`,
              pointerEvents: 'none',
            }}
          />
        );
      })}

      {/* Main full-scale transparent chroma-keyed character */}
      <AbsoluteFill
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: isV ? '150px 36px 50px' : '98px 120px 36px',
        }}
      >
        <div
          style={{
            position: 'relative',
            width: isV ? `${(beat.scale ?? 0.95) * 100}%` : undefined,
            height: isV ? undefined : '88%',
            maxHeight: isV ? '86%' : '90%',
            maxWidth: '100%',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transform: `translate(${camX}px, ${(beat.yOffset ?? 24) + floatY + camY + repShiftY}px) scale(${zoom * voiceBreath * (0.965 + 0.035 * enter)})`,
            filter: 'drop-shadow(0 28px 60px rgba(0,0,0,0.65))',
            WebkitMaskImage: beat.featherEdge
              ? 'linear-gradient(to bottom, black 0%, black 88%, transparent 100%)'
              : undefined,
            maskImage: beat.featherEdge
              ? 'linear-gradient(to bottom, black 0%, black 88%, transparent 100%)'
              : undefined,
          }}
        >
          <Img
            src={staticFile(activePanel)}
            style={{
              width: isV ? '100%' : undefined,
              height: isV ? undefined : '100%',
              maxHeight: '100%',
              maxWidth: '100%',
              objectFit: 'contain',
              display: 'block',
            }}
          />
          {/* Exact anatomical crimson muscle highlight slowly flickering/breathing (NO blurry blobs, NO red circles!) */}
          {beat.panelHighlight && !showAlt ? (
            <Img
              src={staticFile(beat.panelHighlight)}
              style={{
                position: 'absolute',
                inset: 0,
                width: '100%',
                height: '100%',
                objectFit: 'contain',
                opacity: 0.14 + 0.80 * (0.5 + 0.5 * Math.sin((frame / fps) * 2.55)),
                pointerEvents: 'none',
              }}
            />
          ) : null}
        </div>
      </AbsoluteFill>

      {/* Foreground animated custom ink elements (45°/90° angle guides, X/check ink slashes!) */}
      {beat.elements?.filter((el) => !el.behind).map((el, idx) => {
        const elT = Math.max(0, sFrame / fps - (el.delay || 0));
        if (sFrame / fps < (el.delay || 0)) return null;
        const pop = spring({ frame: Math.round(elT * fps), fps, config: { damping: 14, stiffness: 260 } });
        const fade = interpolate(elT, [0, 0.16], [0, 1], { extrapolateRight: 'clamp' });
        return (
          <Img
            key={`f-${idx}`}
            src={staticFile(el.file)}
            style={{
              position: 'absolute',
              left: `${el.x}%`,
              top: `${el.y}%`,
              width: el.size,
              height: 'auto',
              opacity: fade,
              transform: `translate(-50%, -50%) scale(${0.65 + 0.35 * pop})`,
              pointerEvents: 'none',
              filter: 'drop-shadow(0 12px 26px rgba(0,0,0,0.72))',
              zIndex: 18,
            }}
          />
        );
      })}

      {/* Razor-crisp tip-locked directional arrows (draw smoothly tail->tip OR pulse along exact vector axis!) */}
      {job.hasRedArrow !== false &&
        beat.arrows?.map((a, idx) => {
          const localS = sFrame / fps;
          if (a.fromX !== undefined && a.fromY !== undefined && a.toX !== undefined && a.toY !== undefined) {
            const cw = isV ? 1080 : 1920;
            const ch = isV ? 1920 : 1080;
            const x1 = (a.fromX / 100) * cw;
            const y1 = (a.fromY / 100) * ch;
            const x2 = (a.toX / 100) * cw;
            const y2 = (a.toY / 100) * ch;
            const dx = x2 - x1;
            const dy = y2 - y1;
            const dist = Math.hypot(dx, dy) || 1;
            const ux = dx / dist;
            const uy = dy / dist;
            const drawP = interpolate(localS, [0.18 + idx * 0.15, 0.56 + idx * 0.15], [0, 1], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            });
            const tipPulse = a.bob ? Math.sin(localS * 6.0 + idx * Math.PI) * 10 : 0;
            const curX2 = x1 + ux * (dist * drawP + tipPulse * drawP);
            const curY2 = y1 + uy * (dist * drawP + tipPulse * drawP);
            const angleDeg = (Math.atan2(dy, dx) * 180) / Math.PI;
            const col = a.color || '#E11D48';
            return (
              <svg
                key={idx}
                width={cw}
                height={ch}
                style={{ position: 'absolute', inset: 0, pointerEvents: 'none', zIndex: 17, filter: 'drop-shadow(0 8px 18px rgba(0,0,0,0.75))' }}
              >
                <line x1={x1} y1={y1} x2={curX2} y2={curY2} stroke="#000000" strokeWidth={22} strokeLinecap="round" opacity={drawP > 0.02 ? 1 : 0} />
                <line x1={x1} y1={y1} x2={curX2} y2={curY2} stroke={col} strokeWidth={12} strokeLinecap="round" opacity={drawP > 0.02 ? 1 : 0} />
                {drawP > 0.25 && (
                  <g transform={`translate(${curX2}, ${curY2}) rotate(${angleDeg})`}>
                    <polygon points="8,0 -34,-20 -24,0 -34,20" fill={col} stroke="#000000" strokeWidth={6} strokeLinejoin="round" />
                  </g>
                )}
              </svg>
            );
          }
          // Legacy crisp PNG arrow pointing along exact axis with tip-lock offset
          const bob = a.bob ? Math.sin(localS * 5.8 + idx * Math.PI) * 12 : 0;
          const rad = (a.rotate * Math.PI) / 180;
          const dx = Math.cos(rad) * bob;
          const dy = Math.sin(rad) * bob;
          const srcFile =
            a.kind === 'curved_down' ? 'elements/arrow_curved_down_red.png' :
            a.kind === 'curved_up' ? 'elements/arrow_curved_up_red.png' :
            'elements/arrow_straight_red.png';
          return (
            <div
              key={idx}
              style={{
                position: 'absolute',
                left: `${a.x}%`,
                top: `${a.y}%`,
                width: a.size,
                transform: `translate(-85%, -50%) translate(${dx}px, ${dy}px) rotate(${a.rotate}deg) scale(${0.75 + 0.25 * enter})`,
                transformOrigin: '85% 50%',
                opacity: interpolate(localS, [0.1, 0.34], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }),
                pointerEvents: 'none',
                filter: 'drop-shadow(0 8px 22px rgba(0,0,0,0.72))',
                zIndex: 17,
              }}
            >
              <Img
                src={staticFile(srcFile)}
                style={{ width: '100%', height: 'auto', display: 'block' }}
              />
            </div>
          );
        })}

      {/* Rare tasteful vibing text (1-3 words max, softly fades in/out on selected beats only) */}
      {beat.vibeText ? (
        <div
          style={{
            position: 'absolute',
            top: isV ? 128 : 54,
            left: 56,
            right: 56,
            textAlign: 'center',
            pointerEvents: 'none',
            opacity:
              interpolate(sFrame, [6, 22], [0, 0.9], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }) *
              interpolate(sFrame, [Math.max(24, sDurF - 22), Math.max(25, sDurF - 4)], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }),
            transform: `translateY(${interpolate(sFrame, [6, 26], [10, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })}px)`,
          }}
        >
          <span
            style={{
              fontFamily: 'Impact, "Arial Black", "Segoe UI", sans-serif',
              fontSize: isV ? 52 : 44,
              letterSpacing: 7,
              color: '#F8FAFC',
              textTransform: 'uppercase',
              textShadow: '0 6px 26px rgba(0,0,0,0.92), 0 0 18px rgba(120,40,200,0.45)',
            }}
          >
            {beat.vibeText}
          </span>
        </div>
      ) : null}

      {/* Character shifted slightly lower only when top voice-synced text is active so head never touches text */}
      {/* Optional titles — OFF by default so output is pure ultra-minimal like Chest_Simplified_30s.mp4 */}
      {showTitles && beat.label ? (
        <div
          style={{
            position: 'absolute',
            top: isV ? 148 : 66,
            left: 64,
            right: 64,
            textAlign: isV ? 'center' : 'left',
            opacity: interpolate(sFrame, [4, 16], [0, 1], { extrapolateRight: 'clamp' }),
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
            {beat.label}
          </div>
          {beat.sublabel ? (
            <div style={{ marginTop: 8, fontFamily: 'monospace', fontSize: isV ? 20 : 17, letterSpacing: 4, color: accentHex, fontWeight: 700 }}>
              {beat.sublabel}
            </div>
          ) : null}
        </div>
      ) : null}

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

      {/* Cinema velvet top/bottom vignette + razor-thin progress hairline */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background:
            'linear-gradient(to bottom, rgba(3,0,8,0.55) 0%, rgba(3,0,8,0) 14%, rgba(3,0,8,0) 80%, rgba(3,0,8,0.78) 100%)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 0,
          height: 4,
          backgroundColor: 'rgba(255,255,255,0.08)',
          pointerEvents: 'none',
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${Math.min(100, Math.max(0, (t / Math.max(1, dur)) * 100))}%`,
            background: 'linear-gradient(90deg, #9333EA 0%, #E11D48 100%)',
          }}
        />
      </div>

      {/* Audio: Crisp Voiceover + Dark Beat (0.18) + Gentle Soft Whoosh Transitions */}
      {job.audioFile ? <Audio src={staticFile(job.audioFile)} volume={1.0} /> : null}
      {(job.video?.bg_beat_volume ?? 0.18) > 0 ? (
        <Loop durationInFrames={fps * 36}>
          <Audio src={staticFile('audio/bg_beat.wav')} volume={job.video?.bg_beat_volume ?? 0.18} />
        </Loop>
      ) : null}
      {(job.video?.ambient_volume ?? 0) > 0 ? (
        <Loop durationInFrames={fps * 66}>
          <Audio src={staticFile('audio/ambient_bed.wav')} volume={job.video?.ambient_volume ?? 0} />
        </Loop>
      ) : null}
      {scenes.map((sc, idx) =>
        idx > 0 ? (
          <Sequence key={idx} from={Math.max(0, Math.round((sc.start - 0.12) * fps))} durationInFrames={20}>
            <Audio src={staticFile('audio/soft_whoosh.wav')} volume={job.video?.whoosh_volume ?? 0.16} />
          </Sequence>
        ) : null
      )}
    </AbsoluteFill>
  );
};
