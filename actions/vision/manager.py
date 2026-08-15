# actions/vision/manager.py
from __future__ import annotations
import time
import hashlib
from typing import Optional, Tuple
from PIL import Image

from actions.vision.contracts import DetectionResult, ActionRequest, ActionResult, BoundingBox
from actions.vision.perception.capture import screen_capture
from actions.vision.perception.change_detector import change_detector
from actions.vision.perception.region_manager import region_manager
from actions.vision.perception.detectors.template_matcher import template_matcher
from actions.vision.perception.detectors.ocr_engine import ocr_engine_detector
from actions.vision.perception.detectors.uia_engine import uia_engine_detector
from actions.vision.perception.coordinates import to_global_coordinates
from actions.vision.reasoning.semantic_reasoner import semantic_reasoner

from actions.vision.memory.session_state import session_state
from actions.vision.memory.persistent_state import persistent_state
from actions.vision.memory.element_memory import element_memory
from actions.vision.memory.task_context import task_context, TaskState

from actions.vision.actions.action_engine import action_engine
from actions.vision.actions.drag_engine import drag_engine
from actions.vision.actions.verifier import verifier
from actions.vision.actions.recovery_engine import recovery_engine
from actions.vision.actions.permission_gate import permission_gate

from actions.vision.infrastructure.window_manager import window_manager
from actions.vision.infrastructure.resource_manager import resource_manager
from actions.vision.infrastructure.health_monitor import health_monitor
from actions.vision.infrastructure.execution_journal import execution_journal
from actions.vision.infrastructure.telemetry import telemetry
from actions.vision.vision_planner import vision_planner

class VisionManager:
    """
    Capability-First VisionManager.
    Orchestrates detection, memory lookup, action execution, state verification,
    and automatic recovery.
    """

    _BROWSER_PROCESSES = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"}

    @staticmethod
    def _screen_fingerprint(img: Image.Image) -> str:
        sample = img.convert("L").resize((24, 14))
        return hashlib.sha1(sample.tobytes()).hexdigest()[:16]

    @classmethod
    def _is_browser(cls, process_name: str) -> bool:
        return process_name.lower() in cls._BROWSER_PROCESSES

    def _prepare_target_window(self) -> dict:
        fg = window_manager.get_foreground_window()
        if not fg.get("hwnd"):
            return fg
        prepared = window_manager.prepare_for_vision(fg["hwnd"], maximize=True)
        session_state.update_window(prepared.get("title", ""), int(prepared.get("hwnd", 0)))
        if self._is_browser(prepared.get("process", "")):
            try:
                from automation_platform.browser_bridge import BrowserBridgeServer
                bridge = BrowserBridgeServer.get_instance()
                if bridge.is_connected:
                    bridge.maximize_window(timeout=2.0)
            except Exception:
                pass
        return prepared

    def find_element(self, target: str, capability: str = "auto", prepare_window: bool = True, use_memory: bool = True) -> Optional[DetectionResult]:
        """
        Locates element on screen using target capability service:
        - 'text' -> OCREngine
        - 'icon' -> TemplateMatcher
        - 'uia' -> UIAutomation
        - 'semantic' -> SemanticReasoner
        - 'auto' -> Memory -> UIA -> TemplateMatcher -> OCR -> Semantic VLM
        """
        start_t = time.time()
        fg = self._prepare_target_window() if prepare_window else window_manager.get_foreground_window()
        if prepare_window and not fg.get("hwnd"):
            execution_journal.record_decision(f"find:{target}", "window", "FAILED", "No safe external target window")
            return None
        app_name = fg.get("process", "desktop")

        # 1. Capture Screen. Never continue on a fake/synthetic frame.
        img = screen_capture.capture_full_screen()
        if img is None:
            execution_journal.record_decision(f"find:{target}", "capture", "FAILED", screen_capture.last_error)
            return None

        context = {
            "hwnd": int(fg.get("hwnd", 0)),
            "rect": list(fg.get("rect", ())),
            "screen": self._screen_fingerprint(img),
            "origin": list(img.info.get("screen_origin", (0, 0))),
        }

        # 2. Short-lived recall is safe only when both the window geometry and a
        # compact screen fingerprint still match.
        if use_memory:
            recalled = element_memory.recall_element(app_name, target, context=context)
            if recalled:
                telemetry.log_detection(recalled.source, (time.time() - start_t)*1000, recalled.confidence, cache_hit=True)
                return recalled

        # Check screen change (dHash)
        has_changed, _ = change_detector.has_screen_changed(img, region_key=app_name)

        # 3. Route to Capability
        result: Optional[DetectionResult] = None

        if capability == "text":
            result = ocr_engine_detector.detect(target, img)
        elif capability == "icon":
            result = template_matcher.detect(target, img)
        elif capability == "uia":
            result = uia_engine_detector.detect(target, img)
        elif capability == "semantic":
            result = semantic_reasoner.locate_element_semantically(target, img)
        else: # Auto cascade
            # Chromium UIA tree walking is both slow and crash-prone. Browser
            # clicks already used the DOM bridge; start visual fallback at OCR.
            result = None if self._is_browser(app_name) else uia_engine_detector.detect(target, img)
            if not result:
                # Tier B: Template Matcher
                result = template_matcher.detect(target, img)
            if not result:
                # Tier C: OCR Engine
                result = ocr_engine_detector.detect(target, img)
            if not result:
                # Tier D: Semantic VLM
                result = semantic_reasoner.locate_element_semantically(target, img)

        dur_ms = (time.time() - start_t) * 1000.0

        result = to_global_coordinates(result, img)

        if result:
            telemetry.log_detection(result.source, dur_ms, result.confidence, cache_hit=False)
            element_memory.remember_element(app_name, target, result, context=context)
            task_context.transition_to(TaskState.FOUND, f"Element '{target}' found via {result.source}")
            execution_journal.record_decision(f"find:{target}", result.source, "FOUND", f"Coords ({result.bounding_box.center_x}, {result.bounding_box.center_y})")

        return result

    def click_element(self, target: str, profile: str = "fast") -> ActionResult:
        """Finds and clicks target element with post-action verification & automatic recovery."""
        # Security permission gate check
        if permission_gate.requires_confirmation(target):
            return ActionResult(success=False, duration_ms=0.0, error="Permission required for sensitive action")

        strategy, req = vision_planner.plan_visual_action(target, action_type="click", profile=profile)
        fg = self._prepare_target_window()
        if not fg.get("hwnd"):
            return ActionResult(success=False, duration_ms=0.0, error="No safe external application window is available for vision")

        # Browser pages expose exact roles, text and link order through the
        # extension. Prefer that over pixels; visual detection remains fallback.
        if self._is_browser(fg.get("process", "")):
            try:
                from automation_platform.browser_bridge import BrowserBridgeServer
                bridge = BrowserBridgeServer.get_instance()
                if bridge.is_connected:
                    dom_result = bridge.click_semantic(target, timeout=max(2.0, req.timeout_ms / 1000.0))
                    if dom_result.get("success"):
                        task_context.transition_to(TaskState.COMPLETED, f"Clicked '{target}' through browser DOM")
                        return ActionResult(success=True, duration_ms=0.0, attempts=1, verification=True, result_data=dom_result)
            except Exception as exc:
                execution_journal.record_decision(f"click:{target}", "browser_dom", "FALLBACK", str(exc))

        pre_img = screen_capture.capture_full_screen()
        if pre_img is None:
            return ActionResult(success=False, duration_ms=0.0, error=f"Screen capture failed: {screen_capture.last_error}")
        result = self.find_element(target, capability="auto", prepare_window=False, use_memory=False)

        if not result or not result.bounding_box:
            # Recovery Attempt
            ok_rec, rec_msg = recovery_engine.attempt_recovery(target, "find_element", attempt_count=1)
            if ok_rec:
                result = self.find_element(target, capability="semantic", prepare_window=False, use_memory=False)

        if not result or not result.bounding_box:
            task_context.transition_to(TaskState.FAILED, f"Could not locate '{target}'")
            return ActionResult(success=False, duration_ms=0.0, error=f"Element '{target}' not found")

        # Execute Action
        task_context.transition_to(TaskState.ACTING, f"Clicking '{target}' at ({result.bounding_box.center_x}, {result.bounding_box.center_y})")
        act_res = action_engine.execute_action(req, result.bounding_box.center_x, result.bounding_box.center_y)

        # Verification
        task_context.transition_to(TaskState.VERIFYING, "Verifying post-click screen change")
        verified = verifier.verify_action_success(pre_img, post_delay_seconds=0.3)
        act_res.verification = verified

        if verified:
            task_context.transition_to(TaskState.COMPLETED, f"Click '{target}' verified successfully")
        else:
            task_context.transition_to(TaskState.COMPLETED, f"Click '{target}' executed (no state change)")

        return act_res

    def drag_and_drop(self, source_desc: str, target_desc: str) -> ActionResult:
        """Visual drag & drop between source and target elements."""
        src_res = self.find_element(source_desc)
        dst_res = self.find_element(target_desc)

        if not src_res or not src_res.bounding_box or not dst_res or not dst_res.bounding_box:
            return ActionResult(success=False, duration_ms=0.0, error="Source or target element not found for drag")

        return drag_engine.drag_and_drop(
            src_res.bounding_box.center_x, src_res.bounding_box.center_y,
            dst_res.bounding_box.center_x, dst_res.bounding_box.center_y
        )

    def analyze_advanced(self, capabilities=None, image: Image.Image | None = None, right_image: Image.Image | None = None, calibration: dict | None = None) -> dict:
        """Run advanced perception against a supplied image or prepared screen."""
        if image is None:
            prepared = self._prepare_target_window()
            if not prepared.get("hwnd"):
                return {"success": False, "error": "No safe external application window is available for vision"}
            image = screen_capture.capture_full_screen()
        if image is None:
            return {"success": False, "error": f"Screen capture failed: {screen_capture.last_error}"}
        from actions.vision.advanced_engine import advanced_vision_engine
        result = advanced_vision_engine.analyze_frame(image, capabilities=capabilities, right_image=right_image, calibration=calibration)
        result["success"] = True
        result["screen_origin"] = image.info.get("screen_origin", (0, 0))
        return result

vision_manager = VisionManager()
