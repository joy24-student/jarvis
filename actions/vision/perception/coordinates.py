from __future__ import annotations

from PIL import Image

from actions.vision.contracts import BoundingBox, DetectionResult


def to_global_coordinates(result: DetectionResult | None, img: Image.Image | None) -> DetectionResult | None:
    """Normalize detector output into virtual-desktop coordinates."""
    if result is None or result.bounding_box is None or result.coordinate_space == "global":
        return result
    if img is None:
        return result

    origin_x, origin_y = img.info.get("screen_origin", (0, 0))
    box = result.bounding_box
    result.bounding_box = BoundingBox(
        x=int(box.x + origin_x),
        y=int(box.y + origin_y),
        width=int(box.width),
        height=int(box.height),
    )
    result.coordinate_space = "global"
    result.metadata["capture_origin"] = (int(origin_x), int(origin_y))
    return result
