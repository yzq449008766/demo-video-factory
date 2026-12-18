import React from "react";
import { Composition } from "remotion";
import { Main } from "./Main";
import timeline from "./data/timeline.json";

const fps = 30;
const total = Math.max(1, Math.round((timeline as { total_duration_sec: number }).total_duration_sec * fps));

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="DemoPromo"
      component={Main}
      durationInFrames={total}
      fps={fps}
      width={1920}
      height={1080}
    />
  );
};
