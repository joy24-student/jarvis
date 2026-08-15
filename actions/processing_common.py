"""Shared helpers for JARVIS document and structured-data processors."""

from __future__ import annotations

import html
import json
import os
import re
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def api_key() -> str:
    config_path = Path(__file__).resolve().parent.parent / "config" / "api_keys.json"
    with config_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    key = data.get("gemini_api_key") or os.getenv("GEMINI_API_KEY", "")
    if not key:
        raise RuntimeError("Gemini API key is not configured.")
    return key


def ai_text(prompt: str, *, model: str | None = None) -> str:
    """Generate text through the maintained Google GenAI SDK."""
    from google import genai

    client = genai.Client(api_key=api_key())
    model_name = model or os.getenv("JARVIS_DOCUMENT_MODEL", "gemini-3.6-flash")
    try:
        response = client.models.generate_content(model=model_name, contents=prompt)
        text = getattr(response, "text", None)
        if not text:
            raise RuntimeError("AI provider returned an empty response.")
        return text.strip()
    finally:
        close = getattr(client, "close", None)
        if callable(close):
            close()


def output_path(source: Path, params: dict, suffix: str, extension: str) -> Path:
    requested = str(params.get("output_path") or "").strip()
    if requested:
        result = Path(requested).expanduser()
        if not result.is_absolute():
            result = source.parent / result
        if result.suffix.lower() != extension.lower():
            result = result.with_suffix(extension)
    else:
        result = source.parent / f"{source.stem}_{suffix}{extension}"
    result.parent.mkdir(parents=True, exist_ok=True)
    return result.resolve()


def companion_path(primary: Path, extension: str) -> Path:
    return primary.with_suffix(extension)


def strip_markdown(markdown_text: str) -> str:
    text = re.sub(r"```(?:\w+)?\s*(.*?)```", r"\1", markdown_text, flags=re.DOTALL)
    text = re.sub(r"!\[[^]]*]\([^)]*\)", "", text)
    text = re.sub(r"\[([^]]+)]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_~`]", "", text)
    return text


def markdown_to_html(title: str, markdown_text: str) -> str:
    try:
        import markdown

        body = markdown.markdown(
            markdown_text,
            extensions=["tables", "fenced_code", "toc", "sane_lists"],
        )
        body = re.sub(
            r'<pre><code class="language-mermaid">(.*?)</code></pre>',
            lambda match: f'<div class="mermaid">{html.unescape(match.group(1))}</div>',
            body,
            flags=re.DOTALL,
        )
    except ImportError:
        body_lines: list[str] = []
        in_code = False
        code_language = ""
        for raw_line in markdown_text.splitlines():
            line = raw_line.rstrip()
            if line.startswith("```"):
                if in_code:
                    body_lines.append("</code></pre>")
                    in_code = False
                else:
                    code_language = line[3:].strip()
                    css = "mermaid" if code_language == "mermaid" else ""
                    body_lines.append(f'<pre class="{css}"><code>')
                    in_code = True
                continue
            if in_code:
                body_lines.append(html.escape(line))
            elif line.startswith("### "):
                body_lines.append(f"<h3>{html.escape(line[4:])}</h3>")
            elif line.startswith("## "):
                body_lines.append(f"<h2>{html.escape(line[3:])}</h2>")
            elif line.startswith("# "):
                body_lines.append(f"<h1>{html.escape(line[2:])}</h1>")
            elif re.match(r"^[-*]\s+", line):
                body_lines.append(f"<li>{html.escape(line[2:])}</li>")
            elif line:
                body_lines.append(f"<p>{html.escape(line)}</p>")
        body = "\n".join(body_lines)

    headings = []
    for level, heading in re.findall(r"<(h[1-3])(?:\s[^>]*)?>(.*?)</\1>", body, flags=re.DOTALL | re.I):
        label = re.sub(r"<[^>]+>", "", heading)
        anchor = re.sub(r"[^a-z0-9]+", "-", html.unescape(label).casefold()).strip("-") or f"section-{len(headings) + 1}"
        headings.append((int(level[1]), label, anchor))
    used: dict[str, int] = {}
    for _, _, anchor in headings:
        used[anchor] = used.get(anchor, 0) + 1
    seen: dict[str, int] = {}
    def add_heading_id(match):
        tag, attributes, inner = match.group(1), match.group(2) or "", match.group(3)
        label = re.sub(r"<[^>]+>", "", inner)
        base = re.sub(r"[^a-z0-9]+", "-", html.unescape(label).casefold()).strip("-") or "section"
        seen[base] = seen.get(base, 0) + 1
        anchor = base if seen[base] == 1 else f"{base}-{seen[base]}"
        return f'<{tag}{attributes} id="{anchor}">{inner}</{tag}>'
    body = re.sub(r"<(h[1-3])(\s[^>]*)?>(.*?)</\1>", add_heading_id, body, flags=re.DOTALL | re.I)
    seen.clear()
    toc_items = []
    for level, label, base in headings:
        seen[base] = seen.get(base, 0) + 1
        anchor = base if seen[base] == 1 else f"{base}-{seen[base]}"
        toc_items.append(f'<li class="level-{level}"><a href="#{anchor}">{label}</a></li>')
    toc = '<nav class="toc"><strong>Table of contents</strong><ol>' + "".join(toc_items) + "</ol></nav>" if toc_items else ""
    body = toc + body

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/highlight.js@11.10.0/styles/github-dark.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/highlight.js@11.10.0/lib/common.min.js"></script>
<style>
:root {{ color-scheme:light dark; --bg:#f8fafc; --card:#fff; --text:#172033; --muted:#526071; --accent:#2563eb; --line:#dbe4ef; }}
body.dark {{ --bg:#0b1220; --card:#111c2e; --text:#e7edf5; --muted:#afbdd0; --accent:#67b7ff; --line:#263650; }}
* {{ box-sizing:border-box }} body {{ margin:0;background:var(--bg);color:var(--text);font:16px/1.7 system-ui,sans-serif }}
main {{ max-width:1050px;margin:auto;padding:32px }} article {{ background:var(--card);padding:clamp(20px,4vw,48px);border:1px solid var(--line);border-radius:18px;box-shadow:0 14px 40px #0001 }}
h1,h2,h3 {{ line-height:1.25;scroll-margin-top:20px }} h1 {{ color:var(--accent) }} h2 {{ border-bottom:1px solid var(--line);padding-bottom:8px }}
table {{ width:100%;border-collapse:collapse;display:block;overflow:auto }} th,td {{ border:1px solid var(--line);padding:9px 12px }} th {{ background:color-mix(in srgb,var(--accent) 12%,var(--card)) }}
pre {{ overflow:auto;padding:16px;border-radius:10px;background:#0d1728;color:#e7edf5 }} blockquote {{ border-left:4px solid var(--accent);margin-left:0;padding:4px 18px;color:var(--muted) }}
.toc {{ padding:14px 18px;margin-bottom:28px;border:1px solid var(--line);border-radius:12px;background:color-mix(in srgb,var(--accent) 6%,var(--card)) }} .toc ol {{ columns:2;padding-left:24px }} .toc .level-2 {{ margin-left:12px }} .toc .level-3 {{ margin-left:24px }}
#theme {{ position:fixed;right:18px;top:18px;padding:9px 12px;border-radius:9px;border:1px solid var(--line);background:var(--card);color:var(--text);cursor:pointer }}
@media print {{ #theme {{display:none}} body {{--bg:#fff;--card:#fff;--text:#000}} article {{box-shadow:none;border:0;padding:0}} }}
</style></head><body><button id="theme" aria-label="Toggle theme">Theme</button><main><article>{body}</article></main>
<script>document.getElementById('theme').onclick=()=>document.body.classList.toggle('dark');
document.addEventListener('DOMContentLoaded',()=>{{if(window.renderMathInElement)renderMathInElement(document.body);if(window.hljs)hljs.highlightAll();if(window.mermaid)mermaid.initialize({{startOnLoad:true,theme:'default'}});}});</script>
</body></html>"""


def write_pdf_report(path: Path, title: str, markdown_text: str) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(
        str(path), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=title,
    )
    story = []
    for line in markdown_text.splitlines():
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 5))
            continue
        if stripped == "---":
            story.append(PageBreak())
            continue
        match = re.match(r"^(#{1,3})\s+(.*)", stripped)
        if match:
            style = styles[f"Heading{len(match.group(1))}"]
            value = match.group(2)
        elif re.match(r"^[-*]\s+", stripped):
            style = styles["BodyText"]
            value = "&#8226; " + stripped[2:]
        else:
            style = styles["BodyText"]
            value = stripped
        story.append(Paragraph(html.escape(strip_markdown(value)), style))
        story.append(Spacer(1, 3))
    document.build(story)


def write_word_report(path: Path, title: str, markdown_text: str) -> None:
    from docx import Document

    document = Document()
    document.add_heading(title, 0)
    for line in markdown_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        match = re.match(r"^(#{1,3})\s+(.*)", stripped)
        if match:
            document.add_heading(strip_markdown(match.group(2)), level=len(match.group(1)))
        elif re.match(r"^[-*]\s+", stripped):
            document.add_paragraph(strip_markdown(stripped[2:]), style="List Bullet")
        else:
            document.add_paragraph(strip_markdown(stripped))
    document.save(path)


def save_report_bundle(
    source: Path,
    params: dict,
    suffix: str,
    markdown_text: str,
    payload: dict[str, Any],
    *,
    word_default: bool = False,
) -> dict[str, Path]:
    md_path = output_path(source, params, suffix, ".md")
    md_path.write_text(markdown_text, encoding="utf-8")
    html_path = companion_path(md_path, ".html")
    html_path.write_text(markdown_to_html(source.stem, markdown_text), encoding="utf-8")
    json_path = companion_path(md_path, ".json")
    payload = {
        "source": str(source),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        **payload,
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    paths = {"markdown": md_path, "html": html_path, "json": json_path}
    try:
        pdf_path = companion_path(md_path, ".pdf")
        write_pdf_report(pdf_path, source.stem, markdown_text)
        paths["pdf"] = pdf_path
    except (ImportError, OSError, ValueError):
        pass
    if params.get("word_report", word_default):
        try:
            word_path = companion_path(md_path, ".docx")
            write_word_report(word_path, source.stem, markdown_text)
            paths["word"] = word_path
        except (ImportError, OSError, ValueError):
            pass
    if params.get("open_report", False):
        webbrowser.open(html_path.as_uri())
    return paths


def paths_summary(paths: dict[str, Path]) -> str:
    return "\n".join(f"{name.title()}: {path}" for name, path in paths.items())


def basic_text_metrics(text: str) -> dict[str, Any]:
    words = re.findall(r"\b[\w'-]+\b", text, flags=re.UNICODE)
    sentences = [part for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part]
    lines = text.splitlines()
    paragraphs = [part for part in re.split(r"\n\s*\n", text.strip()) if part.strip()]
    headings = re.findall(r"^#{1,6}\s+.+$", text, flags=re.MULTILINE)
    code_blocks = len(re.findall(r"```", text)) // 2
    links = len(re.findall(r"https?://\S+|\[[^]]+]\([^)]+\)", text))
    syllables = sum(_syllable_count(word) for word in words)
    sentence_count = max(1, len(sentences))
    word_count = len(words)
    readability = 0.0
    if word_count:
        readability = 206.835 - 1.015 * (word_count / sentence_count) - 84.6 * (syllables / word_count)
    repeated: dict[str, int] = {}
    for word in words:
        key = word.casefold()
        if len(key) > 3:
            repeated[key] = repeated.get(key, 0) + 1
    repeated = dict(sorted(repeated.items(), key=lambda item: (-item[1], item[0]))[:20])
    return {
        "characters": len(text),
        "characters_without_spaces": len(re.sub(r"\s", "", text)),
        "words": word_count,
        "lines": len(lines),
        "paragraphs": len(paragraphs),
        "headings": len(headings),
        "sentences": len(sentences),
        "code_blocks": code_blocks,
        "links": links,
        "average_sentence_length": round(word_count / sentence_count, 2),
        "estimated_reading_minutes": round(word_count / 225, 2),
        "estimated_speaking_minutes": round(word_count / 130, 2),
        "readability_score": round(readability, 1),
        "repeated_words": repeated,
    }


def _syllable_count(word: str) -> int:
    cleaned = re.sub(r"[^a-z]", "", word.casefold())
    if not cleaned:
        return 1
    groups = re.findall(r"[aeiouy]+", cleaned)
    count = len(groups)
    if cleaned.endswith("e") and count > 1:
        count -= 1
    return max(1, count)
