"""Top-level re-export of agent.core.perception for backwards compatibility."""
from agent.core.perception import (
    take_screenshot,
    grab_screen,
    get_ui_tree,
    get_ui_tree_atspi,
    ocr_find,
    template_find,
    normalize_bbox,
    extract_visual_bounding_boxes,
    get_unified_elements,
    generate_set_of_marks,
)
from agent.core.actions import denormalize_coords
from agent.safety.guards import StuckDetector

def compute_phash(png_bytes: bytes) -> str:
    return StuckDetector().compute_fingerprint(png_bytes)

# Compatibility aliases
capture_screen = grab_screen
get_ui_hierarchy = get_ui_tree
find_text_regions = ocr_find
ocr_screen = ocr_find
template_match = template_find
denormalize_bbox = denormalize_coords

__all__ = [
    "take_screenshot",
    "grab_screen",
    "capture_screen",
    "compute_phash",
    "denormalize_bbox",
    "denormalize_coords",
    "find_text_regions",
    "generate_set_of_marks",
    "get_ui_hierarchy",
    "get_ui_tree",
    "get_ui_tree_atspi",
    "normalize_bbox",
    "ocr_screen",
    "ocr_find",
    "template_match",
    "template_find",
    "extract_visual_bounding_boxes",
    "get_unified_elements",
]
