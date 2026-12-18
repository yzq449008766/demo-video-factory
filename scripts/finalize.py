"""Post-render finalizer: -16 LUFS loudnorm, deliverable copy, and 2x2 QA grid extraction.

Usage:
  python scripts/finalize.py --raw-mp4 ./remotion/out/raw.mp4 --timeline ./work/timeline.json \
    --srt ./work/subtitles.srt --out-mp4 ./deliver/demo.mp4 --qa-grid ./work/qa_grid_2x2.png
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


def probe_dur(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            text=True,
        ).strip()
    )


def pick_4_scenes(scenes: list[dict], requested: list[str]) -> list[dict]:
    if requested:
        by_id = {s["id"]: s for s in scenes}
        picked = [by_id[sid] for sid in requested if sid in by_id]
        if len(picked) == 4:
            return picked
    n = len(scenes)
    if n == 0:
        return []
    idxs = sorted({0, max(0, n // 3), max(0, (2 * n) // 3), n - 1})
    while len(idxs) < 4:
        idxs.append(idxs[-1])
    return [scenes[i] for i in idxs[:4]]


def main() -> None:
    parser = argparse.ArgumentParser(description="Loudnorm, package deliverables, and build 2x2 QA grid")
    parser.add_argument("--raw-mp4", required=True)
    parser.add_argument("--timeline", required=True)
    parser.add_argument("--srt", default="")
    parser.add_argument("--out-mp4", required=True)
    parser.add_argument("--qa-grid", default="")
    parser.add_argument("--qa-scenes", default="", help="Comma-separated 4 scene IDs for 2x2 grid")
    args = parser.parse_args()

    raw = Path(args.raw_mp4)
    out_mp4 = Path(args.out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_norm = out_mp4.with_suffix(".norm.tmp.mp4")

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(raw),
            "-c:v", "copy",
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
            str(tmp_norm),
        ],
        check=True,
    )
    tmp_norm.replace(out_mp4)

    if args.srt and Path(args.srt).is_file():
        shutil.copy2(args.srt, out_mp4.with_suffix(".srt"))

    if args.qa_grid:
        tl = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
        req = [x.strip() for x in args.qa_scenes.split(",") if x.strip()]
        picked = pick_4_scenes(tl.get("scenes") or [], req)
        if len(picked) == 4:
            grid = Path(args.qa_grid)
            grid.parent.mkdir(parents=True, exist_ok=True)
            frames: list[Path] = []
            for idx, sc in enumerate(picked):
                t = float(sc["start_sec"]) + float(sc["total_dur"]) * 0.55
                f_img = grid.parent / f"_qa_tmp_{idx}.png"
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(out_mp4), "-frames:v", "1", str(f_img)],
                    check=True,
                )
                frames.append(f_img)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-i", str(frames[0]), "-i", str(frames[1]),
                    "-i", str(frames[2]), "-i", str(frames[3]),
                    "-filter_complex",
                    "[0:v]scale=960:540[a];[1:v]scale=960:540[b];[2:v]scale=960:540[c];[3:v]scale=960:540[d];"
                    "[a][b][c][d]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0[v]",
                    "-map", "[v]", str(grid),
                ],
                check=True,
            )
            for f_img in frames:
                f_img.unlink(missing_ok=True)

    dur = probe_dur(out_mp4)
    size_mb = out_mp4.stat().st_size / 1048576
    print(f"FINALIZE_OK {out_mp4} dur={dur:.1f}s size={size_mb:.1f}MB")


if __name__ == "__main__":
    main()
