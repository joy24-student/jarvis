"""
JARVIS Supreme PDF Builder Engine
Generates rich, colorful PDFs with structured headings, styled tables, mathematical equations, callouts, and code blocks using ReportLab & Chromium Headless.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas


class NumberedCanvas(canvas.Canvas):
    """Canvas that adds Page X of Y and running header/footer."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#64748B"))

        # Footer page number
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(letter[0] - 54, 36, page_text)
        self.drawString(54, 36, "JARVIS Supreme Document Generator")

        # Footer divider line
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(54, 48, letter[0] - 54, 48)

        self.restoreState()


def _transform_math_expression(math_str: str) -> str:
    """Transforms LaTeX math math_str ONLY inside math delimiters."""
    if not math_str:
        return ""

    # Strip all stray dollar signs
    math_str = math_str.replace("$", "").strip()

    # 1. Integral and limits e.g. \int_{a}^{b} or \int_a^b
    math_str = re.sub(r"\\int_\{([^{}]+)\}\^\{([^{}]+)\}", r"&int;<sub>\1</sub><sup>\2</sup>", math_str)
    math_str = re.sub(r"\\int_([a-zA-Z0-9])\^([a-zA-Z0-9])", r"&int;<sub>\1</sub><sup>\2</sup>", math_str)
    math_str = math_str.replace(r"\int", "&int;")

    # 2. Subscript & Superscript with or without curly braces e.g. _{a}^{b} or ^{2} or ^2
    math_str = re.sub(r"_\{([^{}]+)\}\^\{([^{}]+)\}", r"<sub>\1</sub><sup>\2</sup>", math_str)
    math_str = re.sub(r"\^\{([^{}]+)\}_\{([^{}]+)\}", r"<sup>\1</sup><sub>\2</sub>", math_str)
    math_str = re.sub(r"_\{([^{}]+)\}", r"<sub>\1</sub>", math_str)
    math_str = re.sub(r"\^\{([^{}]+)\}", r"<sup>\1</sup>", math_str)
    math_str = re.sub(r"\^([a-zA-Z0-9]+)", r"<sup>\1</sup>", math_str)
    math_str = re.sub(r"_([a-zA-Z0-9]+)", r"<sub>\1</sub>", math_str)

    # 3. LaTeX symbols
    replacements = [
        (r"\alpha", "&alpha;"), (r"\beta", "&beta;"), (r"\gamma", "&gamma;"),
        (r"\delta", "&delta;"), (r"\theta", "&theta;"), (r"\pi", "&pi;"),
        (r"\lambda", "&lambda;"), (r"\sigma", "&sigma;"), (r"\omega", "&omega;"),
        (r"\infty", "&infin;"), (r"\sum", "&sum;"),
        (r"\sqrt", "&radic;"), (r"\approx", "&approx;"), (r"\neq", "&ne;"),
        (r"\leq", "&le;"), (r"\geq", "&ge;"), (r"\pm", "&plusmn;"),
        (r"\times", "&times;"), (r"\div", "&divide;"), (r"\cdot", "&middot;")
    ]

    for sym, html_sym in replacements:
        math_str = math_str.replace(sym, html_sym)

    return math_str.strip()


def format_latex_equations(text: str, is_html: bool = False) -> str:
    """
    Safely converts LaTeX math expressions into HTML5 markup (for Chromium) or ReportLab markup (for ReportLab).
    Ignores snake_case identifiers like file_controller or variable_name.
    """
    if not text:
        return ""

    # Replace block math $$...$$
    def _block_math(match):
        eq = _transform_math_expression(match.group(1))
        if is_html:
            return f'<div class="equation-box"><div class="eq-icon">📐</div><div class="eq-body"><strong>Formula:</strong> <i>{eq}</i></div></div>'
        return f'📐 <b>Formula:</b> <font color="#1e3a8a"><i>{eq}</i></font>'

    if "$$" in text:
        text = re.sub(r"\$\$([^$]+)\$\$", _block_math, text)

    # Replace inline math $...$
    def _inline_math(match):
        eq = _transform_math_expression(match.group(1))
        if is_html:
            return f'<span class="math-inline"><i>{eq}</i></span>'
        return f'<font color="#1e40af"><i>{eq}</i></font>'

    if "$" in text:
        text = re.sub(r"\$([^$]+)\$", _inline_math, text)

    # Automatically transform LaTeX math lines even if surrounding $ delimiters were missing or mismatched!
    latex_cmds = [r"\int", r"\sum", r"\frac", r"\sqrt", r"\alpha", r"\beta", r"\gamma", r"\delta", r"\theta", r"\pi", r"\lambda", r"\sigma", r"\omega", r"\infty", r"\approx", r"\neq", r"\leq", r"\geq", r"\pm", r"\times", r"\div", r"\cdot"]
    has_latex_cmd = any(cmd in text for cmd in latex_cmds)
    has_math_sub_sup = bool(re.search(r"_\{[^{}]+\}|\^\{[^{}]+\}|\^[0-9a-zA-Z]+|_[0-9]+\b", text))

    if (has_latex_cmd or has_math_sub_sup) and not re.search(r"<font|<span|<div", text):
        transformed = _transform_math_expression(text)
        if is_html:
            return f'<span class="math-inline"><i>{transformed}</i></span>'
        return f'<font color="#1e40af"><i>{transformed}</i></font>'

    return text


def format_markdown_inline(text: str, is_html: bool = False) -> str:
    """
    Parses inline markdown syntax like **bold**, *italic*, and `inline code`
    into HTML5 tags (for Chromium) or ReportLab tags (for ReportLab),
    then formats LaTeX equations.
    """
    if not text:
        return ""

    # Parse **bold**
    if "**" in text:
        if is_html:
            text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
        else:
            text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)

    # Parse *italic*
    if "*" in text and not text.startswith("* "):
        if is_html:
            text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
        else:
            text = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", text)

    # Parse `inline code`
    if "`" in text:
        if is_html:
            text = re.sub(r"`([^`]+)`", r"<code class='inline-code'>\1</code>", text)
        else:
            text = re.sub(r"`([^`]+)`", r'<font face="Courier" color="#0f172a">\1</font>', text)

    return format_latex_equations(text, is_html=is_html)


def parse_markdown_table(table_lines: list[str]) -> tuple[list[list[str]], list[int]]:
    """Parses markdown table lines into clean cell data matrix."""
    matrix = []
    for line in table_lines:
        line = line.strip()
        if not line.startswith("|"):
            continue
        # Skip separator line like |---|---|
        if re.match(r"^\|[\s\-:|]+\|$", line):
            continue
        parts = [p.strip() for p in line.split("|")[1:-1]]
        if parts:
            matrix.append(parts)
    return matrix


def convert_html_to_pdf(html_input: str | Path, pdf_output: str | Path) -> bool:
    """
    Converts raw HTML file or HTML string directly into a PDF document using Headless Chrome/Edge.
    """
    html_path = Path(html_input)
    pdf_path = Path(pdf_output)

    temp_html = None
    if not html_path.exists() and ("<html" in str(html_input).lower() or "<body" in str(html_input).lower() or "<div" in str(html_input).lower()):
        import tempfile
        temp_dir = Path(tempfile.mkdtemp(prefix="jarvis_html2pdf_"))
        temp_html = temp_dir / "document.html"
        temp_html.write_text(str(html_input), encoding="utf-8")
        html_path = temp_html
    elif not html_path.exists():
        return False

    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    browser_executables = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        shutil.which("msedge"),
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium")
    ]

    chrome_bin = None
    for b in browser_executables:
        if b and os.path.exists(b):
            chrome_bin = b
            break

    if chrome_bin:
        import tempfile
        user_data_dir = Path(tempfile.mkdtemp(prefix="jarvis_chrome_pdf_"))
        for headless_flag in ["--headless", "--headless=new"]:
            try:
                cmd = [
                    chrome_bin,
                    headless_flag,
                    "--disable-gpu",
                    "--no-sandbox",
                    "--disable-software-rasterizer",
                    "--run-all-compositor-stages-before-draw",
                    f"--user-data-dir={user_data_dir.resolve()}",
                    "--print-to-pdf-no-header",
                    f"--print-to-pdf={pdf_path.resolve()}",
                    html_path.resolve().as_uri()
                ]
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if pdf_path.exists() and pdf_path.stat().st_size > 0:
                    if temp_html:
                        shutil.rmtree(temp_html.parent, ignore_errors=True)
                    shutil.rmtree(user_data_dir, ignore_errors=True)
                    return True
            except Exception as err:
                print(f"[HTML2PDF] Browser engine ({headless_flag}) error: {err}")
        shutil.rmtree(user_data_dir, ignore_errors=True)

    if temp_html:
        shutil.rmtree(temp_html.parent, ignore_errors=True)
    return False


def should_use_html_engine(content: str) -> bool:
    """
    Determines if the document requires HTML/CSS engine (images, graphs, charts, SVG, HTML tags,
    complex CSS layouts, or large rich documents).
    """
    content_lower = str(content).lower()
    
    # Check explicitly if input is HTML
    if "<html" in content_lower or "<body" in content_lower or "<!doctype html" in content_lower or content_lower.endswith(".html"):
        return True

    # Check for images, graphs/charts, complex tables, SVG, or large document size (>1500 chars)
    has_images = bool(re.search(r"!\[.*?\]\(.*?\)|<img|\.png|\.jpg|\.svg", content_lower))
    has_charts = any(kw in content_lower for kw in ["chart", "graph", "mermaid", "<svg", "canvas", "visualization"])
    has_tables = content_lower.count("|") >= 6 or "<table" in content_lower
    has_complex_equations = content_lower.count("$$") >= 2 or "\\begin{matrix}" in content_lower or "\\frac" in content_lower
    is_large_doc = len(content_lower) > 1500

    return has_images or has_charts or (has_tables and is_large_doc) or has_complex_equations or is_large_doc


def generate_supreme_html_template(content: str, title: str = "JARVIS Supreme Document") -> str:
    """
    Wraps markdown/HTML content into a full, stylish HTML5 document with CSS styling, responsive tables,
    math equation callouts, and print media rules for Chromium PDF rendering.
    """
    if "<!doctype html" in content.lower() or "<html" in content.lower():
        return content

    # Replace escaped literal newlines
    content = str(content).replace("\\n", "\n")

    lines = content.split("\n")
    html_lines = []
    in_table = False
    in_code = False
    table_buffer = []
    first_title = title

    for line in lines:
        raw_line = line
        stripped = line.strip()

        # Code block handling
        if stripped.startswith("```"):
            if in_code:
                html_lines.append("</code></pre></div>")
                in_code = False
            else:
                lang = stripped.lstrip("`").strip() or "python"
                html_lines.append(f'<div class="code-box"><div class="code-header">{lang}</div><pre><code>')
                in_code = True
            continue

        if in_code:
            # Preserve raw code lines 100% untouched
            html_lines.append(raw_line.replace("<", "&lt;").replace(">", "&gt;"))
            continue

        # Table handling
        if stripped.startswith("|") and "|" in stripped[1:]:
            if not in_table:
                in_table = True
                table_buffer = []
            table_buffer.append(stripped)
            continue
        elif in_table:
            in_table = False
            matrix = parse_markdown_table(table_buffer)
            if matrix:
                tbl_html = ["<div class='table-container'><table>"]
                for r_idx, row in enumerate(matrix):
                    tag = "th" if r_idx == 0 else "td"
                    tbl_html.append("<tr>" + "".join(f"<{tag}>{format_markdown_inline(c, is_html=True)}</{tag}>" for c in row) + "</tr>")
                tbl_html.append("</table></div>")
                html_lines.append("".join(tbl_html))
            table_buffer = []

        # Headings
        if stripped.startswith("# "):
            heading_text = stripped[2:].strip()
            first_title = heading_text
            html_lines.append(f"<h1 class='doc-heading-1'>{format_markdown_inline(heading_text, is_html=True)}</h1>")
        elif stripped.startswith("## "):
            html_lines.append(f"<h2 class='doc-heading-2'>{format_markdown_inline(stripped[3:], is_html=True)}</h2>")
        elif stripped.startswith("### "):
            html_lines.append(f"<h3 class='doc-heading-3'>{format_markdown_inline(stripped[4:], is_html=True)}</h3>")
        # Display math $$...$$
        elif stripped.startswith("$$") and stripped.endswith("$$"):
            clean_eq = stripped.strip("$")
            html_lines.append(f'<div class="equation-box"><div class="eq-icon">📐</div><div class="eq-body"><strong>Formula:</strong> {_transform_math_expression(clean_eq)}</div></div>')
        elif stripped.startswith(("- ", "* ", "• ")):
            html_lines.append(f"<ul class='doc-list'><li>{format_markdown_inline(stripped[2:], is_html=True)}</li></ul>")
        elif stripped:
            html_lines.append(f"<p class='doc-paragraph'>{format_markdown_inline(stripped, is_html=True)}</p>")

    if in_table and table_buffer:
        matrix = parse_markdown_table(table_buffer)
        if matrix:
            tbl_html = ["<div class='table-container'><table>"]
            for r_idx, row in enumerate(matrix):
                tag = "th" if r_idx == 0 else "td"
                tbl_html.append("<tr>" + "".join(f"<{tag}>{format_markdown_inline(c, is_html=True)}</{tag}>" for c in row) + "</tr>")
            tbl_html.append("</table></div>")
            html_lines.append("".join(tbl_html))

    body_html = "\n".join(html_lines)

    full_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{first_title}</title>
<style>
@page {{
    size: A4;
    margin: 15mm;
}}
* {{
    box-sizing: border-box;
}}
body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    color: #1e293b;
    background: #ffffff;
    line-height: 1.6;
    font-size: 13.5px;
    margin: 0;
    padding: 0;
}}
.document-container {{
    width: 100%;
    max-width: 900px;
    margin: 0 auto;
}}
h1.doc-heading-1 {{
    color: #0f172a;
    font-size: 24px;
    border-bottom: 3px solid #2563eb;
    padding-bottom: 8px;
    margin-top: 10px;
    margin-bottom: 14px;
    font-weight: 700;
}}
h2.doc-heading-2 {{
    color: #1e3a8a;
    font-size: 17px;
    margin-top: 22px;
    margin-bottom: 10px;
    font-weight: 600;
}}
h3.doc-heading-3 {{
    color: #2563eb;
    font-size: 14.5px;
    margin-top: 16px;
    margin-bottom: 8px;
}}
.doc-paragraph {{
    color: #334155;
    margin-bottom: 12px;
    font-size: 13.5px;
}}
.table-container {{
    width: 100%;
    overflow-x: auto;
    margin: 16px 0;
    border-radius: 8px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
    border: 1px solid #cbd5e1;
}}
table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
}}
th {{
    background: #1e3a8a;
    color: #ffffff;
    padding: 10px 14px;
    text-align: left;
    font-weight: 600;
    letter-spacing: 0.3px;
}}
td {{
    border-top: 1px solid #e2e8f0;
    padding: 10px 14px;
    background: #ffffff;
    color: #334155;
}}
tr:nth-child(even) td {{
    background: #f8fafc;
}}
.equation-box {{
    background: #f0f9ff;
    border: 1px solid #bae6fd;
    border-left: 5px solid #0284c7;
    color: #0369a1;
    padding: 12px 16px;
    border-radius: 6px;
    margin: 16px 0;
    display: flex;
    align-items: center;
    gap: 12px;
}}
.equation-box .eq-icon {{
    font-size: 20px;
}}
.equation-box .eq-body {{
    font-size: 14.5px;
    font-family: 'Georgia', 'Times New Roman', serif;
}}
.math-inline {{
    background: #f1f5f9;
    padding: 2px 6px;
    border-radius: 4px;
    font-family: 'Georgia', 'Times New Roman', serif;
    color: #1e40af;
}}
.inline-code {{
    background: #f1f5f9;
    color: #0f172a;
    padding: 2px 6px;
    border-radius: 4px;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 12px;
}}
.code-box {{
    background: #0f172a;
    border-radius: 8px;
    margin: 16px 0;
    overflow: hidden;
    box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);
}}
.code-header {{
    background: #1e293b;
    color: #94a3b8;
    padding: 6px 14px;
    font-size: 11px;
    text-transform: uppercase;
    font-family: monospace;
    border-bottom: 1px solid #334155;
}}
.code-box pre {{
    margin: 0;
    padding: 14px;
    font-family: 'Consolas', 'Fira Code', 'Courier New', monospace;
    font-size: 12.5px;
    color: #f8fafc;
    line-height: 1.5;
    overflow-x: auto;
}}
ul.doc-list {{
    padding-left: 22px;
    margin: 10px 0;
}}
ul.doc-list li {{
    margin-bottom: 6px;
    color: #334155;
}}
.document-footer {{
    margin-top: 36px;
    padding-top: 12px;
    border-top: 1px solid #e2e8f0;
    font-size: 11px;
    color: #64748b;
    display: flex;
    justify-content: space-between;
}}
</style>
</head>
<body>
<div class="document-container">
{body_html}
<div class="document-footer">
<span>JARVIS Supreme Web Suite</span>
<span>Page 1 of 1</span>
</div>
</div>
</body>
</html>"""
    return full_html


def build_supreme_pdf(
    target_path: Path | str,
    content: str,
    title: str = None,
    theme: str = "modern_blue"
) -> str:
    """
    Generates a high-quality, colorful PDF document with tables, math equations,
    callout boxes, code blocks, and structured headings. Uses Smart Router: HTML-to-PDF for rich/large documents,
    and Direct Pure Python ReportLab Engine for simple/small documents.
    """
    try:
        target = Path(target_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        content_str = str(content).strip()
        doc_title = title or target.stem.replace("_", " ").title()

        # SMART ROUTER
        if should_use_html_engine(content_str):
            html_doc = generate_supreme_html_template(content_str, title=doc_title)
            if convert_html_to_pdf(html_doc, target):
                return f"Supreme PDF generated via Full HTML/CSS Engine: {target.name} at {target}"

        return _build_reportlab_pdf(target, content_str, title=doc_title, theme=theme)
    except Exception as e:
        print(f"[pdf_builder] PDF generation error: {e}")
        return f"Could not generate PDF: {e}"


def _build_reportlab_pdf(
    target: Path,
    content: str,
    title: str = None,
    theme: str = "modern_blue"
) -> str:
    doc = SimpleDocTemplate(
        str(target),
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=64
    )

    theme_colors = {
        "primary": colors.HexColor("#0F172A"),
        "accent": colors.HexColor("#2563EB"),
        "table_header": colors.HexColor("#1E3A8A"),
        "table_alt": colors.HexColor("#F8FAFC"),
        "callout_bg": colors.HexColor("#EFF6FF"),
        "callout_border": colors.HexColor("#3B82F6"),
        "text": colors.HexColor("#334155"),
    }

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=22,
        leading=26,
        textColor=theme_colors["primary"],
        spaceAfter=6
    )

    h1_style = ParagraphStyle(
        "Heading1_Custom",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=theme_colors["accent"],
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        "Heading2_Custom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=theme_colors["primary"],
        spaceBefore=10,
        spaceAfter=6,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        "Body_Custom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=theme_colors["text"],
        spaceAfter=6
    )

    bullet_style = ParagraphStyle(
        "Bullet_Custom",
        parent=body_style,
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=4
    )

    equation_box_style = ParagraphStyle(
        "EqBox",
        parent=body_style,
        fontName="Helvetica-Oblique",
        fontSize=10.5,
        leading=15,
        textColor=colors.HexColor("#1E3A8A"),
        backColor=colors.HexColor("#F0F9FF"),
        borderColor=colors.HexColor("#BAE6FD"),
        borderWidth=1,
        borderPadding=8,
        spaceBefore=6,
        spaceAfter=8,
        borderRadius=4
    )

    code_style = ParagraphStyle(
        "CodeBox",
        parent=body_style,
        fontName="Courier",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#0F172A"),
        backColor=colors.HexColor("#F1F5F9"),
        borderColor=colors.HexColor("#CBD5E1"),
        borderWidth=0.5,
        borderPadding=6,
        spaceBefore=6,
        spaceAfter=8
    )

    story = []

    # Title / Header Banner
    doc_title = title or target.stem.replace("_", " ").title()
    story.append(Paragraph(doc_title, title_style))
    story.append(HRFlowable(width="100%", thickness=2, color=theme_colors["accent"], spaceAfter=14))

    lines = (content or "").split("\n")
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Markdown Table Detection
        if stripped.startswith("|") and "|" in stripped[1:]:
            table_lines = []
            while i < n and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            
            matrix = parse_markdown_table(table_lines)
            if matrix:
                table_cells = []
                for row_idx, row in enumerate(matrix):
                    cell_row = []
                    for col in row:
                        formatted_col = format_markdown_inline(col, is_html=False)
                        c_style = ParagraphStyle(
                            "TCell",
                            parent=body_style,
                            fontSize=9,
                            leading=12,
                            textColor=colors.white if row_idx == 0 else theme_colors["text"]
                        )
                        cell_row.append(Paragraph(formatted_col, c_style))
                    table_cells.append(cell_row)

                col_count = max(len(r) for r in table_cells)
                usable_width = doc.width
                col_w = usable_width / col_count

                t = Table(table_cells, colWidths=[col_w] * col_count)
                t.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), theme_colors["table_header"]),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                    ('BACKGROUND', (0, 1), (-1, -1), theme_colors["table_alt"]),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ]))
                story.append(Spacer(1, 4))
                story.append(t)
                story.append(Spacer(1, 8))
            continue

        # Code Block Detection
        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1 # pass closing ```
            code_content = "<br/>".join([c.replace(" ", "&nbsp;") for c in code_lines])
            story.append(Paragraph(code_content, code_style))
            continue

        # Headings
        if stripped.startswith("# "):
            text = format_markdown_inline(stripped[2:], is_html=False)
            story.append(Paragraph(text, h1_style))
            story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0"), spaceAfter=8))
        elif stripped.startswith("## "):
            text = format_markdown_inline(stripped[3:], is_html=False)
            story.append(Paragraph(text, h2_style))
        elif stripped.startswith("### "):
            text = format_markdown_inline(stripped[4:], is_html=False)
            story.append(Paragraph(text, h2_style))

        # Equation / Math Line Detection (e.g. $$...$$ or contains math symbols)
        elif stripped.startswith("$$") or (stripped.startswith("$") and stripped.endswith("$")) or "integral" in stripped.lower() or "equation:" in stripped.lower():
            clean_eq = stripped.strip("$")
            formatted_eq = format_markdown_inline(clean_eq, is_html=False)
            story.append(Paragraph(f"📐 <b>Equation:</b> {formatted_eq}", equation_box_style))

        # Bullet points
        elif stripped.startswith(("- ", "* ", "• ")):
            text = format_markdown_inline(stripped[2:], is_html=False)
            story.append(Paragraph(f"• {text}", bullet_style))
        elif re.match(r"^\d+\.\s", stripped):
            text = format_markdown_inline(stripped, is_html=False)
            story.append(Paragraph(text, bullet_style))

        # Standard Paragraphs
        else:
            formatted_text = format_markdown_inline(stripped, is_html=False)
            story.append(Paragraph(formatted_text, body_style))

        i += 1

    doc.build(story, canvasmaker=NumberedCanvas)
    return f"Supreme PDF generated successfully: {target.name} at {target}"
