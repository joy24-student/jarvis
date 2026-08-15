# actions/vision/infrastructure/cache.py
from __future__ import annotations
import os
import time
from pathlib import Path
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
TEMPLATES_DIR = BASE_DIR / "config" / "vision" / "templates"

class TemplateCacheManager:
    def __init__(self):
        TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

    def save_template(self, app_name: str, template_name: str, img: Image.Image) -> str:
        """Saves cropped icon template into config/vision/templates/<app_name>/<template_name>.png"""
        app_dir = TEMPLATES_DIR / app_name.lower().replace(" ", "_")
        app_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"{template_name.lower().replace(' ', '_')}.png"
        filepath = app_dir / filename
        try:
            img.save(str(filepath))
            print(f"[TemplateCacheManager] Saved template: {filepath}")
            return str(filepath)
        except Exception as e:
            print(f"[TemplateCacheManager] Save error: {e}")
            return ""

    def get_template_path(self, app_name: str, template_name: str) -> str:
        app_dir = TEMPLATES_DIR / app_name.lower().replace(" ", "_")
        filename = f"{template_name.lower().replace(' ', '_')}.png"
        filepath = app_dir / filename
        return str(filepath) if filepath.exists() else ""

    def list_templates(self, app_name: str | None = None) -> list[str]:
        if app_name:
            app_dir = TEMPLATES_DIR / app_name.lower().replace(" ", "_")
            if not app_dir.exists():
                return []
            return [str(f) for f in app_dir.glob("*.png")]
        return [str(f) for f in TEMPLATES_DIR.glob("**/*.png")]

template_cache = TemplateCacheManager()
