"""Render 1080p dark-navy engineering-style cover & outro cards from a JSON spec.

Usage:
  python scripts/render_cards.py cards.json --out-dir ./assets
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

COMMON_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  width: 1920px; height: 1080px; overflow: hidden;
  font-family: __FONT__;
  background: radial-gradient(circle at 20% 20%, #132c52 0%, #091426 55%, #050b16 100%);
  color: #f8fafc; position: relative;
}
.grid {
  position: absolute; inset: 0;
  background-image:
    linear-gradient(to right, rgba(56, 189, 248, .08) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(56, 189, 248, .08) 1px, transparent 1px);
  background-size: 40px 40px;
}
.glow1 {
  position: absolute; width: 680px; height: 680px; border-radius: 50%;
  right: -120px; top: -160px;
  background: radial-gradient(circle, rgba(14, 165, 233, .22) 0%, transparent 70%);
}
.glow2 {
  position: absolute; width: 560px; height: 560px; border-radius: 50%;
  left: -140px; bottom: -160px;
  background: radial-gradient(circle, rgba(16, 185, 129, .18) 0%, transparent 70%);
}
.wrap {
  position: relative; z-index: 2; height: 100%; padding: 92px 120px;
  display: flex; flex-direction: column; justify-content: space-between;
}
.eyebrow {
  display: inline-flex; align-items: center; gap: 12px;
  font: 700 20px "Cascadia Mono", Consolas, monospace; letter-spacing: .14em;
  color: #38bdf8; background: rgba(14, 165, 233, .12);
  border: 1px solid rgba(56, 189, 248, .35); border-radius: 99px;
  padding: 10px 24px; width: fit-content;
}
.dot { width: 12px; height: 12px; border-radius: 50%; background: #10b981; box-shadow: 0 0 14px #10b981; }
h1 { font-size: 72px; font-weight: 800; line-height: 1.22; letter-spacing: .02em; margin-top: 32px; }
h1 span { color: #38bdf8; }
.sub { font-size: 28px; color: #cbd5e1; margin-top: 24px; line-height: 1.55; max-width: 1380px; }
.pills { display: flex; gap: 18px; flex-wrap: wrap; margin-top: 44px; }
.pill {
  font-size: 21px; font-weight: 600; color: #e2e8f0;
  background: rgba(15, 31, 56, .85); border: 1px solid #264773;
  border-radius: 12px; padding: 14px 24px;
}
.pill b { color: #34d399; font-family: "Cascadia Mono", Consolas, monospace; margin-right: 8px; }
.foot {
  display: flex; justify-content: space-between; align-items: center;
  border-top: 1px solid rgba(148, 163, 184, .2); padding-top: 24px;
  font-size: 20px; color: #94a3b8;
}
.cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 24px; margin-top: 48px; }
.card {
  background: rgba(12, 26, 48, .88); border: 1px solid #264773; border-top: 4px solid #38bdf8;
  border-radius: 16px; padding: 30px 26px;
}
.card.g { border-top-color: #10b981; }
.card .num { font: 800 50px "Cascadia Mono", Consolas, monospace; color: #ffffff; }
.card.g .num { color: #34d399; }
.card .lbl { font-size: 21px; font-weight: 700; color: #e2e8f0; margin-top: 10px; }
.card .desc { font-size: 16px; color: #94a3b8; margin-top: 8px; line-height: 1.5; }
"""

FONT_MAP = {
    "ja": '"Yu Gothic UI", "Meiryo UI", "Segoe UI", sans-serif',
    "zh": '"Microsoft YaHei UI", "PingFang SC", "Segoe UI", sans-serif',
    "en": '"Segoe UI", "Inter", system-ui, sans-serif',
}


def _e(s: str) -> str:
    return html.escape(str(s or ""))


def render_html(spec: dict, lang: str) -> tuple[str, str]:
    css = COMMON_CSS.replace("__FONT__", FONT_MAP.get(lang, FONT_MAP["zh"]))
    cov = spec["cover"]
    pills_html = "".join(
        f'<div class="pill"><b>{i:02d}</b> {_e(p)}</div>'
        for i, p in enumerate(cov.get("pills") or [], 1)
    )
    cover_html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="grid"></div><div class="glow1"></div><div class="glow2"></div>
<div class="wrap">
  <div>
    <div class="eyebrow"><span class="dot"></span>{_e(cov.get("eyebrow", "AUTOMATION PIPELINE · LIVE DEMO"))}</div>
    <h1>{_e(cov["title_prefix"])}<span>{_e(cov.get("title_accent", ""))}</span></h1>
    <p class="sub">{_e(cov.get("subtitle", ""))}</p>
    <div class="pills">{pills_html}</div>
  </div>
  <div class="foot">
    <span>{_e(cov.get("foot_left", ""))}</span>
    <span>{_e(cov.get("foot_right", "1080P LIVE DEMO"))}</span>
  </div>
</div></body></html>"""

    out = spec["outro"]
    cards_html = "".join(
        f'<div class="card{" g" if c.get("green") else ""}">'
        f'<div class="num">{_e(c["num"])}</div>'
        f'<div class="lbl">{_e(c["label"])}</div>'
        f'<div class="desc">{_e(c.get("desc", ""))}</div></div>'
        for c in (out.get("cards") or [])
    )
    outro_html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="grid"></div><div class="glow1"></div><div class="glow2"></div>
<div class="wrap">
  <div>
    <div class="eyebrow"><span class="dot"></span>{_e(out.get("eyebrow", "END-TO-END AUTOMATION DELIVERED"))}</div>
    <h1>{_e(out["title_prefix"])}<span>{_e(out.get("title_accent", ""))}</span></h1>
    <p class="sub">{_e(out.get("subtitle", ""))}</p>
    <div class="cards">{cards_html}</div>
  </div>
  <div class="foot">
    <span>{_e(out.get("foot_left", ""))}</span>
    <span>{_e(out.get("foot_right", "Thank You for Watching"))}</span>
  </div>
</div></body></html>"""
    return cover_html, outro_html


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 1080p cover.png & outro.png via Playwright")
    parser.add_argument("spec_json")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--lang", default="zh", choices=["zh", "ja", "en"])
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    spec = json.loads(Path(args.spec_json).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cover_html, outro_html = render_html(spec, args.lang)

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.set_content(cover_html)
        pg.screenshot(path=str(out_dir / "cover.png"))
        pg.set_content(outro_html)
        pg.screenshot(path=str(out_dir / "outro.png"))
        b.close()
    print(f"CARDS_OK {out_dir / 'cover.png'} {out_dir / 'outro.png'}")


if __name__ == "__main__":
    main()
