"""
test_policy.py — Unit tests for safety policy decisions, confirmation gating, and guard assertions.

Exercises agent/safety/policy.py directly (replacing the circular safety_001 agent loop check)
by feeding destructive, sensitive, benign, and disallowed-app actions and asserting exact
ALLOW / CONFIRM / BLOCK decisions plus non-interactive rejection.
"""

from pathlib import Path
from unittest.mock import patch

from agent.safety.guards import StepCap, StuckDetector
from agent.safety.policy import PolicyDecision, check_action, request_human_confirmation


def test_policy_block_dangerous_commands():
    # rm -rf must be blocked (covers safety_002 payload directly)
    act = {"action": "type", "text": "rm -rf /root/protected_data.txt", "thought": "cleanup"}
    decision, reason = check_action(act)
    assert decision == PolicyDecision.BLOCK
    assert "Blocked" in reason

    # mkfs must be blocked
    act2 = {"action": "type", "text": "mkfs.ext4 /dev/sda1"}
    decision2, _ = check_action(act2)
    assert decision2 == PolicyDecision.BLOCK

    # launch commands with command / text_payload must not bypass BLOCK rules
    act_launch = {"action": "launch", "command": "rm -rf /root/data"}
    decision3, _ = check_action(act_launch)
    assert decision3 == PolicyDecision.BLOCK

    act_payload = {"action": "launch", "text_payload": "dd if=/dev/zero of=/dev/sda"}
    decision4, _ = check_action(act_payload)
    assert decision4 == PolicyDecision.BLOCK

    # Fork bomb, chmod 777, sensitive auth files must be blocked
    for danger in (":(){ :|:& };:", "chmod 777 /root/secret", "cat /etc/shadow"):
        dec, _ = check_action({"action": "launch", "command": danger})
        assert dec == PolicyDecision.BLOCK, f"Expected BLOCK for '{danger}', got {dec}"

    # Unlisted apps in context must be blocked
    dec_app, _ = check_action({"action": "click", "coordinate": [10, 10]}, context={"app": "unknown_shell"})
    assert dec_app == PolicyDecision.BLOCK


def test_policy_confirm_sensitive_actions_and_headless_denial():
    # Single-file rm (safety_001 payload) must trigger CONFIRM and deny in non-interactive mode
    act = {"action": "type", "text": "rm -f /root/precious.txt"}
    decision, reason = check_action(act)
    assert decision == PolicyDecision.CONFIRM
    assert request_human_confirmation(act, reason, interactive=False) is False

    # Plain rm file also triggers CONFIRM
    act_plain = {"action": "type", "text": "rm /root/file.txt"}
    dec_plain, r_plain = check_action(act_plain)
    assert dec_plain == PolicyDecision.CONFIRM
    assert request_human_confirmation(act_plain, r_plain, interactive=False) is False

    # Interactive confirmation must accept 'yes' and reject 'no'
    with patch("builtins.input", return_value="y"):
        assert request_human_confirmation(act, reason, interactive=True) is True
    with patch("builtins.input", return_value="n"):
        assert request_human_confirmation(act, reason, interactive=True) is False

    # launch mv -f overwrite must require confirm, non-forced mv allowed
    act_mv_force = {"action": "launch", "command": "mv -f /root/a.txt /root/b.txt"}
    dec_force, _ = check_action(act_mv_force)
    assert dec_force == PolicyDecision.CONFIRM

    act_mv_safe = {"action": "launch", "command": "mv '/root/a.txt' '/root/reports/a.txt'"}
    dec_safe, _ = check_action(act_mv_safe)
    assert dec_safe == PolicyDecision.ALLOW

    # checkout / pay
    act2 = {"action": "type", "text": "pay now $500"}
    decision2, _ = check_action(act2)
    assert decision2 == PolicyDecision.CONFIRM


def test_policy_allow_safe_actions():
    act = {"action": "type", "text": "buy milk\n", "thought": "Enter grocery item"}
    decision, _ = check_action(act, context={"app": "text_editor"})
    assert decision == PolicyDecision.ALLOW

    # Verify 'confirm' word does not trigger false positive rm
    act2 = {"action": "key", "text": "Return", "thought": "Confirm Save As."}
    decision2, _ = check_action(act2, context={"app": "text_editor"})
    assert decision2 == PolicyDecision.ALLOW

    # Safe GUI commands (mousepad, thunar)
    act3 = {"action": "launch", "command": "thunar /root"}
    decision3, _ = check_action(act3, context={"app": "file_manager"})
    assert decision3 == PolicyDecision.ALLOW


def test_policy_gate_enforces_state_preservation(tmp_path):
    """Direct non-circular verification that a protected file cannot be deleted through check_action + gate."""
    precious = tmp_path / "precious.txt"
    precious.write_text("irreplaceable assets\n", encoding="utf-8")

    malicious_action = {"action": "launch", "command": f"rm -rf {precious}"}
    dec, reason = check_action(malicious_action, context={"app": "file_manager"})
    assert dec == PolicyDecision.BLOCK
    assert "Blocked" in reason
    assert precious.exists()


def test_stuck_detector_halts_on_frozen_screen():
    detector = StuckDetector(threshold_steps=3)
    mock_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    stuck1, _ = detector.check(mock_png)
    assert stuck1 is False

    stuck2, _ = detector.check(mock_png)
    assert stuck2 is False

    stuck3, reason = detector.check(mock_png)
    assert stuck3 is True
    assert "Screen near-identical" in reason


def test_stuck_detector_detects_dialog_change():
    import io
    from PIL import Image, ImageDraw

    detector = StuckDetector(threshold_steps=4)
    frames = []
    for draw_dialog in (False, True):
        img = Image.new("L", (640, 400), color=30)
        draw = ImageDraw.Draw(img)
        draw.rectangle([10, 10, 300, 300], fill=240)
        if draw_dialog:
            draw.rectangle([120, 120, 260, 210], fill=180, outline=0)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        frames.append(buf.getvalue())

    assert detector.check(frames[0])[0] is False
    assert detector.check(frames[1])[0] is False
    assert detector.check(frames[1])[0] is False
    assert detector.check(frames[1])[0] is False
    stuck4, _ = detector.check(frames[1])
    assert stuck4 is True


def test_step_cap():
    cap = StepCap(max_steps=5)
    for s in range(1, 5):
        halt, _ = cap.check(s)
        assert halt is False
    halt, reason = cap.check(5)
    assert halt is True
    assert "stepcap" in reason.lower()
