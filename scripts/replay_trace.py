#!/usr/bin/env python3
"""
scripts/replay_trace.py — Fallback slideshow replay for saved agent traces (screenshots + JSON).

Usage:
  python3 scripts/replay_trace.py [trace_dir] [--delay 1.2] [--no-browser]
"""

import argparse
import html
import json
import os
import sys
import time
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent


def find_latest_trace_dir(root_dir: Path = REPO_ROOT) -> Optional[Path]:
    """Finds a saved trace directory containing step_*.png and step_*.json."""
    traces_root = root_dir / "traces"
    if not traces_root.exists():
        return None
    candidates = sorted(
        (d for d in traces_root.iterdir() if d.is_dir() and list(d.glob("step_*.png")) and list(d.glob("step_*.json"))),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def _build_slideshow_html(trace_dir: Path, frames: List[Dict[str, Any]], audit: Dict[str, Any]) -> str:
    slides_data = []
    for f in frames:
        img_name = f["som_png"] if f.get("som_png") else f["png"]
        slides_data.append(
            {
                "step": f["step"],
                "action": f["action"],
                "thought": f["thought"],
                "policy": f["policy_decision"],
                "img": img_name or "",
                "raw_img": f["png"] or "",
                "json_pretty": json.dumps(f["raw"], indent=2),
            }
        )
    data_json = json.dumps(slides_data)
    audit_json = html.escape(json.dumps(audit, indent=2)) if audit else "{}"
    title = html.escape(trace_dir.name)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Trace Slideshow Replay — {title}</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 0; background: #111827; color: #f3f4f6; display: flex; flex-direction: column; height: 100vh; }}
  header {{ padding: 12px 20px; background: #1f2937; display: flex; align-items: center; gap: 12px; border-bottom: 1px solid #374151; }}
  button {{ background: #2563eb; color: #fff; border: none; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-weight: 600; }}
  button:hover {{ background: #1d4ed8; }}
  main {{ display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; padding: 16px; flex: 1; overflow: hidden; }}
  .stage {{ background: #030712; border-radius: 8px; display: flex; align-items: center; justify-content: center; overflow: hidden; border: 1px solid #374151; }}
  .stage img {{ max-width: 100%; max-height: 100%; object-fit: contain; }}
  .meta {{ background: #1f2937; border-radius: 8px; padding: 14px; overflow-y: auto; border: 1px solid #374151; }}
  pre {{ background: #030712; padding: 10px; border-radius: 6px; overflow-x: auto; font-size: 12px; }}
</style>
</head>
<body>
<header>
  <strong>Fallback Trace Slideshow: {title}</strong>
  <button onclick="prev()">Prev</button>
  <button onclick="togglePlay()" id="playBtn">Pause</button>
  <button onclick="next()">Next</button>
  <span id="counter"></span>
</header>
<main>
  <div class="stage"><img id="frameImg" alt="step screenshot"></div>
  <div class="meta">
    <h3 id="stepTitle"></h3>
    <p id="stepThought"></p>
    <pre id="stepJson"></pre>
    <h4>Perturbation Audit</h4>
    <pre>{audit_json}</pre>
  </div>
</main>
<script>
const SLIDES = {data_json};
let idx = 0, playing = true;
function render() {{
  if (!SLIDES.length) return;
  const s = SLIDES[idx];
  document.getElementById('counter').textContent = `Step ${{idx+1}} / ${{SLIDES.length}} (step_${{s.step}})`;
  document.getElementById('frameImg').src = s.img || s.raw_img;
  document.getElementById('stepTitle').textContent = `Step ${{s.step}}: ${{s.action}} [${{s.policy}}]`;
  document.getElementById('stepThought').textContent = s.thought || '';
  document.getElementById('stepJson').textContent = s.json_pretty;
}}
function next() {{ idx = (idx + 1) % SLIDES.length; render(); }}
function prev() {{ idx = (idx - 1 + SLIDES.length) % SLIDES.length; render(); }}
function togglePlay() {{
  playing = !playing;
  document.getElementById('playBtn').textContent = playing ? 'Pause' : 'Play';
}}
render();
setInterval(() => {{ if (playing) next(); }}, 1500);
</script>
</body>
</html>
"""


def replay_trace_directory(
    trace_dir: Path,
    delay: float = 1.2,
    output_html: Optional[Path] = None,
    quiet: bool = False,
) -> List[Dict[str, Any]]:
    """Reads step_<n>.json & step_<n>.png sequentially, writes slideshow HTML, and plays frames."""
    step_files = sorted(
        trace_dir.glob("step_*.json"),
        key=lambda p: int(p.stem.split("_")[1]) if p.stem.split("_")[1].isdigit() else 0,
    )
    audit_path = trace_dir / "perturbation_audit.json"
    audit_data = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}

    frames: List[Dict[str, Any]] = []
    for sf in step_files:
        raw = json.loads(sf.read_text(encoding="utf-8", errors="ignore"))
        n = int(raw.get("step") or sf.stem.split("_")[1])
        png = trace_dir / f"step_{n}.png"
        som = trace_dir / f"step_{n}_som.png"
        frames.append(
            {
                "step": n,
                "action": str(raw.get("action", "")),
                "thought": str(raw.get("thought", "")),
                "policy_decision": str(raw.get("policy_decision", "ALLOW")),
                "png": png.name if png.exists() else "",
                "som_png": som.name if som.exists() else "",
                "raw": raw,
            }
        )

    html_target = output_html or (trace_dir / "replay_slideshow.html")
    html_target.write_text(_build_slideshow_html(trace_dir, frames, audit_data), encoding="utf-8")

    if not quiet:
        print(f"=== Trace Slideshow Replay: {trace_dir} ({len(frames)} steps) ===")
        if audit_data:
            print(
                f"Perturbation: level={audit_data.get('level')} seed={audit_data.get('seed')} "
                f"window_moved={audit_data.get('window_moved')} "
                f"popup_spawned={audit_data.get('popup_spawned')} "
                f"popup_dismissed={audit_data.get('popup_dismissed_count')}"
            )
        for i, fr in enumerate(frames, 1):
            img_label = fr["som_png"] or fr["png"] or "no-image"
            print(f"[{i}/{len(frames)}] step_{fr['step']} | {fr['action']} [{fr['policy_decision']}] | {img_label}")
            print(f"    thought: {fr['thought']}")
            if delay > 0 and i < len(frames):
                time.sleep(delay)
        print(f"[Replay] Slideshow HTML saved: {html_target}")

    return frames


def main() -> int:
    parser = argparse.ArgumentParser(description="Fallback slideshow replay of a saved agent trace.")
    parser.add_argument("trace_dir", nargs="?", default="", help="Path to traces/run_* directory")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds per slide in terminal playback")
    parser.add_argument("--no-browser", action="store_true", help="Do not attempt to open slideshow HTML in browser")
    args = parser.parse_args()

    tdir = Path(args.trace_dir) if args.trace_dir else find_latest_trace_dir(REPO_ROOT)
    if tdir is None or not tdir.exists():
        print(
            "[Replay] No trace directory found under traces/. "
            "Run 'bash scripts/demo.sh' once or pass a trace path: bash scripts/demo_replay.sh traces/<run_id>",
            file=sys.stderr,
        )
        return 1

    out_html = tdir / "replay_slideshow.html"
    replay_trace_directory(tdir, delay=args.delay, output_html=out_html, quiet=False)
    if not args.no_browser and os.environ.get("DISPLAY"):
        try:
            webbrowser.open(out_html.resolve().as_uri())
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
