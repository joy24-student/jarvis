"""
file_processor.py — JARVIS Universal File Processor

Supported types:
  image   → describe, ocr, resize, convert, compress, image_to_pdf, passport_size
  pdf     → summarize, extract_text, extract_pages, to_word, merge_pdf
  docx    → summarize, extract_text, reformat, translate_hint
  txt/md  → summarize, reformat, translate_hint, word_count
  csv     → analyze, filter, sort, convert, stats
  xlsx    → analyze, filter, convert, stats
  json    → validate, format, extract, convert
  code    → explain, review, fix, run, document
  audio   → transcribe, trim, convert, info
  video   → trim, extract_audio, extract_frame, info, compress
  zip     → list, extract
  pptx    → summarize, extract_text, to_pdf
"""

import os
import re
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime

from google import genai
from google.genai import types as genai_types


def _get_api_key() -> str:
    config_path = Path(__file__).resolve().parent.parent / "config" / "api_keys.json"
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)["gemini_api_key"]


class _GeminiModelAdapter:
    """Compatibility adapter for simple calls made by legacy file handlers."""

    def __init__(self):
        self.model = os.getenv("JARVIS_DOCUMENT_MODEL", "gemini-3.6-flash")

    def generate_content(self, contents):
        normalized = []
        values = contents if isinstance(contents, list) else [contents]
        for value in values:
            if isinstance(value, dict) and "data" in value and "mime_type" in value:
                normalized.append(genai_types.Part.from_bytes(data=value["data"], mime_type=value["mime_type"]))
                continue
            try:
                from PIL import Image
                if isinstance(value, Image.Image):
                    import io
                    buffer = io.BytesIO()
                    value.convert("RGB").save(buffer, "JPEG", quality=95)
                    normalized.append(genai_types.Part.from_bytes(data=buffer.getvalue(), mime_type="image/jpeg"))
                    continue
            except ImportError:
                pass
            normalized.append(value)
        client = genai.Client(api_key=_get_api_key())
        try:
            return client.models.generate_content(model=self.model, contents=normalized)
        finally:
            close = getattr(client, "close", None)
            if callable(close):
                close()


def _gemini_client():
    return _GeminiModelAdapter()


def _detect_type(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    image_exts = {"jpg", "jpeg", "png", "gif", "webp", "bmp", "tiff", "svg", "ico"}
    video_exts = {"mp4", "avi", "mov", "mkv", "wmv", "flv", "webm", "m4v", "3gp"}
    audio_exts = {"mp3", "wav", "ogg", "m4a", "aac", "flac", "wma", "opus"}
    code_exts  = {"py", "js", "ts", "jsx", "tsx", "html", "css", "java", "c",
                  "cpp", "cs", "go", "rs", "rb", "php", "swift", "kt", "sh",
                  "bash", "ps1", "lua", "r", "m", "sql", "toml"}
    archive_exts = {"zip", "rar", "tar", "gz", "7z", "bz2", "xz"}

    if ext in image_exts:  return "image"
    if ext in video_exts:  return "video"
    if ext in audio_exts:  return "audio"
    if ext in code_exts:   return "code"
    if ext in archive_exts: return "archive"
    if ext == "pdf":       return "pdf"
    if ext in ("docx", "doc"): return "docx"
    if ext in ("txt", "md", "rst", "log"): return "text"
    if ext in ("csv", "tsv"): return "csv"
    if ext in ("xlsx", "xls", "xlsm", "ods"): return "excel"
    if ext == "json":      return "json"
    if ext == "xml":       return "xml"
    if ext in ("yaml", "yml"): return "structured"
    if ext in ("pptx", "ppt"): return "pptx"
    return "unknown"


def _file_size_str(path: Path) -> str:
    size = path.stat().st_size
    if size < 1024:        return f"{size} B"
    if size < 1024**2:     return f"{size/1024:.1f} KB"
    if size < 1024**3:     return f"{size/1024**2:.1f} MB"
    return f"{size/1024**3:.1f} GB"

def _output_path(src: Path, suffix: str, new_ext: str = None) -> Path:
    ext  = new_ext or src.suffix
    name = f"{src.stem}_{suffix}{ext}"
    return src.parent / name


def _requested_output_path(src: Path, params: dict, suffix: str, extension: str) -> Path:
    """Return an explicit output path, or a predictable path next to the source."""
    requested = str(params.get("output_path") or "").strip()
    if requested:
        out = Path(requested).expanduser()
        if not out.is_absolute():
            out = src.parent / out
        if out.suffix.lower() != extension.lower():
            out = out.with_suffix(extension)
        out.parent.mkdir(parents=True, exist_ok=True)
        return out.resolve()
    return _output_path(src, suffix, extension)


def _rgb_image(image):
    """Flatten transparency onto white and return a PDF/JPEG-safe RGB image."""
    from PIL import Image

    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGBA", rgba.size, "white")
        background.alpha_composite(rgba)
        return background.convert("RGB")
    return image.convert("RGB")


def _image_paths(path: Path, params: dict) -> list[Path]:
    paths = params.get("input_paths") or [path]
    return [candidate for candidate in paths if _detect_type(candidate) == "image"]

def _process_image(path: Path, action: str, params: dict, speak=None) -> str:
    try:
        from PIL import Image
    except ImportError:
        return "Pillow is not installed. Run: pip install Pillow"

    action = action or "describe"

    if action in ("to_pdf", "image_to_pdf", "images_to_pdf") or (
        action == "convert" and str(params.get("format", "")).lower().strip(".") == "pdf"
    ):
        image_paths = _image_paths(path, params)
        if not image_paths:
            return "No supported images were provided for PDF conversion."
        out = _requested_output_path(path, params, "images", ".pdf")
        opened = []
        pages = []
        try:
            from PIL import ImageOps

            for image_path in image_paths:
                image = Image.open(image_path)
                opened.append(image)
                pages.append(_rgb_image(ImageOps.exif_transpose(image)))
            first, *remaining = pages
            dpi = max(72, int(params.get("dpi", 300)))
            first.save(out, "PDF", save_all=True, append_images=remaining, resolution=dpi)
            return f"Converted {len(pages)} image(s) to PDF. Saved: {out}"
        except Exception as e:
            return f"Image-to-PDF conversion failed: {e}"
        finally:
            for image in opened:
                image.close()
            for page in pages:
                page.close()

    if action in ("passport_size", "passport_photo", "passport", "pasport_size"):
        try:
            from PIL import ImageOps

            width_mm = float(params.get("photo_width_mm", 35))
            height_mm = float(params.get("photo_height_mm", 45))
            dpi = max(72, int(params.get("dpi", 300)))
            if width_mm <= 0 or height_mm <= 0:
                return "Passport photo width and height must be greater than zero."

            target_size = (
                round(width_mm / 25.4 * dpi),
                round(height_mm / 25.4 * dpi),
            )
            out = _requested_output_path(
                path,
                params,
                f"passport_{width_mm:g}x{height_mm:g}mm",
                ".jpg",
            )
            with Image.open(path) as source:
                source = ImageOps.exif_transpose(source)
                photo = ImageOps.fit(
                    _rgb_image(source),
                    target_size,
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )
                photo.save(out, "JPEG", quality=95, dpi=(dpi, dpi), optimize=True)
                photo.close()
            return (
                f"Passport-size photo created: {width_mm:g} x {height_mm:g} mm, "
                f"{target_size[0]}x{target_size[1]} px at {dpi} DPI. Saved: {out}"
            )
        except (TypeError, ValueError) as e:
            return f"Invalid passport photo dimensions: {e}"
        except Exception as e:
            return f"Passport photo creation failed: {e}"

    if action in ("describe", "ocr", "analyze", "read", "extract_text"):
        try:
            model  = _gemini_client()
            img    = Image.open(path)
            prompt = {
                "describe": "Describe this image in detail.",
                "ocr":      "Extract all text visible in this image. Return only the text, formatted clearly.",
                "analyze":  "Analyze this image thoroughly: objects, colors, composition, any text, context.",
                "read":     "Read all text in this image, preserving structure and formatting.",
                "extract_text": "Extract all text from this image.",
            }.get(action, "Describe this image.")

            if params.get("instruction"):
                prompt = params["instruction"]

            response = model.generate_content([prompt, img])
            result   = response.text.strip()

            if len(result) > 500 and params.get("save", True):
                out = _output_path(path, "result", ".txt")
                out.write_text(result, encoding="utf-8")
                return f"{result[:300]}...\n\nFull result saved to: {out}"
            return result
        except Exception as e:
            return f"AI image analysis failed: {e}"

    if action == "resize":
        width  = int(params.get("width",  0))
        height = int(params.get("height", 0))
        scale  = float(params.get("scale", 0))
        try:
            img = Image.open(path)
            w, h = img.size
            if scale:
                new_size = (int(w * scale), int(h * scale))
            elif width and height:
                new_size = (width, height)
            elif width:
                new_size = (width, int(h * width / w))
            elif height:
                new_size = (int(w * height / h), height)
            else:
                return "Please specify width, height, or scale."
            out = _output_path(path, f"resized_{new_size[0]}x{new_size[1]}")
            img.resize(new_size, Image.LANCZOS).save(out)
            return f"Resized from {w}x{h} to {new_size[0]}x{new_size[1]}. Saved: {out.name}"
        except Exception as e:
            return f"Resize failed: {e}"

    if action == "convert":
        fmt = params.get("format", "png").lower().strip(".")
        fmt_map = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG",
                   "webp": "WEBP", "bmp": "BMP", "tiff": "TIFF"}
        pil_fmt = fmt_map.get(fmt, fmt.upper())
        try:
            img = Image.open(path).convert("RGB") if fmt == "jpg" else Image.open(path)
            out = _output_path(path, "converted", f".{fmt}")
            img.save(out, pil_fmt)
            return f"Converted to {fmt.upper()}. Saved: {out.name}"
        except Exception as e:
            return f"Convert failed: {e}"

    if action == "compress":
        quality = int(params.get("quality", 70))
        try:
            img = Image.open(path).convert("RGB")
            out = _output_path(path, f"compressed_q{quality}", ".jpg")
            img.save(out, "JPEG", quality=quality, optimize=True)
            before = _file_size_str(path)
            after  = _file_size_str(out)
            return f"Compressed: {before} → {after}. Saved: {out.name}"
        except Exception as e:
            return f"Compress failed: {e}"

    if action == "info":
        try:
            img = Image.open(path)
            return (f"Image info: {img.format}, {img.size[0]}x{img.size[1]}px, "
                    f"mode: {img.mode}, size: {_file_size_str(path)}")
        except Exception as e:
            return f"Info failed: {e}"

    return _process_image(path, "describe", {"instruction": f"{action}: {params}"})

def _render_markdown_to_html(title: str, markdown_str: str) -> str:
    """Renders raw Markdown output into a standalone HTML file with KaTeX equations and Mermaid diagrams."""
    try:
        import markdown
        html_body = markdown.markdown(markdown_str, extensions=['tables', 'fenced_code'])
    except ImportError:
        lines = markdown_str.split('\n')
        html_lines = []
        in_code = False
        for line in lines:
            if line.startswith('# '):
                html_lines.append(f'<h1>{line[2:]}</h1>')
            elif line.startswith('## '):
                html_lines.append(f'<h2>{line[3:]}</h2>')
            elif line.startswith('### '):
                html_lines.append(f'<h3>{line[4:]}</h3>')
            elif line.startswith('> '):
                html_lines.append(f'<blockquote>{line[2:]}</blockquote>')
            elif line.startswith('- ') or line.startswith('* '):
                html_lines.append(f'<li>{line[2:]}</li>')
            elif line.startswith('```mermaid'):
                html_lines.append('<div class="mermaid">')
                in_code = True
            elif line.startswith('```') and in_code:
                html_lines.append('</div>')
                in_code = False
            elif in_code:
                html_lines.append(line)
            elif '|' in line and '-' in line:
                continue
            elif line.startswith('|'):
                cells = [c.strip() for c in line.split('|')[1:-1]]
                row_html = "".join([f"<td>{c}</td>" for c in cells])
                html_lines.append(f"<tr>{row_html}</tr>")
            elif line.strip():
                html_lines.append(f'<p>{line}</p>')
        html_body = "\n".join(html_lines)

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/katex.min.css">
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/katex.min.js"></script>
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/contrib/auto-render.min.js" onload="renderMathInElement(document.body);"></script>
    <script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
    <style>
        body {{
            background-color: #0f172a;
            color: #e2e8f0;
            font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            line-height: 1.7;
            padding: 40px 20px;
            max-width: 950px;
            margin: 0 auto;
        }}
        h1 {{ color: #38bdf8; border-bottom: 2px solid #334155; padding-bottom: 12px; font-size: 2em; }}
        h2 {{ color: #a78bfa; margin-top: 32px; border-bottom: 1px solid #1e293b; padding-bottom: 6px; }}
        h3 {{ color: #f472b6; margin-top: 24px; }}
        p, li {{ font-size: 1.05em; color: #cbd5e1; }}
        li {{ margin-bottom: 6px; }}
        strong {{ color: #f3f4f6; }}
        blockquote {{
            background: #1e293b;
            border-left: 4px solid #38bdf8;
            padding: 16px 20px;
            border-radius: 8px;
            color: #cbd5e1;
            margin: 20px 0;
            font-style: italic;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 24px 0;
            background: #1e293b;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        }}
        th {{ background: #334155; color: #38bdf8; padding: 14px; text-align: left; font-weight: 600; }}
        td {{ padding: 12px 14px; border-top: 1px solid #334155; color: #e2e8f0; }}
        tr:hover {{ background: #26334d; }}
        code {{ background: #334155; color: #f472b6; padding: 3px 6px; border-radius: 4px; font-family: monospace; }}
        pre {{ background: #1e293b; padding: 18px; border-radius: 8px; overflow-x: auto; border: 1px solid #334155; }}
        .mermaid {{ background: #1e293b; padding: 24px; border-radius: 8px; text-align: center; margin: 24px 0; border: 1px solid #334155; }}
    </style>
</head>
<body>
    {html_body}
    <script>
        document.addEventListener("DOMContentLoaded", function() {{
            mermaid.initialize({{startOnLoad:true, theme:'dark'}});
        }});
    </script>
</body>
</html>"""
    return full_html


def _process_pdf(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "summarize"

    def _extract_pdf_text(max_chars=60000) -> str:
        text = ""
        try:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    text += (page.extract_text() or "") + "\n"
        except ImportError:
            try:
                import PyPDF2
                with open(path, "rb") as f:
                    reader = PyPDF2.PdfReader(f)
                    for page in reader.pages:
                        text += page.extract_text() + "\n"
            except ImportError:
                return ""
        return text[:max_chars]

    if action in ("merge", "merge_pdf", "merge_pdfs"):
        pdf_paths = [
            candidate
            for candidate in (params.get("input_paths") or [path])
            if _detect_type(candidate) == "pdf"
        ]
        if len(pdf_paths) < 2:
            return "PDF merge needs at least two PDF files in file_path/file_paths."

        out = _requested_output_path(path, params, "merged", ".pdf")
        if any(out == candidate.resolve() for candidate in pdf_paths):
            return "The merged PDF output path must be different from every input PDF."

        temp_path = None
        handles = []
        try:
            from PyPDF2 import PdfReader, PdfWriter

            writer = PdfWriter()
            page_count = 0
            password = str(params.get("password") or "")
            for pdf_path in pdf_paths:
                handle = open(pdf_path, "rb")
                handles.append(handle)
                reader = PdfReader(handle)
                if reader.is_encrypted:
                    if not password or not reader.decrypt(password):
                        return f"Cannot merge password-protected PDF: {pdf_path.name}"
                for page in reader.pages:
                    writer.add_page(page)
                    page_count += 1

            with tempfile.NamedTemporaryFile(
                mode="wb", suffix=".pdf", prefix="jarvis_merge_", dir=out.parent, delete=False
            ) as temp_file:
                temp_path = Path(temp_file.name)
                writer.write(temp_file)
            os.replace(temp_path, out)
            temp_path = None
            return (
                f"Merged {len(pdf_paths)} PDFs ({page_count} pages). Saved: {out}"
            )
        except ImportError:
            return "PyPDF2 is not installed. Run: pip install PyPDF2"
        except Exception as e:
            return f"PDF merge failed: {e}"
        finally:
            for handle in handles:
                handle.close()
            if temp_path and temp_path.exists():
                temp_path.unlink()

    if action == "extract_text":
        text = _extract_pdf_text()
        if not text.strip():
            return "Could not extract text from PDF (it may be scanned/image-based)."
        out = _output_path(path, "text", ".txt")
        out.write_text(text, encoding="utf-8")
        return f"Text extracted ({len(text)} chars). Saved: {out.name}"

    if action == "info":
        try:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                pages = len(pdf.pages)
            return f"PDF: {pages} pages, size: {_file_size_str(path)}"
        except Exception:
            return f"PDF size: {_file_size_str(path)}"

    fmt = str(params.get("format", "")).lower().strip(".")
    if action in ("to_word", "convert") or (action == "convert" and fmt in ("docx", "doc", "word", "")):
        text = _extract_pdf_text()
        if not text:
            return "Could not extract text to convert."
        try:
            from docx import Document
            doc = Document()
            doc.add_heading(path.stem, 0)
            for para in text.split("\n\n"):
                if para.strip():
                    doc.add_paragraph(para.strip())
            out = _requested_output_path(path, params, "converted", ".docx")
            doc.save(out)
            return f"Converted to Word document. Saved: {out}"
        except ImportError:
            return "python-docx not installed. Run: pip install python-docx"

    if action not in ("summarize", "analyze", "deep_analyze", "research", "to_word", "convert"):
        return (
            f"Unknown PDF action: '{action}'. Try: summarize, analyze, deep_analyze, "
            "research, extract_text, info, to_word, convert, merge_pdf"
        )

    prompt_pdf_full = """
You are an expert document analyst, scholar, and technical note synthesizer.
Perform a comprehensive, in-depth, beautifully structured analysis and detailed summary of this entire PDF document.

Format your output in RICH MARKDOWN using the exact structure below:

# 📄 [Document Title]
> **Executive Summary**: Provide a clear 3-4 sentence high-level synthesis of what this document is about.

## 📌 Document Overview & Metadata
- **Document Type**: [Research Paper / Business Report / Textbook Chapter / Financial Statement / User Manual / Notes]
- **Core Subject**: [Main Topic]
- **Target Audience / Purpose**: [Purpose]

## 📊 Detailed Section-by-Section Breakdown
Deconstruct the entire document thoroughly:
- Group analysis into logical sub-topics or chapters.
- Use bold technical terms, precise definitions, key data points, and complete explanations.
- Do NOT leave out essential figures, statistics, or conclusions.

## 📈 Data Tables & Comparisons
(Include at least one clean Markdown table summarizing metrics, experimental results, comparisons, or key numerical data from the document)

## 🧮 Mathematical Formulas & Equations
(If the document contains any formulas, math, or physics equations, represent them explicitly using LaTeX syntax: `\\(...\\)` for inline math, and `\\[...\\]` for display block equations. If no formulas exist, state relevant mathematical principles or logic)

## 🔄 Visual Concept / Workflow Diagram
(Include a Mermaid diagram code block using ```mermaid ... ``` syntax mapping out the process, architecture, key concept hierarchy, or workflow described in the document)

## 💡 Crucial Takeaways & Action Items
1. **Key Takeaway 1**: ...
2. **Key Takeaway 2**: ...
3. **Key Takeaway 3**: ...
"""

    uploaded_file = None
    result_md = ""

    try:
        client = _gemini_client()
        print(f"[FileProcessor] Uploading PDF to Gemini File API for multimodal analysis: {path.name}...")
        uploaded_file = client.files.upload(file=str(path))
        import time
        time.sleep(2.0)

        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=[uploaded_file, prompt_pdf_full]
        )
        result_md = response.text.strip()
    except Exception as upload_err:
        print(f"[FileProcessor] File API upload failed/skipped: {upload_err}. Falling back to text extraction...")
        extracted_text = _extract_pdf_text()
        if not extracted_text.strip():
            return "Could not read text from PDF (it may be a scanned image-based PDF requiring OCR)."

        try:
            try:
                response = client.models.generate_content(
                    model="gemini-3.6-flash",
                    contents=[f"{prompt_pdf_full}\n\nDocument Text:\n{extracted_text}"]
                )
            except Exception as e_36:
                if "429" in str(e_36) or "RESOURCE_EXHAUSTED" in str(e_36):
                    print(f"[FileProcessor] gemini-3.6-flash rate limited (429), falling back to gemini-3.5-flash-lite...")
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=[f"{prompt_pdf_full}\n\nDocument Text:\n{extracted_text}"]
                    )
                else:
                    raise e_36
            result_md = response.text.strip()
        except Exception as e:
            return f"AI PDF Analysis failed: {e}"

    finally:
        if uploaded_file:
            try:
                client.files.delete(name=uploaded_file.name)
            except Exception:
                pass
    md_out.write_text(result_md, encoding="utf-8")

    html_content = _render_markdown_to_html(path.stem.replace("_", " ").title(), result_md)
    html_out = _output_path(path, "colorful_note", ".html")
    html_out.write_text(html_content, encoding="utf-8")

    try:
        import webbrowser
        webbrowser.open(f"file:///{html_out.resolve()}")
    except Exception as e:
        print(f"[FileProcessor] Could not auto-open HTML note: {e}")

    summary_preview = result_md[:400] + "..." if len(result_md) > 400 else result_md
    return (
        f"📄 **PDF Detailed Analysis Complete!**\n\n"
        f"{summary_preview}\n\n"
        f"✅ **Saved Markdown Note**: {md_out.name}\n"
        f"🎨 **Saved & Opened Colorful HTML Note**: {html_out.name}"
    )

def _process_text_doc(path: Path, file_type: str, action: str,
                       params: dict, speak=None) -> str:
    action = action or "summarize"

    def _read_content() -> str:
        if file_type == "docx":
            try:
                from docx import Document
                doc  = Document(path)
                return "\n".join(p.text for p in doc.paragraphs)
            except ImportError:
                return "python-docx not installed."
            except Exception as e:
                return f"Read failed: {e}"
        else:
            return path.read_text(encoding="utf-8", errors="ignore")

    content = _read_content()
    if not content.strip():
        return "File appears to be empty."

    if action == "word_count":
        words = len(content.split())
        chars = len(content)
        lines = content.count("\n")
        return f"Word count: {words} words, {chars} characters, {lines} lines."

    if action == "extract_text":
        if file_type != "txt":
            out = _output_path(path, "extracted", ".txt")
            out.write_text(content, encoding="utf-8")
            return f"Text extracted. Saved: {out.name}"
        return content[:2000]

    instruction = params.get("instruction", "")
    prompt_map  = {
        "summarize":  f"Summarize this document concisely:\n\n{content[:40000]}",
        "analyze":    f"Analyze this document:\n\n{content[:40000]}",
        "reformat":   f"Reformat this text with clean structure, proper headings and paragraphs:\n\n{content[:40000]}",
        "fix":        f"Fix grammar, spelling and style issues in this text:\n\n{content[:40000]}",
        "translate_hint": f"What language is this and what does it say? Summarize:\n\n{content[:10000]}",
        "to_bullet":  f"Convert this text into a clear bullet-point summary:\n\n{content[:40000]}",
        "custom":     f"{instruction}\n\n{content[:40000]}",
    }

    if action not in prompt_map:

        action  = "custom"
        instruction = action

    try:
        model    = _gemini_client()
        response = model.generate_content(prompt_map[action])
        result   = response.text.strip()
        if len(result) > 600 and params.get("save", True):
            out = _output_path(path, action, ".txt")
            out.write_text(result, encoding="utf-8")
            return f"{result[:400]}...\n\nFull result saved: {out.name}"
        return result
    except Exception as e:
        return f"AI processing failed: {e}"


def _process_data(path: Path, file_type: str, action: str,
                  params: dict, speak=None) -> str:
    try:
        import pandas as pd
    except ImportError:
        return "pandas not installed. Run: pip install pandas openpyxl"

    action = action or "analyze"

    try:
        if file_type == "csv":
            df = pd.read_csv(path, encoding="utf-8", errors="replace")
        else:
            df = pd.read_excel(path)
    except Exception as e:
        return f"Could not read file: {e}"

    if action == "info":
        return (f"Rows: {len(df)}, Columns: {len(df.columns)}\n"
                f"Columns: {', '.join(df.columns.tolist())}\n"
                f"Size: {_file_size_str(path)}")

    if action == "stats":
        try:
            desc = df.describe(include="all").to_string()
            return f"Statistics:\n{desc[:2000]}"
        except Exception as e:
            return f"Stats failed: {e}"

    if action == "analyze":
        preview = df.head(50).to_string()
        prompt  = (f"Analyze this dataset. Columns: {list(df.columns)}\n"
                   f"Rows: {len(df)}\nPreview:\n{preview}\n\n"
                   f"Give insights, patterns, and notable findings.")
        try:
            model    = _gemini_client()
            response = model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            return f"AI analysis failed: {e}"

    if action in ("convert", "to_csv", "to_excel", "to_json"):
        fmt = {"to_csv": "csv", "to_excel": "xlsx", "to_json": "json",
               "convert": params.get("format", "csv")}.get(action, "csv")
        try:
            if fmt == "csv":
                out = _output_path(path, "converted", ".csv")
                df.to_csv(out, index=False, encoding="utf-8")
            elif fmt == "xlsx":
                out = _output_path(path, "converted", ".xlsx")
                df.to_excel(out, index=False)
            elif fmt == "json":
                out = _output_path(path, "converted", ".json")
                df.to_json(out, orient="records", force_ascii=False, indent=2)
            return f"Converted to {fmt.upper()}. Saved: {out.name}"
        except Exception as e:
            return f"Convert failed: {e}"

    if action == "filter":
        col       = params.get("column", "")
        value     = params.get("value", "")
        condition = params.get("condition", "equals")
        if not col or col not in df.columns:
            return f"Column '{col}' not found. Available: {', '.join(df.columns)}"
        try:
            if condition == "equals":     filtered = df[df[col] == value]
            elif condition == "contains": filtered = df[df[col].astype(str).str.contains(str(value), case=False)]
            elif condition == "gt":       filtered = df[df[col] > float(value)]
            elif condition == "lt":       filtered = df[df[col] < float(value)]
            else:                         filtered = df[df[col] == value]
            out = _output_path(path, "filtered", ".csv")
            filtered.to_csv(out, index=False)
            return f"Filtered: {len(filtered)} rows match. Saved: {out.name}"
        except Exception as e:
            return f"Filter failed: {e}"

    if action == "sort":
        col = params.get("column", df.columns[0])
        asc = params.get("ascending", True)
        try:
            sorted_df = df.sort_values(col, ascending=asc)
            out = _output_path(path, "sorted", path.suffix)
            sorted_df.to_csv(out, index=False)
            return f"Sorted by '{col}'. Saved: {out.name}"
        except Exception as e:
            return f"Sort failed: {e}"

    preview = df.head(30).to_string()
    try:
        model    = _gemini_client()
        response = model.generate_content(
            f"Task: {action}\nDataset ({len(df)} rows, cols: {list(df.columns)}):\n{preview}"
        )
        return response.text.strip()
    except Exception as e:
        return f"Processing failed: {e}"


def _process_json(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "analyze"
    try:
        content = path.read_text(encoding="utf-8")
        data    = json.loads(content)
    except Exception as e:
        return f"Invalid JSON: {e}"

    if action == "validate":
        return f"Valid JSON. Type: {type(data).__name__}, size: {_file_size_str(path)}"

    if action == "format":
        out = _output_path(path, "formatted", ".json")
        out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return f"Formatted JSON saved: {out.name}"

    if action in ("analyze", "summarize", "extract"):
        preview = json.dumps(data, indent=2, ensure_ascii=False)[:8000]
        prompt  = f"Task: {action} this JSON data:\n{preview}"
        if params.get("instruction"):
            prompt = f"{params['instruction']}\n\nJSON data:\n{preview}"
        try:
            model    = _gemini_client()
            response = model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            return f"AI processing failed: {e}"

    if action == "to_csv":
        try:
            import pandas as pd
            if isinstance(data, list):
                df  = pd.DataFrame(data)
                out = _output_path(path, "converted", ".csv")
                df.to_csv(out, index=False)
                return f"Converted to CSV. Saved: {out.name}"
            return "JSON must be an array of objects to convert to CSV."
        except ImportError:
            return "pandas not installed."

    return _process_json(path, "analyze", {"instruction": action})

def _process_code(path: Path, action: str, params: dict, speak=None) -> str:
    action  = action or "explain"
    content = path.read_text(encoding="utf-8", errors="ignore")
    ext     = path.suffix.lstrip(".")

    if action == "run":
        if ext == "py":
            try:
                result = subprocess.run(
                    ["python", str(path)],
                    capture_output=True, text=True, timeout=30
                )
                out = result.stdout or result.stderr
                return f"Output:\n{out[:2000]}" if out else "No output."
            except subprocess.TimeoutExpired:
                return "Execution timed out (30s)."
            except Exception as e:
                return f"Run failed: {e}"
        return f"Direct execution not supported for .{ext} files."

    if action == "info":
        lines = content.count("\n")
        words = len(content.split())
        return f"Code file: {lines} lines, {words} words, {_file_size_str(path)}"

    prompt_map = {
        "explain":   f"Explain this {ext} code clearly:\n\n```{ext}\n{content[:30000]}\n```",
        "review":    f"Review this {ext} code for bugs, issues, and improvements:\n\n```{ext}\n{content[:30000]}\n```",
        "fix":       f"Fix any bugs in this {ext} code and return the corrected version:\n\n```{ext}\n{content[:30000]}\n```",
        "optimize":  f"Optimize this {ext} code for performance and readability:\n\n```{ext}\n{content[:30000]}\n```",
        "document":  f"Add proper documentation/comments to this {ext} code:\n\n```{ext}\n{content[:30000]}\n```",
        "summarize": f"Summarize what this {ext} code does:\n\n```{ext}\n{content[:30000]}\n```",
        "test":      f"Write unit tests for this {ext} code:\n\n```{ext}\n{content[:30000]}\n```",
    }

    instruction = params.get("instruction", "")
    if action not in prompt_map:
        prompt = f"{action}\n\n```{ext}\n{content[:30000]}\n```"
        if instruction:
            prompt = f"{instruction}\n\n```{ext}\n{content[:30000]}\n```"
    else:
        prompt = prompt_map[action]

    try:
        model    = _gemini_client()
        response = model.generate_content(prompt)
        result   = response.text.strip()

        if action in ("fix", "optimize", "document") and params.get("save", True):
            out = _output_path(path, action)
            code_match = re.search(r"```(?:\w+)?\n(.*?)```", result, re.DOTALL)
            code_to_save = code_match.group(1) if code_match else result
            out.write_text(code_to_save, encoding="utf-8")
            return f"{result[:400]}...\n\nSaved: {out.name}"
        return result
    except Exception as e:
        return f"AI processing failed: {e}"

def _process_audio(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "transcribe"

    if action == "info":
        try:
            from pydub import AudioSegment
            audio    = AudioSegment.from_file(path)
            duration = len(audio) / 1000
            mins, secs = divmod(int(duration), 60)
            return (f"Audio: {mins}m {secs}s, "
                    f"{audio.channels} ch, "
                    f"{audio.frame_rate}Hz, "
                    f"{_file_size_str(path)}")
        except ImportError:
            return f"Audio file: {_file_size_str(path)} (install pydub for more info)"
        except Exception as e:
            return f"Info failed: {e}"

    if action == "transcribe":
        try:
            model   = _gemini_client()
            content = path.read_bytes()
            mime    = {
                "mp3": "audio/mp3", "wav": "audio/wav",
                "ogg": "audio/ogg", "m4a": "audio/mp4",
                "aac": "audio/aac", "flac": "audio/flac",
            }.get(path.suffix.lstrip(".").lower(), "audio/mpeg")
            response = model.generate_content([
                "Transcribe all speech in this audio file accurately.",
                {"mime_type": mime, "data": content}
            ])
            result = response.text.strip()
            if params.get("save", True):
                out = _output_path(path, "transcript", ".txt")
                out.write_text(result, encoding="utf-8")
                return f"Transcription saved: {out.name}\n\nPreview: {result[:300]}"
            return result
        except Exception as e:
            return f"Transcription failed: {e}"

    if action == "convert":
        fmt = params.get("format", "mp3").lstrip(".")
        try:
            from pydub import AudioSegment
            audio = AudioSegment.from_file(path)
            out   = _output_path(path, "converted", f".{fmt}")
            audio.export(out, format=fmt)
            return f"Converted to {fmt.upper()}. Saved: {out.name}"
        except ImportError:
            return "pydub not installed. Run: pip install pydub"
        except Exception as e:
            return f"Convert failed: {e}"

    if action == "trim":
        start = float(params.get("start", 0))
        end   = float(params.get("end",   0))
        try:
            from pydub import AudioSegment
            audio   = AudioSegment.from_file(path)
            end_ms  = int(end * 1000)   if end   else len(audio)
            trimmed = audio[int(start * 1000):end_ms]
            out     = _output_path(path, f"trim_{int(start)}s_{int(end)}s")
            trimmed.export(out, format=path.suffix.lstrip("."))
            return f"Trimmed audio ({int(start)}s–{int(end)}s). Saved: {out.name}"
        except ImportError:
            return "pydub not installed."
        except Exception as e:
            return f"Trim failed: {e}"

    return f"Unknown audio action: '{action}'. Try: transcribe, info, convert, trim"

def _process_video(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "info"


    def _ffmpeg_available() -> bool:
        try:
            subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=3)
            return True
        except Exception:
            return False

    if action == "info":
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json",
                 "-show_format", "-show_streams", str(path)],
                capture_output=True, text=True, timeout=10
            )
            data     = json.loads(result.stdout)
            fmt      = data.get("format", {})
            duration = float(fmt.get("duration", 0))
            mins, secs = divmod(int(duration), 60)
            size     = _file_size_str(path)
            streams  = data.get("streams", [])
            video_s  = next((s for s in streams if s["codec_type"] == "video"), {})
            w        = video_s.get("width", "?")
            h        = video_s.get("height", "?")
            fps      = video_s.get("r_frame_rate", "?")
            return f"Video: {mins}m {secs}s, {w}x{h}, {fps} fps, {size}"
        except Exception:
            return f"Video file: {_file_size_str(path)}"

    if action == "extract_audio":
        if not _ffmpeg_available():
            return "ffmpeg not found. Install ffmpeg to extract audio."
        out = _output_path(path, "audio", ".mp3")
        try:
            subprocess.run(
                ["ffmpeg", "-i", str(path), "-q:a", "0", "-map", "a", str(out), "-y"],
                capture_output=True, timeout=300
            )
            return f"Audio extracted. Saved: {out.name}"
        except Exception as e:
            return f"Extract audio failed: {e}"

    if action == "trim":
        start = params.get("start", "00:00:00")
        end   = params.get("end",   "")
        if not _ffmpeg_available():
            return "ffmpeg not found."
        out = _output_path(path, f"trim", path.suffix)
        try:
            cmd = ["ffmpeg", "-i", str(path), "-ss", str(start)]
            if end:
                cmd += ["-to", str(end)]
            cmd += ["-c", "copy", str(out), "-y"]
            subprocess.run(cmd, capture_output=True, timeout=600)
            return f"Trimmed video saved: {out.name}"
        except Exception as e:
            return f"Trim failed: {e}"

    if action == "extract_frame":
        timestamp = params.get("timestamp", "00:00:01")
        if not _ffmpeg_available():
            return "ffmpeg not found."
        out = _output_path(path, f"frame_{timestamp.replace(':', '')}", ".jpg")
        try:
            subprocess.run(
                ["ffmpeg", "-i", str(path), "-ss", timestamp,
                 "-vframes", "1", str(out), "-y"],
                capture_output=True, timeout=30
            )
            return f"Frame extracted at {timestamp}. Saved: {out.name}"
        except Exception as e:
            return f"Extract frame failed: {e}"

    if action == "compress":
        crf = int(params.get("quality", 28))  
        if not _ffmpeg_available():
            return "ffmpeg not found."
        out = _output_path(path, f"compressed_crf{crf}", ".mp4")
        try:
            subprocess.run(
                ["ffmpeg", "-i", str(path),
                 "-c:v", "libx264", "-crf", str(crf),
                 "-preset", "medium", "-c:a", "copy",
                 str(out), "-y"],
                capture_output=True, timeout=1800
            )
            before = _file_size_str(path)
            after  = _file_size_str(out)
            return f"Compressed: {before} → {after}. Saved: {out.name}"
        except Exception as e:
            return f"Compress failed: {e}"

    if action == "transcribe":
        if not _ffmpeg_available():
            return "ffmpeg not found. Needed for video transcription."
        tmp_audio = Path(tempfile.mktemp(suffix=".mp3"))
        try:
            subprocess.run(
                ["ffmpeg", "-i", str(path), "-q:a", "0", "-map", "a",
                 str(tmp_audio), "-y"],
                capture_output=True, timeout=300
            )
            result = _process_audio(tmp_audio, "transcribe", params, speak)
            return result
        except Exception as e:
            return f"Video transcription failed: {e}"
        finally:
            if tmp_audio.exists():
                tmp_audio.unlink()

    if action == "convert":
        fmt = params.get("format", "mp4").lstrip(".")
        if not _ffmpeg_available():
            return "ffmpeg not found."
        out = _output_path(path, "converted", f".{fmt}")
        try:
            subprocess.run(
                ["ffmpeg", "-i", str(path), str(out), "-y"],
                capture_output=True, timeout=1800
            )
            return f"Converted to {fmt.upper()}. Saved: {out.name}"
        except Exception as e:
            return f"Convert failed: {e}"

    return f"Unknown video action: '{action}'. Try: info, trim, extract_audio, extract_frame, compress, transcribe, convert"

def _process_archive(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "list"

    if action == "list":
        try:
            import zipfile, tarfile
            ext = path.suffix.lower()
            if ext == ".zip":
                with zipfile.ZipFile(path) as z:
                    names = z.namelist()
            elif ext in (".tar", ".gz", ".bz2", ".xz"):
                with tarfile.open(path) as t:
                    names = t.getnames()
            else:
                return f"Unsupported archive format: {ext}"
            preview = "\n".join(names[:30])
            suffix  = f"\n... and {len(names)-30} more" if len(names) > 30 else ""
            return f"Archive contains {len(names)} files:\n{preview}{suffix}"
        except Exception as e:
            return f"List failed: {e}"

    if action == "extract":
        dest = Path(params.get("destination", str(path.parent / path.stem)))
        dest.mkdir(parents=True, exist_ok=True)
        try:
            shutil.unpack_archive(path, dest)
            return f"Extracted to: {dest}"
        except Exception as e:
            return f"Extract failed: {e}"

    return f"Unknown archive action: '{action}'. Try: list, extract"

def _process_pptx(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "summarize"

    def _read_pptx_text() -> str:
        try:
            from pptx import Presentation
            prs  = Presentation(path)
            text = []
            for i, slide in enumerate(prs.slides, 1):
                slide_text = f"\n--- Slide {i} ---\n"
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text += shape.text.strip() + "\n"
                text.append(slide_text)
            return "\n".join(text)
        except ImportError:
            return "python-pptx not installed."

    if action in ("summarize", "extract_text", "analyze"):
        text = _read_pptx_text()
        if action == "extract_text":
            out = _output_path(path, "text", ".txt")
            out.write_text(text, encoding="utf-8")
            return f"Text extracted. Saved: {out.name}"
        try:
            model    = _gemini_client()
            prompt   = f"{'Summarize' if action == 'summarize' else 'Analyze'} this presentation:\n{text[:30000]}"
        except Exception as e:
            return f"AI processing failed: {e}"

    return f"Unknown PPTX action: '{action}'. Try: summarize, extract_text, analyze"

def _find_any_file_path(file_path_str: str) -> Path:
    """Finds any file across Desktop, Downloads, Documents, Pictures, Videos, OneDrive, workspace or subdirectories."""
    if not file_path_str:
        return None

    try:
        path = Path(file_path_str).expanduser().resolve()
        if path.exists() and path.is_file():
            return path
    except Exception:
        pass

    raw_path = Path(file_path_str)
    clean_q = raw_path.stem.lower()
    suffix_q = raw_path.suffix.lower()

    from actions.path_resolver import get_search_roots
    search_roots = get_search_roots()

    for root in search_roots:
        if not root.exists():
            continue
        cand = root / file_path_str
        if cand.exists() and cand.is_file():
            return cand

        if not suffix_q:
            for ext in [".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".mp4", ".xlsx", ".pptx", ".zip"]:
                cand_ext = root / f"{file_path_str}{ext}"
                if cand_ext.exists() and cand_ext.is_file():
                    return cand_ext

    for root in search_roots:
        if not root.exists():
            continue
        try:
            for f in root.glob("*"):
                if f.is_file() and (f.name.lower() == raw_path.name.lower() or clean_q in f.stem.lower()):
                    return f
        except Exception:
            pass

    for root in search_roots:
        if not root.exists():
            continue
        try:
            for f in root.rglob(f"*{clean_q}*"):
                if f.is_file():
                    if suffix_q and f.suffix.lower() == suffix_q:
                        return f
                    elif not suffix_q:
                        return f
        except Exception:
            pass

    return None


def _file_path_values(parameters: dict) -> list[str]:
    """Accept a single path, an array of paths, or semicolon/newline-separated paths."""
    values = []
    for key in ("file_path", "file_paths"):
        raw = parameters.get(key)
        if not raw:
            continue
        if isinstance(raw, (list, tuple)):
            values.extend(str(item).strip() for item in raw if str(item).strip())
            continue
        raw = str(raw).strip()
        if key == "file_paths" and raw.startswith("["):
            try:
                decoded = json.loads(raw)
                if isinstance(decoded, list):
                    values.extend(str(item).strip() for item in decoded if str(item).strip())
                    continue
            except json.JSONDecodeError:
                pass
        values.extend(item.strip() for item in re.split(r"[;\r\n]+", raw) if item.strip())

    # Preserve the user's order while removing duplicate path strings.
    return list(dict.fromkeys(values))


def _process_pdf_complete(path: Path, action: str, params: dict, speak=None) -> str:
    if action in ("merge", "merge_pdf", "merge_pdfs"):
        return _process_pdf(path, action, params, speak)
    from actions.document_suite import process_pdf
    return process_pdf(path, action, params, speak)


def _process_word_complete(path: Path, action: str, params: dict, speak=None) -> str:
    from actions.document_suite import process_word
    return process_word(path, action, params, speak)


def _process_text_complete(path: Path, action: str, params: dict, speak=None) -> str:
    from actions.document_suite import process_text
    return process_text(path, action, params, speak)


def _process_presentation_complete(path: Path, action: str, params: dict, speak=None) -> str:
    from actions.document_suite import process_presentation
    return process_presentation(path, action, params, speak)


def _process_tabular_complete(path: Path, action: str, params: dict, speak=None) -> str:
    from actions.data_suite import process_tabular
    return process_tabular(path, action, params, speak)


def _process_structured_complete(path: Path, action: str, params: dict, speak=None) -> str:
    from actions.data_suite import process_structured
    return process_structured(path, action, params, speak)

def file_processor(parameters: dict, player=None, speak=None) -> str:
    path_values = _file_path_values(parameters)
    if not path_values:
        return "No file path provided."

    input_paths = []
    for file_path_str in path_values:
        resolved = _find_any_file_path(file_path_str)
        if not resolved:
            return f"File not found across Desktop, Downloads, Documents, or Workspace: {file_path_str}"
        if not resolved.is_file():
            return f"Path is not a file: {file_path_str}"
        resolved = resolved.resolve()
        if resolved not in input_paths:
            input_paths.append(resolved)
    path = input_paths[0]

    file_type   = _detect_type(path)
    action      = re.sub(r"[\s-]+", "_", (parameters.get("action") or "").lower().strip())
    instruction = parameters.get("instruction", "")
    params      = {**parameters, "instruction": instruction, "input_paths": input_paths}

    log_msg = f"[FileProcessor] {file_type.upper()} | {path.name} | action={action or 'auto'}"
    print(log_msg)
    if player:
        player.write_log(log_msg)

    if file_type == "unknown":
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")[:10000]
            model   = _gemini_client()
            prompt  = f"File: {path.name}\nContent preview:\n{content}\n\nTask: {action or instruction or 'Describe what this file contains and what can be done with it.'}"
            response = model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            return f"Unknown file type ({path.suffix}). Could not process: {e}"

    dispatch = {
        "image":   _process_image,
        "pdf":     _process_pdf_complete,
        "docx":    _process_word_complete,
        "text":    _process_text_complete,
        "csv":     _process_tabular_complete,
        "excel":   _process_tabular_complete,
        "json":    _process_structured_complete,
        "xml":     _process_structured_complete,
        "structured": _process_structured_complete,
        "code":    _process_code,
        "audio":   _process_audio,
        "video":   _process_video,
        "archive": _process_archive,
        "pptx":    _process_presentation_complete,
    }

    handler = dispatch.get(file_type)
    if not handler:
        return f"Unsupported file type: {file_type}"

    try:
        result = handler(path, action, params, speak)
        return result or "Done."
    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"Processing failed: {e}"
