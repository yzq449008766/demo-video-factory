"""Generate narration audio, timeline.json, clauses.json, and SRT subtitles using edge-tts.

Usage:
  python scripts/tts_edge.py storyboard.json --work-dir ./work --bgm-src ./bgm.mp3
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
from pathlib import Path


def probe_dur(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    return round(float(out), 3)


def split_clauses(text: str, max_chars: int = 24) -> list[str]:
    raw = [p.strip() for p in re.split(r"(?<=[。！？；，、.!?])", text) if p.strip()]
    out: list[str] = []
    buf = ""
    for part in raw:
        if buf and len(buf) + len(part) > max_chars:
            out.append(buf.rstrip("，、,"))
            buf = part
        else:
            buf += part
    if buf:
        out.append(buf.rstrip("，、,"))
    final: list[str] = []
    for line in out:
        if len(line) <= max_chars + 4:
            final.append(line)
        else:
            mid = len(line) // 2
            final.append(line[:mid])
            final.append(line[mid:])
    return [x for x in final if x]


def fmt_srt(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def apply_lexicon(text: str, lexicon: dict[str, str]) -> str:
    for k, v in lexicon.items():
        text = text.replace(k, v)
    return text


async def _synth_one(text: str, wav_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    mp3_path = wav_path.with_suffix(".mp3")
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(mp3_path))
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(mp3_path), "-ar", "48000", "-ac", "2", str(wav_path)],
        check=True,
    )
    mp3_path.unlink(missing_ok=True)


async def run(storyboard_path: Path, work_dir: Path, bgm_src: Path | None) -> None:
    sb = json.loads(storyboard_path.read_text(encoding="utf-8"))
    tts_cfg = sb.get("tts") or {}
    voice = str(tts_cfg.get("voice") or "zh-CN-YunjianNeural")
    rate = str(tts_cfg.get("rate") or "+5%")
    max_chars = int(tts_cfg.get("max_clause_chars") or 24)
    lexicon = sb.get("lexicon") or {}

    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    cursor = 0.0
    entries = []
    srt_lines = []
    srt_idx = 1
    clauses_all = []

    for sc in sb["scenes"]:
        sid = sc["id"]
        display = sc["narration"].strip()
        spoken = apply_lexicon(sc.get("tts_text") or display, lexicon).strip()
        pad = float(sc.get("pad_sec", 0.45))
        wav = audio_dir / f"{sid}.wav"
        await _synth_one(spoken, wav, voice, rate)
        sdur = probe_dur(wav)
        tdur = round(sdur + pad, 3)
        print(f"[TTS] {sid}: speech={sdur:.2f}s total={tdur:.2f}s", flush=True)

        clauses = split_clauses(display, max_chars=max_chars)
        total_chars = sum(len(c) for c in clauses) or 1
        sub_t = cursor
        scene_clauses = []
        for c in clauses:
            cdur = sdur * (len(c) / total_chars)
            c_end = min(cursor + sdur, sub_t + cdur)
            srt_lines.append(f"{srt_idx}\n{fmt_srt(sub_t)} --> {fmt_srt(c_end)}\n{c}\n")
            scene_clauses.append({
                "text": c,
                "start_sec": round(sub_t - cursor, 3),
                "end_sec": round(c_end - cursor, 3),
            })
            srt_idx += 1
            sub_t = c_end
        clauses_all.append({"id": sid, "clauses": scene_clauses})

        entries.append({
            "id": sid,
            "chapter": (sc.get("chapter") or "").strip(),
            "narration": display,
            "spoken": spoken,
            "audio_path": str(wav),
            "start_sec": round(cursor, 3),
            "speech_dur": sdur,
            "total_dur": tdur,
            "end_sec": round(cursor + tdur, 3),
        })
        cursor += tdur

    tl = {"title": sb.get("title", "Demo Video"), "total_duration_sec": round(cursor, 3), "scenes": entries}
    (work_dir / "timeline.json").write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding="utf-8")
    (work_dir / "clauses.json").write_text(json.dumps(clauses_all, ensure_ascii=False, indent=2), encoding="utf-8")
    (work_dir / "subtitles.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    if bgm_src and bgm_src.is_file():
        bgm_wav = audio_dir / "bgm.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(bgm_src), "-ar", "48000", "-ac", "2", str(bgm_wav)],
            check=True,
        )
        print(f"[BGM] converted -> {bgm_wav}", flush=True)

    print(f"TTS_EDGE_DONE total={cursor:.1f}s scenes={len(entries)}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate edge-tts voiceover & timeline for storyboard.json")
    parser.add_argument("storyboard")
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--bgm-src", default="")
    args = parser.parse_args()
    asyncio.run(run(Path(args.storyboard), Path(args.work_dir), Path(args.bgm_src) if args.bgm_src else None))


if __name__ == "__main__":
    main()
