"""Generate publication-grade PDF versions of the Research Paper & Executive Summary via headless Microsoft Edge."""

from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDGE_PATHS = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)

PDF_CSS = """
@page {
  size: A4;
  margin: 16mm 16mm 18mm 16mm;
}
body {
  font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Arial, sans-serif;
  color: #15283B;
  font-size: 9.8pt;
  line-height: 1.48;
  margin: 0;
}
.cover-bar {
  background: #15283B;
  color: #FFFFFF;
  padding: 16px 22px;
  border-radius: 6px;
  border-bottom: 4px solid #00685F;
  margin-bottom: 18px;
}
.cover-bar h1 {
  color: #FFFFFF;
  font-size: 16.5pt;
  margin: 0 0 4px 0;
  letter-spacing: -0.015em;
}
.cover-bar .meta {
  font-size: 8.8pt;
  color: #C7D7E6;
}
.cover-bar code {
  background: rgba(255, 255, 255, 0.16);
  color: #FFFFFF;
}
h1 {
  font-size: 15pt;
  color: #15283B;
  border-bottom: 2px solid #00685F;
  padding-bottom: 4px;
  margin-top: 18px;
}
h2 {
  font-size: 11.8pt;
  color: #00685F;
  border-bottom: 1px solid #DCE4EC;
  padding-bottom: 3px;
  margin-top: 16px;
  page-break-after: avoid;
}
h3 {
  font-size: 10.2pt;
  color: #15283B;
  margin-top: 11px;
  page-break-after: avoid;
}
p { margin: 6px 0; }
ul, ol { margin: 5px 0 8px 20px; padding: 0; }
li { margin-bottom: 3px; }
table {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0 12px 0;
  font-size: 8.2pt;
  page-break-inside: avoid;
}
th {
  background: #15283B;
  color: #FFFFFF;
  text-align: left;
  padding: 5px 6px;
  font-weight: 600;
}
td {
  border-bottom: 1px solid #DCE4EC;
  padding: 4px 6px;
  vertical-align: top;
}
tr:nth-child(even) td { background: #F7FAFC; }
code {
  font-family: Consolas, "Courier New", monospace;
  font-size: 8.4pt;
  background: #EDF2F7;
  padding: 1px 3px;
  border-radius: 3px;
}
blockquote {
  border-left: 3.5px solid #B54708;
  background: #FFFAEB;
  padding: 7px 11px;
  margin: 8px 0;
  font-size: 8.8pt;
  color: #7A2E0E;
}
.fig-box {
  text-align: center;
  margin: 10px 0 12px 0;
  page-break-inside: avoid;
}
.fig-box img {
  max-width: 100%;
  max-height: 92mm;
  border: 1px solid #DCE4EC;
  border-radius: 4px;
}
.fig-cap {
  font-size: 8pt;
  color: #5A6B7D;
  margin-top: 3px;
}
.footer-note {
  margin-top: 16px;
  padding-top: 6px;
  border-top: 1px solid #DCE4EC;
  font-size: 7.8pt;
  color: #697D91;
}
"""


def _inline_md(text: str) -> str:
    t = html.escape(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)
    return t


def _md_to_html(md_text: str, figures_dir: Path | None = None) -> str:
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    in_ul = False
    in_ol = False
    in_table = False
    first_h1_done = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def close_table() -> None:
        nonlocal in_table
        if in_table:
            out.append("</tbody></table>")
            in_table = False

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if not stripped:
            close_lists()
            close_table()
            i += 1
            continue

        # Image embed syntax ![caption](path)
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if m_img:
            close_lists()
            close_table()
            cap, rel = m_img.group(1), m_img.group(2)
            img_path = (figures_dir / rel).resolve() if figures_dir and not Path(rel).is_absolute() else Path(rel)
            if img_path.is_file():
                uri = img_path.as_uri()
                out.append(
                    f'<div class="fig-box"><img src="{uri}" alt="{html.escape(cap)}">'
                    f'<div class="fig-cap">{_inline_md(cap)}</div></div>'
                )
            i += 1
            continue

        # Table block
        if stripped.startswith("|") and stripped.endswith("|"):
            close_lists()
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if not in_table:
                # Check separator line next
                if i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
                    out.append("<table><thead><tr>")
                    out.extend(f"<th>{_inline_md(c)}</th>" for c in cells)
                    out.append("</tr></thead><tbody>")
                    in_table = True
                    i += 2
                    continue
            else:
                out.append("<tr>")
                out.extend(f"<td>{_inline_md(c)}</td>" for c in cells)
                out.append("</tr>")
                i += 1
                continue

        close_table()

        if stripped.startswith("# "):
            close_lists()
            title = stripped[2:].strip()
            if not first_h1_done:
                meta_line = ""
                if i + 2 < len(lines) and lines[i + 2].strip().startswith("**"):
                    meta_line = _inline_md(lines[i + 2].strip())
                    i += 2
                out.append(f'<div class="cover-bar"><h1>{_inline_md(title)}</h1><div class="meta">{meta_line}</div></div>')
                first_h1_done = True
            else:
                out.append(f"<h1>{_inline_md(title)}</h1>")
            i += 1
            continue

        if stripped.startswith("## "):
            close_lists()
            out.append(f"<h2>{_inline_md(stripped[3:].strip())}</h2>")
            i += 1
            continue

        if stripped.startswith("### "):
            close_lists()
            out.append(f"<h3>{_inline_md(stripped[4:].strip())}</h3>")
            i += 1
            continue

        if stripped.startswith("> "):
            close_lists()
            out.append(f"<blockquote>{_inline_md(stripped[2:].strip())}</blockquote>")
            i += 1
            continue

        if re.match(r"^[-*] ", stripped):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline_md(stripped[2:].strip())}</li>")
            i += 1
            continue

        m_ol = re.match(r"^\d+\.\s+(.*)$", stripped)
        if m_ol:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline_md(m_ol.group(1).strip())}</li>")
            i += 1
            continue

        close_lists()
        out.append(f"<p>{_inline_md(stripped)}</p>")
        i += 1

    close_lists()
    close_table()
    return "\n".join(out)


def render_markdown_to_pdf(md_path: Path, pdf_path: Path) -> Path:
    edge_exe = next((p for p in EDGE_PATHS if p.is_file()), None)
    if edge_exe is None:
        raise FileNotFoundError("Microsoft Edge executable not found for PDF printing.")

    md_text = md_path.read_text(encoding="utf-8")
    body_html = _md_to_html(md_text, figures_dir=md_path.parent)
    full_html = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{html.escape(md_path.stem)}</title><style>{PDF_CSS}</style></head>"
        f"<body>{body_html}"
        "<div class='footer-note'>DineIQ — Restaurant Growth Intelligence Platform · Unified Mentor · SkyCity Auckland Restaurants &amp; Bars</div>"
        "</body></html>"
    )
    html_tmp = pdf_path.with_suffix(".tmp.html")
    html_tmp.write_text(full_html, encoding="utf-8")

    try:
        cmd = [
            str(edge_exe),
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path.resolve()}",
            html_tmp.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode != 0 or not pdf_path.is_file():
            # Fallback to --headless flag
            cmd[1] = "--headless"
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
            raise RuntimeError(f"Edge PDF export failed: {res.stderr}")
    finally:
        if html_tmp.exists():
            html_tmp.unlink()

    return pdf_path


def main() -> None:
    rep = ROOT / "reports"
    for name in ("RESEARCH_PAPER", "EXECUTIVE_SUMMARY_GOVERNMENT"):
        md_p = rep / f"{name}.md"
        pdf_p = rep / f"{name}.pdf"
        out = render_markdown_to_pdf(md_p, pdf_p)
        print(f"PDF generated: {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
