# actions/vision/perception/change_detector.py
from __future__ import annotations
import cv2
import numpy as np
from PIL import Image

class ChangeDetector:
    def __init__(self, hash_threshold: int = 2):
        self.hash_threshold = hash_threshold
        self._last_hashes: dict[str, str] = {}

    def compute_dhash(self, img: Image.Image, hash_size: int = 8) -> str:
        """Computes 64-bit difference hash (dHash) for an image in sub-1ms."""
        # Convert PIL to grayscale numpy array
        gray = np.array(img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR))
        # Compute horizontal gradient
        diff = gray[:, 1:] > gray[:, :-1]
        # Convert boolean array to hex string
        return hex(int("".join(["1" if b else "0" for b in diff.flatten()]), 2))[2:].zfill(16)

    def hamming_distance(self, hash1: str, hash2: str) -> int:
        """Calculates hamming distance between two hex hashes."""
        try:
            n1 = int(hash1, 16)
            n2 = int(hash2, 16)
            return bin(n1 ^ n2).count("1")
        except Exception:
            return 999

    def has_screen_changed(self, img: Image.Image, region_key: str = "full_screen") -> tuple[bool, str]:
        """
        Returns (has_changed, current_hash).
        If Hamming distance < hash_threshold, returns False (screen static).
        """
        cur_hash = self.compute_dhash(img)
        last_hash = self._last_hashes.get(region_key, "")

        if not last_hash:
            self._last_hashes[region_key] = cur_hash
            return True, cur_hash

        dist = self.hamming_distance(cur_hash, last_hash)
        has_changed = dist >= self.hash_threshold

        if has_changed:
            self._last_hashes[region_key] = cur_hash

        return has_changed, cur_hash

change_detector = ChangeDetector()
