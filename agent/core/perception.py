"""
perception.py — Classical perception pipeline (Screenshots, AT-SPI tree, OCR, Template Matching).

Why this file exists:
An agent must perceive the desktop screen through multiple complementary modalities:
1. AT-SPI: High-level structural accessibility DOM with exact roles, names, states, and coordinates.
2. OCR: Optical character recognition (Tesseract) to locate visible rendered text when AT-SPI is incomplete.
3. Template Matching: Multi-scale computer vision (OpenCV) to find icons or visual controls.
"""

import base64
import io
import os
import subprocess
import tempfile
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

TARGET_WIDTH = 1280
TARGET_HEIGHT = 800
DEFAULT_DISPLAY = os.environ.get("DISPLAY", ":1")

# Per-step UI tree cache
_STEP_TREE_CACHE: Optional[List[Dict[str, Any]]] = None


def clear_step_cache():
    global _STEP_TREE_CACHE
    _STEP_TREE_CACHE = None


def take_screenshot() -> Tuple[bytes, str]:
    """Captures a screenshot of the virtual display via scrot."""
    env = os.environ.copy()
    env["DISPLAY"] = DEFAULT_DISPLAY

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp_file:
        tmp_path = tmp_file.name

    try:
        cmd = ["scrot", "--overwrite", tmp_path]
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=10)
        if proc.returncode != 0:
            raise RuntimeError(f"scrot failed (exit {proc.returncode}): {proc.stderr}")

        with open(tmp_path, "rb") as f:
            png_bytes = f.read()

        if not png_bytes:
            raise RuntimeError("scrot generated an empty screenshot file.")

        b64_str = base64.b64encode(png_bytes).decode("utf-8")
        return png_bytes, b64_str

    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def get_ui_tree(use_cache: bool = True) -> List[Dict[str, Any]]:
    """Retrieves full accessibility hierarchy with role, name, states, bounding box, and parent path.

    Cached per step to avoid redundant D-Bus traffic.
    """
    global _STEP_TREE_CACHE
    if use_cache and _STEP_TREE_CACHE is not None:
        return _STEP_TREE_CACHE

    elements: List[Dict[str, Any]] = []

    try:
        import pyatspi
        reg = pyatspi.Registry
        desktop = reg.getDesktop(0)

        def walk(acc, path="/desktop", depth=0):
            if depth > 7 or len(elements) >= 120:
                return
            try:
                role = acc.getRoleName()
                name = acc.name or ""
                state_set = acc.getState().getStates()

                # Check visibility
                is_visible = pyatspi.STATE_VISIBLE in state_set and pyatspi.STATE_SHOWING in state_set
                state_names = [pyatspi.stateToString(s) for s in state_set if s is not None]

                comp = None
                bbox = None
                try:
                    comp = acc.queryComponent()
                    ext = comp.getExtents(pyatspi.DESKTOP_COORDS)
                    if ext.width > 2 and ext.height > 2:
                        bbox = [ext.x, ext.y, ext.width, ext.height]
                except Exception:
                    pass

                current_path = f"{path}/{role}:{name[:20]}"
                if bbox is not None:
                    elements.append({
                        "role": role,
                        "name": name,
                        "states": state_names,
                        "bbox": bbox,
                        "path": current_path,
                    })

                for child in acc:
                    if child:
                        walk(child, current_path, depth + 1)
            except Exception:
                pass

        for app in desktop:
            if app:
                walk(app, f"/desktop/{app.name}")

    except Exception:
        pass

    # Fallback to visible windows via wmctrl if AT-SPI is unpopulated
    if not elements:
        try:
            res = subprocess.run(["wmctrl", "-lG"], capture_output=True, text=True, timeout=2)
            if res.returncode == 0:
                for line in res.stdout.strip().splitlines():
                    parts = line.split(maxsplit=8)
                    if len(parts) >= 8:
                        wid, _, x, y, w, h, _, title = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5], parts[6], parts[7]
                        elements.append({
                            "role": "window",
                            "name": title,
                            "states": ["visible"],
                            "bbox": [int(x), int(y), int(w), int(h)],
                            "path": f"/desktop/window:{title}",
                        })
        except Exception:
            pass

    _STEP_TREE_CACHE = elements
    return elements


def ocr_find(query_text: str, image_bytes: Optional[bytes] = None) -> List[Dict[str, Any]]:
    """Finds words or phrases in screenshot using Tesseract OCR.

    Returns:
        [{"box": [x, y, w, h], "text": matched_text, "confidence": float}, ...]
    """
    matches: List[Dict[str, Any]] = []
    if not query_text:
        return matches

    try:
        import pytesseract
        from pytesseract import Output

        if image_bytes is None:
            image_bytes, _ = take_screenshot()

        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        data = pytesseract.image_to_data(img, output_type=Output.DICT)

        q_lower = query_text.lower().strip()
        n_boxes = len(data["text"])

        for i in range(n_boxes):
            word = data["text"][i].strip()
            conf = float(data["conf"][i])
            if not word or conf <= 0:
                continue

            if q_lower in word.lower():
                matches.append({
                    "box": [data["left"][i], data["top"][i], data["width"][i], data["height"][i]],
                    "text": word,
                    "confidence": round(conf / 100.0, 3),
                })

    except Exception:
        pass

    return matches


def template_find(
    template_img: np.ndarray,
    screenshot_bytes: Optional[bytes] = None,
    threshold: float = 0.75,
) -> Optional[Dict[str, Any]]:
    """Multi-scale OpenCV template matching to locate UI widgets or icons."""
    try:
        import cv2

        if screenshot_bytes is None:
            screenshot_bytes, _ = take_screenshot()

        screen_np = cv2.imdecode(np.frombuffer(screenshot_bytes, np.uint8), cv2.IMREAD_COLOR)
        if screen_np is None or template_img is None:
            return None

        screen_gray = cv2.cvtColor(screen_np, cv2.COLOR_BGR2GRAY)
        if len(template_img.shape) == 3:
            tpl_gray = cv2.cvtColor(template_img, cv2.COLOR_BGR2GRAY)
        else:
            tpl_gray = template_img

        best_score = -1.0
        best_box = None

        # Check at 3 scales
        for scale in [0.9, 1.0, 1.1]:
            new_w = int(tpl_gray.shape[1] * scale)
            new_h = int(tpl_gray.shape[0] * scale)
            if new_w >= screen_gray.shape[1] or new_h >= screen_gray.shape[0] or new_w < 5 or new_h < 5:
                continue

            resized_tpl = cv2.resize(tpl_gray, (new_w, new_h))
            res = cv2.matchTemplate(screen_gray, resized_tpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)

            if max_val > best_score:
                best_score = float(max_val)
                best_box = [max_loc[0], max_loc[1], new_w, new_h]

        if best_score >= threshold and best_box is not None:
            return {
                "box": best_box,
                "score": round(best_score, 3),
            }

    except Exception:
        pass

    return None


def grab_screen() -> bytes:
    """Captures and returns raw screenshot PNG bytes."""
    png_bytes, _ = take_screenshot()
    return png_bytes


def normalize_bbox(x: int, y: int, w: int, h: int, screen_w: int = 1280, screen_h: int = 800) -> Dict[str, int]:
    """Normalizes bounding box coordinates into [0, 1000] scale."""
    return {
        "x_norm": int((x / float(screen_w)) * 1000),
        "y_norm": int((y / float(screen_h)) * 1000),
        "w_norm": int((w / float(screen_w)) * 1000),
        "h_norm": int((h / float(screen_h)) * 1000),
    }


def generate_set_of_marks(
    image_input: Any,
    ui_elements: List[Dict[str, Any]],
    output_path: Optional[str] = None,
) -> Tuple[str, Dict[int, Tuple[int, int]]]:
    """Overlays numbered badges on interactive UI bounding boxes (Set-of-Marks).

    Args:
        image_input: File path (str) or raw PNG bytes.
        ui_elements: List of UI elements with 'bbox': [x, y, w, h] or {'x', 'y', 'width', 'height'}.
        output_path: Optional explicit output path for annotated image.

    Returns:
        (tagged_image_path, {mark_id: (center_x, center_y)})
    """
    import cv2

    if isinstance(image_input, str):
        img_path = image_input
        img = cv2.imread(img_path)
        if output_path is None:
            output_path = img_path.replace(".png", "_som.png")
    elif isinstance(image_input, (bytes, bytearray)):
        img = cv2.imdecode(np.frombuffer(image_input, np.uint8), cv2.IMREAD_COLOR)
        if output_path is None:
            with tempfile.NamedTemporaryFile(suffix="_som.png", delete=False) as tmp:
                output_path = tmp.name
    else:
        raise ValueError(f"Unsupported image_input type: {type(image_input)}")

    if img is None:
        raise RuntimeError("Failed to decode screenshot for Set-of-Marks overlay.")

    mark_mapping: Dict[int, Tuple[int, int]] = {}

    for idx, elem in enumerate(ui_elements, start=1):
        # Support both 'bbox': [x, y, w, h] and {'x', 'y', 'width', 'height'}
        if "bbox" in elem and isinstance(elem["bbox"], (list, tuple)) and len(elem["bbox"]) >= 4:
            x, y, w, h = [int(v) for v in elem["bbox"][:4]]
        else:
            x = int(elem.get("x", 0))
            y = int(elem.get("y", 0))
            w = int(elem.get("width", elem.get("w", 0)))
            h = int(elem.get("height", elem.get("h", 0)))

        if w <= 0 or h <= 0:
            continue

        center_x = x + (w // 2)
        center_y = y + (h // 2)
        mark_mapping[idx] = (center_x, center_y)

        # Draw bounding box outline
        cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)

        # Draw solid badge background label
        label = str(idx)
        (text_w, text_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
        badge_y1 = max(0, y - text_h - 6)
        badge_y2 = max(text_h + 6, y)
        cv2.rectangle(img, (x, badge_y1), (x + text_w + 6, badge_y2), (0, 255, 0), -1)

        # Draw badge number
        cv2.putText(
            img,
            label,
            (x + 3, max(text_h + 2, y - 3)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 0, 0),
            2,
        )

    cv2.imwrite(output_path, img)
    return output_path, mark_mapping
