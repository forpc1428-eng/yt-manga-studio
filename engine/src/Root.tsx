import React from 'react';
import { Composition } from 'remotion';
import { SilkyMinimalVideo, SilkyJob } from './components/SilkyMinimalVideo';
import { MinimalMangaVideo, JobData } from './components/MinimalMangaVideo';
import silkyJobRaw from './data/silky_job.json';
import activeJobRaw from './data/active_job.json';

const silkyJob = silkyJobRaw as SilkyJob;
const activeJob = activeJobRaw as JobData;
const FPS = silkyJob.video?.fps || 30;
const silkyFrames = Math.max(90, Math.ceil((silkyJob.duration || 10) * FPS));
const activeFrames = Math.max(90, Math.ceil((activeJob.duration || 10) * FPS));

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="SilkyShort"
        component={SilkyMinimalVideo}
        durationInFrames={silkyFrames}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ job: silkyJob, orientation: 'vertical' as const }}
      />
      <Composition
        id="SilkyLong"
        component={SilkyMinimalVideo}
        durationInFrames={silkyFrames}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ job: silkyJob, orientation: 'horizontal' as const }}
      />
      <Composition
        id="ShortVideo"
        component={MinimalMangaVideo}
        durationInFrames={activeFrames}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{ job: activeJob, orientation: 'vertical' as const }}
      />
      <Composition
        id="LongVideo"
        component={MinimalMangaVideo}
        durationInFrames={activeFrames}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ job: activeJob, orientation: 'horizontal' as const }}
      />
    </>
  );
};
