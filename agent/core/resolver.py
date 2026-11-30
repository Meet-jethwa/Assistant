"""
resolver.py — Semantic UI Element Resolver using layered fallbacks.

Why this file exists:
Unlike Baseline A which clicks blind coordinates (e.g. [250, 200]), the resolver finds
interactive elements by meaning and runtime geometry.
It executes a disciplined fallback cascade:
1. AT-SPI exact match (role + name) -> 1.0 confidence
2. AT-SPI fuzzy match (normalized text / difflib token similarity) -> 0.85-0.95
3. AT-SPI contextual proximity (role + adjacent label) -> 0.75-0.85
4. OCR text match (Tesseract bounding box) -> 0.65-0.80
5. Computer Vision Template Match (OpenCV) -> 0.60-0.75

Returns ResolvedElement containing:
- center_x, center_y (runtime computed coordinate to click)
- bounding_box [x, y, w, h]
- strategy_used (str)
- confidence (0.0 to 1.0)
"""

import difflib
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np
from agent.core import perception


@dataclass
class TargetSpec:
    role: Optional[str] = None          # e.g., "push button", "text", "menu item"
    name: Optional[str] = None          # Exact accessible name
    name_regex: Optional[str] = None    # Regex pattern
    approximate_text: Optional[str] = None  # Free text query for OCR/fuzzy
    parent_app: Optional[str] = None    # Application hint
    template_img: Optional[np.ndarray] = None  # OpenCV template array if available


@dataclass
class ResolvedElement:
    center_x: int
    center_y: int
    bbox: List[int]                     # [x, y, w, h]
    strategy_used: str                  # "atspi_exact", "atspi_fuzzy", "atspi_role_label", "ocr", "template"
    confidence: float
    element_info: Dict[str, Any] = field(default_factory=dict)


def _normalize(s: str) -> str:
    """Lowercases, strips, and cleans punctuation/spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", s.lower())).strip()


def resolve(
    target: TargetSpec,
    screenshot_bytes: Optional[bytes] = None,
    preferred_strategy: Optional[str] = None,
) -> Optional[ResolvedElement]:
    """Resolves target specification to physical screen coordinates via layered fallbacks.
    Tries preferred_strategy first if specified by locator memory."""
    tree = perception.get_ui_tree(target_app=target.parent_app)

    def _eval_atspi_exact() -> Optional[ResolvedElement]:
        if target.name or target.role or target.name_regex:
            matches = []
            for el in tree:
                if target.parent_app and target.parent_app.lower() not in el.get("path", "").lower():
                    continue
                role_match = not target.role or (el.get("role", "").lower() == target.role.lower())
                name_match = False
                if target.name and el.get("name"):
                    name_match = (el["name"].strip() == target.name.strip())
                elif target.name_regex and el.get("name"):
                    name_match = bool(re.search(target.name_regex, el["name"], re.IGNORECASE))
                elif not target.name and not target.name_regex:
                    name_match = True

                if role_match and name_match and el.get("bbox"):
                    matches.append(el)

            if matches:
                # If matching by role alone without name, prefer visible largest element
                if not target.name and not target.name_regex:
                    el = max(
                        matches,
                        key=lambda e: (bool(e.get("visible", True)), e["bbox"][2] * e["bbox"][3]),
                    )
                else:
                    el = matches[0]
                bbox = el["bbox"]
                cx = bbox[0] + bbox[2] // 2
                cy = bbox[1] + bbox[3] // 2
                return ResolvedElement(
                    center_x=cx,
                    center_y=cy,
                    bbox=bbox,
                    strategy_used="atspi_exact",
                    confidence=1.0,
                    element_info=el,
                )
        return None

    def _eval_atspi_fuzzy() -> Optional[ResolvedElement]:
        target_text = target.approximate_text or target.name
        if target_text:
            t_norm = _normalize(target_text)
            best_ratio = 0.0
            best_el = None
            for el in tree:
                if target.parent_app and target.parent_app.lower() not in el.get("path", "").lower():
                    continue
                el_role = el.get("role", "").lower()
                if target.role and el_role != target.role.lower():
                    continue
                el_name = el.get("name", "")
                if not el_name:
                    continue
                el_norm = _normalize(el_name)
                if t_norm and (t_norm in el_norm or el_norm in t_norm):
                    ratio = 0.92
                else:
                    ratio = difflib.SequenceMatcher(None, t_norm, el_norm).ratio()
                if ratio > best_ratio and ratio >= 0.70:
                    best_ratio = ratio
                    best_el = el
            if best_el is not None:
                bbox = best_el["bbox"]
                return ResolvedElement(
                    center_x=bbox[0] + bbox[2] // 2,
                    center_y=bbox[1] + bbox[3] // 2,
                    bbox=bbox,
                    strategy_used="atspi_fuzzy",
                    confidence=round(best_ratio, 3),
                    element_info=best_el,
                )
        return None

    def _eval_atspi_role_label() -> Optional[ResolvedElement]:
        target_text = target.approximate_text or target.name
        if target.role:
            for el in tree:
                if target.parent_app and target.parent_app.lower() not in el.get("path", "").lower():
                    continue
                if el.get("role", "").lower() == target.role.lower():
                    if target_text and target_text.lower() in el.get("path", "").lower():
                        bbox = el["bbox"]
                        return ResolvedElement(
                            center_x=bbox[0] + bbox[2] // 2,
                            center_y=bbox[1] + bbox[3] // 2,
                            bbox=bbox,
                            strategy_used="atspi_role_label",
                            confidence=0.82,
                            element_info=el,
                        )
        return None

    def _eval_ocr() -> Optional[ResolvedElement]:
        target_text = target.approximate_text or target.name
        if target_text:
            ocr_results = perception.ocr_find(target_text, image_bytes=screenshot_bytes)
            if ocr_results:
                best_ocr = max(ocr_results, key=lambda r: r["confidence"])
                box = best_ocr["box"]
                return ResolvedElement(
                    center_x=box[0] + box[2] // 2,
                    center_y=box[1] + box[3] // 2,
                    bbox=box,
                    strategy_used="ocr",
                    confidence=best_ocr["confidence"],
                    element_info=best_ocr,
                )
        return None

    def _eval_template() -> Optional[ResolvedElement]:
        if target.template_img is not None:
            tpl_res = perception.template_find(target.template_img, screenshot_bytes=screenshot_bytes)
            if tpl_res:
                box = tpl_res["box"]
                return ResolvedElement(
                    center_x=box[0] + box[2] // 2,
                    center_y=box[1] + box[3] // 2,
                    bbox=box,
                    strategy_used="template",
                    confidence=tpl_res["score"],
                    element_info=tpl_res,
                )
        return None

    evaluators = {
        "atspi_exact": _eval_atspi_exact,
        "atspi_fuzzy": _eval_atspi_fuzzy,
        "atspi_role_label": _eval_atspi_role_label,
        "ocr": _eval_ocr,
        "template": _eval_template,
    }

    # 1. Try preferred strategy first if requested
    if preferred_strategy and preferred_strategy in evaluators:
        res = evaluators[preferred_strategy]()
        if res is not None:
            return res

    # 2. Sequential fallback order
    fallback_order = ["atspi_exact", "atspi_fuzzy", "atspi_role_label", "ocr", "template"]
    for s_name in fallback_order:
        if s_name == preferred_strategy:
            continue
        res = evaluators[s_name]()
        if res is not None:
            return res

    return None

