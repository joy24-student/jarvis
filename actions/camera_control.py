"""
JARVIS Supreme Orchestrator v10 - Desktop Camera & Computer Vision Engine
========================================================================
Captures desktop camera photos, saves images to disk, analyzes camera feed,
detects faces using OpenCV Haar Cascades, and performs object detection via Vision AI.

Usage:
    camera_control({"action": "take_picture", "save_path": "my_photo.jpg"})
    camera_control({"action": "analyze", "prompt": "What do you see?"})
    camera_control({"action": "detect_faces"})
    camera_control({"action": "detect_objects"})
"""
from __future__ import annotations
import cv2
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Optional, Tuple

def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent

BASE_DIR = _get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"
CAPTURES_DIR = BASE_DIR / "config" / "screenshots"


def get_camera_index() -> int:
    """Locate active desktop webcam index."""
    try:
        if API_CONFIG_PATH.exists():
            cfg = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            if "camera_index" in cfg:
                return int(cfg["camera_index"])
    except Exception:
        pass

    for idx in range(6):
        try:
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            if not cap or not cap.isOpened():
                if cap: cap.release()
                continue
            for _ in range(5):
                cap.read()
            ret, frame = cap.read()
            cap.release()
            if ret and frame is not None and frame.mean() > 5:
                try:
                    cfg = {}
                    if API_CONFIG_PATH.exists():
                        cfg = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
                    cfg["camera_index"] = idx
                    API_CONFIG_PATH.write_text(json.dumps(cfg, indent=4), encoding="utf-8")
                except Exception:
                    pass
                return idx
        except Exception:
            continue
    return 0


def capture_camera_frame(camera_index: int | None = None) -> Tuple[bool, Any, str]:
    """Capture a raw OpenCV frame from the desktop webcam."""
    idx = camera_index if camera_index is not None else get_camera_index()
    try:
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if not cap or not cap.isOpened():
            if cap: cap.release()
            return False, None, f"Camera at index {idx} could not be opened."

        # Warmup camera sensor for 10 frames
        for _ in range(10):
            cap.read()

        ret, frame = cap.read()
        cap.release()
        if not ret or frame is None:
            return False, None, "Failed to capture frame from webcam."

        return True, frame, f"Successfully captured frame from camera #{idx}."
    except Exception as e:
        return False, None, f"Camera error: {e}"


def take_picture(save_path: str = "", camera_index: int | None = None) -> Tuple[bool, str, str]:
    """
    Takes a photo with desktop webcam and saves it to disk.
    Returns: (success, result_message, absolute_file_path)
    """
    CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
    ok, frame, msg = capture_camera_frame(camera_index)
    if not ok or frame is None:
        return False, f"Photo capture failed: {msg}", ""

    if not save_path:
        ts = time.strftime("%Y%m%d_%H%M%S")
        file_path = CAPTURES_DIR / f"camera_photo_{ts}.jpg"
    else:
        file_path = Path(save_path).resolve()
        file_path.parent.mkdir(parents=True, exist_ok=True)

    written = cv2.imwrite(str(file_path), frame)
    if written:
        try:
            os.startfile(str(file_path))
            print(f"[Camera] 🖼️ Opened photo in default viewer: {file_path}")
        except Exception as e_open:
            print(f"[Camera] Could not auto-open photo: {e_open}")
        return True, f"Photo taken successfully, saved, and opened ({file_path.name})", str(file_path)
    return False, "Failed to save camera photo to disk.", ""


def detect_faces(save_annotated: bool = True, camera_index: int | None = None) -> Tuple[bool, int, str, str]:
    """
    Detects faces in the webcam feed using OpenCV Haar Cascades.
    Draws bounding boxes around detected faces and saves annotated image.
    """
    CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
    ok, frame, msg = capture_camera_frame(camera_index)
    if not ok or frame is None:
        return False, 0, f"Face detection failed: {msg}", ""

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    # Load OpenCV pre-bundled Haar Cascade for Frontal Face Detection
    face_cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    eye_cascade_path = cv2.data.haarcascades + "haarcascade_eye.xml"

    face_cascade = cv2.CascadeClassifier(face_cascade_path)
    eye_cascade = cv2.CascadeClassifier(eye_cascade_path)

    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
    face_count = len(faces)

    annotated = frame.copy()
    for (x, y, w, h) in faces:
        cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.putText(annotated, "Face", (x, max(y - 10, 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        # Detect eyes within face region
        roi_gray = gray[y:y+h, x:x+w]
        roi_color = annotated[y:y+h, x:x+w]
        eyes = eye_cascade.detectMultiScale(roi_gray)
        for (ex, ey, ew, eh) in eyes:
            cv2.rectangle(roi_color, (ex, ey), (ex + ew, ey + eh), (255, 0, 0), 1)

    ts = time.strftime("%Y%m%d_%H%M%S")
    out_path = CAPTURES_DIR / f"camera_faces_{ts}.jpg"
    cv2.imwrite(str(out_path), annotated)
    try:
        os.startfile(str(out_path))
        print(f"[Camera] 🖼️ Opened face detection image: {out_path}")
    except Exception:
        pass

    summary = f"Detected {face_count} face(s) in webcam view."
    if face_count > 0:
        summary += f" Annotated image saved and opened ({out_path.name})."
    else:
        summary += " No clear faces detected."

    return True, face_count, summary, str(out_path)


def analyze_camera_view(prompt: str = "Describe what you see in this webcam photo in detail, including people, objects, and environment.", camera_index: int | None = None) -> Tuple[bool, str, str]:
    """
    Captures a webcam frame and performs visual analysis / object detection via Vision AI.
    """
    ok, photo_msg, photo_path = take_picture(camera_index=camera_index)
    if not ok or not photo_path:
        return False, photo_msg, ""

    try:
        from PIL import Image
        from actions.supreme.screen_vision_ocr import screen_vision_ocr
        img = Image.open(photo_path)
        ok_vision, text_out = screen_vision_ocr.analyze_screen(prompt, img=img)
        if ok_vision:
            return True, f"Camera Analysis: {text_out}", photo_path
        return False, f"Camera captured at {photo_path}, but vision AI analysis failed: {text_out}", photo_path
    except Exception as e:
        return False, f"Vision analysis exception: {e}", photo_path


def camera_control(parameters: dict, player=None) -> str:
    """
    Primary handler for desktop camera actions:
    take_picture | capture | save | analyze | detect_faces | detect_objects
    """
    action = (parameters.get("action") or "take_picture").lower().strip()
    prompt = parameters.get("prompt") or parameters.get("text") or "Describe what is visible in front of the desktop camera."
    save_path = parameters.get("save_path") or parameters.get("path") or ""

    if action in ("take_picture", "capture", "photo", "save"):
        ok, msg, file_path = take_picture(save_path=save_path)
        if ok and file_path:
            # If user wanted analysis alongside saving
            if parameters.get("analyze"):
                _, vision_text, _ = analyze_camera_view(prompt=prompt)
                return f"{msg}. {vision_text}"
            return f"📷 {msg}. File path: {file_path}"
        return f"⚠️ {msg}"

    elif action in ("detect_faces", "face_detection", "faces"):
        ok, count, msg, out_path = detect_faces()
        if ok:
            # Ask Vision AI for facial characteristics if faces present
            if count > 0:
                _, vision_text, _ = analyze_camera_view(prompt="Identify and describe the person/faces in the webcam photo (expression, appearance, features).")
                return f"👤 {msg}\n{vision_text}"
            return f"👤 {msg}"
        return f"⚠️ {msg}"

    elif action in ("detect_objects", "objects"):
        ok, vision_text, path = analyze_camera_view(prompt="Detect and list all objects visible in this webcam image with their approximate positions.")
        if ok:
            return f"🔍 {vision_text} (Photo saved to {Path(path).name})"
        return f"⚠️ {vision_text}"

    elif action in ("analyze", "look", "what_do_you_see", "describe"):
        ok, vision_text, path = analyze_camera_view(prompt=prompt)
        if ok:
            return f"👁️ {vision_text}"
        return f"⚠️ {vision_text}"

    else:
        # Default to taking a photo and analyzing
        ok, vision_text, path = analyze_camera_view(prompt=prompt)
        if ok:
            return f"📷 Camera captured. {vision_text}"
        return f"⚠️ Camera control action failed: {vision_text}"
