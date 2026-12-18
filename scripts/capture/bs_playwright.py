"""B/S Web / Electron automated demo recorder built on Playwright.

Features:
- Clean 1920x1080 headless Chromium recording (immune to desktop popups & taskbar)
- Injected smooth SVG cursor + click ripple overlay
- Incremental `markers.json` persistence for reliable clip cutting
- `domcontentloaded` navigation default (never hangs on SSE / WebSocket streams)
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

CURSOR_INIT_JS = r"""
(() => {
  if (window.__dvfCursorInit) return;
  window.__dvfCursorInit = true;
  window.addEventListener('DOMContentLoaded', () => {
    const style = document.createElement('style');
    style.textContent = `
      #__dvf_cursor {
        position: fixed; left: -60px; top: -60px; z-index: 999999; pointer-events: none;
        width: 28px; height: 28px; transform: translate(-4px, -3px);
        filter: drop-shadow(0 3px 8px rgba(2, 132, 199, .55));
      }
      .__dvf_ripple {
        position: fixed; z-index: 999998; pointer-events: none;
        width: 18px; height: 18px; border-radius: 50%;
        border: 3px solid #38bdf8; background: rgba(56, 189, 248, .28);
        transform: translate(-50%, -50%) scale(0.4);
        animation: __dvf_rip .62s cubic-bezier(.16, 1, .3, 1) forwards;
      }
      @keyframes __dvf_rip {
        to { transform: translate(-50%, -50%) scale(3.2); opacity: 0; }
      }
    `;
    document.head.appendChild(style);
    const cur = document.createElement('div');
    cur.id = '__dvf_cursor';
    cur.innerHTML = `<svg viewBox="0 0 28 28" width="28" height="28">
      <path d="M4 2 L4 22 L9.5 16.8 L14 25 L17.2 23.4 L12.7 15.2 L20.5 15.2 Z"
            fill="#ffffff" stroke="#0b1628" stroke-width="2" stroke-linejoin="round"/>
      <circle cx="5" cy="4" r="2.2" fill="#38bdf8"/>
    </svg>`;
    document.body.appendChild(cur);
    window.__dvfMove = (x, y) => { cur.style.left = x + 'px'; cur.style.top = y + 'px'; };
    window.__dvfRipple = (x, y) => {
      const r = document.createElement('div');
      r.className = '__dvf_ripple';
      r.style.left = x + 'px'; r.style.top = y + 'px';
      document.body.appendChild(r);
      setTimeout(() => r.remove(), 680);
    };
  });
})();
"""


class BSRecorder:
    """Context manager for recording polished B/S web demos with markers."""

    def __init__(
        self,
        raw_video_dir: str | Path,
        markers_path: str | Path,
        *,
        width: int = 1920,
        height: int = 1080,
        headless: bool = True,
        downloads_dir: str | Path | None = None,
    ) -> None:
        self.raw_video_dir = Path(raw_video_dir)
        self.markers_path = Path(markers_path)
        self.downloads_dir = Path(downloads_dir) if downloads_dir else None
        self.width = width
        self.height = height
        self.headless = headless
        self.markers: list[dict[str, Any]] = []
        self.cur_pos = [width / 2.0, height / 2.0]
        self._pw: Any = None
        self._browser: Any = None
        self._context: Any = None
        self.page: Any = None
        self._t0: float = 0.0
        self.raw_video_path: Path | None = None

    def __enter__(self) -> "BSRecorder":
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError("Playwright is required for B/S recording: pip install playwright && playwright install chromium") from exc

        self.raw_video_dir.mkdir(parents=True, exist_ok=True)
        if self.downloads_dir:
            self.downloads_dir.mkdir(parents=True, exist_ok=True)
        for old in self.raw_video_dir.glob("*.webm"):
            old.unlink(missing_ok=True)

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(
            viewport={"width": self.width, "height": self.height},
            accept_downloads=bool(self.downloads_dir),
            record_video_dir=str(self.raw_video_dir),
            record_video_size={"width": self.width, "height": self.height},
        )
        self._context.add_init_script(CURSOR_INIT_JS)
        self.page = self._context.new_page()
        self._t0 = time.monotonic()
        return self

    def goto(self, url: str, *, settle_ms: int = 1500) -> None:
        self.page.goto(url, wait_until="domcontentloaded")
        self.page.wait_for_timeout(settle_ms)
        self.page.evaluate("([x,y]) => window.__dvfMove && window.__dvfMove(x,y)", self.cur_pos)

    def mark(self, name: str, kind: str = "scene") -> float:
        t = round(time.monotonic() - self._t0, 3)
        self.markers.append({"name": name, "kind": kind, "t": t})
        self._flush_markers(partial=True)
        return t

    def smooth_move(self, tx: float, ty: float, *, steps: int = 16, dur: float = 0.36) -> None:
        sx, sy = self.cur_pos
        for i in range(1, steps + 1):
            u = i / steps
            e = 4 * u * u * u if u < 0.5 else 1 - ((-2 * u + 2) ** 3) / 2
            nx = sx + (tx - sx) * e
            ny = sy + (ty - sy) * e
            self.page.evaluate("([x,y]) => window.__dvfMove && window.__dvfMove(x,y)", [nx, ny])
            time.sleep(dur / steps)
        self.cur_pos = [tx, ty]

    def smooth_click(self, selector: str, *, pause_before: float = 0.14, pause_after: float = 0.55) -> None:
        loc = self.page.locator(selector).first
        loc.scroll_into_view_if_needed()
        box = loc.bounding_box()
        if box:
            cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            self.smooth_move(cx, cy)
            time.sleep(pause_before)
            self.page.evaluate("([x,y]) => window.__dvfRipple && window.__dvfRipple(x,y)", [cx, cy])
        loc.click()
        time.sleep(pause_after)

    def smooth_type(self, selector: str, text: str, *, delay_ms: int = 85, pause_after: float = 0.35) -> None:
        self.smooth_click(selector, pause_after=0.15)
        self.page.locator(selector).first.press_sequentially(text, delay=delay_ms)
        time.sleep(pause_after)

    def _flush_markers(self, *, partial: bool = False) -> None:
        payload = {
            "raw_video": str(self.raw_video_path) if self.raw_video_path else "",
            "markers": self.markers,
        }
        target = self.markers_path.with_suffix(".partial.json") if partial else self.markers_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if self.page is not None and self.page.video is not None:
                self.raw_video_path = Path(self.page.video.path())
        finally:
            if self._context is not None:
                self._context.close()
            if self._browser is not None:
                self._browser.close()
            if self._pw is not None:
                self._pw.stop()
            self._flush_markers(partial=False)


def cut_segment_to_dur(
    src: Path,
    dst: Path,
    start_sec: float,
    end_sec: float,
    target_dur: float,
    *,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
) -> None:
    """Cut [start_sec, end_sec] from raw video and gently fit to target_dur."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    span = max(0.4, end_sec - start_sec)
    ratio = target_dur / span
    scale_pad = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={fps}"
    if ratio <= 1.35:
        vf = f"setpts={ratio:.5f}*PTS,{scale_pad}"
    else:
        pad_s = max(0.0, target_dur - span * 1.25)
        vf = f"setpts=1.25*PTS,tpad=stop_mode=clone:stop_duration={pad_s:.3f},{scale_pad}"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{start_sec:.3f}", "-to", f"{end_sec:.3f}", "-i", str(src),
            "-an", "-vf", vf, "-t", f"{target_dur:.3f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
            str(dst),
        ],
        check=True,
    )
