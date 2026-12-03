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
import time
from typing import Any, Dict, List, Optional, Tuple

# Import live geometry resolver — used by normalize_bbox to avoid hardcoded defaults.
# Import is deferred inside normalize_bbox to prevent a circular import at module load.


def _resolve_geometry():
    """Returns (screen_w, screen_h) from the actions module at call time.

    Falls back to TARGET_WIDTH / TARGET_HEIGHT if xdotool is not available
    (e.g. unit tests running on Windows/macOS without a virtual display).
    Logs a warning so callers know the fallback was used.
    """
    import logging
    _log = logging.getLogger(__name__)
    try:
        from agent.core.actions import get_screen_resolution
        return get_screen_resolution()
    except Exception as e:
        _log.warning(
            "normalize_bbox: falling back to (%d, %d) because geometry query "
            "failed: %s", TARGET_WIDTH, TARGET_HEIGHT, e
        )
        return TARGET_WIDTH, TARGET_HEIGHT

import numpy as np
from PIL import Image

TARGET_WIDTH = 1280
TARGET_HEIGHT = 800
DEFAULT_DISPLAY = os.environ.get("DISPLAY", ":1")

# Per-step UI tree cache keyed by target_app (None = full filtered tree)
_STEP_TREE_CACHE: Dict[Optional[str], List[Dict[str, Any]]] = {}

_APP_NAME_ALIASES = {
    "text_editor": ("mousepad", "gedit"),
    "file_manager": ("thunar",),
    "browser": ("firefox", "chromium"),
}


def clear_step_cache():
    global _STEP_TREE_CACHE
    _STEP_TREE_CACHE = {}


def take_screenshot() -> Tuple[bytes, str]:
    """Captures a screenshot via Windows backend (if active) or virtual X11 scrot."""
    try:
        from agent.platform import WindowsUIABackend, is_windows_backend_active
        if is_windows_backend_active():
            return WindowsUIABackend().take_screenshot()
    except ImportError:
        pass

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


def _has_atspi_bus() -> bool:
    """Checks whether an AT-SPI accessibility bus is reachable without triggering fatal dbind aborts."""
    if os.environ.get("AT_SPI_BUS_ADDRESS"):
        return True
    dbus_addr = os.environ.get("DBUS_SESSION_BUS_ADDRESS", "")
    if dbus_addr.startswith("unix:path="):
        sock_path = dbus_addr.split("unix:path=", 1)[1].split(",", 1)[0]
        if sock_path and os.path.exists(sock_path):
            cache_dir = os.path.expanduser("~/.cache/at-spi")
            if os.path.isdir(cache_dir) and any(name.startswith("bus") for name in os.listdir(cache_dir)):
                return True
    try:
        env = os.environ.copy()
        env["DISPLAY"] = os.environ.get("DISPLAY", DEFAULT_DISPLAY)
        out = subprocess.check_output(
            ["xprop", "-root", "AT_SPI_BUS"],
            env=env,
            stderr=subprocess.DEVNULL,
            timeout=2,
        ).decode("utf-8", errors="ignore")
        if "AT_SPI_BUS(STRING)" in out and "not found" not in out.lower():
            return True
    except Exception:
        pass
    return False


def _app_matches_target(app_name: str, target_app: Optional[str]) -> bool:
    if not target_app:
        return True
    t_low = target_app.strip().lower()
    a_low = app_name.strip().lower()
    aliases = _APP_NAME_ALIASES.get(t_low, (t_low,))
    return any(alias in a_low for alias in aliases)


def get_ui_tree(
    use_cache: bool = True,
    target_app: Optional[str] = None,
    max_per_app: int = 60,
    time_budget: float = 4.0,
) -> List[Dict[str, Any]]:
    """Retrieves accessibility hierarchy with role, name, states, bounding box, and parent path.

    Bounds per-app elements and total wall-clock walk time so noisy background windows
    cannot starve the foreground target app or trigger step_timeout.
    """
    global _STEP_TREE_CACHE
    cache_key = target_app.lower().strip() if target_app else None
    if use_cache and cache_key in _STEP_TREE_CACHE:
        return _STEP_TREE_CACHE[cache_key]

    try:
        from agent.platform import WindowsUIABackend, is_windows_backend_active
        if is_windows_backend_active():
            elements = WindowsUIABackend().get_ui_tree(
                target_app=target_app,
                max_nodes=max_per_app,
                time_budget=time_budget,
            )
            _STEP_TREE_CACHE[cache_key] = elements
            return elements
    except ImportError:
        pass

    elements: List[Dict[str, Any]] = []
    if not _has_atspi_bus():
        return elements

    deadline = time.monotonic() + time_budget
    try:
        import pyatspi  # type: ignore
        reg = pyatspi.Registry
        desktop = reg.getDesktop(0)

        def walk(acc, path: str, app_cap: int, start_len: int, depth: int = 0):
            if (
                depth > 7
                or len(elements) >= 120
                or (len(elements) - start_len) >= app_cap
                or time.monotonic() > deadline
            ):
                return
            try:
                role = acc.getRoleName()
                name = acc.name or ""
                state_set = acc.getState().getStates()

                is_visible = pyatspi.STATE_VISIBLE in state_set and pyatspi.STATE_SHOWING in state_set
                state_names = [pyatspi.stateToString(s) for s in state_set if s is not None]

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
                        "visible": is_visible,
                    })

                for child in acc:
                    if child:
                        if time.monotonic() > deadline:
                            return
                        walk(child, current_path, app_cap, start_len, depth + 1)
            except Exception:
                pass

        _IGNORED_ATSPI_APPS = {
            "xfce4-appfinder",
            "xfce4-panel",
            "wrapper-2.0",
            "xfdesktop",
            "xfsettingsd",
            "xfce4-session",
            "xfwm4",
            "xfce4-notifyd",
            "nm-applet",
            "evolution-alarm-notify",
        }
        apps = [a for a in desktop if a and (getattr(a, "name", "") or "").strip().lower() not in _IGNORED_ATSPI_APPS]
        if target_app:
            matching = [a for a in apps if _app_matches_target(getattr(a, "name", "") or "", target_app)]
            others = [a for a in apps if a not in matching]
            ordered_apps = matching + others
        else:
            matching = []
            ordered_apps = apps

        for app in ordered_apps:
            if time.monotonic() > deadline or len(elements) >= 120:
                break
            is_target = bool(target_app and app in matching)
            # If target_app was explicitly found, keep background noise tightly capped
            if target_app and matching and not is_target:
                continue
            app_cap = 120 if is_target else max_per_app
            walk(app, f"/desktop/{app.name}", app_cap=app_cap, start_len=len(elements))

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
                        _, _, x, y, w, h, _, title = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5], parts[6], parts[7]
                        elements.append({
                            "role": "window",
                            "name": title,
                            "states": ["visible"],
                            "bbox": [int(x), int(y), int(w), int(h)],
                            "path": f"/desktop/window:{title}",
                        })
        except Exception:
            pass

    _STEP_TREE_CACHE[cache_key] = elements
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
        import pytesseract  # type: ignore
        from pytesseract import Output  # type: ignore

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
        import cv2  # type: ignore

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


def normalize_bbox(*args, **kwargs) -> Dict[str, int]:
    """Normalizes bounding box coordinates into [0, 1000] scale.

    Supports both:
      normalize_bbox(x, y, w, h)                       — queries live geometry
      normalize_bbox(x, y, w, h, screen_w=W, screen_h=H) — uses explicit dims
      normalize_bbox(bbox_dict)                         — queries live geometry
      normalize_bbox(bbox_dict, screen_w=W, screen_h=H) — uses explicit dims

    When screen_w / screen_h are not supplied, the function queries the active
    display geometry at call time via _resolve_geometry().  This prevents the
    silent 1280×800 default that produced incorrect normalized coordinates on
    displays with a different resolution.
    """
    def _live_dims():
        return _resolve_geometry()

    if len(args) == 1 and isinstance(args[0], dict):
        d = args[0]
        x = d.get("x", 0)
        y = d.get("y", 0)
        w = d.get("width", d.get("w", 0))
        h = d.get("height", d.get("h", 0))
        screen_w = kwargs.get("screen_w")
        screen_h = kwargs.get("screen_h")
        if screen_w is None or screen_h is None:
            screen_w, screen_h = _live_dims()
    elif len(args) >= 3 and isinstance(args[0], dict):
        d = args[0]
        x = d.get("x", 0)
        y = d.get("y", 0)
        w = d.get("width", d.get("w", 0))
        h = d.get("height", d.get("h", 0))
        screen_w = args[1]
        screen_h = args[2]
    elif len(args) >= 4:
        x, y, w, h = args[:4]
        screen_w = args[4] if len(args) > 4 else kwargs.get("screen_w")
        screen_h = args[5] if len(args) > 5 else kwargs.get("screen_h")
        if screen_w is None or screen_h is None:
            screen_w, screen_h = _live_dims()
    else:
        raise ValueError("Invalid arguments for normalize_bbox")

    return {
        "x_norm": int((x / float(screen_w)) * 1000),
        "y_norm": int((y / float(screen_h)) * 1000),
        "w_norm": int((w / float(screen_w)) * 1000),
        "h_norm": int((h / float(screen_h)) * 1000),
    }


def extract_visual_bounding_boxes(image_path: Any) -> List[Dict[str, Any]]:
    """Fallback visual parser: detects interactive buttons/inputs via OpenCV contours."""
    import cv2  # type: ignore
    if isinstance(image_path, str):
        img = cv2.imread(image_path)
    elif isinstance(image_path, (bytes, bytearray)):
        img = cv2.imdecode(np.frombuffer(image_path, np.uint8), cv2.IMREAD_COLOR)
    else:
        return []

    if img is None:
        return []

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(blurred, 50, 150)

    contours, _ = cv2.findContours(edged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: List[Dict[str, Any]] = []

    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        # Filter out tiny noise and full-screen outer frames
        if 15 < w < 800 and 15 < h < 600:
            boxes.append({"x": x, "y": y, "w": w, "h": h, "bbox": [x, y, w, h], "source": "cv_contour"})

    return boxes


# Alias matching get_ui_tree_atspi
get_ui_tree_atspi = get_ui_tree


def get_unified_elements(image_path: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Hybrid pipeline: Tries AT-SPI, falls back to OpenCV vision on low yield (< 3 elements)."""
    elements = get_ui_tree_atspi()

    if len(elements) < 3:
        if image_path is None:
            image_path = grab_screen()
        cv_boxes = extract_visual_bounding_boxes(image_path)
        if cv_boxes:
            elements = cv_boxes

    return elements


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
    import cv2  # type: ignore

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
