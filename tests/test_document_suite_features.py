import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from docx import Document
from PIL import Image
from pptx import Presentation
from pptx.util import Inches
from reportlab.pdfgen import canvas

from actions.file_processor import file_processor
from actions.document_suite import _ai_pdf_file


class DocumentSuiteFeatureTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _pdf(self, name: str, lines: list[str]) -> Path:
        path = self.root / name
        report = canvas.Canvas(str(path))
        for line in lines:
            report.drawString(72, 750, line)
            report.showPage()
        report.save()
        return path

    def _word(self, name: str, changed=False) -> Path:
        path = self.root / name
        document = Document()
        document.add_heading("Project Report", level=1)
        document.add_paragraph("Budget is 150 dollars." if changed else "Budget is 100 dollars.")
        document.add_paragraph("First action", style="List Bullet")
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Item"
        table.cell(0, 1).text = "Cost"
        table.cell(1, 0).text = "Server"
        table.cell(1, 1).text = "150" if changed else "100"
        document.sections[0].header.paragraphs[0].text = "Confidential"
        document.sections[0].footer.paragraphs[0].text = "Footer"
        document.save(path)
        return path

    def test_pdf_extraction_info_conversion_and_comparison(self):
        first = self._pdf("first.pdf", ["Alpha project costs 100 dollars.", "Deadline is June 1."])
        second = self._pdf("second.pdf", ["Alpha project costs 150 dollars.", "Deadline is July 1."])
        extraction = self.root / "pages.json"

        result = file_processor({"file_path": str(first), "action": "extract_text", "output_format": "json", "output_path": str(extraction)})
        self.assertIn("Extracted 2 page(s)", result)
        pages = json.loads(extraction.read_text(encoding="utf-8"))["pages"]
        self.assertEqual([page["page_number"] for page in pages], [1, 2])
        self.assertIn("Alpha project", pages[0]["text"])

        info = file_processor({"file_path": str(first), "action": "info"})
        self.assertIn("Page Count**: 2", info)
        self.assertIn("Estimated Word Count", info)

        word_path = self.root / "converted.docx"
        converted = file_processor({"file_path": str(first), "action": "to_word", "output_path": str(word_path)})
        self.assertIn("Converted 2 PDF page(s)", converted)
        self.assertTrue(word_path.exists())

        comparison = self.root / "pdf_changes.md"
        compared = file_processor({"file_paths": [str(first), str(second)], "action": "compare", "semantic": False, "output_path": str(comparison)})
        self.assertIn("page(s) changed", compared)
        self.assertIn("150", comparison.read_text(encoding="utf-8"))
        self.assertTrue(comparison.with_suffix(".json").exists())
        self.assertTrue(comparison.with_suffix(".html").exists())

    def test_word_extraction_metrics_normalization_and_comparison(self):
        first = self._word("first.docx")
        second = self._word("second.docx", changed=True)
        extracted = self.root / "word.md"
        result = file_processor({"file_path": str(first), "action": "extract_text", "output_path": str(extracted)})
        self.assertIn("Extracted headings", result)
        content = extracted.read_text(encoding="utf-8")
        self.assertIn("Project Report", content)
        self.assertIn("| Item | Cost |", content)

        metrics = file_processor({"file_path": str(first), "action": "word_count"})
        self.assertIn("Table Count**: 1", metrics)
        self.assertIn("Estimated Reading Minutes", metrics)

        normalized = self.root / "normalized.docx"
        result = file_processor({"file_path": str(first), "action": "normalize", "output_path": str(normalized)})
        self.assertIn("Normalized Word formatting", result)
        self.assertTrue(normalized.exists())

        comparison = self.root / "word_changes.md"
        result = file_processor({"file_paths": [str(first), str(second)], "action": "compare", "output_path": str(comparison)})
        self.assertIn("Compared two Word documents", result)
        self.assertIn("150", comparison.read_text(encoding="utf-8"))

    def test_text_clean_log_analysis_metrics_and_render(self):
        markdown = self.root / "notes.md"
        markdown.write_text("#Heading\nA broken\nline\n\n* item\n```python\nprint('x')", encoding="utf-8")
        cleaned = self.root / "clean.md"
        result = file_processor({"file_path": str(markdown), "action": "clean", "output_path": str(cleaned)})
        self.assertIn("Cleaned and normalized", result)
        self.assertIn("# Heading", cleaned.read_text(encoding="utf-8"))
        self.assertTrue(cleaned.read_text(encoding="utf-8").rstrip().endswith("```"))

        rendered = self.root / "rendered.html"
        result = file_processor({"file_path": str(cleaned), "action": "render", "output_path": str(rendered)})
        self.assertIn("responsive HTML", result)
        self.assertIn("Toggle theme", rendered.read_text(encoding="utf-8"))
        self.assertIn("Table of contents", rendered.read_text(encoding="utf-8"))

        log = self.root / "server.log"
        log.write_text("2026-01-01 10:00:00 ERROR connection timeout\n2026-01-01 10:00:00 ERROR connection timeout\nWARNING invalid token", encoding="utf-8")
        report = self.root / "log_report.md"
        result = file_processor({"file_path": str(log), "action": "analyze_logs", "output_path": str(report)})
        self.assertIn("Log analysis complete", result)
        self.assertIn("Repeated Failures", report.read_text(encoding="utf-8"))

    def test_powerpoint_extracts_slides_tables_notes_and_markdown(self):
        path = self.root / "deck.pptx"
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = "Results"
        textbox = slide.shapes.add_textbox(Inches(1), Inches(1.5), Inches(4), Inches(1))
        textbox.text_frame.text = "Revenue increased by 20%."
        table = slide.shapes.add_table(2, 2, Inches(1), Inches(3), Inches(5), Inches(1)).table
        table.cell(0, 0).text, table.cell(0, 1).text = "Year", "Revenue"
        table.cell(1, 0).text, table.cell(1, 1).text = "2026", "120"
        slide.notes_slide.notes_text_frame.text = "Explain the growth drivers."
        presentation.save(path)

        output = self.root / "slides.md"
        result = file_processor({"file_path": str(path), "action": "to_markdown", "output_path": str(output)})
        self.assertIn("Extracted 1 slides", result)
        markdown = output.read_text(encoding="utf-8")
        self.assertIn("Revenue increased", markdown)
        self.assertIn("Speaker Notes", markdown)
        self.assertIn("| Year | Revenue |", markdown)

    def test_pdf_ai_analysis_uses_file_api_and_removes_upload(self):
        source = self._pdf("ai.pdf", ["Tiny document"])
        uploaded = SimpleNamespace(name="files/123", state=SimpleNamespace(name="ACTIVE"))
        client = MagicMock()
        client.files.upload.return_value = uploaded
        client.models.generate_content.return_value = SimpleNamespace(text="Analysis with [Page 1].")

        with patch("google.genai.Client", return_value=client):
            result = _ai_pdf_file(source, "Analyze", {"model": "test-model"}, "fallback")

        self.assertEqual(result, "Analysis with [Page 1].")
        client.files.upload.assert_called_once_with(file=str(source))
        client.models.generate_content.assert_called_once()
        client.files.delete.assert_called_once_with(name="files/123")


if __name__ == "__main__":
    unittest.main()
