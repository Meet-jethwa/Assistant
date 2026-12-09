# Third-Party Dependencies & Licenses (`docs/THIRD_PARTY.md`)

`computer-agent` is licensed under the [**MIT License**](../LICENSE). All core runtime dependencies are open-source packages (no commercial LLM/VLM SDKs or API clients).

---

## 1. Python Packages ([`requirements.txt`](../requirements.txt) & [`docker/requirements.txt`](../docker/requirements.txt))

| Package | Pinned Version | License | Role in Project |
|---|---|---|---|
| `pillow` | `10.4.0` | HPND (Historical Permission Notice and Disclaimer) | Screenshot downsampling for `StuckDetector` & overlays |
| `python-dotenv` | `1.0.1` | BSD-3-Clause | Optional `.env` loading |
| `pydantic` | `2.8.2` | MIT | Structured data validation |
| `numpy` | `1.26.4` | BSD-3-Clause | Pixel array transforms |
| `opencv-python-headless` | `4.10.0.84` | Apache-2.0 | Multi-scale template matching & Canny contour SoM |
| `pytesseract` | `0.3.10` | Apache-2.0 | Python wrapper around Tesseract OCR |
| `scikit-learn` | `1.5.1` | BSD-3-Clause | Lightweight ML/statistical utilities |
| `pytest` | `8.3.2` | MIT | Unit and live end-to-end test suite runner |
| `matplotlib` | `3.8.4` | PSF (Matplotlib License) | Results charts (`gui_success_chart.png`, `learning_curve.png`) |
| `playwright` | `1.45.0` | Apache-2.0 | Lazy headless browser automation driver |

*(Archived experimental voice dependencies live solely in `future/voice/requirements.txt` and are not installed in the container or imported by core.)*

---

## 2. Linux Container System Packages (`docker/Dockerfile`)

- **Display / Desktop:** `xvfb` (MIT/X11), `xfce4` / `mousepad` / `thunar` / `xfce4-terminal` (GPL-2.0+), `x11vnc` (GPL-2.0), `novnc` (MPL-2.0), `websockify` (LGPL-3.0).
- **Accessibility / Perception / Control:** `at-spi2-core` & `python3-pyatspi` (LGPL-2.1+), `dbus-x11` (AFL-2.1 / GPL-2.0+), `xdotool` (BSD-3-Clause), `wmctrl` (GPL-2.0+), `scrot` (MIT), `zenity` (LGPL-2.1+), `tesseract-ocr` (Apache-2.0).
- **Browser Runtime (Chromium via Playwright):** Apache-2.0 / BSD components; `firefox` is only an Ubuntu snap placeholder stub inside Docker.
