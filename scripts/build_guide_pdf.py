"""Build the illustrated PDF manual from guide_content.manual_html().

Usage: .venv311\Scripts\python.exe scripts\build_guide_pdf.py
Output:
  static/world/guide/夜航世界书-使用说明书.pdf
  docs/guide/manual.html (source of the print layout, for debugging)
"""
from __future__ import annotations

import base64
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import guide_content as guide  # noqa: E402

GUIDE_DIR = ROOT / "static" / "world" / "guide"
FONT_DIR = ROOT / "static" / "world" / "fonts"
OUT_HTML = ROOT / "docs" / "guide" / "manual.html"
OUT_PDF = GUIDE_DIR / "夜航世界书-使用说明书.pdf"

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def font_face(family: str, file: str, weight: str = "400", style: str = "normal") -> str:
    p = FONT_DIR / file
    if not p.exists():
        return ""
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return (
        "@font-face{font-family:'" + family + "';src:url(data:font/woff2;base64," + b64 + ")"
        " format('woff2');font-weight:" + weight + ";font-style:" + style + ";font-display:swap}"
    )


def image_map() -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(GUIDE_DIR.glob("*.jpg")):
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        out[p.name] = "data:image/jpeg;base64," + b64
    return out


CSS = """
@page { size: A4; margin: 14mm 13mm 15mm 13mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
:root {
  --paper: #FBF6EA; --card: #FFFDF7; --ink: #2E251C; --ink2: #4A3D2F;
  --muted: #7A6A52; --coral: #D95A3E; --coral2: #B9452F; --brass: #B08A4F;
  --brass-soft: rgba(176,138,79,.30); --mint: #8FB8A2; --mint2: #6FA38B;
  --serif: 'Noto Serif SC', 'Songti SC', SimSun, serif;
  --display: 'Cinzel', 'Noto Serif SC', serif;
  --script: 'Pinyon Script', 'Noto Serif SC', cursive;
}
html, body { margin: 0; padding: 0; }
body { background: var(--paper); color: var(--ink); font-family: var(--serif); font-size: 10.2pt; line-height: 1.85; }
p { margin: .45rem 0; color: var(--ink2); }
b, strong { color: var(--ink); }
code { font-family: Consolas, 'Courier New', monospace; font-size: .88em; background: rgba(176,138,79,.14); padding: 1px 5px; border-radius: 4px; }
a { color: inherit; text-decoration: none; }

/* Cover */
.guide-hero { position: relative; height: 256mm; border: 1px solid var(--brass-soft); border-radius: 4mm; overflow: hidden; background: var(--paper); page-break-after: always; }
.guide-hero .gi { position: absolute; right: 0; top: 0; width: 52%; height: 100%; background-size: cover; background-position: center; opacity: .92; }
.guide-hero::after { content: ''; position: absolute; inset: 0; background: linear-gradient(100deg, rgba(251,246,234,1) 0%, rgba(251,246,234,1) 40%, rgba(251,246,234,.86) 55%, rgba(251,246,234,.08) 82%); }
.guide-hero .gt { position: relative; z-index: 2; width: 70%; padding: 32mm 0 0 12mm; }
.guide-hero .script { font-family: var(--script); font-size: 23pt; color: var(--coral); line-height: 1.2; }
.guide-hero .kicker { font-family: var(--display); font-size: 8.5pt; letter-spacing: .22em; color: var(--muted); margin-top: 6mm; }
.guide-hero h1 { font-size: 26pt; line-height: 1.45; margin: 5mm 0 7mm; color: var(--ink); font-weight: 700; letter-spacing: .02em; }
.guide-hero p { font-size: 10.6pt; line-height: 2.05; color: var(--ink2); }
.guide-hero .stamp { position: absolute; z-index: 3; left: 14mm; bottom: 13mm; font-family: var(--display); font-size: 8pt; letter-spacing: .16em; color: var(--muted); }
.guide-hero .stamp { position: absolute; z-index: 4; left: 12mm; bottom: 12mm; font-family: var(--display); font-size: 8pt; letter-spacing: .16em; color: var(--muted); }
.guide-hero .stamp b { color: var(--coral); font-weight: 600; }

.guide-hero .stamp { position: absolute; z-index: 4; left: 12mm; bottom: 12mm; font-family: var(--display); font-size: 8pt; letter-spacing: .16em; color: var(--brass); }
.guide-hero .stamp b { color: var(--coral2); font-weight: 600; }

/* Table of contents */
.guide-layout { display: block; }
.guide-toc { page-break-after: always; border: 1px solid var(--brass-soft); border-radius: 4mm; padding: 10mm 12mm; background: var(--card); min-height: 120mm; }
.guide-toc b { display: block; font-family: var(--display); font-size: 9pt; letter-spacing: .2em; color: var(--coral2); margin-bottom: 7mm; padding-bottom: 4mm; border-bottom: 1px solid var(--brass-soft); }
.guide-toc a { display: block; padding: 4.2mm 0; font-size: 12.5pt; color: var(--ink2); border-bottom: 1px dashed rgba(176,138,79,.28); page-break-inside: avoid; }
.guide-toc a::after { content: ' ·'; color: var(--coral); }

/* Chapters */
.guide-chapter { page-break-before: always; }
#ch-1 { page-break-before: auto; }
.guide-chapter .ch-no { font-family: var(--display); font-size: 8.5pt; letter-spacing: .2em; color: var(--coral2); margin-bottom: 1mm; }
.guide-chapter h2 { font-size: 21pt; line-height: 1.35; margin: 1mm 0 5mm; padding-bottom: 3.5mm; border-bottom: 1.5px solid var(--brass); color: var(--ink); font-weight: 700; }
.guide-chapter h3 { font-size: 13pt; margin: 6mm 0 2mm; color: var(--ink); }
.guide-chapter p { line-height: 1.95; margin: 2.4mm 0; }
.guide-chapter ul { margin: 2mm 0 3mm; padding-left: 6mm; }
.guide-chapter li { line-height: 1.9; color: var(--ink2); margin: 1.2mm 0; }
.guide-chapter section { page-break-inside: auto; }

.guide-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 3.2mm; margin: 4mm 0 5mm; }
.guide-cards > div { border: 1px solid var(--brass-soft); border-radius: 3mm; padding: 3.4mm 4mm; background: var(--card); page-break-inside: avoid; }
.guide-cards b { display: block; font-size: 10.5pt; margin-bottom: 1mm; }
.guide-cards span { font-size: 9.2pt; color: var(--muted); line-height: 1.72; }

.guide-fig { margin: 4.5mm 0 5.5mm; border: 1px solid var(--brass-soft); border-radius: 3.5mm; overflow: hidden; background: var(--card); page-break-inside: avoid; }
.guide-fig img { display: block; width: 100%; height: auto; max-height: 112mm; object-fit: cover; }
.guide-fig figcaption { padding: 2.2mm 4mm; font-size: 8.6pt; color: var(--muted); border-top: 1px solid var(--brass-soft); background: rgba(247,238,220,.55); line-height: 1.6; }

.guide-step { display: flex; gap: 4mm; align-items: flex-start; border: 1px solid var(--brass-soft); border-radius: 3.5mm; padding: 3.8mm 4.2mm; background: var(--card); margin-bottom: 3mm; page-break-inside: avoid; }
.guide-step .sn { flex: 0 0 10mm; height: 10mm; border-radius: 50%; background: var(--coral); color: #fff; display: flex; align-items: center; justify-content: center; font-family: var(--display); font-size: 10pt; }
.guide-step h3 { margin: 0 0 1mm; font-size: 12pt; }
.guide-step p { margin: 0; font-size: 9.5pt; line-height: 1.8; }

.guide-tip { border-left: 1.2mm solid var(--mint2); background: rgba(143,184,162,.14); border-radius: 0 3mm 3mm 0; padding: 3mm 4.2mm; margin: 4mm 0; line-height: 1.82; font-size: 9.4pt; color: var(--ink2); page-break-inside: avoid; }
.guide-warn { border-left: 1.2mm solid var(--coral); background: rgba(217,90,62,.09); border-radius: 0 3mm 3mm 0; padding: 3mm 4.2mm; margin: 4mm 0; line-height: 1.82; font-size: 9.4pt; color: var(--ink2); page-break-inside: avoid; }

.backcover { page-break-before: always; height: 250mm; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; border: 1px solid var(--brass-soft); border-radius: 4mm; background: var(--card); }
.backcover .script { font-family: var(--script); font-size: 30pt; color: var(--coral); }
.backcover h2 { border: none; font-size: 20pt; margin: 3mm 0 1mm; }
.backcover p { max-width: 105mm; color: var(--muted); }
.backcover .mark { font-family: var(--display); font-size: 8pt; letter-spacing: .25em; color: var(--brass); margin-top: 8mm; }
"""


def build_html() -> str:
    fonts = "".join([
        font_face("Noto Serif SC", "noto-serif-sc-400.woff2", "400"),
        font_face("Noto Serif SC", "noto-serif-sc-600.woff2", "600"),
        font_face("Noto Serif SC", "noto-serif-sc-700.woff2", "700"),
        font_face("Cinzel", "cinzel-600.woff2", "600"),
        font_face("Cinzel", "cinzel-400.woff2", "400"),
        font_face("Pinyon Script", "pinyon-script-400.woff2", "400"),
    ])
    body = guide.manual_html()
    for name, data in image_map().items():
        body = body.replace(guide.GUIDE_IMG + name, data)
    # 插画位已停用：若正文仍留有空背景，直接去掉，不再要求 hero.jpg 存在。
    body = body.replace('style="background-image:url(' + guide.GUIDE_IMG + 'hero.jpg)"></div>', '></div>')
    extra = (
        '<div class="stamp"><b>夜航 · 世界书</b>　/　使用说明书　/　' + str(date.today().year) + ' 版</div>'
    )
    body = body.replace('</div></div><div class="guide-layout">', extra + '</div></div><div class="guide-layout">', 1)
    body += (
        '<div class="backcover">'
        '<div class="script">Nightvoyage</div>'
        '<h2>把书合上，世界还在。</h2>'
        '<p>世界书先写好，角色再走进去。<br>你写下的每一句话，都会留在书脊里。</p>'
        '<div class="mark">WORLDBOOK ENGINE / EVENT-SOURCED MEMORY</div>'
        '</div>'
    )
    return (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<title>夜航·世界书 使用说明书</title><style>' + fonts + CSS + '</style></head><body>' +
        body + '</body></html>'
    )


def find_edge() -> str:
    for p in EDGE_CANDIDATES:
        if Path(p).exists():
            return p
    for name in ("msedge.exe", "chrome.exe"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit("未找到 Edge/Chrome，无法生成 PDF")


def main() -> int:
    if not (FONT_DIR / "noto-serif-sc-400.woff2").exists():
        raise SystemExit("缺少字体文件: " + str(FONT_DIR))
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    html = build_html()
    OUT_HTML.write_text(html, encoding="utf-8")
    edge = find_edge()
    if OUT_PDF.exists():
        OUT_PDF.unlink()
    profile = Path(tempfile.mkdtemp(prefix="nv-guide-pdf-"))
    cmd = [
        edge, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
        "--no-first-run", "--no-default-browser-check", "--disable-extensions",
        "--user-data-dir=" + str(profile),
        "--print-to-pdf=" + str(OUT_PDF), OUT_HTML.as_uri(),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=240)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    err = (proc.stderr or b"").decode("utf-8", "replace")
    leak = (proc.stdout or b"").decode("utf-8", "replace")
    print("[edge]", proc.returncode, (err or leak)[-300:])
    if not OUT_PDF.exists():
        raise SystemExit("PDF 生成失败")
    print(f"[ok] {OUT_PDF}  {OUT_PDF.stat().st_size:,} B  (html {OUT_HTML.stat().st_size:,} B)")
    try:
        from pypdf import PdfReader
        print("[pages]", len(PdfReader(str(OUT_PDF)).pages))
    except Exception as exc:  # noqa: BLE001
        print("[pages] (pypdf not available:", exc, ")")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
