# actions/vision/actions/verifier.py
from __future__ import annotations
import time
from PIL import Image, ImageChops, ImageStat
from actions.vision.perception.capture import screen_capture

class ActionVerifier:
    def verify_action_success(self, pre_img: Image.Image, post_delay_seconds: float = 0.3) -> bool:
        """
        Captures post-action screen state and verifies whether the screen state actually changed.
        """
        time.sleep(post_delay_seconds)
        post_img = screen_capture.capture_full_screen()
        if post_img is None or pre_img is None:
            return False

        if pre_img.size != post_img.size:
            return True
        # Compare the actual before/after frames. The previous implementation
        # compared the post frame to unrelated detector state, which could mark a
        # missed click as successful.
        difference = ImageChops.difference(pre_img.convert("RGB"), post_img.convert("RGB"))
        means = ImageStat.Stat(difference).mean
        mean_delta = sum(means) / max(1, len(means))
        return mean_delta >= 0.75

verifier = ActionVerifier()
