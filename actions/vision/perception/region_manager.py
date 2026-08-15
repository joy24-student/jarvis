# actions/vision/perception/region_manager.py
from __future__ import annotations
from PIL import Image

class RegionManager:
    """Pre-defined UI regions (top toolbar, sidebar, status bar) to avoid scanning full 1080p frames."""
    
    @staticmethod
    def crop_top_toolbar(img: Image.Image, height_px: int = 100) -> tuple[Image.Image, tuple[int, int, int, int]]:
        w, _ = img.size
        bbox = (0, 0, w, min(height_px, img.height))
        return img.crop(bbox), bbox

    @staticmethod
    def crop_left_sidebar(img: Image.Image, width_px: int = 300) -> tuple[Image.Image, tuple[int, int, int, int]]:
        _, h = img.size
        bbox = (0, 0, min(width_px, img.width), h)
        return img.crop(bbox), bbox

    @staticmethod
    def crop_bottom_bar(img: Image.Image, height_px: int = 80) -> tuple[Image.Image, tuple[int, int, int, int]]:
        w, h = img.size
        bbox = (0, max(0, h - height_px), w, h)
        return img.crop(bbox), bbox

region_manager = RegionManager()
