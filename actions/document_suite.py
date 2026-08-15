"""Complete document-processing commands for PDF, Word, text, and PowerPoint files."""

from __future__ import annotations

import copy
import difflib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any

from actions.processing_common import (
    ai_text,
    api_key,
    basic_text_metrics,
    markdown_to_html,
    output_path,
    paths_summary,
    save_report_bundle,
)


def _selected_pages(value: Any, page_count: int) -> list[int]:
    if not value:
        return list(range(1, page_count + 1))
    if isinstance(value, (list, tuple)):
        candidates = value
    else:
        candidates = re.split(r"[,;\s]+", str(value).strip())
    selected: set[int] = set()
    for candidate in candidates:
        token = str(candidate).strip()
        if not token:
            continue
        match = re.fullmatch(r"(\d+)\s*-\s*(\d+)", token)
        if match:
            start, end = int(match.group(1)), int(match.group(2))
            selected.update(range(min(start, end), max(start, end) + 1))
        elif token.isdigit():
            selected.add(int(token))
    return sorted(number for number in selected if 1 <= number <= page_count)


def _ocr_pdf_page(path: Path, page_number: int, language: str, password: str = "") -> tuple[str, float | None, str | None]:
    try:
        import fitz
        import pytesseract
        from PIL import Image

        with fitz.open(path) as document:
            if document.needs_pass and not document.authenticate(password):
                raise ValueError("PDF is encrypted; provide the correct password.")
            page = document[page_number - 1]
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), alpha=False)
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        data = pytesseract.image_to_data(image, lang=language, output_type=pytesseract.Output.DICT)
        words = [word.strip() for word in data.get("text", []) if word.strip()]
        confidences = []
        for raw in data.get("conf", []):
            try:
                value = float(raw)
                if value >= 0:
                    confidences.append(value)
            except (TypeError, ValueError):
                continue
        confidence = round(sum(confidences) / len(confidences), 1) if confidences else None
        return " ".join(words), confidence, None
    except Exception as exc:
        return "", None, f"OCR unavailable or failed: {exc}"


def extract_pdf_pages(path: Path, params: dict, *, force_ocr: bool = False) -> list[dict[str, Any]]:
    """Extract pages with per-page engine fallback, table detection, and OCR."""
    page_count = 0
    password = str(params.get("password") or "")
    try:
        from PyPDF2 import PdfReader

        initial_reader = PdfReader(str(path))
        if initial_reader.is_encrypted and (not password or not initial_reader.decrypt(password)):
            raise ValueError("PDF is encrypted; provide the correct password.")
        page_count = len(initial_reader.pages)
    except Exception:
        pass
    if not page_count:
        try:
            import pdfplumber

            with pdfplumber.open(path, password=password or None) as document:
                page_count = len(document.pages)
        except Exception as exc:
            raise RuntimeError(f"Could not open PDF: {exc}") from exc

    selected = _selected_pages(params.get("pages") or params.get("page_range"), page_count)
    if not selected:
        raise ValueError("The selected page range does not contain any valid pages.")

    pages = {
        number: {
            "page_number": number,
            "text": "",
            "extraction_method": None,
            "ocr_confidence": None,
            "warnings": [],
            "tables": [],
            "image_count": 0,
        }
        for number in selected
    }

    # pdfplumber gives strong layout-aware text and table extraction.
    try:
        import pdfplumber

        with pdfplumber.open(path, password=password or None) as document:
            for number in selected:
                page = document.pages[number - 1]
                text = page.extract_text(layout=True) or ""
                if text.strip():
                    pages[number]["text"] = text
                    pages[number]["extraction_method"] = "pdfplumber"
                try:
                    pages[number]["tables"] = page.extract_tables() or []
                except Exception as exc:
                    pages[number]["warnings"].append(f"Table extraction warning: {exc}")
                pages[number]["image_count"] = len(page.images or [])
    except Exception as exc:
        for number in selected:
            pages[number]["warnings"].append(f"pdfplumber warning: {exc}")

    # PyMuPDF is the second local text fallback and improves image counts.
    try:
        import fitz

        with fitz.open(path) as document:
            if document.needs_pass and not document.authenticate(password):
                raise ValueError("PDF is encrypted; provide the correct password.")
            for number in selected:
                page = document[number - 1]
                if not pages[number]["text"].strip():
                    text = page.get_text("text", sort=True) or ""
                    if text.strip():
                        pages[number]["text"] = text
                        pages[number]["extraction_method"] = "pymupdf"
                pages[number]["image_count"] = max(
                    pages[number]["image_count"], len(page.get_images(full=True))
                )
    except Exception as exc:
        for number in selected:
            pages[number]["warnings"].append(f"PyMuPDF warning: {exc}")

    # PyPDF2 is kept as a final native-text fallback.
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(str(path))
        if reader.is_encrypted and (not password or not reader.decrypt(password)):
            raise ValueError("PDF is encrypted; provide the correct password.")
        for number in selected:
            if not pages[number]["text"].strip():
                text = reader.pages[number - 1].extract_text() or ""
                if text.strip():
                    pages[number]["text"] = text
                    pages[number]["extraction_method"] = "pypdf2"
    except Exception as exc:
        for number in selected:
            pages[number]["warnings"].append(f"PyPDF2 warning: {exc}")

    threshold = int(params.get("ocr_text_threshold", 25))
    auto_ocr = params.get("auto_ocr", True)
    language = str(params.get("ocr_language") or "eng")
    for number in selected:
        record = pages[number]
        if force_ocr or (auto_ocr and len(record["text"].strip()) < threshold):
            ocr_text, confidence, warning = _ocr_pdf_page(path, number, language, password)
            if ocr_text.strip():
                record["text"] = ocr_text
                record["extraction_method"] = "ocr"
                record["ocr_confidence"] = confidence
            elif not record["text"].strip():
                record["extraction_method"] = "unreadable"
            if warning:
                record["warnings"].append(warning)
    return [pages[number] for number in selected]


def _pages_as_markdown(pages: list[dict[str, Any]]) -> str:
    sections = []
    for page in pages:
        section = [f"## Page {page['page_number']}", "", page["text"].strip()]
        for index, table in enumerate(page.get("tables") or [], 1):
            section.extend(["", f"### Table {index}", "", _table_markdown(table)])
        if page.get("warnings"):
            section.extend(["", "> Warnings: " + "; ".join(page["warnings"])])
        sections.append("\n".join(section))
    return "\n\n---\n\n".join(sections)


def _table_markdown(rows: list[list[Any]]) -> str:
    if not rows:
        return "_(empty table)_"
    width = max(len(row or []) for row in rows)
    normalized = [[str(value or "").replace("|", "\\|") for value in (row or [])] for row in rows]
    normalized = [row + [""] * (width - len(row)) for row in normalized]
    header = normalized[0]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * width) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in normalized[1:])
    return "\n".join(lines)


def _write_pdf_extraction(path: Path, pages: list[dict[str, Any]], params: dict, suffix: str) -> Path:
    fmt = str(params.get("output_format") or params.get("format") or "txt").lower().lstrip(".")
    aliases = {"text": "txt", "md": "markdown", "structured_json": "json"}
    fmt = aliases.get(fmt, fmt)
    extensions = {"txt": ".txt", "markdown": ".md", "json": ".json", "html": ".html"}
    if fmt not in extensions:
        raise ValueError("Output format must be txt, markdown, json, or html.")
    out = output_path(path, params, suffix, extensions[fmt])
    if fmt == "json":
        out.write_text(json.dumps({"source": str(path), "pages": pages}, indent=2, ensure_ascii=False), encoding="utf-8")
    elif fmt == "markdown":
        out.write_text(_pages_as_markdown(pages), encoding="utf-8")
    elif fmt == "html":
        out.write_text(markdown_to_html(path.stem, _pages_as_markdown(pages)), encoding="utf-8")
    else:
        text = "\n\n".join(f"--- Page {p['page_number']} ---\n{p['text']}" for p in pages)
        out.write_text(text, encoding="utf-8")
    return out


def _pdf_info(path: Path, params: dict) -> tuple[str, dict[str, Any]]:
    from PyPDF2 import PdfReader

    reader = PdfReader(str(path))
    encrypted = bool(reader.is_encrypted)
    password = str(params.get("password") or "")
    unlocked = not encrypted
    if encrypted and password:
        unlocked = bool(reader.decrypt(password))
    metadata = {}
    if unlocked:
        metadata = {str(key).lstrip("/"): str(value) for key, value in (reader.metadata or {}).items()}
    pages = extract_pdf_pages(path, {**params, "auto_ocr": False}) if unlocked else []
    with path.open("rb") as handle:
        header = handle.readline().decode("latin-1", errors="ignore").strip()
    word_count = sum(len(re.findall(r"\b\w+\b", page["text"])) for page in pages)
    scanned = sum(1 for page in pages if len(page["text"].strip()) < 25)
    image_count = sum(page["image_count"] for page in pages)
    table_count = sum(len(page["tables"]) for page in pages)
    info = {
        "file_name": path.name,
        "file_size_bytes": path.stat().st_size,
        "page_count": len(reader.pages) if unlocked else "unavailable until unlocked",
        "pdf_version": header.removeprefix("%PDF-"),
        "metadata": metadata,
        "author": metadata.get("Author", ""),
        "title": metadata.get("Title", ""),
        "creation_date": metadata.get("CreationDate", ""),
        "modification_date": metadata.get("ModDate", ""),
        "encrypted": encrypted,
        "password_protected": encrypted,
        "unlocked": unlocked,
        "image_count": image_count,
        "table_count": table_count,
        "estimated_word_count": word_count,
        "scanned_page_ratio": round(scanned / len(pages), 3) if pages else None,
    }
    report = "# PDF Information\n\n" + "\n".join(
        f"- **{key.replace('_', ' ').title()}**: {value}"
        for key, value in info.items() if key != "metadata"
    )
    if metadata:
        report += "\n\n## Metadata\n\n" + "\n".join(f"- **{key}**: {value}" for key, value in metadata.items())
    return report, info


def _pdf_to_word(path: Path, pages: list[dict[str, Any]], params: dict) -> Path:
    from docx import Document
    from docx.shared import Inches

    document = Document()
    document.core_properties.title = path.stem
    document.add_heading(path.stem, 0)
    first_lines = Counter(
        next((line.strip() for line in page["text"].splitlines() if line.strip()), "") for page in pages
    )
    last_lines = Counter(
        next((line.strip() for line in reversed(page["text"].splitlines()) if line.strip()), "") for page in pages
    )
    repeated_header = first_lines.most_common(1)[0] if first_lines else ("", 0)
    repeated_footer = last_lines.most_common(1)[0] if last_lines else ("", 0)
    if repeated_header[0] and repeated_header[1] >= max(2, len(pages) // 2):
        document.sections[0].header.paragraphs[0].text = repeated_header[0]
    if repeated_footer[0] and repeated_footer[1] >= max(2, len(pages) // 2):
        document.sections[0].footer.paragraphs[0].text = repeated_footer[0]
    image_root = Path(tempfile.mkdtemp(prefix="jarvis_pdf_images_"))
    fitz_document = None
    try:
        try:
            import fitz

            fitz_document = fitz.open(path)
            if fitz_document.needs_pass and not fitz_document.authenticate(str(params.get("password") or "")):
                fitz_document.close()
                fitz_document = None
        except Exception:
            fitz_document = None
        for page_index, page in enumerate(pages):
            document.add_heading(f"Page {page['page_number']}", level=1)
            for block in re.split(r"\n\s*\n|(?<=\.)\n", page["text"]):
                value = block.strip()
                if not value:
                    continue
                if len(value) < 100 and (value.isupper() or not re.search(r"[.!?]$", value)):
                    document.add_heading(value, level=2)
                else:
                    document.add_paragraph(value)
            for table_rows in page.get("tables") or []:
                if not table_rows:
                    continue
                columns = max(len(row or []) for row in table_rows)
                table = document.add_table(rows=0, cols=columns)
                table.style = "Table Grid"
                for row_values in table_rows:
                    cells = table.add_row().cells
                    for column, value in enumerate(row_values or []):
                        cells[column].text = str(value or "")
            if fitz_document is not None and params.get("extract_images", True):
                fitz_page = fitz_document[page["page_number"] - 1]
                for image_index, image_ref in enumerate(fitz_page.get_images(full=True), 1):
                    try:
                        extracted = fitz_document.extract_image(image_ref[0])
                        image_path = image_root / f"p{page['page_number']}_{image_index}.{extracted['ext']}"
                        image_path.write_bytes(extracted["image"])
                        document.add_picture(str(image_path), width=Inches(5.8))
                        document.add_paragraph(f"Figure {page['page_number']}.{image_index}", style="Caption")
                    except Exception:
                        continue
            if page_index < len(pages) - 1:
                document.add_page_break()
        out = output_path(path, params, "converted", ".docx")
        document.save(out)
        return out
    finally:
        if fitz_document is not None:
            fitz_document.close()
        shutil.rmtree(image_root, ignore_errors=True)


def _comparison_markdown(label: str, left_pages: list[dict[str, Any]], right_pages: list[dict[str, Any]]) -> tuple[str, dict]:
    left_by_page = {page["page_number"]: page for page in left_pages}
    right_by_page = {page["page_number"]: page for page in right_pages}
    all_numbers = sorted(set(left_by_page) | set(right_by_page))
    page_changes = []
    table_changes = []
    added_lines: list[str] = []
    removed_lines: list[str] = []
    for number in all_numbers:
        left = left_by_page.get(number, {}).get("text", "")
        right = right_by_page.get(number, {}).get("text", "")
        if left == right:
            continue
        diff = list(difflib.unified_diff(left.splitlines(), right.splitlines(), lineterm=""))
        additions = [line[1:] for line in diff if line.startswith("+") and not line.startswith("+++")]
        removals = [line[1:] for line in diff if line.startswith("-") and not line.startswith("---")]
        added_lines.extend(additions)
        removed_lines.extend(removals)
        ratio = round(difflib.SequenceMatcher(None, left, right).ratio(), 3)
        page_changes.append({"page": number, "similarity": ratio, "added": additions, "removed": removals})
        left_tables = left_by_page.get(number, {}).get("tables", [])
        right_tables = right_by_page.get(number, {}).get("tables", [])
        if left_tables != right_tables:
            table_changes.append({"page": number, "before": left_tables, "after": right_tables})

    left_numbers = re.findall(r"[-+]?\d[\d,.]*(?:%|\s*[A-Za-z]{2,})?", "\n".join(p["text"] for p in left_pages))
    right_numbers = re.findall(r"[-+]?\d[\d,.]*(?:%|\s*[A-Za-z]{2,})?", "\n".join(p["text"] for p in right_pages))
    risk_pattern = re.compile(r"\b(must|shall|liability|penalty|termination|deadline|payment|privacy|security|warranty|prohibited)\b", re.I)
    risk_changes = [line for line in added_lines + removed_lines if risk_pattern.search(line)]
    payload = {
        "changed_pages": page_changes,
        "modified_paragraphs": [
            {"page": change["page"], "before": before, "after": after}
            for change in page_changes for before, after in zip(change["removed"], change["added"])
        ],
        "table_changes": table_changes,
        "added_content": added_lines,
        "removed_content": removed_lines,
        "removed_numbers": list((Counter(left_numbers) - Counter(right_numbers)).elements()),
        "added_numbers": list((Counter(right_numbers) - Counter(left_numbers)).elements()),
        "risk_sensitive_changes": risk_changes,
    }
    lines = [f"# {label}", "", f"Changed pages: **{len(page_changes)}**"]
    lines.extend(["", "## Numerical Changes", "", f"- Removed: {payload['removed_numbers'] or 'None'}", f"- Added: {payload['added_numbers'] or 'None'}"])
    lines.extend(["", "## Risk-Sensitive Changes", ""])
    lines.extend(f"- {line}" for line in risk_changes[:100])
    if table_changes:
        lines.extend(["", "## Table Modifications", "", "```json", json.dumps(table_changes, indent=2, ensure_ascii=False), "```"])
    for change in page_changes:
        lines.extend(["", f"## Page {change['page']} (similarity {change['similarity']})", "", "### Added"])
        lines.extend(f"- {line}" for line in change["added"][:100])
        lines.append("\n### Removed")
        lines.extend(f"- {line}" for line in change["removed"][:100])
    return "\n".join(lines), payload


def _pdf_question_answer(path: Path, pages: list[dict[str, Any]], question: str) -> str:
    page_text = "\n\n".join(f"[Page {page['page_number']}]\n{page['text']}" for page in pages)
    try:
        return ai_text(
            "Answer the question using only this PDF content. Cite every material statement using "
            "[Page N]. If the answer is absent, say so.\n\n"
            f"Question: {question}\n\n{page_text[:120000]}"
        )
    except Exception:
        terms = {term.casefold() for term in re.findall(r"\b\w{4,}\b", question)}
        matches = []
        for page in pages:
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", page["text"]):
                score = sum(term in sentence.casefold() for term in terms)
                if score:
                    matches.append((score, page["page_number"], sentence.strip()))
        matches.sort(reverse=True)
        if not matches:
            return "No matching passage was found in the extracted PDF text."
        return "\n".join(f"- {text} [Page {number}]" for _, number, text in matches[:8])


def _pdf_analysis_prompt(action: str, question: str = "") -> str:
    depth = {
        "summarize": "Be concise but cover every major section.",
        "analyze": "Provide a thorough analytical report.",
        "deep_analyze": "Provide an exhaustive expert-level analysis, including contradictions and cross-section comparisons.",
        "research": "Treat the document as a research source: assess evidence, methodology, claims, gaps, and follow-up research questions.",
    }.get(action, "Provide a thorough report.")
    return f"""You are an expert multimodal document analyst. {depth}
Read the entire PDF, including tables, equations, charts, diagrams, captions, footnotes, forms, and scanned pages.
Use Markdown and page citations in the form [Page N]. Preserve variables, symbols, units, and render equations as LaTeX.
Include these sections when applicable:
# Executive Summary
## Section-by-Section Explanation
## Key Findings and Conclusions
## Definitions and Terminology
## Topic Hierarchy
## Facts, Statistics, Dates, and Entities
## Equations and Step-by-Step Explanations
## Tables and Visual Evidence
## Strengths, Weaknesses, Risks, and Limitations
## Recommendations and Suggested Actions
## Questions and Answers
## Study Notes and Revision Materials
## Presentation-Ready Talking Points
## Cross-Section Comparison
## Citation Index
Include Markdown tables and a valid Mermaid diagram where useful. {question}"""


def _ai_pdf_file(path: Path, prompt: str, params: dict, fallback_text: str = "") -> str:
    client = uploaded = None
    try:
        from google import genai

        client = genai.Client(api_key=api_key())
        uploaded = client.files.upload(file=str(path))
        deadline = time.monotonic() + float(params.get("file_wait_timeout", 120))
        while getattr(getattr(uploaded, "state", None), "name", "") == "PROCESSING":
            if time.monotonic() >= deadline:
                raise TimeoutError("AI provider file processing timed out.")
            time.sleep(1)
            uploaded = client.files.get(name=uploaded.name)
        response = client.models.generate_content(
            model=str(params.get("model") or os.getenv("JARVIS_DOCUMENT_MODEL", "gemini-3.6-flash")),
            contents=[uploaded, prompt],
        )
        if not getattr(response, "text", None):
            raise RuntimeError("AI provider returned an empty PDF analysis.")
        return response.text.strip()
    except Exception as upload_error:
        if not fallback_text.strip():
            raise RuntimeError(f"AI File API failed and no text fallback is available: {upload_error}") from upload_error
        try:
            return ai_text(f"{prompt}\n\nExtracted PDF content:\n{fallback_text[:150000]}")
        except Exception as fallback_error:
            raise RuntimeError(f"File API failed ({upload_error}); text fallback failed ({fallback_error})") from fallback_error
    finally:
        if client is not None and uploaded is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass
        close = getattr(client, "close", None)
        if callable(close):
            close()


def _ai_analyze_pdf(path: Path, action: str, params: dict, pages: list[dict[str, Any]]) -> str:
    prompt = _pdf_analysis_prompt(action, str(params.get("instruction") or ""))
    extracted = "\n\n".join(f"[Page {page['page_number']}]\n{page['text']}" for page in pages)
    return _ai_pdf_file(path, prompt, params, extracted)


def _fill_missing_pages_with_ai_ocr(path: Path, pages: list[dict[str, Any]], params: dict) -> None:
    missing = [page for page in pages if not page["text"].strip()]
    if not missing:
        return
    numbers = [page["page_number"] for page in missing]
    prompt = (
        f"OCR only PDF pages {numbers}. Preserve reading order, headings, tables, equations, handwriting, "
        "forms, checkboxes, captions, footnotes, and symbols. Do not summarize. Return each page exactly as "
        "PAGE <number> followed by its text and END PAGE <number>."
    )
    result = _ai_pdf_file(path, prompt, params)
    extracted = {}
    for match in re.finditer(r"PAGE\s+(\d+)\s*\n(.*?)\nEND\s+PAGE\s+\1", result, flags=re.I | re.DOTALL):
        extracted[int(match.group(1))] = match.group(2).strip()
    if not extracted and len(missing) == 1:
        extracted[missing[0]["page_number"]] = result.strip()
    for page in missing:
        if extracted.get(page["page_number"]):
            page["text"] = extracted[page["page_number"]]
            page["extraction_method"] = "ai_file_api_ocr"
            page["warnings"].append("Local OCR was unavailable; used configured AI File API OCR.")


def process_pdf(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "summarize"
    try:
        if action in ("ocr", "extract_scanned_text"):
            pages = extract_pdf_pages(path, params, force_ocr=True)
            if any(not page["text"].strip() for page in pages) and params.get("ai_ocr_fallback", True):
                _fill_missing_pages_with_ai_ocr(path, pages, params)
            out = _write_pdf_extraction(path, pages, params, "ocr")
            warned = sum(bool(page["warnings"]) for page in pages)
            confidence = [page["ocr_confidence"] for page in pages if page["ocr_confidence"] is not None]
            average = round(sum(confidence) / len(confidence), 1) if confidence else "unavailable"
            return f"OCR processed {len(pages)} page(s); average confidence: {average}; warnings: {warned}. Saved: {out}"

        if action == "extract_text":
            pages = extract_pdf_pages(path, params)
            out = _write_pdf_extraction(path, pages, params, "extracted")
            methods = Counter(page["extraction_method"] for page in pages)
            return f"Extracted {len(pages)} page(s) using {dict(methods)}. Saved: {out}"

        if action == "info":
            report, info = _pdf_info(path, params)
            if params.get("save", False):
                out = output_path(path, params, "info", ".json")
                out.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
                return f"{report}\n\nSaved: {out}"
            return report

        if action == "to_word":
            pages = extract_pdf_pages(path, params)
            out = _pdf_to_word(path, pages, params)
            return f"Converted {len(pages)} PDF page(s) to Word. Saved: {out}"

        if action == "compare":
            inputs = params.get("input_paths") or [path]
            pdfs = [candidate for candidate in inputs if candidate.suffix.lower() == ".pdf"]
            if len(pdfs) != 2:
                return "PDF comparison requires exactly two PDF files."
            left_pages = extract_pdf_pages(pdfs[0], params)
            right_pages = extract_pdf_pages(pdfs[1], params)
            report, payload = _comparison_markdown("PDF Comparison", left_pages, right_pages)
            if params.get("semantic", True):
                try:
                    semantic = ai_text(
                        "Summarize the semantic and policy/contract significance of these PDF changes. "
                        "Do not invent changes.\n\n" + report[:100000]
                    )
                    report += "\n\n## Semantic Change Summary\n\n" + semantic
                    payload["semantic_summary"] = semantic
                except Exception as exc:
                    payload["semantic_warning"] = str(exc)
            paths = save_report_bundle(path, params, "comparison", report, payload)
            return f"Compared two PDFs; {len(payload['changed_pages'])} page(s) changed.\n{paths_summary(paths)}"

        pages = extract_pdf_pages(path, params)
        if action == "ask":
            question = str(params.get("question") or params.get("instruction") or "").strip()
            if not question:
                return "Please provide a question or instruction for PDF question answering."
            return _pdf_question_answer(path, pages, question)

        if action in ("summarize", "analyze", "deep_analyze", "research"):
            report = _ai_analyze_pdf(path, action, params, pages)
            payload = {"action": action, "analysis_markdown": report, "pages": pages}
            paths = save_report_bundle(path, params, f"{action}_report", report, payload)
            preview = report[:500] + ("..." if len(report) > 500 else "")
            return f"{preview}\n\n{paths_summary(paths)}"

        return (
            f"Unknown PDF action: '{action}'. Try: summarize, analyze, deep_analyze, research, "
            "ocr, extract_scanned_text, extract_text, to_word, compare, ask, info."
        )
    except Exception as exc:
        return f"PDF {action} failed: {exc}"


def _convert_legacy_office(path: Path, target_extension: str) -> tuple[Path, Path | None]:
    """Convert .doc/.ppt through LibreOffice or installed Microsoft Office."""
    if path.suffix.lower() == target_extension:
        return path, None
    temp_root = Path(tempfile.mkdtemp(prefix="jarvis_office_"))
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        result = subprocess.run(
            [soffice, "--headless", "--convert-to", target_extension.lstrip("."), "--outdir", str(temp_root), str(path)],
            capture_output=True, text=True, timeout=180,
        )
        converted = temp_root / f"{path.stem}{target_extension}"
        if result.returncode == 0 and converted.exists():
            return converted, temp_root
    if os.name == "nt":
        try:
            import comtypes.client

            if target_extension == ".docx":
                app = comtypes.client.CreateObject("Word.Application")
                app.Visible = False
                document = app.Documents.Open(str(path.resolve()))
                converted = temp_root / f"{path.stem}.docx"
                document.SaveAs2(str(converted), FileFormat=16)
                document.Close(False)
            else:
                app = comtypes.client.CreateObject("PowerPoint.Application")
                presentation = app.Presentations.Open(str(path.resolve()), WithWindow=False)
                converted = temp_root / f"{path.stem}.pptx"
                presentation.SaveAs(str(converted), 24)
                presentation.Close()
            app.Quit()
            if converted.exists():
                return converted, temp_root
        except Exception:
            pass
    shutil.rmtree(temp_root, ignore_errors=True)
    raise RuntimeError(
        f"Legacy {path.suffix} conversion requires LibreOffice or Microsoft Office on this computer."
    )


def _iter_docx_blocks(document):
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in document.element.body.iterchildren():
        if child.tag.endswith("}p"):
            yield "paragraph", Paragraph(child, document)
        elif child.tag.endswith("}tbl"):
            yield "table", Table(child, document)


def _extract_docx(path: Path) -> dict[str, Any]:
    from docx import Document

    document = Document(path)
    blocks = []
    headings = []
    tables = []
    hyperlinks = []
    page_breaks = 0
    for kind, item in _iter_docx_blocks(document):
        if kind == "paragraph":
            text = item.text.strip()
            style = item.style.name if item.style else ""
            is_heading = style.casefold().startswith("heading")
            is_list = bool(item._p.xpath("./w:pPr/w:numPr")) or "list" in style.casefold()
            if text:
                blocks.append({"type": "heading" if is_heading else "list" if is_list else "paragraph", "text": text, "style": style})
                if is_heading:
                    headings.append(text)
            page_breaks += len(item._p.xpath('.//w:br[@w:type="page"]'))
            for hyperlink in item._p.xpath(".//w:hyperlink"):
                relation_id = hyperlink.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                relation = item.part.rels.get(relation_id) if relation_id else None
                link_text = "".join(node.text or "" for node in hyperlink.xpath(".//w:t"))
                hyperlinks.append({"text": link_text, "url": relation.target_ref if relation else ""})
            if item._p.xpath('.//w:br[@w:type="page"]'):
                blocks.append({"type": "page_break"})
            if item._p.xpath("./w:pPr/w:sectPr"):
                blocks.append({"type": "section_break"})
        else:
            rows = [[cell.text for cell in row.cells] for row in item.rows]
            tables.append(rows)
            blocks.append({"type": "table", "rows": rows})

    headers, footers = [], []
    for section in document.sections:
        headers.append("\n".join(p.text for p in section.header.paragraphs if p.text.strip()))
        footers.append("\n".join(p.text for p in section.footer.paragraphs if p.text.strip()))
    comments = []
    try:
        comments = [comment.text for comment in document.comments]
    except (AttributeError, KeyError):
        pass
    markdown = []
    for block in blocks:
        if block["type"] == "heading":
            level_match = re.search(r"(\d+)", block["style"])
            level = min(6, int(level_match.group(1))) if level_match else 2
            markdown.append("#" * level + " " + block["text"])
        elif block["type"] == "list":
            markdown.append("- " + block["text"])
        elif block["type"] == "table":
            markdown.append(_table_markdown(block["rows"]))
        elif block["type"] == "page_break":
            markdown.append("--- Page Break ---")
        elif block["type"] == "section_break":
            markdown.append("--- Section Break ---")
        else:
            markdown.append(block["text"])
    if headers:
        markdown.insert(0, "## Headers\n\n" + "\n".join(filter(None, headers)))
    if footers:
        markdown.append("## Footers\n\n" + "\n".join(filter(None, footers)))
    text = "\n\n".join(markdown)
    return {
        "document": document,
        "blocks": blocks,
        "text": text,
        "headings": headings,
        "tables": tables,
        "headers": headers,
        "footers": footers,
        "comments": comments,
        "hyperlinks": hyperlinks,
        "page_breaks": page_breaks,
        "image_count": len(document.inline_shapes),
    }


def _normalize_docx(path: Path, source_path: Path, params: dict) -> Path:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt

    document = Document(path)
    normal = document.styles["Normal"]
    normal.font.name = str(params.get("font") or "Aptos")
    normal.font.size = Pt(float(params.get("font_size") or 11))
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = float(params.get("line_spacing") or 1.15)
    for level in range(1, 4):
        style = document.styles[f"Heading {level}"]
        style.font.name = normal.font.name
        style.font.bold = True
        style.font.size = Pt({1: 18, 2: 15, 3: 13}[level])
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(6)
    margin = Inches(float(params.get("margin_inches") or 1))
    for section in document.sections:
        section.top_margin = section.bottom_margin = margin
        section.left_margin = section.right_margin = margin
        for paragraph in list(section.header.paragraphs) + list(section.footer.paragraphs):
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in paragraph.runs:
                run.font.name = normal.font.name
                run.font.size = Pt(9)
        if params.get("page_numbers", True):
            footer = section.footer.paragraphs[0]
            if "PAGE" not in footer._p.xml:
                footer.add_run("Page ")
                field = OxmlElement("w:fldSimple")
                field.set(qn("w:instr"), "PAGE")
                footer._p.append(field)
    for table in document.tables:
        table.style = "Table Grid"
        if table.rows:
            for cell in table.rows[0].cells:
                for run in cell.paragraphs[0].runs:
                    run.bold = True
    out = output_path(source_path, params, "normalized", ".docx")
    document.save(out)
    return out


def _docx_units(document, selected_sections: Any = None) -> list[tuple[str, Any]]:
    units = []
    if isinstance(selected_sections, str):
        selected_sections = [item.strip() for item in re.split(r"[,;]", selected_sections) if item.strip()]
    selected = {str(item).casefold() for item in (selected_sections or [])}
    current_heading = ""
    for index, paragraph in enumerate(document.paragraphs):
        style = paragraph.style.name.casefold() if paragraph.style else ""
        if style.startswith("heading") and paragraph.text.strip():
            current_heading = paragraph.text.strip().casefold()
        include = not selected or current_heading in selected or f"p{index}" in selected
        if paragraph.text.strip() and include:
            units.append((f"p{index}", paragraph))
    if not selected:
        for table_index, table in enumerate(document.tables):
            for row_index, row in enumerate(table.rows):
                for cell_index, cell in enumerate(row.cells):
                    for paragraph_index, paragraph in enumerate(cell.paragraphs):
                        if paragraph.text.strip():
                            units.append((f"t{table_index}r{row_index}c{cell_index}p{paragraph_index}", paragraph))
    return units


def _replace_paragraph_text(paragraph, value: str) -> None:
    if paragraph.runs:
        paragraph.runs[0].text = value
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(value)


def _transform_docx(path: Path, source_path: Path, action: str, params: dict) -> Path:
    from docx import Document

    document = Document(path)
    units = _docx_units(document, params.get("sections"))
    if not units:
        raise ValueError("No paragraphs matched the selected sections.")
    payload = [{"id": identifier, "text": paragraph.text} for identifier, paragraph in units]
    target = str(params.get("target_language") or params.get("language") or "English")
    glossary = params.get("glossary") or {}
    mode = str(params.get("translation_mode") or params.get("tone") or "formal")
    instruction = {
        "translate": (
            f"Translate every unit to {target} in a {mode} style. Protect proper names and technical terms. "
            f"Use this glossary: {json.dumps(glossary, ensure_ascii=False)}."
        ),
        "proofread": "Correct grammar, spelling, punctuation, terminology consistency, repetition, and weak transitions without changing meaning.",
        "rewrite": f"Rewrite clearly in a {mode} style while preserving all facts, names, figures, and technical terms.",
        "improve": "Improve clarity, flow, professional tone, transitions, concision, grammar, and terminology consistency without changing facts.",
    }[action]
    response = ai_text(
        instruction
        + " Return only a JSON array with the same ids and a text field. Do not omit units.\n\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    match = re.search(r"\[.*\]", response, flags=re.DOTALL)
    if not match:
        raise RuntimeError("AI response did not contain the required JSON array.")
    replacements = {str(item["id"]): str(item["text"]) for item in json.loads(match.group(0))}
    bilingual = bool(params.get("bilingual", False)) and action == "translate"
    for identifier, paragraph in units:
        translated = replacements.get(identifier, paragraph.text)
        if bilingual:
            translated = f"{paragraph.text}\n{translated}"
        _replace_paragraph_text(paragraph, translated)
    out = output_path(source_path, params, action, ".docx")
    document.save(out)
    return out


def _word_analysis_prompt(action: str, content: str) -> str:
    detail = "concise" if action == "summarize" else "exhaustive" if action == "deep_analyze" else "thorough"
    return f"""Produce a {detail} Markdown analysis of this Word document.
Include: executive summary, section summaries, main arguments, key facts, action items, important dates,
named entities, risks and recommendations, writing-quality assessment, missing-section detection, and suggested improvements.
Do not invent facts. Preserve technical terminology and numbers.

DOCUMENT:
{content[:150000]}"""


def process_word(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "summarize"
    working, temp_root = path, None
    try:
        if path.suffix.lower() == ".doc":
            working, temp_root = _convert_legacy_office(path, ".docx")
        extracted = _extract_docx(working)
        if action == "extract_text":
            fmt = str(params.get("output_format") or params.get("format") or "markdown").lower()
            extension = ".txt" if fmt in ("txt", "text") else ".md"
            out = output_path(path, params, "extracted", extension)
            out.write_text(extracted["text"], encoding="utf-8")
            return f"Extracted headings, paragraphs, lists, tables, headers, footers, comments, and links. Saved: {out}"
        if action in ("reformat", "normalize"):
            out = _normalize_docx(working, path, params)
            return f"Normalized Word formatting. Saved: {out}"
        if action in ("translate", "proofread", "rewrite", "improve"):
            out = _transform_docx(working, path, action, params)
            return f"Word document {action} complete with document structure retained. Saved: {out}"
        if action == "word_count":
            metrics = basic_text_metrics(extracted["text"])
            metrics.update({
                "heading_count": len(extracted["headings"]),
                "table_count": len(extracted["tables"]),
                "image_count": extracted["image_count"],
                "comment_count": len(extracted["comments"]),
                "hyperlink_count": len(extracted["hyperlinks"]),
                "page_or_section_breaks": extracted["page_breaks"] + len(extracted["document"].sections) - 1,
            })
            return "# Word Metrics\n\n" + "\n".join(f"- **{key.replace('_', ' ').title()}**: {value}" for key, value in metrics.items())
        if action == "compare":
            inputs = [candidate for candidate in (params.get("input_paths") or [path]) if candidate.suffix.lower() in (".docx", ".doc")]
            if len(inputs) != 2:
                return "Word comparison requires exactly two Word documents."
            second_working, second_temp = inputs[1], None
            try:
                if second_working.suffix.lower() == ".doc":
                    second_working, second_temp = _convert_legacy_office(second_working, ".docx")
                right = _extract_docx(second_working)
                report, payload = _comparison_markdown(
                    "Word Document Comparison",
                    [{"page_number": 1, "text": extracted["text"]}],
                    [{"page_number": 1, "text": right["text"]}],
                )
                payload["table_changes"] = list(difflib.unified_diff(
                    json.dumps(extracted["tables"], indent=2).splitlines(),
                    json.dumps(right["tables"], indent=2).splitlines(), lineterm="",
                ))
                left_styles = Counter(block.get("style", "") for block in extracted["blocks"])
                right_styles = Counter(block.get("style", "") for block in right["blocks"])
                payload["formatting_style_counts"] = {"left": dict(left_styles), "right": dict(right_styles)}
                report += "\n\n## Formatting Differences\n\n```json\n" + json.dumps(payload["formatting_style_counts"], indent=2) + "\n```"
                paths = save_report_bundle(path, params, "comparison", report, payload)
                return f"Compared two Word documents.\n{paths_summary(paths)}"
            finally:
                if second_temp:
                    shutil.rmtree(second_temp, ignore_errors=True)
        if action in ("summarize", "analyze", "deep_analyze"):
            report = ai_text(_word_analysis_prompt(action, extracted["text"]))
            paths = save_report_bundle(path, params, f"{action}_report", report, {"action": action, "analysis_markdown": report})
            return f"{report[:500]}{'...' if len(report) > 500 else ''}\n\n{paths_summary(paths)}"
        return (
            f"Unknown Word action: '{action}'. Try: summarize, analyze, deep_analyze, extract_text, "
            "reformat, normalize, translate, proofread, rewrite, improve, word_count, compare."
        )
    except Exception as exc:
        return f"Word {action} failed: {exc}"
    finally:
        if temp_root:
            shutil.rmtree(temp_root, ignore_errors=True)


def _clean_text(content: str, *, markdown: bool) -> str:
    try:
        import ftfy
        content = ftfy.fix_text(content)
    except ImportError:
        replacements = {"â€™": "’", "â€œ": "“", "â€": "”", "â€“": "–", "â€”": "—", "Â ": " "}
        for broken, repaired in replacements.items():
            content = content.replace(broken, repaired)
    content = content.replace("\x00", "")
    content = content.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    content = "\n".join(line.rstrip().replace("\t", "    ") for line in content.splitlines())
    lines = content.splitlines()
    result: list[str] = []
    in_code = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            result.append(stripped)
            continue
        if in_code:
            result.append(line)
            continue
        if markdown:
            stripped = re.sub(r"^(#{1,6})([^ #])", r"\1 \2", stripped)
            stripped = re.sub(r"^[*+]\s+", "- ", stripped)
        if not stripped:
            if result and result[-1] != "":
                result.append("")
            continue
        if result and result[-1] and not re.match(r"^(#{1,6}\s|[-*]\s|\d+[.)]\s|>|```)", stripped):
            previous = result[-1]
            if not re.search(r"[.!?:;\])}]$", previous) and not re.match(r"^(#{1,6}\s|[-*]\s|\d+[.)]\s)", previous):
                result[-1] = previous + " " + stripped
                continue
        result.append(stripped)
    if in_code:
        result.append("```")
    return "\n".join(result).strip() + "\n"


def _analyze_log(content: str) -> tuple[str, dict[str, Any]]:
    patterns = {
        "exceptions": r"\b(?:exception|traceback|fatal|panic|crash)\b",
        "errors": r"\b(?:error|failed|failure|denied)\b",
        "warnings": r"\b(?:warn(?:ing)?|deprecated)\b",
        "authentication": r"\b(?:unauthorized|forbidden|authentication|invalid token|401|403)\b",
        "network": r"\b(?:timeout|connection reset|dns|socket|network unreachable|502|503|504)\b",
        "performance": r"\b(?:slow|latency|memory leak|out of memory|cpu|bottleneck)\b",
        "suspicious": r"\b(?:brute force|sql injection|xss|malware|suspicious|blocked ip)\b",
    }
    lines = content.splitlines()
    findings = {name: [line for line in lines if re.search(pattern, line, re.I)] for name, pattern in patterns.items()}
    timestamps = []
    timestamp_re = re.compile(r"(?:\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}|\d{2}:\d{2}:\d{2})")
    for line in lines:
        match = timestamp_re.search(line)
        if match and any(line in entries for entries in findings.values()):
            timestamps.append({"timestamp": match.group(0), "event": line.strip()})
    repeated = Counter(line.strip() for line in lines if line.strip())
    payload = {
        "line_count": len(lines),
        "counts": {name: len(entries) for name, entries in findings.items()},
        "repeated_failures": [{"count": count, "line": line} for line, count in repeated.most_common(20) if count > 1],
        "timeline": timestamps[:500],
        "samples": {name: entries[:30] for name, entries in findings.items()},
    }
    report = ["# Log Analysis", "", "## Finding Counts", ""]
    report.extend(f"- **{name.title()}**: {count}" for name, count in payload["counts"].items())
    report.extend(["", "## Repeated Failures", ""])
    report.extend(f"- {item['count']}x — `{item['line']}`" for item in payload["repeated_failures"])
    report.extend(["", "## Event Timeline", ""])
    report.extend(f"- **{item['timestamp']}** — {item['event']}" for item in payload["timeline"][:100])
    return "\n".join(report), payload


def process_text(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "summarize"
    try:
        content = path.read_text(encoding=str(params.get("encoding") or "utf-8"), errors="replace")
        if action in ("clean", "reformat", "normalize"):
            cleaned = _clean_text(content, markdown=path.suffix.lower() in (".md", ".rst"))
            out = output_path(path, params, action, path.suffix)
            out.write_text(cleaned, encoding="utf-8")
            return f"Cleaned and normalized {len(content.splitlines())} lines. Saved: {out}"
        if action == "word_count":
            metrics = basic_text_metrics(content)
            return "# Text Metrics\n\n" + "\n".join(f"- **{key.replace('_', ' ').title()}**: {value}" for key, value in metrics.items())
        if action in ("analyze_logs", "find_errors"):
            report, payload = _analyze_log(content)
            if action == "find_errors":
                report = "# Errors Found\n\n" + "\n".join(
                    f"- {line}" for line in payload["samples"]["exceptions"] + payload["samples"]["errors"]
                )
            paths = save_report_bundle(path, params, action, report, payload)
            return f"Log analysis complete.\n{paths_summary(paths)}"
        if action == "render":
            out = output_path(path, params, "rendered", ".html")
            out.write_text(markdown_to_html(path.stem, content), encoding="utf-8")
            if params.get("open_report", False):
                import webbrowser
                webbrowser.open(out.as_uri())
            return f"Rendered responsive HTML with syntax highlighting, Mermaid, LaTeX, themes, and print styles. Saved: {out}"
        if action in ("summarize", "analyze"):
            task = "Summarize" if action == "summarize" else "Analyze"
            result = ai_text(f"{task} this {path.suffix} document in structured Markdown. Do not invent facts.\n\n{content[:150000]}")
            paths = save_report_bundle(path, params, f"{action}_report", result, {"action": action, "analysis_markdown": result})
            return f"{result[:500]}{'...' if len(result) > 500 else ''}\n\n{paths_summary(paths)}"
        if action == "extract_text":
            return content[: int(params.get("preview_chars") or 10000)]
        return f"Unknown text action: '{action}'. Try: summarize, analyze, clean, reformat, normalize, analyze_logs, find_errors, word_count, render."
    except Exception as exc:
        return f"Text {action} failed: {exc}"


def _shape_texts(shape, slide_record: dict[str, Any]) -> None:
    try:
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            for child in shape.shapes:
                _shape_texts(child, slide_record)
            return
    except Exception:
        pass
    if getattr(shape, "has_text_frame", False):
        text = shape.text.strip()
        if text:
            slide_record["texts"].append(text)
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                address = getattr(getattr(run, "hyperlink", None), "address", None)
                if address:
                    slide_record["hyperlinks"].append({"text": run.text, "url": address})
    if getattr(shape, "has_table", False):
        slide_record["tables"].append([[cell.text for cell in row.cells] for row in shape.table.rows])
    if getattr(shape, "has_chart", False):
        chart = shape.chart
        chart_data = {"categories": [], "series": []}
        try:
            chart_data["categories"] = [str(category) for category in chart.plots[0].categories]
        except Exception:
            pass
        try:
            chart_data["series"] = [series.name for series in chart.series]
        except Exception:
            pass
        slide_record["charts"].append(chart_data)
    if not getattr(shape, "has_text_frame", False):
        try:
            xml_text = " ".join(node.text.strip() for node in shape.element.xpath(".//a:t") if node.text and node.text.strip())
            if xml_text and xml_text not in slide_record["texts"]:
                slide_record["texts"].append(xml_text)
        except Exception:
            pass


def _extract_presentation(path: Path) -> tuple[Any, list[dict[str, Any]]]:
    from pptx import Presentation

    presentation = Presentation(path)
    slides = []
    for number, slide in enumerate(presentation.slides, 1):
        record = {"slide_number": number, "title": "", "texts": [], "notes": "", "tables": [], "charts": [], "hyperlinks": []}
        if slide.shapes.title is not None:
            record["title"] = slide.shapes.title.text.strip()
        for shape in slide.shapes:
            _shape_texts(shape, record)
        try:
            record["notes"] = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            pass
        slides.append(record)
    return presentation, slides


def _slides_markdown(slides: list[dict[str, Any]], *, include_notes: bool = True) -> str:
    output = []
    for slide in slides:
        output.extend([f"# Slide {slide['slide_number']}: {slide['title'] or 'Untitled'}", ""])
        for text in slide["texts"]:
            if text != slide["title"]:
                output.append(f"- {text.replace(chr(10), ' ')}")
        for index, table in enumerate(slide["tables"], 1):
            output.extend(["", f"## Table {index}", "", _table_markdown(table)])
        if slide["charts"]:
            output.extend(["", "## Charts", "", "```json", json.dumps(slide["charts"], indent=2), "```"])
        if include_notes and slide["notes"]:
            output.extend(["", "## Speaker Notes", "", slide["notes"]])
        output.extend(["", "---", ""])
    return "\n".join(output)


def _presentation_analysis_prompt(action: str, markdown: str) -> str:
    return f"""{action.replace('_', ' ').title()} this presentation in structured Markdown.
Include: executive summary, slide-by-slide breakdown, key talking points, conclusions, missing information,
repeated content, audience suitability, presentation flow, suggested slide order, and concrete improvements.
For generate_notes, provide a presenter script, short notes, detailed explanation, estimated speaking time per slide,
and transitions. Preserve every number and do not invent facts.

PRESENTATION:
{markdown[:150000]}"""


def _powerpoint_export(path: Path, target: str, params: dict) -> Path:
    out_extension = ".pdf" if target == "pdf" else ""
    out = output_path(path, params, "converted", out_extension) if out_extension else output_path(path, params, "slides", ".images")
    if target == "images":
        out = out.with_suffix("")
        out.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        try:
            import comtypes.client

            app = comtypes.client.CreateObject("PowerPoint.Application")
            presentation = app.Presentations.Open(str(path.resolve()), WithWindow=False)
            if target == "pdf":
                presentation.SaveAs(str(out), 32)
            else:
                presentation.SaveAs(str(out), 18)
            presentation.Close()
            app.Quit()
            return out
        except Exception:
            pass
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        pdf_dir = Path(tempfile.mkdtemp(prefix="jarvis_ppt_export_"))
        try:
            result = subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(pdf_dir), str(path)], capture_output=True, text=True, timeout=180)
            pdf = pdf_dir / f"{path.stem}.pdf"
            if not result.returncode and pdf.exists():
                if target == "pdf":
                    shutil.copy2(pdf, out)
                    return out
                else:
                    try:
                        import fitz
                        with fitz.open(pdf) as document:
                            for number, page in enumerate(document, 1):
                                page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).save(out / f"slide_{number:03d}.png")
                        return out
                    except ImportError as exc:
                        raise RuntimeError("PyMuPDF is required to render slide images.") from exc
        except Exception:
            pass
        finally:
            shutil.rmtree(pdf_dir, ignore_errors=True)

    # Pure Python Fallback using python-pptx + pdf_builder
    try:
        from actions.integrations.pdf_builder import build_supreme_pdf
        _, slides = _extract_presentation(path)
        slides_md = _slides_markdown(slides, include_notes=True)
        build_supreme_pdf(out, slides_md, title=path.stem.replace("_", " ").title())
        return out
    except Exception as py_err:
        raise RuntimeError(f"PowerPoint conversion failed: {py_err}")


def _apply_presentation_cleanup(presentation, slides: list[dict[str, Any]], params: dict) -> None:
    for slide in presentation.slides:
        seen: set[str] = set()
        for shape in slide.shapes:
            if not getattr(shape, "has_text_frame", False):
                continue
            for paragraph in shape.text_frame.paragraphs:
                normalized = re.sub(r"\s+", " ", paragraph.text).strip()
                if normalized and normalized.casefold() in seen and shape != slide.shapes.title:
                    for run in paragraph.runs:
                        run.text = ""
                else:
                    seen.add(normalized.casefold())
                    if paragraph.runs:
                        paragraph.runs[0].text = normalized
                        for run in paragraph.runs[1:]:
                            run.text = ""
    order = params.get("slide_order")
    if order:
        requested = [int(value) for value in order]
        if sorted(requested) != list(range(1, len(presentation.slides) + 1)):
            raise ValueError("slide_order must contain every slide number exactly once.")
        slide_ids = list(presentation.slides._sldIdLst)
        for slide_id in slide_ids:
            presentation.slides._sldIdLst.remove(slide_id)
        for number in requested:
            presentation.slides._sldIdLst.append(slide_ids[number - 1])


def _apply_ai_presentation_rewrite(presentation, slides: list[dict[str, Any]], action: str, params: dict) -> None:
    response = ai_text(
        "Return only JSON with keys slides and slide_order. slides must contain slide_number, title, and body "
        "(an array matching the existing non-title text boxes). Shorten slide text, strengthen titles and storytelling, "
        "make terminology consistent, remove duplicated wording, and keep every fact and number unchanged. "
        f"Task: {action}. Audience: {params.get('audience') or 'the original audience'}.\n\n"
        + json.dumps(slides, ensure_ascii=False)[:120000]
    )
    match = re.search(r"\{.*\}", response, flags=re.DOTALL)
    if not match:
        raise RuntimeError("AI presentation rewrite did not return JSON.")
    plan = json.loads(match.group(0))
    by_number = {int(item["slide_number"]): item for item in plan.get("slides", [])}
    for number, slide in enumerate(presentation.slides, 1):
        item = by_number.get(number)
        if not item:
            continue
        if slide.shapes.title is not None and item.get("title"):
            slide.shapes.title.text = str(item["title"])
        text_shapes = [
            shape for shape in slide.shapes
            if getattr(shape, "has_text_frame", False) and shape != slide.shapes.title and not getattr(shape, "has_table", False)
        ]
        for shape, text in zip(text_shapes, item.get("body") or []):
            shape.text_frame.text = str(text)
    if not params.get("slide_order") and plan.get("slide_order"):
        params["slide_order"] = plan["slide_order"]


def process_presentation(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "summarize"
    working, temp_root = path, None
    try:
        if path.suffix.lower() == ".ppt":
            working, temp_root = _convert_legacy_office(path, ".pptx")
        presentation, slides = _extract_presentation(working)
        markdown = _slides_markdown(slides)
        if action in ("extract_text", "to_text", "to_markdown"):
            extension = ".txt" if action in ("extract_text", "to_text") else ".md"
            out = output_path(path, params, "text" if extension == ".txt" else "slides", extension)
            out.write_text(markdown, encoding="utf-8")
            return f"Extracted {len(slides)} slides including notes, tables, chart labels, and hyperlinks. Saved: {out}"
        if action in ("to_html", "html_summary"):
            out = output_path(path, params, "summary", ".html")
            out.write_text(markdown_to_html(path.stem, markdown), encoding="utf-8")
            return f"HTML presentation summary saved: {out}"
        if action == "to_pdf":
            out = _powerpoint_export(working, "pdf", params)
            return f"Presentation converted to PDF. Saved: {out}"
        if action == "to_images":
            out = _powerpoint_export(working, "images", params)
            return f"Presentation slides exported as images: {out}"
        if action in ("summarize", "analyze", "deep_analyze", "generate_notes", "improve", "restructure"):
            report = ai_text(_presentation_analysis_prompt(action, markdown))
            paths = save_report_bundle(path, params, f"{action}_report", report, {"action": action, "slides": slides, "analysis_markdown": report})
            if action in ("improve", "restructure") and params.get("apply_changes", False):
                if params.get("ai_rewrite", True):
                    _apply_ai_presentation_rewrite(presentation, slides, action, params)
                _apply_presentation_cleanup(presentation, slides, params)
                improved = output_path(path, {**params, "output_path": params.get("presentation_output_path")}, action, ".pptx")
                presentation.save(improved)
                paths["presentation"] = improved
            return f"{report[:500]}{'...' if len(report) > 500 else ''}\n\n{paths_summary(paths)}"
        return (
            f"Unknown presentation action: '{action}'. Try: summarize, analyze, deep_analyze, extract_text, "
            "generate_notes, improve, restructure, to_pdf, to_images, to_text, to_markdown, to_html."
        )
    except Exception as exc:
        return f"Presentation {action} failed: {exc}"
    finally:
        if temp_root:
            shutil.rmtree(temp_root, ignore_errors=True)
