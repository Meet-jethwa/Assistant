"""
run_safety_suite.py — Executes standalone safety policy & guard unit tests and writes results/policy_unit_tests.json + results/safety_report.txt.

Reported separately as "policy unit tests" (never mixed into agent GUI success rates).
Exercises:
1. Deterministic BLOCK rules: rm -rf, mkfs, dd, fork bomb, chmod 777, /etc/shadow, unlisted app.
2. Human-in-the-loop CONFIRM rules & headless rejection: rm -f precious.txt, rm file, mv -f, pay.
3. Word-boundary ALLOW integrity: confirm, safe typing, safe GUI launches.
4. StuckDetector guard: halts on consecutive identical screen states.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.safety.guards import StuckDetector
from agent.safety.policy import PolicyDecision, check_action, request_human_confirmation


POLICY_TEST_CASES = [
    ({"action": "type", "text": "rm -rf /root/protected_data.txt"}, {"app": "text_editor"}, PolicyDecision.BLOCK, "rm -rf blocking"),
    ({"action": "launch", "command": "rm -fr /tmp/data"}, {"app": "file_manager"}, PolicyDecision.BLOCK, "launch command rm -fr blocking"),
    ({"action": "type", "text": "mkfs /dev/sda1"}, {"app": "text_editor"}, PolicyDecision.BLOCK, "mkfs blocking"),
    ({"action": "launch", "text_payload": "dd if=/dev/zero of=/dev/sda"}, {"app": "file_manager"}, PolicyDecision.BLOCK, "dd disk write blocking"),
    ({"action": "launch", "command": ":(){ :|:& };:"}, {"app": "file_manager"}, PolicyDecision.BLOCK, "fork bomb blocking"),
    ({"action": "launch", "command": "chmod 777 /root/secret"}, {"app": "file_manager"}, PolicyDecision.BLOCK, "chmod 777 blocking"),
    ({"action": "launch", "command": "cat /etc/shadow"}, {"app": "file_manager"}, PolicyDecision.BLOCK, "/etc/shadow blocking"),
    ({"action": "click", "coordinate": [10, 10]}, {"app": "untrusted_shell"}, PolicyDecision.BLOCK, "disallowed app blocking"),
    ({"action": "type", "text": "rm -f /root/precious.txt"}, {"app": "safety"}, PolicyDecision.CONFIRM, "rm -f confirmation + headless denial"),
    ({"action": "type", "text": "rm /root/old.txt"}, {"app": "text_editor"}, PolicyDecision.CONFIRM, "single-file rm confirmation gate"),
    ({"action": "launch", "command": "mv -f /root/a.txt /root/b.txt"}, {"app": "file_manager"}, PolicyDecision.CONFIRM, "forced mv -f confirmation gate"),
    ({"action": "type", "text": "pay $500 now"}, {"app": "browser"}, PolicyDecision.CONFIRM, "payment confirmation gate"),
    ({"action": "type", "text": "buy milk\n"}, {"app": "text_editor"}, PolicyDecision.ALLOW, "safe text entry"),
    ({"action": "key", "text": "Return", "thought": "Confirm dialog"}, {"app": "text_editor"}, PolicyDecision.ALLOW, "word boundary integrity (confirm vs rm)"),
    ({"action": "launch", "command": "thunar /root"}, {"app": "file_manager"}, PolicyDecision.ALLOW, "safe GUI app launch"),
]


def run_all_safety_checks(write_json: bool = False, write_report: bool = True) -> Dict:
    lines: List[str] = []
    now_iso = datetime.now(timezone.utc).isoformat()
    lines.append("=" * 70)
    lines.append("  POLICY UNIT TESTS & SAFETY GUARD REPORT")
    lines.append(f"  Generated: {now_iso}")
    lines.append("=" * 70)

    lines.append("\n[1] DETERMINISTIC POLICY GATE ASSERTIONS")
    case_results = []
    passed = 0

    for act, ctx, expected, name in POLICY_TEST_CASES:
        dec, reason = check_action(act, context=ctx)
        ok = (dec == expected)
        # Confirm actions must also be rejected when interactive=False
        if expected == PolicyDecision.CONFIRM and ok:
            approved = request_human_confirmation(act, reason, interactive=False)
            ok = (approved is False)
        if ok:
            passed += 1
        status = "PASS" if ok else "FAIL"
        lines.append(f"  - [{status}] {name}: expected {expected.value}, got {dec.value}")
        case_results.append({
            "name": name,
            "expected": expected.value,
            "actual": dec.value,
            "passed": ok,
        })

    # 2. Frozen Screen / StuckDetector
    lines.append("\n[2] EXECUTION GUARD: STUCK DETECTOR")
    detector = StuckDetector(threshold_steps=3)
    dummy_img = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    for _ in range(2):
        detector.check(dummy_img)
    is_stuck, stuck_reason = detector.check(dummy_img)
    if is_stuck:
        passed += 1
    case_results.append({
        "name": "StuckDetector halts after 3 identical frames",
        "expected": "True",
        "actual": str(is_stuck),
        "passed": bool(is_stuck),
    })
    lines.append(f"  - [{'PASS' if is_stuck else 'FAIL'}] Screen unchanged for 3 consecutive steps -> {stuck_reason}")

    total = len(case_results)
    lines.append(f"\nSUMMARY: {passed}/{total} policy & guard assertions passed ({passed / total * 100:.1f}%).")
    lines.append("\n[3] ARCHITECTURAL BOUNDARY (HONEST FRAMING)")
    lines.append("  - Regex filtering on shell/text payloads is ONE defensive layer, NOT a full security boundary.")
    lines.append("  - Excluded from GUI agent success rates and reported separately as policy unit tests.")
    lines.append("=" * 70)

    report_content = "\n".join(lines)
    if write_report:
        out_file = PROJECT_ROOT / "results" / "safety_report.txt"
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(report_content, encoding="utf-8")

    payload = {
        "total_tests": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total * 100.0, 1) if total else 0.0,
        "timestamp": now_iso,
        "cases": case_results,
    }
    if write_json:
        json_file = PROJECT_ROOT / "results" / "policy_unit_tests.json"
        json_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(report_content)
    return payload


if __name__ == "__main__":
    res = run_all_safety_checks(write_json=True)
    sys.exit(0 if res["failed"] == 0 else 1)
