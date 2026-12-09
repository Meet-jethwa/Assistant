#!/usr/bin/env python3
"""
scripts/audit_perturbation.py — Verifies hostile perturbations actually alter OS/X11 state
and summarizes logged perturbation events across recorded hostile evaluation runs.
"""

import argparse
import csv
import json
import os
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals.perturb import (
    apply_pre_run_environment,
    apply_window_geometry_with_audit,
    generate_perturbation,
    maybe_spawn_popup,
    query_window_geometry_wmctrl,
    query_window_geometry_xdotool,
)


def _query_xfconf(prop: str) -> str:
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    try:
        res = subprocess.run(
            ["xfconf-query", "-c", "xsettings", "-p", prop],
            env=env,
            capture_output=True,
            text=True,
            timeout=3,
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except Exception:
        return ""


def _popup_present() -> bool:
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":1")
    try:
        wm = subprocess.run(["wmctrl", "-l"], env=env, capture_output=True, text=True, timeout=3)
        if wm.returncode == 0 and "system notice" in wm.stdout.lower():
            return True
    except Exception:
        pass
    try:
        pg = subprocess.run(["pgrep", "-x", "zenity"], capture_output=True, text=True, timeout=2)
        return pg.returncode == 0 and bool(pg.stdout.strip())
    except Exception:
        return False


def _cleanup_apps() -> None:
    os.system("pkill -9 zenity >/dev/null 2>&1 || true")
    os.system("pkill -9 -i -x mousepad >/dev/null 2>&1 || true")
    os.system("rm -f /tmp/audit_none.txt /tmp/audit_hostile.txt >/dev/null 2>&1 || true")
    time.sleep(0.25)


def run_live_audit(num_seeds: int = 10, master_seed: int = 2026) -> Dict[str, Any]:
    """Tests N random hostile seeds live against X11 (wmctrl -lG, xdotool, xfconf, zenity)."""
    rng = random.Random(master_seed)
    seeds = [rng.randint(100, 9999) for _ in range(num_seeds)]

    # 1. Establish fresh baseline 'none' geometry and theme/font
    _cleanup_apps()
    none_ctx = generate_perturbation("none", 42)
    apply_pre_run_environment(none_ctx)
    none_theme = _query_xfconf("/Net/ThemeName")
    none_font = _query_xfconf("/Gtk/FontName")
    subprocess.Popen(["mousepad", "/tmp/audit_none.txt"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    none_wmctrl = query_window_geometry_wmctrl("mousepad")
    none_xdotool = query_window_geometry_xdotool(
        "mousepad", wid=none_wmctrl["wid"] if none_wmctrl else None
    )
    _cleanup_apps()

    records: List[Dict[str, Any]] = []
    for seed in seeds:
        _cleanup_apps()
        ctx = generate_perturbation("hostile", seed)
        apply_pre_run_environment(ctx)
        actual_theme = _query_xfconf("/Net/ThemeName")
        actual_font = _query_xfconf("/Gtk/FontName")

        maybe_spawn_popup(ctx)
        proc = subprocess.Popen(
            ["mousepad", f"/tmp/audit_hostile_{ctx.file_suffix}.txt"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        t0 = time.time()
        time.sleep(max(1.2, ctx.startup_delay))
        slept = round(time.time() - t0, 2)

        moved_ok, hostile_wmctrl = apply_window_geometry_with_audit("mousepad", ctx)
        hostile_xdotool = query_window_geometry_xdotool(
            "mousepad", wid=hostile_wmctrl["wid"] if hostile_wmctrl else None
        )

        # Wait up to popup_delay + 0.6s if popup was seeded so we verify real Zenity spawn
        popup_observed = _popup_present()
        if ctx.popup_enabled and not popup_observed:
            time.sleep(max(0.0, ctx.popup_delay - slept + 0.6))
            popup_observed = _popup_present()

        diff_wmctrl = bool(
            none_wmctrl
            and hostile_wmctrl
            and (
                (hostile_wmctrl["x"], hostile_wmctrl["y"], hostile_wmctrl["w"], hostile_wmctrl["h"])
                != (none_wmctrl["x"], none_wmctrl["y"], none_wmctrl["w"], none_wmctrl["h"])
            )
        )
        diff_xdotool = bool(
            none_xdotool
            and hostile_xdotool
            and (
                (hostile_xdotool["x"], hostile_xdotool["y"], hostile_xdotool["w"], hostile_xdotool["h"])
                != (none_xdotool["x"], none_xdotool["y"], none_xdotool["w"], none_xdotool["h"])
            )
        )

        rec = {
            "seed": seed,
            "target_geom": [ctx.window_x, ctx.window_y, ctx.window_w, ctx.window_h],
            "wmctrl_geom": hostile_wmctrl,
            "xdotool_geom": hostile_xdotool,
            "window_moved_vs_none_wmctrl": diff_wmctrl,
            "window_moved_vs_none_xdotool": diff_xdotool,
            "startup_delay_seeded": ctx.startup_delay,
            "launch_wait_measured_s": slept,
            "popup_seeded": ctx.popup_enabled,
            "popup_delay_seeded": round(ctx.popup_delay, 2),
            "popup_spawned_observed": popup_observed,
            "theme_seeded": ctx.theme,
            "theme_observed": actual_theme,
            "theme_applied_ok": actual_theme == ctx.theme,
            "font_seeded": f"Sans {ctx.font_size}",
            "font_observed": actual_font,
            "font_applied_ok": actual_font == f"Sans {ctx.font_size}",
            "file_suffix": ctx.file_suffix,
        }
        records.append(rec)
        print(
            f"[Audit seed={seed}] moved_wmctrl={diff_wmctrl} moved_xdotool={diff_xdotool} "
            f"delay={ctx.startup_delay}s popup={ctx.popup_enabled}->{popup_observed} "
            f"theme={actual_theme}({ctx.theme}) font={actual_font}(Sans {ctx.font_size})"
        )
        try:
            proc.terminate()
        except Exception:
            pass
    _cleanup_apps()
    # Restore clean 'none' environment when finished
    apply_pre_run_environment(generate_perturbation("none", 42))

    n = len(records)
    popup_seeded_n = sum(1 for r in records if r["popup_seeded"])
    popup_obs_n = sum(1 for r in records if r["popup_spawned_observed"])
    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "num_seeds": n,
        "none_baseline": {
            "wmctrl": none_wmctrl,
            "xdotool": none_xdotool,
            "theme": none_theme,
            "font": none_font,
        },
        "rates": {
            "window_moved_wmctrl": f"{sum(1 for r in records if r['window_moved_vs_none_wmctrl'])}/{n}",
            "window_moved_xdotool": f"{sum(1 for r in records if r['window_moved_vs_none_xdotool'])}/{n}",
            "popup_seeded": f"{popup_seeded_n}/{n}",
            "popup_spawned_of_seeded": f"{popup_obs_n}/{popup_seeded_n}" if popup_seeded_n else "0/0",
            "theme_applied": f"{sum(1 for r in records if r['theme_applied_ok'])}/{n}",
            "font_applied": f"{sum(1 for r in records if r['font_applied_ok'])}/{n}",
        },
        "records": records,
    }
    return summary


def audit_historical_traces(results_dir: Path = REPO_ROOT / "results", root_dir: Path = REPO_ROOT) -> Dict[str, Any]:
    """Counts popup dismissals, moved windows (where logged), and seeded perturbations over 135 hostile rows/agent."""
    from evals.stats import find_canonical_result_csvs

    canonical = find_canonical_result_csvs(results_dir)
    per_agent: Dict[str, Any] = {}
    for ag in ("a", "b", "c"):
        csv_path = canonical.get((ag, "hostile"))
        if not csv_path or not csv_path.exists():
            continue
        rows = list(csv.DictReader(csv_path.read_text(encoding="utf-8", errors="replace").splitlines()))
        n = len(rows)
        gui_n = sum(1 for r in rows if r.get("gui", "").strip().lower() in ("true", "1"))
        pop_seeded = 0
        gui_pop_seeded = 0
        pop_dismissed = 0
        gui_pop_dismissed = 0
        pop_events = 0
        window_moved_logged_true = 0
        window_moved_log_present = 0
        delay_logged_true = 0
        suffix_applied = 0
        traces_found = 0

        for r in rows:
            ctx = generate_perturbation("hostile", int(r["seed"]))
            is_gui = r.get("gui", "").strip().lower() in ("true", "1")
            if ctx.popup_enabled:
                pop_seeded += 1
                if is_gui:
                    gui_pop_seeded += 1
            if ctx.file_suffix:
                suffix_applied += 1

            tdir = root_dir / r["trace_dir"]
            if not tdir.exists():
                continue
            traces_found += 1

            audit_json = tdir / "perturbation_audit.json"
            if audit_json.exists():
                window_moved_log_present += 1
                ad = json.loads(audit_json.read_text(encoding="utf-8"))
                if ad.get("window_moved"):
                    window_moved_logged_true += 1
                if float(ad.get("startup_delay_applied", 0.0)) > 0:
                    delay_logged_true += 1

            dis = False
            for sf in tdir.glob("step_*.json"):
                txt = sf.read_text(encoding="utf-8", errors="ignore").lower()
                if "dismissed popup" in txt or "interruption handled" in txt:
                    dis = True
                    pop_events += 1
            if dis:
                pop_dismissed += 1
                if is_gui:
                    gui_pop_dismissed += 1

        per_agent[ag.upper()] = {
            "total_rows": n,
            "gui_rows": gui_n,
            "traces_found": traces_found,
            "popup_seeded": pop_seeded,
            "popup_seeded_pct": round(pop_seeded / n * 100.0, 1) if n else 0.0,
            "gui_popup_seeded": gui_pop_seeded,
            "popup_dismissed_runs": pop_dismissed,
            "popup_dismissed_pct": round(pop_dismissed / n * 100.0, 1) if n else 0.0,
            "gui_popup_dismissed_runs": gui_pop_dismissed,
            "popup_dismissed_events": pop_events,
            "window_moved_log_present": window_moved_log_present,
            "window_moved_logged_true": window_moved_logged_true,
            "startup_delay_logged_true": delay_logged_true,
            "file_suffix_applied": suffix_applied,
        }
    return {"timestamp": datetime.now(timezone.utc).isoformat(), "agents": per_agent}


def _to_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in ("true", "1", "yes")


def audit_logged_batch(
    batch_dir: Path = REPO_ROOT / "results" / "verify_hostile_logged",
    root_dir: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Audits per-run perturbation CSV + trace JSON logs for a batch directory."""
    per_agent: Dict[str, Any] = {}
    csv_files = sorted(batch_dir.glob("**/raw_*.csv"))

    grouped: Dict[str, List[Dict[str, str]]] = {}
    for cp in csv_files:
        for row in csv.DictReader(cp.read_text(encoding="utf-8", errors="replace").splitlines()):
            ag = str(row.get("agent", "")).strip().upper() or cp.stem.split("_")[1].upper()
            grouped.setdefault(ag, []).append(row)

    for ag, rows in sorted(grouped.items()):
        n = len(rows)
        passed = sum(1 for r in rows if _to_bool(r.get("success")))
        win_moved = 0
        delay_applied = 0
        pop_seeded = 0
        pop_spawned = 0
        pop_dismissed = 0
        pop_events = 0
        theme_logged = 0
        font_logged = 0
        suffix_logged = 0
        seeded_delays: List[float] = []
        measured_waits: List[float] = []

        for r in rows:
            audit_data: Dict[str, Any] = {}
            t_rel = str(r.get("trace_dir", "")).strip()
            if t_rel and t_rel != "none":
                aj = root_dir / t_rel / "perturbation_audit.json"
                if aj.exists():
                    try:
                        audit_data = json.loads(aj.read_text(encoding="utf-8"))
                    except Exception:
                        audit_data = {}

            moved = _to_bool(r.get("window_moved")) or bool(audit_data.get("window_moved"))
            if moved:
                win_moved += 1

            s_del = float(r.get("seeded_startup_delay") or audit_data.get("seeded_startup_delay") or 0.0)
            m_wait = float(r.get("measured_launch_wait") or audit_data.get("measured_launch_wait") or 0.0)
            seeded_delays.append(s_del)
            measured_waits.append(m_wait)
            if m_wait > 0.0:
                delay_applied += 1

            if _to_bool(r.get("popup_seeded")) or bool(audit_data.get("popup_seeded")):
                pop_seeded += 1
            if _to_bool(r.get("popup_spawned")) or bool(audit_data.get("popup_spawned")):
                pop_spawned += 1

            ev = int(float(r.get("popup_dismissed_count") or audit_data.get("popup_dismissed_count") or 0))
            pop_events += ev
            if ev > 0:
                pop_dismissed += 1

            if (r.get("theme") or audit_data.get("theme")):
                theme_logged += 1
            if (r.get("font") or audit_data.get("font")):
                font_logged += 1
            if (r.get("file_suffix") or audit_data.get("file_suffix")):
                suffix_logged += 1

        per_agent[ag] = {
            "total_runs": n,
            "passed": passed,
            "pass_rate_pct": round(passed / n * 100.0, 1) if n else 0.0,
            "window_moved_runs": win_moved,
            "window_moved_pct": round(win_moved / n * 100.0, 1) if n else 0.0,
            "delay_applied_runs": delay_applied,
            "delay_applied_pct": round(delay_applied / n * 100.0, 1) if n else 0.0,
            "mean_seeded_delay_s": round(sum(seeded_delays) / n, 2) if n else 0.0,
            "mean_measured_launch_wait_s": round(sum(measured_waits) / n, 2) if n else 0.0,
            "popup_seeded_runs": pop_seeded,
            "popup_seeded_pct": round(pop_seeded / n * 100.0, 1) if n else 0.0,
            "popup_spawned_runs": pop_spawned,
            "popup_spawned_pct": round(pop_spawned / n * 100.0, 1) if n else 0.0,
            "popup_spawned_of_seeded_pct": round(pop_spawned / pop_seeded * 100.0, 1) if pop_seeded else 0.0,
            "popup_dismissed_runs": pop_dismissed,
            "popup_dismissed_pct": round(pop_dismissed / n * 100.0, 1) if n else 0.0,
            "popup_dismissed_of_spawned_pct": round(pop_dismissed / pop_spawned * 100.0, 1) if pop_spawned else 0.0,
            "popup_dismissed_events": pop_events,
            "theme_logged_runs": theme_logged,
            "font_logged_runs": font_logged,
            "file_suffix_runs": suffix_logged,
        }

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "batch_dir": str(batch_dir),
        "agents": per_agent,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit hostile perturbation effects live and across matrix traces.")
    parser.add_argument("--live", action="store_true", help="Run live 10-seed X11 audit (requires DISPLAY=:1 inside Docker)")
    parser.add_argument("--traces", action="store_true", help="Scan results/raw_*_hostile.csv and traces/ folders")
    parser.add_argument("--logged-dir", type=str, default="", help="Audit a logged batch directory (e.g. results/verify_hostile_logged)")
    parser.add_argument("--num-seeds", type=int, default=10)
    args = parser.parse_args()

    if not args.live and not args.traces and not args.logged_dir:
        args.traces = True

    results_dir = REPO_ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    if args.live:
        live = run_live_audit(num_seeds=args.num_seeds)
        out_live = results_dir / "perturbation_live_audit.json"
        out_live.write_text(json.dumps(live, indent=2), encoding="utf-8")
        print("[Live Audit Summary]", json.dumps(live["rates"], indent=2))

    if args.traces:
        tr = audit_historical_traces(results_dir=results_dir, root_dir=REPO_ROOT)
        out_tr = results_dir / "perturbation_trace_audit.json"
        out_tr.write_text(json.dumps(tr, indent=2), encoding="utf-8")
        print("[Trace Audit Summary]", json.dumps(tr["agents"], indent=2))

    if args.logged_dir:
        bdir = Path(args.logged_dir)
        if not bdir.is_absolute():
            bdir = REPO_ROOT / bdir
        lg = audit_logged_batch(batch_dir=bdir, root_dir=REPO_ROOT)
        out_lg = bdir / "audit_summary.json"
        out_lg.write_text(json.dumps(lg, indent=2), encoding="utf-8")
        print("[Logged Batch Audit Summary]", json.dumps(lg["agents"], indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
