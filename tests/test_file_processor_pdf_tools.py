import tempfile
import unittest
from pathlib import Path

from PIL import Image
from PyPDF2 import PdfReader, PdfWriter

from actions.file_processor import file_processor


class FileProcessorPdfToolTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _blank_pdf(self, name: str, pages: int) -> Path:
        path = self.root / name
        writer = PdfWriter()
        for _ in range(pages):
            writer.add_blank_page(width=200, height=300)
        with path.open("wb") as output:
            writer.write(output)
        return path

    def _image(self, name: str, color: str, size=(800, 600)) -> Path:
        path = self.root / name
        Image.new("RGB", size, color).save(path)
        return path

    def test_merge_pdfs_preserves_input_order_and_all_pages(self):
        first = self._blank_pdf("first.pdf", 1)
        second = self._blank_pdf("second.pdf", 2)
        output = self.root / "combined.pdf"

        result = file_processor({
            "file_paths": [str(first), str(second)],
            "action": "merge_pdf",
            "output_path": str(output),
        })

        self.assertIn("Merged 2 PDFs (3 pages)", result)
        self.assertTrue(output.exists())
        self.assertEqual(len(PdfReader(str(output)).pages), 3)

    def test_multiple_images_convert_to_multipage_pdf(self):
        first = self._image("red.png", "red")
        second = self._image("blue.png", "blue")
        output = self.root / "photos.pdf"

        result = file_processor({
            "file_path": str(first),
            "file_paths": [str(second)],
            "action": "image_to_pdf",
            "output_path": str(output),
        })

        self.assertIn("Converted 2 image(s) to PDF", result)
        self.assertTrue(output.exists())
        self.assertEqual(len(PdfReader(str(output)).pages), 2)

    def test_passport_photo_defaults_to_35_by_45_mm_at_300_dpi(self):
        source = self._image("portrait.png", "green", size=(1000, 1000))
        output = self.root / "passport.jpg"

        result = file_processor({
            "file_path": str(source),
            "action": "pasport_size",
            "output_path": str(output),
        })

        self.assertIn("35 x 45 mm", result)
        with Image.open(output) as photo:
            self.assertEqual(photo.size, (413, 531))
            self.assertAlmostEqual(photo.info["dpi"][0], 300, delta=1)
            self.assertAlmostEqual(photo.info["dpi"][1], 300, delta=1)

    def test_merge_requires_two_pdf_inputs(self):
        only = self._blank_pdf("only.pdf", 1)

        result = file_processor({"file_path": str(only), "action": "merge"})

        self.assertIn("at least two PDF files", result)


if __name__ == "__main__":
    unittest.main()
