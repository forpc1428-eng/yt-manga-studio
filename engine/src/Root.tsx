import React from 'react';
import { Composition } from 'remotion';
import { MinimalMangaVideo, JobData } from './components/MinimalMangaVideo';
import activeJobRaw from './data/active_job.json';

const job = activeJobRaw as JobData;
const FPS = job.video?.fps || 30;
const durFrames = Math.max(90, Math.ceil((job.duration || 12) * FPS));

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="ShortVideo"
        component={MinimalMangaVideo}
        durationInFrames={durFrames}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ job, orientation: 'vertical' as const }}
      />
      <Composition
        id="LongVideo"
        component={MinimalMangaVideo}
        durationInFrames={durFrames}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ job, orientation: 'horizontal' as const }}
      />
    </>
  );
};
