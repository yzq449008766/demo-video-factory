"""Fast single-scene hotfix: partially re-render one scene in Remotion (~2 min) and splice seamlessly.

Keeps the original continuous audio track intact (zero audio clicks/seams) and applies -16 LUFS loudnorm.

Usage:
  python scripts/patch_scene.py --remotion-dir ./remotion --timeline ./work/timeline.json \
    --scene-id s08_step5_6 --orig-mp4 ./remotion/out/raw.mp4 --out-mp4 ./deliver/demo.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

FPS = 30


def main() -> None:
    parser = argparse.ArgumentParser(description="Partially re-render one scene and splice into existing MP4")
    parser.add_argument("--remotion-dir", required=True)
    parser.add_argument("--composition", default="DemoPromo")
    parser.add_argument("--timeline", required=True)
    parser.add_argument("--scene-id", required=True)
    parser.add_argument("--orig-mp4", required=True)
    parser.add_argument("--out-mp4", required=True)
    parser.add_argument("--margin-frames", type=int, default=26, help="Extra frames around scene for crossfade")
    args = parser.parse_args()

    rem = Path(args.remotion_dir)
    tl = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    sc = next((s for s in tl["scenes"] if s["id"] == args.scene_id), None)
    if sc is None:
        raise ValueError(f"Scene not found in timeline: {args.scene_id}")

    total_frames = int(round(float(tl["total_duration_sec"]) * FPS))
    f_start = max(0, int(round(float(sc["start_sec"]) * FPS)) - args.margin_frames)
    f_end = min(total_frames - 1, int(round(float(sc["end_sec"]) * FPS)) + args.margin_frames)
    print(f"[PATCH] scene={args.scene_id} frames={f_start}-{f_end} ({f_end - f_start + 1} frames)", flush=True)

    (rem / "out").mkdir(parents=True, exist_ok=True)
    patch_mp4 = rem / "out" / f"_patch_{args.scene_id}.mp4"
    log_file = rem / "out" / f"_patch_{args.scene_id}.log"

    with log_file.open("wb") as lf:
        res = subprocess.run(
            [
                "node", "node_modules/@remotion/cli/remotion-cli.js", "render",
                "src/index.ts", args.composition, str(patch_mp4),
                f"--frames={f_start}-{f_end}", "--crf=18", "--concurrency=4",
            ],
            cwd=str(rem),
            stdout=lf,
            stderr=subprocess.STDOUT,
        )
    if res.returncode != 0:
        raise RuntimeError(f"Remotion partial render failed (exit {res.returncode}). See {log_file}")

    out_mp4 = Path(args.out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out_mp4.with_suffix(".patch.tmp.mp4")

    fc = (
        f"[0:v]trim=start_frame=0:end_frame={f_start},setpts=PTS-STARTPTS[v0];"
        f"[1:v]setpts=PTS-STARTPTS[v1];"
        f"[0:v]trim=start_frame={f_end + 1},setpts=PTS-STARTPTS[v2];"
        f"[v0][v1][v2]concat=n=3:v=1:a=0[vout];"
        f"[0:a]loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(args.orig_mp4),
            "-i", str(patch_mp4),
            "-filter_complex", fc,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
            str(tmp_out),
        ],
        check=True,
    )
    tmp_out.replace(out_mp4)
    print(f"PATCH_OK {out_mp4}")


if __name__ == "__main__":
    main()
