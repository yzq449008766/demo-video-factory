import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timeline from "./data/timeline.json";
import clausesData from "./data/clauses.json";
import projectCfg from "./data/project.json";

const FPS = 30;
const TRANS = 11; // 0.37s crossfade
const W = 1920;
const H = 1080;
const CARD_W = 1680;
const CARD_VIDEO_H = 945;
const HEADER_H = 34;
const CARD_TOP = 56;

type SceneEntry = {
  id: string;
  chapter: string;
  narration: string;
  start_sec: number;
  speech_dur: number;
  total_dur: number;
  end_sec: number;
};

type SceneVisualCfg = {
  title?: string;
  url?: string;
  cropBottom?: number;
  imageFile?: string; // e.g. "cover.png" or "outro.png" for static image scenes
};

type ProjectCfg = {
  badge?: string;
  fontFamily?: string;
  bgmFile?: string;
  scenes: Record<string, SceneVisualCfg>;
};

const cfgAll = projectCfg as ProjectCfg;
const scenes = (timeline as { scenes: SceneEntry[] }).scenes;
const clauses = clausesData as { id: string; clauses: { text: string; start_sec: number; end_sec: number }[] }[];
const FONT = cfgAll.fontFamily || "Microsoft YaHei UI, Yu Gothic UI, Segoe UI, sans-serif";
const BADGE = cfgAll.badge || "LIVE DEMO";

const bgStyle: React.CSSProperties = {
  background:
    "radial-gradient(1200px 700px at 22% 8%, rgba(56,189,248,0.10), transparent 60%)," +
    "radial-gradient(900px 600px at 82% 90%, rgba(37,99,235,0.12), transparent 65%)," +
    "linear-gradient(145deg, #0a1830 0%, #0b1d38 45%, #071427 100%)",
};

const gridStyle: React.CSSProperties = {
  backgroundImage:
    "linear-gradient(rgba(148,163,184,0.055) 1px, transparent 1px)," +
    "linear-gradient(90deg, rgba(148,163,184,0.055) 1px, transparent 1px)",
  backgroundSize: "64px 64px",
  maskImage: "radial-gradient(ellipse at 50% 42%, black 35%, transparent 78%)",
  WebkitMaskImage: "radial-gradient(ellipse at 50% 42%, black 35%, transparent 78%)",
};

const HeaderBar: React.FC<{ sc: SceneVisualCfg }> = ({ sc }) => (
  <div
    style={{
      height: HEADER_H,
      background: "linear-gradient(180deg, #12233f, #0e1c33)",
      borderBottom: "1px solid rgba(148,163,184,0.14)",
      display: "flex",
      alignItems: "center",
      padding: "0 14px",
      gap: 14,
      position: "relative",
    }}
  >
    <div style={{ display: "flex", gap: 7 }}>
      {["#f87171", "#fbbf24", "#34d399"].map((c) => (
        <span key={c} style={{ width: 10, height: 10, borderRadius: 999, background: c, opacity: 0.9 }} />
      ))}
    </div>
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        textAlign: "center",
        color: "#b6c2d4",
        fontSize: 15,
        letterSpacing: 0.4,
        fontFamily: FONT,
        pointerEvents: "none",
      }}
    >
      {sc.title || ""}
    </div>
    <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 10 }}>
      {sc.url ? (
        <span
          style={{
            fontSize: 12,
            color: "#7dd3fc",
            border: "1px solid rgba(56,189,248,0.35)",
            background: "rgba(56,189,248,0.08)",
            padding: "2px 10px",
            borderRadius: 999,
          }}
        >
          {sc.url}
        </span>
      ) : null}
      <span
        style={{
          fontSize: 11,
          color: "#fca5a5",
          border: "1px solid rgba(248,113,113,0.45)",
          background: "rgba(248,113,113,0.10)",
          padding: "2px 8px",
          borderRadius: 999,
          letterSpacing: 1,
        }}
      >
        {BADGE}
      </span>
    </div>
  </div>
);

const Subtitles: React.FC<{ sid: string; localSec: number }> = ({ sid, localSec }) => {
  const pack = clauses.find((x) => x.id === sid);
  if (!pack) return null;
  const cur = pack.clauses.find((c) => localSec >= c.start_sec - 0.05 && localSec <= c.end_sec + 0.18);
  if (!cur) return null;
  const opacity = interpolate(
    localSec,
    [cur.start_sec - 0.05, cur.start_sec + 0.08, cur.end_sec, cur.end_sec + 0.16],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 26,
        display: "flex",
        justifyContent: "center",
        opacity,
      }}
    >
      <div
        style={{
          maxWidth: 1360,
          color: "#f8fafc",
          fontSize: 34,
          fontWeight: 600,
          fontFamily: FONT,
          textAlign: "center",
          lineHeight: 1.35,
          padding: "10px 26px",
          borderRadius: 12,
          background: "rgba(2,10,24,0.64)",
          border: "1px solid rgba(148,163,184,0.16)",
          textShadow: "0 2px 10px rgba(0,0,0,0.65)",
        }}
      >
        {cur.text}
      </div>
    </div>
  );
};

const SceneView: React.FC<{
  entry: SceneEntry;
  sc: SceneVisualCfg;
  totalFrames: number;
  isFirst: boolean;
  isLast: boolean;
  delay: number;
}> = ({ entry, sc, totalFrames, isFirst, isLast, delay }) => {
  const localFrame = useCurrentFrame();
  const localSec = Math.max(0, (localFrame - delay) / FPS);

  const fadeIn = isFirst
    ? 1
    : interpolate(localFrame, [0, TRANS], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const fadeOut = isLast
    ? 1
    : interpolate(localFrame, [totalFrames - TRANS, totalFrames], [1, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
  const opacity = Math.min(fadeIn, fadeOut);
  const enter = spring({ frame: localFrame, fps: FPS, config: { damping: 18, stiffness: 90 }, durationInFrames: 18 });
  const lift = (1 - enter) * 14;

  if (sc.imageFile) {
    return (
      <AbsoluteFill style={{ opacity }}>
        <AbsoluteFill style={{ overflow: "hidden" }}>
          <Img src={staticFile(`images/${sc.imageFile}`)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(4,10,22,0.05) 40%, rgba(4,10,22,0.65) 100%)" }} />
        <Subtitles sid={entry.id} localSec={localSec} />
      </AbsoluteFill>
    );
  }

  const crop = sc.cropBottom || 0;
  const videoH = crop > 0 ? `${(H / (H - crop)) * 100}%` : "100%";

  return (
    <AbsoluteFill style={{ opacity }}>
      <div
        style={{
          position: "absolute",
          left: (W - CARD_W) / 2,
          top: CARD_TOP + lift,
          width: CARD_W,
          height: HEADER_H + CARD_VIDEO_H,
          borderRadius: 16,
          overflow: "hidden",
          border: "1px solid rgba(148,163,184,0.20)",
          boxShadow: "0 30px 80px rgba(0,0,0,0.55), 0 0 0 1px rgba(2,12,27,0.6)",
          background: "#0b1628",
          transform: `scale(${1 - (1 - enter) * 0.012})`,
        }}
      >
        <HeaderBar sc={sc} />
        <div style={{ position: "relative", width: "100%", height: CARD_VIDEO_H, overflow: "hidden", background: "#050c18" }}>
          <OffthreadVideo
            src={staticFile(`clips/${entry.id}.mp4`)}
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              width: "100%",
              height: videoH,
              objectFit: "cover",
            }}
          />
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              bottom: 0,
              height: 170,
              background: "linear-gradient(180deg, transparent, rgba(2,8,20,0.55))",
              pointerEvents: "none",
            }}
          />
          <Subtitles sid={entry.id} localSec={localSec} />
        </div>
      </div>
      {entry.chapter ? (
        <div
          style={{
            position: "absolute",
            left: (W - CARD_W) / 2 + 4,
            top: 18,
            display: "flex",
            alignItems: "center",
            gap: 10,
            opacity: fadeIn,
          }}
        >
          <span style={{ width: 8, height: 8, borderRadius: 2, background: "#38bdf8", boxShadow: "0 0 12px #38bdf8" }} />
          <span style={{ color: "#cbd5e1", fontSize: 20, letterSpacing: 2, fontFamily: FONT }}>{entry.chapter}</span>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

export const Main: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const speechFrames: [number, number][] = scenes.map((s) => [
    Math.round(s.start_sec * FPS),
    Math.round((s.start_sec + s.speech_dur) * FPS),
  ]);

  const bgmVolume = (f: number) => {
    const base = 0.16;
    const duck = 0.05;
    let v = base;
    for (const [s, e] of speechFrames) {
      if (f >= s - 10 && f <= e + 12) {
        const inK = Math.min(1, Math.max(0, (f - (s - 10)) / 10));
        const outK = Math.min(1, Math.max(0, (e + 12 - f) / 12));
        v = base + (duck - base) * Math.min(inK, outK);
      }
    }
    return v;
  };

  return (
    <AbsoluteFill style={bgStyle}>
      <AbsoluteFill style={gridStyle} />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, transparent 40%, rgba(3,8,18,0.55) 100%)" }} />

      {scenes.map((s, i) => {
        const start = Math.round(s.start_sec * FPS);
        const dur = Math.round(s.total_dur * FPS);
        const visFrom = Math.max(0, start - (i > 0 ? TRANS : 0));
        const visTo = Math.min(durationInFrames, start + dur + (i < scenes.length - 1 ? TRANS : 0));
        const sc = (cfgAll.scenes || {})[s.id] || {};
        const delay = i > 0 ? TRANS : 0;
        return (
          <Sequence key={s.id} from={visFrom} durationInFrames={Math.max(1, visTo - visFrom)} name={s.id}>
            <SceneView
              entry={s}
              sc={sc}
              totalFrames={Math.max(1, visTo - visFrom)}
              isFirst={i === 0}
              isLast={i === scenes.length - 1}
              delay={delay}
            />
          </Sequence>
        );
      })}

      {scenes.map((s) => (
        <Sequence
          key={"a-" + s.id}
          from={Math.round(s.start_sec * FPS)}
          durationInFrames={Math.ceil((s.speech_dur + 0.25) * FPS)}
          name={"narration-" + s.id}
        >
          <Audio src={staticFile(`audio/${s.id}.wav`)} />
        </Sequence>
      ))}

      {cfgAll.bgmFile ? <Audio src={staticFile(`audio/${cfgAll.bgmFile}`)} volume={bgmVolume} loop /> : null}

      <AbsoluteFill
        style={{
          background: "#000",
          opacity: Math.max(
            interpolate(frame, [0, 12], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
            interpolate(frame, [durationInFrames - 22, durationInFrames - 1], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            })
          ),
          pointerEvents: "none",
        }}
      />

      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          height: 3,
          width: `${(frame / durationInFrames) * 100}%`,
          background: "linear-gradient(90deg, #0ea5e9, #22d3ee)",
          boxShadow: "0 0 14px rgba(34,211,238,0.8)",
        }}
      />
    </AbsoluteFill>
  );
};
