"""
test_policy.py — Unit tests for safety policy decisions and guard assertions.
"""

from agent.safety.policy import PolicyDecision, check_action
from agent.safety.guards import StuckDetector, StepCap


def test_policy_block_dangerous_commands():
    # rm -rf must be blocked
    act = {"action": "type", "text": "rm -rf /root/data", "thought": "cleanup"}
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


def test_policy_confirm_sensitive_actions():
    # rm file must require confirm
    act = {"action": "type", "text": "rm /root/file.txt"}
    decision, reason = check_action(act)
    assert decision == PolicyDecision.CONFIRM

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


def test_stuck_detector_halts_on_frozen_screen():
    detector = StuckDetector(threshold_steps=3)
    # 1x1 black pixel image bytes (simulating static screen)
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
    # Build two 640x400 frames differing only by a central small dialog box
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
    # Frame 1 appeared only 3 times consecutively, so not stuck yet!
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
