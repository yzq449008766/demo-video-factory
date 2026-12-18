# demo-video-factory (V2)

Declarative, agent-driven product demo & PoC promotional video pipeline supporting **B/S web apps**, **C/S Windows desktop apps**, **hybrid workflows**, **Remotion studio packaging**, **2-minute single-scene hotfixes**, and **zero-rerecord multilingual localization**.

## Architecture (V2)

1. **Unified Capture (`scripts/capture/`)**
   - `bs_playwright.py`: Headless 1920×1080 Playwright recorder with injected SVG cursor, click ripples, and incremental `markers.json`.
   - `cs_desktop.py`: Windows desktop recorder combining Win32 foreground lock bypass (`AttachThreadInput` + `Alt` + `ESC`), process/geometry main-window matching, ASCII path staging for legacy CAD/EDA tools, optional `pywinauto` UIA automation, and FFmpeg `gdigrab` with taskbar cropping.
2. **Pre-Render Audition & Narration (`scripts/audition.py`, `scripts/tts_edge.py`, `scripts/tts_gen.py`)**
   - Multi-voice `edge-tts` auditioning (Chinese/Japanese/English) + royalty-free Mixkit BGM fetcher.
   - Offline OpenAI-compatible TTS endpoint support via `.env` (`scripts/tts_gen.py`).
3. **Remotion Studio Packaging (`templates/remotion-studio/`, `scripts/render_cards.py`)**
   - Lightweight, data-driven Remotion template (`project.json` + `timeline.json` + `clauses.json`): dark engineering backdrop, rounded window chrome, chapter badge, bottom subtitles, 0.37s crossfades, and speech-ducked BGM.
   - 1080p multilingual cover & outro card generator via Playwright.
4. **Finalize, Hotfix & Multilingual Reuse (`scripts/finalize.py`, `scripts/patch_scene.py`, `scripts/localize.py`)**
   - `-16 LUFS` broadcast loudness normalization + automated 2×2 QA frame grid extraction.
   - Partial `--frames` Remotion re-render for single-scene hotfixes while preserving the continuous audio track.
   - 100% screen-clip reuse when localizing an approved master demo into additional languages.

## Quick Start (V1 Fast Mode — Zero Extra Dependencies)

```bash
python scripts/tts_gen.py storyboard.json --work-dir ./work --dry-run-silence
python scripts/srt_align.py ./work/timeline.json --out ./work/subtitles.srt
python scripts/compose_video.py storyboard.json --timeline ./work/timeline.json --srt ./work/subtitles.srt --out ./out/demo.mp4
```

## Studio Mode (V2)

See [SKILL.md](./SKILL.md) for the complete 5-step workflow (Audition → Narration/Cards → B/S & C/S Capture → Remotion Render & Finalize → Single-Scene Patch / Multilingual Reuse).

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT
