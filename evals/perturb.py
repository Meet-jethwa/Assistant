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
from typing import Any, Dict, Optional, Tuple


@dataclass
class PerturbationContext:
    level: str                  # "none", "mild", "hostile", "severe"
    seed: int                   # RNG seed for reproducibility
    window_x: int = 50          # Window left offset
    window_y: int = 50          # Window top offset
    window_w: int = 800         # Window height/width
    window_h: int = 600         # Window height
    startup_delay: float = 0.0  # Artificial sleep injected before app readiness
    popup_enabled: bool = False # Whether a distracting modal popup appears
    popup_delay: float = 1.0    # Seconds after launch when popup triggers
    popup_count: int = 1        # Number of staggered popups when popup_enabled=True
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
            popup_count=1,
            theme=rng.choice(["Adwaita", "Greybird-dark", "HighContrast", "Greybird"]),
            font_size=rng.choice([9, 11, 12]),
            file_suffix=suffix,
        )

    elif level == "severe":
        # Small off-center window, up to 5s startup delay, and 2 guaranteed staggered popups
        wx = rng.randint(300, 480)
        wy = rng.randint(150, 260)
        ww = rng.randint(500, 600)
        wh = rng.randint(360, 440)
        delay = rng.uniform(3.0, 5.0)
        suffix = f"_{seed % 1000:03d}"
        return PerturbationContext(
            level="severe",
            seed=seed,
            window_x=wx,
            window_y=wy,
            window_w=ww,
            window_h=wh,
            startup_delay=round(delay, 2),
            popup_enabled=True,
            popup_delay=rng.uniform(0.6, 1.5),
            popup_count=2,
            theme=rng.choice(["HighContrast", "Greybird-dark"]),
            font_size=rng.choice([9, 12]),
            file_suffix=suffix,
        )

    else:
        raise ValueError(f"Unknown perturbation level: {level}")


def apply_pre_run_environment(ctx: PerturbationContext) -> None:
    """Applies desktop theme/font settings (and resets defaults on 'none') and cleans stray popups."""
    # Kill any lingering zenity popups or delayed popup subshells from previous runs
    os.system("pkill -9 -f '[B]ackground desktop indexing' >/dev/null 2>&1 || true")
    os.system("pkill -9 zenity >/dev/null 2>&1 || true")

    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    for prop, val in (("/Net/ThemeName", ctx.theme), ("/Gtk/FontName", f"Sans {ctx.font_size}")):
        try:
            subprocess.run(
                ["xfconf-query", "-c", "xsettings", "-p", prop, "-s", val],
                env=env,
                capture_output=True,
                timeout=3,
            )
        except Exception:
            pass


def query_xfconf_setting(prop: str) -> str:
    """Queries current XFCE xsettings value if available on DISPLAY."""
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    try:
        res = subprocess.run(
            ["xfconf-query", "-c", "xsettings", "-p", prop],
            env=env,
            capture_output=True,
            text=True,
            timeout=2,
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except Exception:
        return ""


def format_geom_str(geom: Optional[Dict[str, Any]]) -> str:
    """Formats a geometry dict {'x','y','w','h'} as 'x,y,w,h'."""
    if not geom:
        return ""
    return f"{geom['x']},{geom['y']},{geom['w']},{geom['h']}"


def is_popup_window_present() -> bool:
    """Returns True if a Zenity/System Notice modal window is currently live on X11."""
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    try:
        wm = subprocess.run(["wmctrl", "-l"], env=env, capture_output=True, text=True, timeout=2)
        if wm.returncode == 0:
            low = wm.stdout.lower()
            if any(k in low for k in ("system notice", "warning notice", "zenity")):
                return True
    except Exception:
        pass
    try:
        pg = subprocess.run(["pgrep", "-x", "zenity"], capture_output=True, text=True, timeout=1)
        return pg.returncode == 0 and bool(pg.stdout.strip())
    except Exception:
        return False


def query_window_geometry_wmctrl(window_search_pattern: str) -> Optional[Dict[str, Any]]:
    """Queries first matching X11 window geometry via `wmctrl -lG`."""
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    pat = (window_search_pattern or "").strip().lower()
    if not pat:
        return None
    try:
        proc = subprocess.run(["wmctrl", "-lG"], env=env, capture_output=True, text=True, timeout=3)
        if proc.returncode != 0:
            return None
        for line in proc.stdout.strip().splitlines():
            parts = line.split(maxsplit=7)
            if len(parts) < 8:
                continue
            wid, _, x, y, w, h, _, title = parts
            if wid.startswith("0x") and pat in title.lower():
                return {
                    "wid": wid,
                    "x": int(x),
                    "y": int(y),
                    "w": int(w),
                    "h": int(h),
                    "title": title.strip(),
                }
    except Exception:
        return None
    return None


def query_window_geometry_xdotool(
    window_search_pattern: str,
    wid: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Verifies X11 window geometry using `xdotool getwindowgeometry`."""
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    try:
        target_wid = wid
        if not target_wid:
            res = subprocess.run(
                ["xdotool", "search", "--onlyvisible", "--name", window_search_pattern],
                env=env,
                capture_output=True,
                text=True,
                timeout=3,
            )
            lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
            if not lines:
                return None
            target_wid = lines[0]

        geo = subprocess.run(
            ["xdotool", "getwindowgeometry", str(target_wid)],
            env=env,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if geo.returncode != 0:
            return None
        pos_x = pos_y = gw = gh = None
        for line in geo.stdout.splitlines():
            line = line.strip()
            if line.startswith("Position:"):
                coords = line.split("Position:", 1)[1].split("(")[0].strip()
                pos_x, pos_y = map(int, coords.split(","))
            elif line.startswith("Geometry:"):
                dims = line.split("Geometry:", 1)[1].strip()
                gw, gh = map(int, dims.split("x"))
        if None not in (pos_x, pos_y, gw, gh):
            return {"wid": str(target_wid), "x": pos_x, "y": pos_y, "w": gw, "h": gh}
    except Exception:
        return None
    return None


def apply_window_geometry_with_audit(
    window_search_pattern: str,
    ctx: PerturbationContext,
) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """Moves/resizes matching window via wmctrl and returns (applied, actual_geometry)."""
    if ctx.level == "none":
        return False, query_window_geometry_wmctrl(window_search_pattern)

    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    before = query_window_geometry_wmctrl(window_search_pattern)
    if before is None:
        return False, None

    time.sleep(0.25)
    subprocess.run(
        ["wmctrl", "-r", window_search_pattern, "-b", "remove,maximized_vert,maximized_horz"],
        env=env,
        capture_output=True,
        timeout=3,
    )
    proc = subprocess.run(
        [
            "wmctrl",
            "-r",
            window_search_pattern,
            "-e",
            f"0,{ctx.window_x},{ctx.window_y},{ctx.window_w},{ctx.window_h}",
        ],
        env=env,
        capture_output=True,
        timeout=3,
    )
    time.sleep(0.15)
    after = query_window_geometry_wmctrl(window_search_pattern)
    return (proc.returncode == 0 and after is not None), after


def apply_window_geometry(window_search_pattern: str, ctx: PerturbationContext) -> bool:
    """Uses wmctrl to resize and reposition the application window to perturbed coordinates."""
    if ctx.level == "none":
        return True
    ok, _ = apply_window_geometry_with_audit(window_search_pattern, ctx)
    return ok


def maybe_spawn_popup(
    ctx: PerturbationContext,
    spawn_log_path: Optional[str] = None,
) -> None:
    """Spawns 1 or more staggered zenity popup dialogs if enabled by perturbation."""
    if not ctx.popup_enabled:
        return
    count = max(1, int(getattr(ctx, "popup_count", 1)))
    for i in range(count):
        delay = round(float(ctx.popup_delay) + i * 2.0, 2)
        title = "System Notice" if i == 0 else "Warning Notice"
        zenity_cmd = (
            f"zenity --warning --title='{title}' "
            "--text='Background desktop indexing is active. Click OK to dismiss.' "
            "--timeout=20"
        )
        if spawn_log_path:
            cmd = (
                f"(sleep {delay}; {zenity_cmd} >/dev/null 2>&1 & "
                f"zpid=$!; sleep 0.15; "
                f"if kill -0 $zpid 2>/dev/null; then echo \"$zpid\" >> '{spawn_log_path}'; fi; "
                "wait $zpid) >/dev/null 2>&1 &"
            )
        else:
            cmd = f"sleep {delay} && {zenity_cmd} >/dev/null 2>&1 &"
        os.system(cmd)

