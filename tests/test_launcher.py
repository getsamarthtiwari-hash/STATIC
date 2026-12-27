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


def test_launcher_disables_uvicorn_console_logging_for_windowed_build(monkeypatch):
    captured = {}

    class FakeServer:
        def __init__(self, config):
            self.config = config

    def fake_config(*args, **kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr("static_core.launcher.uvicorn.Config", fake_config)
    monkeypatch.setattr("static_core.launcher.uvicorn.Server", FakeServer)

    from static_core.launcher import _create_server

    server = _create_server()

    assert isinstance(server, FakeServer)
    assert captured["log_config"] is None
    assert captured["access_log"] is False


def test_static_client_attaches_ephemeral_bearer_token(monkeypatch):
    from static_core.ui import StaticClient

    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"status":"ok"}'

    def fake_urlopen(request, timeout):
        captured["authorization"] = request.get_header("Authorization")
        return Response()

    monkeypatch.setattr("static_core.ui.urlopen", fake_urlopen)
    client = StaticClient(api_token="ephemeral-test-token")
    assert client.request("/v1/status") == {"status": "ok"}
    assert captured["authorization"] == "Bearer ephemeral-test-token"
