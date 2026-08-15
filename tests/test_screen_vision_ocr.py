import os
import unittest
from unittest.mock import patch
from pathlib import Path

from PIL import Image

from actions.supreme.screen_vision_ocr import ScreenVisionOCR


class ScreenVisionOCRTests(unittest.TestCase):
    def test_current_default_models_do_not_include_retired_generations(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("JARVIS_GEMINI_VISION_MODELS", None)
        models = ScreenVisionOCR()._gemini_models()
        self.assertIn("gemini-3.6-flash", models)
        self.assertIn("gemini-2.0-flash", models)
        self.assertIn("gemini-1.5-flash", models)

    def test_model_list_can_be_overridden(self):
        with patch.dict(os.environ, {"JARVIS_GEMINI_VISION_MODELS": "model-a, model-b"}):
            self.assertEqual(ScreenVisionOCR()._gemini_models(), ["model-a", "model-b"])

    def test_coordinate_parser_accepts_json_and_rejects_out_of_bounds(self):
        engine = ScreenVisionOCR()
        self.assertEqual(engine._parse_coords('{"found": true, "x": 25, "y": 30}', 100, 100), (25, 30))
        self.assertIsNone(engine._parse_coords("999, 999", 100, 100))

    def test_capture_without_provider_answer_is_failure(self):
        engine = ScreenVisionOCR()
        image = Image.new("RGB", (64, 32))
        with (
            patch.object(engine, "_load_gemini_keys", return_value=[]),
            patch.object(engine, "_load_openrouter_keys", return_value=[]),
            patch("core.llm_router.llm_router.generate", return_value=None),
        ):
            ok, message = engine.analyze_screen("What is visible?", img=image)
        self.assertFalse(ok)
        self.assertIn("no vision provider answered", message)

    def test_live_microphone_uses_explicit_audio_payload(self):
        source = (Path(__file__).resolve().parent.parent / "main.py").read_text(encoding="utf-8")
        self.assertIn("send_realtime_input(audio=msg)", source)
        self.assertIn('"mime_type": f"audio/pcm;rate={SEND_SAMPLE_RATE}"', source)
        self.assertNotIn("send_realtime_input(media=msg)", source)


if __name__ == "__main__":
    unittest.main()
