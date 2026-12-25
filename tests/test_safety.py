import json

import pytest

from static_core.audit import ActivityLog
from static_core.safety import SafetyController


def test_emergency_stop_persists_until_confirmed_resume(tmp_path) -> None:
    flag = tmp_path / "state" / "stop.flag"
    controller = SafetyController(str(flag))
    assert not controller.stopped
    controller.stop()
    assert controller.stopped
    restarted = SafetyController(str(flag))
    assert restarted.stopped
    with pytest.raises(ValueError):
        restarted.resume(confirmed=False)
    restarted.resume(confirmed=True)
    assert not SafetyController(str(flag)).stopped


def test_activity_log_records_metadata_only_and_rotates(tmp_path) -> None:
    log = ActivityLog(str(tmp_path / "activity.jsonl"), max_bytes=150)
    log.record("chat_request")
    log.record("desktop_launch", outcome="blocked")
    lines = log.path.read_text(encoding="utf-8").splitlines()
    assert all("secret" not in line for line in lines)
    assert json.loads(lines[-1])["event"] == "desktop_launch"
    assert log.path.with_suffix(".jsonl.1").exists()


def test_activity_log_rejects_unstructured_event(tmp_path) -> None:
    log = ActivityLog(str(tmp_path / "activity.jsonl"))
    with pytest.raises(ValueError):
        log.record("chat request with user content")
