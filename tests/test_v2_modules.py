"""Unit tests for demo-video-factory V2 modules and packaging hygiene."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load(rel_path: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, ROOT / rel_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestV2Modules(unittest.TestCase):
    def test_tts_edge_helpers(self) -> None:
        m = _load("scripts/tts_edge.py", "tts_edge")
        self.assertEqual(m.fmt_srt(0.0), "00:00:00,000")
        self.assertEqual(m.fmt_srt(65.432), "00:01:05,432")
        self.assertEqual(m.apply_lexicon("Hello ACME CAD", {"ACME": "Acme"}), "Hello Acme CAD")
        clauses = m.split_clauses("第一句测试文案，第二句测试文案。第三句结束！", max_chars=12)
        self.assertGreaterEqual(len(clauses), 2)

    def test_finalize_pick_4_scenes(self) -> None:
        m = _load("scripts/finalize.py", "finalize")
        scenes = [{"id": f"s{i:02d}", "start_sec": i * 5.0, "total_dur": 5.0} for i in range(10)]
        picked = m.pick_4_scenes(scenes, [])
        self.assertEqual(len(picked), 4)
        self.assertEqual(picked[0]["id"], "s00")
        self.assertEqual(picked[-1]["id"], "s09")

    def test_render_cards_html_multilingual(self) -> None:
        m = _load("scripts/render_cards.py", "render_cards")
        spec = {
            "cover": {"title_prefix": "Demo ", "title_accent": "System", "pills": ["A", "B"]},
            "outro": {"title_prefix": "Done ", "title_accent": "Now", "cards": [{"num": "10x", "label": "Fast"}]},
        }
        cov, out = m.render_html(spec, "ja")
        self.assertIn("Yu Gothic UI", cov)
        self.assertIn("Demo ", cov)
        self.assertIn("10x", out)

    def test_cs_ascii_staging(self) -> None:
        m = _load("scripts/capture/cs_desktop.py", "cs_desktop")
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "中文目录" / "sample_测试.dwg"
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_bytes(b"DWG")
            staged = m.ascii_staging_copy(src, Path(td) / "ascii_out")
            self.assertTrue(staged.is_file())
            self.assertTrue(all(ord(ch) < 128 for ch in staged.name))

    def test_remotion_template_files_present_and_lightweight(self) -> None:
        tpl = ROOT / "templates/remotion-studio"
        required = [
            "package.json",
            "tsconfig.json",
            "remotion.config.ts",
            "src/index.ts",
            "src/Root.tsx",
            "src/Main.tsx",
        ]
        total_bytes = 0
        for rel in required:
            p = tpl / rel
            self.assertTrue(p.is_file(), f"Missing template file: {rel}")
            total_bytes += p.stat().st_size
        self.assertLess(total_bytes, 50_000)

    def test_no_hardcoded_internal_urls_or_basic_auth(self) -> None:
        import re

        patterns = [
            re.compile(r"https?://10\.\d+\.\d+\.\d+"),
            re.compile(r"Basic\s+[A-Za-z0-9+/=]{12,}"),
        ]
        self_path = Path(__file__).resolve()
        for p in ROOT.rglob("*"):
            if not p.is_file() or p.resolve() == self_path or ".git" in p.parts or "__pycache__" in p.parts:
                continue
            if p.suffix.lower() in {".py", ".ts", ".tsx", ".json", ".md"}:
                text = p.read_text(encoding="utf-8", errors="ignore")
                for pat in patterns:
                    self.assertIsNone(pat.search(text), f"Hardcoded internal URL/auth matched {pat.pattern!r} in {p}")


if __name__ == "__main__":
    unittest.main()
