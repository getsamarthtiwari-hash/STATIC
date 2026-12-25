from static_core.launcher import _wait_until_ready


class ReadyServer:
    started = True
    should_exit = False


class StartingServer:
    started = False
    should_exit = False


class HealthyResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def test_wait_until_ready_checks_owned_server_and_health_endpoint(monkeypatch):
    requested = []
    monkeypatch.setattr(
        "static_core.launcher.urlopen",
        lambda url, timeout: requested.append((url, timeout)) or HealthyResponse(),
    )

    assert _wait_until_ready(ReadyServer(), "http://127.0.0.1:8765", timeout_seconds=1)
    assert requested[0][0] == "http://127.0.0.1:8765/health"


def test_wait_until_ready_does_not_accept_another_process_health(monkeypatch):
    monkeypatch.setattr(
        "static_core.launcher.urlopen",
        lambda *_args, **_kwargs: HealthyResponse(),
    )

    assert not _wait_until_ready(StartingServer(), "http://127.0.0.1:8765", timeout_seconds=0)
