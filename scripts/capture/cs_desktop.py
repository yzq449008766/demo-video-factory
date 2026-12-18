"""C/S Windows Desktop application recorder (Win32 + gdigrab + optional pywinauto UIA).

Battle-tested solutions codified here:
1. Strict main-window matching by process name + minimum geometry (never grabs splash/IDE).
2. Foreground lock bypass via AttachThreadInput + Alt tap + TOPMOST + immediate ESC tap
   (exits Office Ribbon KeyTips so COM calls never fail with RPC_E_CALL_REJECTED).
3. ASCII staging copy helper for legacy CAD/EDA tools whose scripts reject UTF-8/CJK paths.
4. Optional `pywinauto` UIA wrapper for generic WinForms / WPF / Qt desktop automation.
5. FFmpeg `gdigrab` screen capture with optional bottom taskbar crop.
"""
from __future__ import annotations

import ctypes
import shutil
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any


def _require_windows() -> None:
    if sys.platform != "win32":
        raise RuntimeError("cs_desktop.py is supported on Windows only")


def find_main_window(
    *,
    process_name: str = "",
    title_contains: str = "",
    min_w: int = 800,
    min_h: int = 500,
    timeout: float = 20.0,
) -> int:
    """Locate the main visible top-level window matching process name and/or title."""
    _require_windows()
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    want_proc = process_name.lower().strip()
    want_title = title_contains.lower().strip()

    def _proc_basename(pid: int) -> str:
        h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.DWORD(512)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return Path(buf.value).name.lower()
            if psapi.GetModuleBaseNameW(h, None, buf, 512):
                return buf.value.lower()
            return ""
        finally:
            kernel32.CloseHandle(h)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        found: list[tuple[int, int]] = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def _enum_cb(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w < min_w or h < min_h:
                return True
            if want_title:
                length = user32.GetWindowTextLengthW(hwnd)
                tbuf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, tbuf, length + 1)
                if want_title not in tbuf.value.lower():
                    return True
            if want_proc:
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if _proc_basename(pid.value) != want_proc:
                    return True
            found.append((w * h, hwnd))
            return True

        user32.EnumWindows(_enum_cb, 0)
        if found:
            found.sort(reverse=True)
            return found[0][1]
        time.sleep(0.4)

    raise TimeoutError(
        f"Main window not found within {timeout}s (process={process_name!r}, title={title_contains!r})"
    )


def force_foreground(hwnd: int, *, verify: bool = True) -> bool:
    """Bring `hwnd` to foreground reliably and dismiss Office Ribbon KeyTips with ESC."""
    _require_windows()
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    SW_MAXIMIZE = 3
    HWND_TOPMOST = -1
    HWND_NOTOPMOST = -2
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    VK_MENU = 0x12  # Alt
    VK_ESCAPE = 0x1B
    KEYEVENTF_KEYUP = 0x0002

    fg = user32.GetForegroundWindow()
    cur_tid = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)

    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, fg_tid, True)
    if tgt_tid and tgt_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, tgt_tid, True)

    try:
        user32.keybd_event(VK_MENU, 0, 0, 0)
        user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
        user32.ShowWindow(hwnd, SW_MAXIMIZE)
        user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        user32.SetForegroundWindow(hwnd)
        user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        time.sleep(0.12)
        # Dismiss Alt Ribbon KeyTips so COM calls won't get RPC_E_CALL_REJECTED
        user32.keybd_event(VK_ESCAPE, 0, 0, 0)
        user32.keybd_event(VK_ESCAPE, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.12)
    finally:
        if fg_tid and fg_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, fg_tid, False)
        if tgt_tid and tgt_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, tgt_tid, False)

    if verify:
        return user32.GetForegroundWindow() == hwnd
    return True


def ascii_staging_copy(src: str | Path, staging_dir: str | Path) -> Path:
    """Copy a file whose path has non-ASCII characters to an ASCII-only staging path."""
    src_p = Path(src)
    dst_dir = Path(staging_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    safe_name = src_p.name.encode("ascii", "ignore").decode("ascii") or f"staged{src_p.suffix}"
    dst = dst_dir / safe_name
    shutil.copy2(src_p, dst)
    return dst


def kill_process(process_name: str) -> None:
    """Force-terminate a desktop process to avoid interactive Save prompts after recording."""
    _require_windows()
    subprocess.run(
        ["taskkill", "/F", "/IM", process_name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


class DesktopRecorder:
    """Context manager that records the Windows desktop via FFmpeg `gdigrab`."""

    def __init__(
        self,
        out_mp4: str | Path,
        *,
        fps: int = 30,
        crop_bottom: int = 0,
        width: int = 1920,
        height: int = 1080,
    ) -> None:
        _require_windows()
        self.out_mp4 = Path(out_mp4)
        self.fps = fps
        self.crop_bottom = crop_bottom
        self.width = width
        self.height = height
        self._proc: subprocess.Popen | None = None

    def __enter__(self) -> "DesktopRecorder":
        self.out_mp4.parent.mkdir(parents=True, exist_ok=True)
        vf_parts: list[str] = []
        if self.crop_bottom > 0:
            vf_parts.append(f"crop=iw:ih-{self.crop_bottom}:0:0")
        vf_parts.append(
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=decrease,"
            f"pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "gdigrab", "-framerate", str(self.fps), "-draw_mouse", "1", "-i", "desktop",
            "-vf", ",".join(vf_parts),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
            str(self.out_mp4),
        ]
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.6)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._proc is not None and self._proc.poll() is None:
            try:
                assert self._proc.stdin is not None
                self._proc.stdin.write(b"q\n")
                self._proc.stdin.flush()
                self._proc.wait(timeout=10)
            except Exception:
                self._proc.terminate()
                self._proc.wait(timeout=5)


class UIADriver:
    """Thin optional wrapper over `pywinauto` (UIA backend) for WinForms / WPF / Qt C/S apps."""

    def __init__(self, *, process_name: str = "", title_re: str = "", timeout: float = 15.0) -> None:
        _require_windows()
        try:
            from pywinauto import Application
        except ImportError as exc:
            raise RuntimeError("pywinauto is required for UIA desktop automation: pip install pywinauto") from exc

        app = Application(backend="uia")
        if process_name:
            app.connect(path=process_name, timeout=timeout)
        elif title_re:
            app.connect(title_re=title_re, timeout=timeout)
        else:
            raise ValueError("Specify either process_name or title_re")
        self.app = app
        self.win = app.top_window()

    def click(self, *, title: str = "", auto_id: str = "", control_type: str = "", pause: float = 0.5) -> None:
        kwargs: dict[str, Any] = {}
        if title:
            kwargs["title"] = title
        if auto_id:
            kwargs["auto_id"] = auto_id
        if control_type:
            kwargs["control_type"] = control_type
        ctrl = self.win.child_window(**kwargs)
        ctrl.wait("visible enabled ready", timeout=10)
        ctrl.click_input()
        time.sleep(pause)

    def type_text(self, text: str, *, auto_id: str = "", title: str = "", pause: float = 0.4) -> None:
        kwargs: dict[str, Any] = {}
        if auto_id:
            kwargs["auto_id"] = auto_id
        if title:
            kwargs["title"] = title
        ctrl = self.win.child_window(**kwargs)
        ctrl.wait("visible enabled ready", timeout=10)
        ctrl.click_input()
        ctrl.type_keys(text, with_spaces=True, pause=0.05)
        time.sleep(pause)
