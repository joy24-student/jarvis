import json
import unittest
from unittest.mock import patch
from pathlib import Path

import numpy as np
from PIL import Image

from actions.vision.advanced_engine import AdvancedVisionEngine, _IoUTracker
from actions.vision.contracts import BoundingBox, DetectionResult
from actions.vision.perception.coordinates import to_global_coordinates
from actions.vision.actions.verifier import ActionVerifier
from actions.vision.infrastructure.window_manager import WindowManager


ROOT = Path(__file__).resolve().parent.parent


class CoordinateTests(unittest.TestCase):
    def test_screenshot_box_is_shifted_to_virtual_desktop(self):
        image = Image.new("RGB", (200, 100))
        image.info["screen_origin"] = (-1920, 40)
        result = DetectionResult(
            bounding_box=BoundingBox(20, 10, 40, 20),
            coordinate_space="screenshot",
        )
        normalized = to_global_coordinates(result, image)
        self.assertEqual(normalized.bounding_box.tuple_box, (-1900, 50, 40, 20))
        self.assertEqual(normalized.coordinate_space, "global")

    def test_global_uia_box_is_not_shifted(self):
        image = Image.new("RGB", (200, 100))
        image.info["screen_origin"] = (1920, 0)
        result = DetectionResult(bounding_box=BoundingBox(30, 40, 10, 10), coordinate_space="global")
        self.assertEqual(to_global_coordinates(result, image).bounding_box.tuple_box, (30, 40, 10, 10))


class TrackingTests(unittest.TestCase):
    def test_track_id_survives_small_frame_to_frame_motion(self):
        tracker = _IoUTracker()
        first = tracker.update([DetectionResult(bounding_box=BoundingBox(10, 10, 50, 80))])[0]
        second = tracker.update([DetectionResult(bounding_box=BoundingBox(14, 12, 50, 80))])[0]
        self.assertEqual(first.metadata["track_id"], second.metadata["track_id"])
        self.assertGreater(second.metadata["displacement_px"], 0)

    def test_depth_map_projects_to_xyz_points(self):
        depth = np.array([[1.0, 2.0], [0.0, 4.0]], dtype=np.float32)
        points = AdvancedVisionEngine.depth_to_point_cloud(depth, focal_length_px=2.0, cx=0.0, cy=0.0)
        self.assertEqual(points.shape, (3, 3))
        self.assertTrue(np.all(points[:, 2] > 0))


class VerificationTests(unittest.TestCase):
    def test_capture_failure_is_not_reported_as_success(self):
        with patch("actions.vision.actions.verifier.screen_capture.capture_full_screen", return_value=None):
            self.assertFalse(ActionVerifier().verify_action_success(Image.new("RGB", (20, 20)), 0))

    def test_actual_before_after_difference_is_detected(self):
        before = Image.new("RGB", (20, 20), "black")
        after = Image.new("RGB", (20, 20), "white")
        with patch("actions.vision.actions.verifier.screen_capture.capture_full_screen", return_value=after):
            self.assertTrue(ActionVerifier().verify_action_success(before, 0))


class ExtensionManifestTests(unittest.TestCase):
    def test_every_declared_content_script_exists(self):
        manifest = json.loads((ROOT / "browser_extension" / "manifest.json").read_text(encoding="utf-8"))
        scripts = [script for group in manifest["content_scripts"] for script in group["js"]]
        missing = [script for script in scripts if not (ROOT / "browser_extension" / script).exists()]
        self.assertEqual(missing, [])

    def test_crop_overlay_is_lightweight_and_self_closing(self):
        source = (ROOT / "browser_extension" / "core" / "vision_inspector.js").read_text(encoding="utf-8")
        self.assertNotIn("rgba(0,0,0,0.4)", source)
        self.assertIn("setTimeout(cancelCrop, 15000)", source)


class WindowTargetTests(unittest.TestCase):
    def setUp(self):
        self.manager = WindowManager.__new__(WindowManager)
        self.manager._own_pid = 100
        self.manager._last_external_hwnd = 0

    @patch("actions.vision.infrastructure.window_manager.win32gui.GetWindowLong", return_value=0)
    @patch("actions.vision.infrastructure.window_manager.win32gui.GetClassName", return_value="QtWindow")
    @patch("actions.vision.infrastructure.window_manager.win32gui.GetWindowRect", return_value=(0, 0, 1000, 700))
    @patch("actions.vision.infrastructure.window_manager.win32gui.GetWindowText", return_value="J.A.R.V.I.S")
    @patch("actions.vision.infrastructure.window_manager.win32gui.IsWindowVisible", return_value=True)
    @patch("actions.vision.infrastructure.window_manager.win32gui.IsWindow", return_value=True)
    @patch("actions.vision.infrastructure.window_manager.win32process.GetWindowThreadProcessId", return_value=(1, 100))
    def test_jarvis_own_window_is_never_a_vision_target(self, *_):
        self.assertFalse(self.manager._is_safe_vision_target(55))

    @patch("actions.vision.infrastructure.window_manager.win32gui.GetWindowLong", return_value=0)
    @patch("actions.vision.infrastructure.window_manager.win32gui.GetClassName", return_value="Chrome_WidgetWin_1")
    @patch("actions.vision.infrastructure.window_manager.win32gui.GetWindowRect", return_value=(0, 0, 1200, 800))
    @patch("actions.vision.infrastructure.window_manager.win32gui.GetWindowText", return_value="Search - Chrome")
    @patch("actions.vision.infrastructure.window_manager.win32gui.IsWindowVisible", return_value=True)
    @patch("actions.vision.infrastructure.window_manager.win32gui.IsWindow", return_value=True)
    @patch("actions.vision.infrastructure.window_manager.win32process.GetWindowThreadProcessId", return_value=(1, 200))
    def test_external_application_is_a_safe_vision_target(self, *_):
        self.assertTrue(self.manager._is_safe_vision_target(77))


if __name__ == "__main__":
    unittest.main()
