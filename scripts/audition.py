"""Pre-render audition helper: generate voice samples (edge-tts) and fetch royalty-free BGM (Mixkit).

Usage:
  python scripts/audition.py voices --out-dir ./work/audition --text-zh "..." --text-ja "..."
  python scripts/audition.py bgm --out-dir ./work/bgm_audition --tech 3 --corp 3
"""
from __future__ import annotations

import argparse
import asyncio
import re
import urllib.request
from pathlib import Path

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}

DEFAULT_ZH = (
    "欢迎观看全自动软件演示实录。从数据导入到标准交付包输出，全程无人值守，兼顾效率与品质。"
)
DEFAULT_JA = (
    "自動化システムの実録デモをご覧ください。データ取込から標準納品パッケージ出力まで、全工程を自動処理します。"
)

VOICE_PRESETS = {
    "zh": [
        ("01_zh_calm_Yunxi.mp3", "zh-CN-YunxiNeural", "+5%"),
        ("02_zh_keynote_Yunjian.mp3", "zh-CN-YunjianNeural", "+5%"),
        ("03_zh_pro_Xiaoxiao.mp3", "zh-CN-XiaoxiaoNeural", "+5%"),
    ],
    "ja": [
        ("04_ja_biz_Nanami.mp3", "ja-JP-NanamiNeural", "+4%"),
        ("05_ja_tech_Keita.mp3", "ja-JP-KeitaNeural", "+4%"),
    ],
}


async def _gen_voices(out_dir: Path, text_zh: str, text_ja: str) -> None:
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("edge-tts is required: pip install edge-tts") from exc

    out_dir.mkdir(parents=True, exist_ok=True)
    jobs: list[tuple[str, str, str, str]] = []
    if text_zh:
        for fname, voice, rate in VOICE_PRESETS["zh"]:
            jobs.append((fname, voice, rate, text_zh))
    if text_ja:
        for fname, voice, rate in VOICE_PRESETS["ja"]:
            jobs.append((fname, voice, rate, text_ja))

    for fname, voice, rate, text in jobs:
        dst = out_dir / fname
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
        await comm.save(str(dst))
        print(f"OK {dst} ({dst.stat().st_size / 1024:.1f} KB)")


def _fetch_mixkit(out_dir: Path, tech_n: int, corp_n: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    def _list(url: str) -> list[tuple[str, str]]:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        urls = re.findall(r'https://assets\.mixkit\.co/music/[^"\']+?\.mp3', html)
        seen: set[str] = set()
        res: list[tuple[str, str]] = []
        for u in urls:
            if u in seen:
                continue
            seen.add(u)
            slug = u.rsplit("/", 1)[-1].replace(".mp3", "").replace("mixkit-", "")
            res.append((slug, u))
        return res

    picks: list[tuple[str, str, str]] = []
    used: set[str] = set()
    for tag, url, limit in [
        ("tech", "https://mixkit.co/free-stock-music/technology/", tech_n),
        ("corporate", "https://mixkit.co/free-stock-music/corporate/", corp_n),
    ]:
        if limit <= 0:
            continue
        cnt = 0
        for slug, mp3_url in _list(url):
            if slug in used:
                continue
            used.add(slug)
            picks.append((tag, slug, mp3_url))
            cnt += 1
            if cnt >= limit:
                break

    for idx, (tag, slug, mp3_url) in enumerate(picks, 1):
        dst = out_dir / f"{idx:02d}_{tag}_{slug}.mp3"
        req = urllib.request.Request(mp3_url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30) as resp:
            dst.write_bytes(resp.read())
        print(f"OK {dst} ({dst.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audition TTS voices and royalty-free BGM tracks")
    sub = parser.add_subparsers(dest="cmd", required=True)

    pv = sub.add_parser("voices", help="Generate multi-voice edge-tts audition samples")
    pv.add_argument("--out-dir", required=True)
    pv.add_argument("--text-zh", default=DEFAULT_ZH)
    pv.add_argument("--text-ja", default=DEFAULT_JA)

    pb = sub.add_parser("bgm", help="Download royalty-free Mixkit BGM candidates")
    pb.add_argument("--out-dir", required=True)
    pb.add_argument("--tech", type=int, default=3)
    pb.add_argument("--corp", type=int, default=3)

    args = parser.parse_args()
    if args.cmd == "voices":
        asyncio.run(_gen_voices(Path(args.out_dir), args.text_zh, args.text_ja))
    elif args.cmd == "bgm":
        _fetch_mixkit(Path(args.out_dir), args.tech, args.corp)


if __name__ == "__main__":
    main()
