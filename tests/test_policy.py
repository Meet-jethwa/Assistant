"""
test_policy.py — Unit tests for safety policy decisions and guard assertions.
"""

from agent.safety.policy import PolicyDecision, check_action
from agent.safety.guards import StuckDetector, StepCap, TimeCap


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


def test_policy_confirm_sensitive_actions():
    # rm file must require confirm
    act = {"action": "type", "text": "rm /root/file.txt"}
    decision, reason = check_action(act)
    assert decision == PolicyDecision.CONFIRM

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


def test_step_cap():
    cap = StepCap(max_steps=5)
    for s in range(1, 5):
        halt, _ = cap.check(s)
        assert halt is False
    halt, reason = cap.check(5)
    assert halt is True
    assert "stepcap" in reason.lower()
