import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtWidgets import QApplication

from avatar_emotion import infer_mood, merge_subtitle_text, visible_subtitle
from ui_main import SpokenSubtitleOverlay, _draw_doraemon_avatar


class AvatarEmotionTests(unittest.TestCase):
    def test_context_maps_to_expected_expressions(self):
        examples = {
            "Great, the export completed successfully!": "SMILE",
            "Haha, that was a funny joke.": "LAUGH",
            "I am sorry; that failure sounds frustrating.": "SYMPATHY",
            "This is tragic and absolutely heartbreaking.": "CRY",
            "Why would you like to change that?": "ASKING",
            "We did it—let's celebrate!": "DANCING",
            "I am proud of you and I love this result.": "EMOTIONAL",
            "Critical warning: stop immediately; this is dangerous.": "ANGRY",
            "The weather is very hot today.": "HOT",
        }
        for text, mood in examples.items():
            with self.subTest(text=text):
                self.assertEqual(infer_mood(text, "SPEAKING"), mood)
        self.assertEqual(infer_mood(state="THINKING"), "ASKING")
        self.assertEqual(infer_mood("Success!", muted=True), "IDLE")

    def test_streaming_subtitle_merges_deltas_and_cumulative_chunks(self):
        text = merge_subtitle_text("", "Hello")
        text = merge_subtitle_text(text, "Hello, I can help")
        text = merge_subtitle_text(text, "help with that.")
        self.assertEqual(text, "Hello, I can help with that.")
        self.assertLessEqual(len(visible_subtitle("word " * 200, 120)), 121)

    def test_doraemon_renders_every_mood_without_clipping_the_canvas(self):
        for mood in ("IDLE", "SMILE", "LAUGH", "SAD", "CRY", "ANGRY", "DANCING", "HOT", "SYMPATHY", "ASKING", "EMOTIONAL"):
            with self.subTest(mood=mood):
                image = QImage(120, 120, QImage.Format.Format_ARGB32_Premultiplied)
                image.fill(Qt.GlobalColor.transparent)
                painter = QPainter(image)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                _draw_doraemon_avatar(painter, 60, 60, 100, mood, "SPEAKING", False, True, 50)
                painter.end()
                visible_pixels = sum(image.pixelColor(x, y).alpha() > 0 for x in range(120) for y in range(120))
                self.assertGreater(visible_pixels, 500)


class SubtitleOverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_overlay_is_topmost_click_through_and_updates_live_text(self):
        overlay = SpokenSubtitleOverlay()
        overlay.set_text("The AI is speaking this subtitle.", final=False)
        self.app.processEvents()
        self.assertTrue(overlay.isVisible())
        self.assertEqual(overlay.label.text(), "The AI is speaking this subtitle.")
        self.assertTrue(bool(overlay.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
        transparent_flag = getattr(Qt.WindowType, "WindowTransparentForInput", None)
        if transparent_flag is not None:
            self.assertTrue(bool(overlay.windowFlags() & transparent_flag))
        overlay.clear()
        self.assertFalse(overlay.isVisible())


if __name__ == "__main__":
    unittest.main()
