"""Multilingual asset reuse: retime existing master clips to a new language's timeline (zero re-recording).

Usage:
  python scripts/localize.py --master-clips ./clips_master --work-dir ./work_ja \
    --remotion-dir ./remotion --project-json ./project_ja.json --cards-dir ./assets_ja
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


def fit_clip(src: Path, dst: Path, target_dur: float, *, fps: int = 30) -> None:
    dur = probe_dur(src)
    ratio = target_dur / max(0.4, dur)
    if ratio <= 1.35:
        vf = f"setpts={ratio:.5f}*PTS,fps={fps}"
    else:
        pad_s = max(0.0, target_dur - dur * 1.25)
        vf = f"setpts=1.25*PTS,tpad=stop_mode=clone:stop_duration={pad_s:.3f},fps={fps}"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-an", "-vf", vf, "-t", f"{target_dur:.3f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
            str(dst),
        ],
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Reuse master clips for a new localized language track")
    parser.add_argument("--master-clips", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--remotion-dir", required=True)
    parser.add_argument("--project-json", required=True)
    parser.add_argument("--cards-dir", default="")
    args = parser.parse_args()

    master = Path(args.master_clips)
    work = Path(args.work_dir)
    rem = Path(args.remotion_dir)

    clips_dst = rem / "public/clips"
    audio_dst = rem / "public/audio"
    images_dst = rem / "public/images"
    data_dst = rem / "src/data"
    for d in (clips_dst, audio_dst, images_dst, data_dst):
        d.mkdir(parents=True, exist_ok=True)

    tl = json.loads((work / "timeline.json").read_text(encoding="utf-8"))
    for sc in tl["scenes"]:
        sid = sc["id"]
        tdur = float(sc["total_dur"])
        wav = work / "audio" / f"{sid}.wav"
        if wav.is_file():
            shutil.copy2(wav, audio_dst / f"{sid}.wav")
        src_clip = master / f"{sid}.mp4"
        if src_clip.is_file():
            fit_clip(src_clip, clips_dst / f"{sid}.mp4", tdur)
            print(f"[REUSE] {sid} -> {tdur:.2f}s", flush=True)

    bgm = work / "audio/bgm.wav"
    if bgm.is_file():
        shutil.copy2(bgm, audio_dst / "bgm.wav")

    if args.cards_dir and Path(args.cards_dir).is_dir():
        for img in Path(args.cards_dir).glob("*.png"):
            shutil.copy2(img, images_dst / img.name)

    shutil.copy2(work / "timeline.json", data_dst / "timeline.json")
    shutil.copy2(work / "clauses.json", data_dst / "clauses.json")
    shutil.copy2(args.project_json, data_dst / "project.json")
    print("LOCALIZE_OK")


if __name__ == "__main__":
    main()
