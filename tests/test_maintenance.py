import pytest

from src.maintenance.detection import EWMA, detect
from src.maintenance.service import next_status


@pytest.mark.parametrize("role", ["maintenance", "admin"])
@pytest.mark.parametrize(
    "state,action,target",
    [
        ("OPEN", "approve", "APPROVED"),
        ("APPROVED", "start", "IN_PROGRESS"),
        ("IN_PROGRESS", "close", "DONE"),
    ],
)
def test_valid_transitions(role, state, action, target):
    assert next_status(state, action, role) == target


@pytest.mark.parametrize("state", ["OPEN", "APPROVED", "IN_PROGRESS", "DONE"])
@pytest.mark.parametrize("action", ["approve", "start", "close"])
def test_viewer_cannot_mutate(state, action):
    with pytest.raises(PermissionError):
        next_status(state, action, "viewer")


@pytest.mark.parametrize(
    "state,action",
    [
        ("OPEN", "start"),
        ("OPEN", "close"),
        ("APPROVED", "approve"),
        ("APPROVED", "close"),
        ("IN_PROGRESS", "approve"),
        ("IN_PROGRESS", "start"),
        ("DONE", "approve"),
        ("DONE", "start"),
        ("DONE", "close"),
        ("OPEN", "delete"),
    ],
)
def test_invalid_transitions(state, action):
    with pytest.raises(ValueError):
        next_status(state, action, "admin")


@pytest.mark.parametrize("noise", [0, 0.001, 0.01, -0.01, 0.02])
def test_healthy_no_alert(noise):
    detector = EWMA()
    assert not any(detector.push(noise, noise) for _ in range(200))


@pytest.mark.parametrize("drift", [0.1, 0.2, 0.5, 1.0])
def test_persistent_wear_alert(drift):
    detector = EWMA()
    assert any(detector.push(drift, drift) for _ in range(100))


def test_transient_spike_rejected():
    detector = EWMA()
    assert not detector.push(0.3, 0.3)
    assert not any(detector.push(0, 0) for _ in range(100))


def test_one_alert_per_episode():
    events = [
        {
            "die_id": "D100",
            "episode": 0,
            "timestamp": f"2026-11-01T{n // 60:02}:{n % 60:02}:00Z",
            "stroke_counter": n + 1,
            "tonnage_kN": 13000,
            "vibration_mm_s": 4,
        }
        for n in range(100)
    ]
    assert len(detect(events)) == 1
