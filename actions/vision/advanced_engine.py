"""Advanced, local-first computer vision capabilities for JARVIS.

Heavy neural models are optional and are loaded only from config/vision/models.
The current dependency set still provides useful OCR, face detection, person
detection/tracking, motion activity, foreground segmentation, and stereo depth.
"""
from __future__ import annotations

import math
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np
from PIL import Image

from actions.vision.contracts import BoundingBox, DetectionResult


BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODEL_DIR = BASE_DIR / "config" / "vision" / "models"


def _as_bgr(image: Image.Image | np.ndarray) -> np.ndarray:
    if isinstance(image, Image.Image):
        return cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    return image.copy()


def _iou(a: BoundingBox, b: BoundingBox) -> float:
    x1, y1 = max(a.x, b.x), max(a.y, b.y)
    x2, y2 = min(a.x + a.width, b.x + b.width), min(a.y + a.height, b.y + b.height)
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    union = a.width * a.height + b.width * b.height - intersection
    return intersection / union if union else 0.0


class _IoUTracker:
    def __init__(self, max_missed: int = 8, threshold: float = 0.25):
        self.max_missed = max_missed
        self.threshold = threshold
        self.next_id = 1
        self.tracks: dict[int, dict] = {}

    def update(self, detections: list[DetectionResult]) -> list[DetectionResult]:
        unmatched = set(self.tracks)
        for detection in detections:
            best_id, best_iou = None, self.threshold
            for track_id in unmatched:
                score = _iou(detection.bounding_box, self.tracks[track_id]["box"])
                if score >= best_iou:
                    best_id, best_iou = track_id, score
            if best_id is None:
                best_id = self.next_id
                self.next_id += 1
            else:
                unmatched.discard(best_id)
            previous = self.tracks.get(best_id, {}).get("box")
            self.tracks[best_id] = {"box": detection.bounding_box, "missed": 0, "previous": previous}
            detection.metadata["track_id"] = best_id
            if previous:
                detection.metadata["displacement_px"] = round(math.hypot(
                    detection.bounding_box.center_x - previous.center_x,
                    detection.bounding_box.center_y - previous.center_y,
                ), 2)

        for track_id in unmatched:
            self.tracks[track_id]["missed"] += 1
            if self.tracks[track_id]["missed"] > self.max_missed:
                del self.tracks[track_id]
        return detections


class AdvancedVisionEngine:
    """Unified APIs for detection, tracking, segmentation, faces, OCR and depth."""

    def __init__(self):
        self._tracker = _IoUTracker()
        self._activity_history: dict[int, deque] = defaultdict(lambda: deque(maxlen=12))
        self._known_faces: dict[str, np.ndarray] = {}
        self._yolo = None
        self._yolo_checked = False
        self._midas = None
        self._midas_checked = False
        self._hog = None
        if hasattr(cv2, "HOGDescriptor") and hasattr(cv2, "HOGDescriptor_getDefaultPeopleDetector"):
            self._hog = cv2.HOGDescriptor()
            self._hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        cascade_path = Path(getattr(getattr(cv2, "data", None), "haarcascades", "")) / "haarcascade_frontalface_default.xml"
        self._face_cascade = cv2.CascadeClassifier(str(cascade_path)) if hasattr(cv2, "CascadeClassifier") and cascade_path.exists() else None

    def _load_yolo(self):
        if self._yolo_checked:
            return self._yolo
        self._yolo_checked = True
        candidates = [MODEL_DIR / "yolo11n.pt", MODEL_DIR / "yolov8n.pt"]
        model_path = next((p for p in candidates if p.exists()), None)
        if model_path:
            try:
                from ultralytics import YOLO
                self._yolo = YOLO(str(model_path))
            except Exception:
                self._yolo = None
        return self._yolo

    def detect_objects(self, image: Image.Image | np.ndarray, confidence: float = 0.35, track: bool = True) -> list[DetectionResult]:
        """Detect objects; uses a local YOLO model when installed, HOG otherwise."""
        frame = _as_bgr(image)
        detections: list[DetectionResult] = []
        model = self._load_yolo()
        if model is not None:
            results = model.predict(frame, conf=confidence, verbose=False)
            for result in results:
                names = result.names
                for box in result.boxes:
                    x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                    class_id = int(box.cls[0])
                    detections.append(DetectionResult(
                        type="object", label=str(names.get(class_id, class_id)), confidence=float(box.conf[0]),
                        bounding_box=BoundingBox(x1, y1, x2 - x1, y2 - y1),
                        coordinate_space="screenshot", source="yolo",
                    ))
        else:
            # Dependency-free real-time fallback. It deliberately labels only
            # people; pretending generic contours are semantic objects creates
            # dangerous false positives for automation.
            if self._hog is None:
                return self._tracker.update(detections) if track else detections
            height, width = frame.shape[:2]
            scale = min(1.0, 960.0 / max(width, height))
            scan = cv2.resize(frame, None, fx=scale, fy=scale) if scale < 1 else frame
            boxes, weights = self._hog.detectMultiScale(scan, winStride=(8, 8), padding=(8, 8), scale=1.05)
            for (x, y, w, h), score in zip(boxes, weights):
                score = float(score)
                if score < confidence:
                    continue
                inv = 1.0 / scale
                detections.append(DetectionResult(
                    type="object", label="person", confidence=min(1.0, score),
                    bounding_box=BoundingBox(int(x * inv), int(y * inv), int(w * inv), int(h * inv)),
                    coordinate_space="screenshot", source="opencv_hog",
                ))
        return self._tracker.update(detections) if track else detections

    def segment_scene(self, image: Image.Image | np.ndarray) -> dict:
        """Return a per-pixel mask and segment summary.

        YOLO segmentation masks are used when the configured model supports them;
        otherwise GrabCut returns honest foreground/background scene semantics.
        """
        frame = _as_bgr(image)
        model = self._load_yolo()
        if model is not None:
            results = model.predict(frame, verbose=False)
            if results and results[0].masks is not None:
                masks = results[0].masks.data.cpu().numpy()
                combined = np.zeros(frame.shape[:2], dtype=np.uint16)
                segments = []
                for index, (mask, box) in enumerate(zip(masks, results[0].boxes), start=1):
                    resized = cv2.resize(mask, (frame.shape[1], frame.shape[0])) > 0.5
                    combined[resized] = index
                    label = str(results[0].names.get(int(box.cls[0]), int(box.cls[0])))
                    segments.append({"id": index, "label": label, "confidence": float(box.conf[0]), "pixels": int(resized.sum())})
                return {"success": True, "backend": "yolo_segmentation", "mask": combined, "segments": segments}

        h, w = frame.shape[:2]
        mask = np.zeros((h, w), np.uint8)
        bg_model = np.zeros((1, 65), np.float64)
        fg_model = np.zeros((1, 65), np.float64)
        margin_x, margin_y = max(1, w // 20), max(1, h // 20)
        cv2.grabCut(frame, mask, (margin_x, margin_y, max(1, w - 2 * margin_x), max(1, h - 2 * margin_y)), bg_model, fg_model, 3, cv2.GC_INIT_WITH_RECT)
        foreground = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1, 0).astype(np.uint8)
        return {
            "success": True, "backend": "opencv_grabcut", "mask": foreground,
            "segments": [
                {"id": 0, "label": "background", "pixels": int((foreground == 0).sum())},
                {"id": 1, "label": "foreground", "pixels": int(foreground.sum())},
            ],
        }

    def enroll_face(self, name: str, image: Image.Image | np.ndarray, consent: bool = False) -> dict:
        """Enroll an explicitly named face locally. Explicit consent is required."""
        if not consent:
            return {"success": False, "error": "Explicit consent is required for face enrollment"}
        try:
            import face_recognition
            rgb = cv2.cvtColor(_as_bgr(image), cv2.COLOR_BGR2RGB)
            encodings = face_recognition.face_encodings(rgb)
            if len(encodings) != 1:
                return {"success": False, "error": "Enrollment image must contain exactly one clear face"}
            self._known_faces[str(name)] = encodings[0]
            return {"success": True, "name": str(name), "storage": "memory_only"}
        except ImportError:
            return {"success": False, "error": "Optional face_recognition package is not installed"}

    def analyze_faces(self, image: Image.Image | np.ndarray, recognize: bool = False) -> list[DetectionResult]:
        """Detect faces and optionally match only explicitly enrolled identities."""
        frame = _as_bgr(image)
        if self._face_cascade is None:
            return []
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        boxes = self._face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(28, 28))
        encodings = []
        if recognize and self._known_faces:
            try:
                import face_recognition
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                locations = [(y, x + w, y + h, x) for x, y, w, h in boxes]
                encodings = face_recognition.face_encodings(rgb, locations)
            except ImportError:
                encodings = []

        results = []
        known_names = list(self._known_faces)
        known_values = list(self._known_faces.values())
        for index, (x, y, w, h) in enumerate(boxes):
            label = "face"
            if index < len(encodings) and known_values:
                try:
                    import face_recognition
                    distances = face_recognition.face_distance(known_values, encodings[index])
                    best = int(np.argmin(distances))
                    if distances[best] <= 0.48:
                        label = known_names[best]
                except Exception:
                    pass
            results.append(DetectionResult(
                type="face", label=label, confidence=0.8,
                bounding_box=BoundingBox(int(x), int(y), int(w), int(h)),
                coordinate_space="screenshot", source="opencv_haar",
                metadata={
                    "recognition_enabled": bool(recognize),
                    "analysis": "identity-match-only",
                    "frontal_face": True,
                    "relative_frame_area": round(float(w * h) / float(frame.shape[0] * frame.shape[1]), 6),
                    "center": (int(x + w // 2), int(y + h // 2)),
                },
            ))
        return results

    def recognize_activities(self, image: Image.Image | np.ndarray, detections: list[DetectionResult] | None = None) -> list[dict]:
        """Recognize stationary/moving activity from tracked-object trajectories."""
        now = time.time()
        activities = []
        for detection in detections if detections is not None else self.detect_objects(image, track=True):
            track_id = int(detection.metadata["track_id"])
            self._activity_history[track_id].append((now, detection.bounding_box.center_x, detection.bounding_box.center_y))
            history = self._activity_history[track_id]
            displacement = 0.0
            if len(history) >= 2:
                displacement = math.hypot(history[-1][1] - history[0][1], history[-1][2] - history[0][2])
            moving = displacement >= max(12.0, detection.bounding_box.height * 0.08)
            activity = "walking_or_running" if moving and detection.label == "person" else ("moving" if moving else "stationary")
            activities.append({"track_id": track_id, "label": detection.label, "activity": activity, "displacement_px": round(displacement, 2), "timestamp": now})
        return activities

    def extract_text(self, image: Image.Image | np.ndarray, language: str = "eng") -> list[DetectionResult]:
        """Extract words with confidence and exact click-ready bounding boxes."""
        import pytesseract
        from actions.supreme.screen_vision_ocr import _configure_pytesseract
        _configure_pytesseract(pytesseract)
        rgb = cv2.cvtColor(_as_bgr(image), cv2.COLOR_BGR2RGB)
        data = pytesseract.image_to_data(rgb, lang=language, output_type=pytesseract.Output.DICT, config="--psm 3")
        results = []
        for index, text in enumerate(data.get("text", [])):
            text = text.strip()
            confidence = float(data["conf"][index]) / 100.0
            if not text or confidence < 0.30:
                continue
            results.append(DetectionResult(
                type="text", label=text, confidence=confidence,
                bounding_box=BoundingBox(int(data["left"][index]), int(data["top"][index]), int(data["width"][index]), int(data["height"][index])),
                coordinate_space="screenshot", source="tesseract",
            ))
        return results

    def estimate_depth(self, left_image: Image.Image | np.ndarray, right_image: Image.Image | np.ndarray | None = None, calibration: dict | None = None) -> dict:
        """Estimate depth from stereo frames or an optional local MiDaS ONNX model."""
        left = _as_bgr(left_image)
        if right_image is not None:
            right = _as_bgr(right_image)
            if right.shape[:2] != left.shape[:2]:
                return {"success": False, "error": "Stereo images must have identical dimensions"}
            matcher = cv2.StereoSGBM_create(minDisparity=0, numDisparities=16 * 8, blockSize=5, P1=8 * 3 * 25, P2=32 * 3 * 25, uniquenessRatio=10, speckleWindowSize=100)
            disparity = matcher.compute(cv2.cvtColor(left, cv2.COLOR_BGR2GRAY), cv2.cvtColor(right, cv2.COLOR_BGR2GRAY)).astype(np.float32) / 16.0
            valid = disparity > 0
            depth = np.zeros_like(disparity, dtype=np.float32)
            calibration = calibration or {}
            focal = float(calibration.get("focal_length_px", 0))
            baseline = float(calibration.get("baseline", 0))
            metric = focal > 0 and baseline > 0
            depth[valid] = (focal * baseline / disparity[valid]) if metric else (1.0 / disparity[valid])
            return {"success": True, "backend": "opencv_stereo_sgbm", "depth_map": depth, "disparity": disparity, "metric": metric, "baseline_unit": calibration.get("baseline_unit", "unspecified")}

        model_path = MODEL_DIR / "midas_small.onnx"
        if not model_path.exists():
            return {"success": False, "error": f"Monocular depth model not installed at {model_path}", "stereo_supported": True}
        if not self._midas_checked:
            self._midas_checked = True
            try:
                self._midas = cv2.dnn.readNet(str(model_path))
            except Exception:
                self._midas = None
        if self._midas is None:
            return {"success": False, "error": "Could not load MiDaS ONNX model"}
        blob = cv2.dnn.blobFromImage(left, 1 / 255.0, (256, 256), (123.675, 116.28, 103.53), swapRB=True, crop=False)
        self._midas.setInput(blob)
        depth = self._midas.forward().squeeze()
        depth = cv2.resize(depth, (left.shape[1], left.shape[0]))
        return {"success": True, "backend": "midas_onnx", "depth_map": depth, "metric": False}

    @staticmethod
    def depth_to_point_cloud(depth_map: np.ndarray, focal_length_px: float, cx: float | None = None, cy: float | None = None, stride: int = 1) -> np.ndarray:
        """Project a calibrated depth map into XYZ camera coordinates."""
        if focal_length_px <= 0:
            raise ValueError("focal_length_px must be positive")
        height, width = depth_map.shape[:2]
        cx = width / 2.0 if cx is None else float(cx)
        cy = height / 2.0 if cy is None else float(cy)
        ys, xs = np.mgrid[0:height:stride, 0:width:stride]
        z = depth_map[::stride, ::stride].astype(np.float32)
        valid = np.isfinite(z) & (z > 0)
        x = (xs.astype(np.float32) - cx) * z / float(focal_length_px)
        y = (ys.astype(np.float32) - cy) * z / float(focal_length_px)
        return np.column_stack((x[valid], y[valid], z[valid])).astype(np.float32)

    def analyze_frame(self, image: Image.Image | np.ndarray, capabilities: Iterable[str] | None = None, right_image=None, calibration: dict | None = None) -> dict:
        """Run selected capabilities on one frame with a stable response contract."""
        requested = set(capabilities or ("objects", "faces", "activities", "ocr"))
        output = {"timestamp": time.time(), "capabilities": sorted(requested)}
        objects = self.detect_objects(image) if requested.intersection({"objects", "activities"}) else []
        if "objects" in requested:
            output["objects"] = objects
        if "segmentation" in requested:
            output["segmentation"] = self.segment_scene(image)
        if "faces" in requested:
            output["faces"] = self.analyze_faces(image)
        if "activities" in requested:
            output["activities"] = self.recognize_activities(image, objects)
        if "ocr" in requested:
            output["text"] = self.extract_text(image)
        if "depth" in requested:
            output["depth"] = self.estimate_depth(image, right_image, calibration=calibration)
        return output

    def analyze_stream(self, frames: Iterable[Image.Image | np.ndarray], capabilities=None):
        """Yield timestamped observations while preserving object track IDs."""
        for frame in frames:
            yield self.analyze_frame(frame, capabilities=capabilities)


advanced_vision_engine = AdvancedVisionEngine()
