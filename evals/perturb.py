"""
perturb.py — Deterministic environment perturbation layer for UI agent evaluation.

Why this module exists:
Real user desktop environments are non-static: windows open in different screen positions,
apps suffer latency/delays, fonts and GTK themes change button sizes/layouts, and modal
dialogs (popups) interrupt user flow.

Baseline A relies on fixed pixel coordinates (e.g., clicking [250, 200]) and static sleeps.
When an environment is perturbed, Baseline A breaks immediately.
Agents with semantic locators (Agent B) and adaptive memory (Agent C) can resolve targets
regardless of window positions or modal interruptions.
"""

import os
import random
import subprocess
import time
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple


@dataclass
class PerturbationContext:
    level: str                  # "none", "mild", "hostile"
    seed: int                   # RNG seed for reproducibility
    window_x: int = 50          # Window left offset
    window_y: int = 50          # Window top offset
    window_w: int = 800         # Window width
    window_h: int = 600         # Window height
    startup_delay: float = 0.0  # Artificial sleep injected before app readiness
    popup_enabled: bool = False # Whether a distracting modal popup appears
    popup_delay: float = 1.0    # Seconds after launch when popup triggers
    theme: str = "Greybird"     # GTK theme
    font_size: int = 10         # Font point size
    file_suffix: str = ""       # Deterministic suffix for filenames (e.g. "_s42")
    custom_params: Dict[str, str] = field(default_factory=dict)


def generate_perturbation(level: str = "none", seed: int = 42) -> PerturbationContext:
    """Generates deterministic perturbation parameters based on level and seed."""
    level = level.lower()
    rng = random.Random(seed)

    if level == "none":
        return PerturbationContext(
            level="none",
            seed=seed,
            window_x=50,
            window_y=50,
            window_w=800,
            window_h=600,
            startup_delay=0.0,
            popup_enabled=False,
            theme="Greybird",
            font_size=10,
            file_suffix="",
        )

    elif level == "mild":
        wx = rng.randint(40, 180)
        wy = rng.randint(40, 120)
        ww = rng.randint(750, 900)
        wh = rng.randint(550, 650)
        delay = rng.uniform(0.3, 1.2)
        popup = rng.random() < 0.25
        suffix = f"_{seed % 1000:03d}"
        return PerturbationContext(
            level="mild",
            seed=seed,
            window_x=wx,
            window_y=wy,
            window_w=ww,
            window_h=wh,
            startup_delay=round(delay, 2),
            popup_enabled=popup,
            popup_delay=rng.uniform(0.5, 1.5),
            theme=rng.choice(["Greybird", "Adwaita"]),
            font_size=rng.choice([10, 11]),
            file_suffix=suffix,
        )

    elif level == "hostile":
        # Displace windows significantly within 1280x800 desktop
        wx = rng.randint(120, 320)
        wy = rng.randint(70, 180)
        ww = rng.randint(650, 850)
        wh = rng.randint(480, 580)
        delay = rng.uniform(0.8, 2.8)
        popup = rng.random() < 0.65  # 65% chance of modal interruption
        suffix = f"_{seed % 1000:03d}"
        return PerturbationContext(
            level="hostile",
            seed=seed,
            window_x=wx,
            window_y=wy,
            window_w=ww,
            window_h=wh,
            startup_delay=round(delay, 2),
            popup_enabled=popup,
            popup_delay=rng.uniform(0.6, 2.0),
            theme=rng.choice(["Adwaita", "Greybird-dark", "HighContrast", "Greybird"]),
            font_size=rng.choice([9, 11, 12]),
            file_suffix=suffix,
        )

    else:
        raise ValueError(f"Unknown perturbation level: {level}")


def apply_pre_run_environment(ctx: PerturbationContext) -> None:
    """Applies desktop theme/font settings and cleans stray popups."""
    # Kill any lingering zenity popups from previous runs
    os.system("pkill -9 zenity >/dev/null 2>&1 || true")

    if ctx.level in ("mild", "hostile"):
        # Apply GTK font or theme via xfconf if available
        os.system(
            f"xfconf-query -c xsettings -p /Net/ThemeName -s '{ctx.theme}' >/dev/null 2>&1 || true"
        )
        os.system(
            f"xfconf-query -c xsettings -p /Gtk/FontName -s 'Sans {ctx.font_size}' >/dev/null 2>&1 || true"
        )


def apply_window_geometry(window_search_pattern: str, ctx: PerturbationContext) -> bool:
    """Uses wmctrl to resize and reposition the application window to perturbed coordinates."""
    if ctx.level == "none":
        return True
    time.sleep(0.3)
    cmd = (
        f"wmctrl -r '{window_search_pattern}' -e 0,{ctx.window_x},{ctx.window_y},{ctx.window_w},{ctx.window_h} "
        ">/dev/null 2>&1"
    )
    res = os.system(cmd)
    return res == 0


def maybe_spawn_popup(ctx: PerturbationContext) -> None:
    """Spawns an asynchronous zenity popup dialog if enabled by perturbation."""
    if not ctx.popup_enabled:
        return
    # Background zenity modal dialog with a standard OK or Close button
    cmd = (
        f"sleep {ctx.popup_delay} && "
        "zenity --warning --title='System Notice' "
        "--text='Background desktop indexing is active. Click OK to dismiss.' "
        "--timeout=20 >/dev/null 2>&1 &"
    )
    os.system(cmd)

