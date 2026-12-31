from datetime import UTC, datetime, timedelta

import httpx
import pytest

from static_core.workspace import WorkspaceController, WorkspaceError


def test_workspace_requires_opt_in(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace")
    assert workspace.status()["enabled"] is False
    with pytest.raises(WorkspaceError, match="disabled"):
        workspace.list_files()


def test_workspace_create_requires_preview_and_is_one_use(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    preview = workspace.preview_create("notes/hello.txt", "Hello STATIC")
    target = tmp_path / "workspace" / "notes" / "hello.txt"
    assert not target.exists()

    result = workspace.execute_create(preview.token)
    assert result == {"created": True, "path": "notes/hello.txt", "byte_count": 12}
    assert target.read_text(encoding="utf-8") == "Hello STATIC"
    with pytest.raises(WorkspaceError, match="invalid, expired, or already used"):
        workspace.execute_create(preview.token)


def test_workspace_never_overwrites_existing_files(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    target = tmp_path / "workspace" / "keep.txt"
    target.parent.mkdir()
    target.write_text("original", encoding="utf-8")
    with pytest.raises(WorkspaceError, match="overwriting is disabled"):
        workspace.preview_create("keep.txt", "replacement")
    assert target.read_text(encoding="utf-8") == "original"


@pytest.mark.parametrize(
    "path", ["../outside.txt", "/outside.txt", "C:/outside.txt", ".", "a/../../b"]
)
def test_workspace_rejects_paths_outside_root(tmp_path, path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    with pytest.raises(WorkspaceError):
        workspace.preview_create(path, "blocked")


def test_workspace_rechecks_destination_after_preview(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    preview = workspace.preview_create("reserved.txt", "STATIC")
    target = tmp_path / "workspace" / "reserved.txt"
    target.write_text("user data", encoding="utf-8")
    with pytest.raises(WorkspaceError, match="appeared after preview"):
        workspace.execute_create(preview.token)
    assert target.read_text(encoding="utf-8") == "user data"


def test_workspace_preview_expires(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True, preview_ttl_seconds=1)
    now = datetime.now(UTC)
    preview = workspace.preview_create("expired.txt", "STATIC", now=now)
    with pytest.raises(WorkspaceError, match="invalid, expired, or already used"):
        workspace.execute_create(preview.token, now=now + timedelta(seconds=2))


def test_workspace_emergency_stop_invalidates_pending_previews(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    preview = workspace.preview_create("blocked.txt", "STATIC")
    workspace.emergency_stop()
    with pytest.raises(WorkspaceError, match="stopped"):
        workspace.preview_create("another.txt", "STATIC")
    workspace.reset_stop()
    with pytest.raises(WorkspaceError, match="invalid, expired, or already used"):
        workspace.execute_create(preview.token)


def test_workspace_read_and_list_are_bounded(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    preview = workspace.preview_create("readme.txt", "A local note")
    workspace.execute_create(preview.token)
    assert workspace.read_text("readme.txt") == {
        "path": "readme.txt",
        "content": "A local note",
        "byte_count": 12,
    }
    assert workspace.list_files() == [{"path": "readme.txt", "byte_count": 12}]
    with pytest.raises(WorkspaceError, match="between 1 and 200"):
        workspace.list_files(limit=201)


@pytest.mark.asyncio
async def test_workspace_api_preview_execute_and_emergency_stop(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    from static_core import system_api, workspace_api
    from static_core.api import app
    from static_core.safety import safety_controller

    controller = WorkspaceController(tmp_path / "workspace", enabled=True)
    monkeypatch.setattr(workspace_api, "workspace_controller", controller)
    monkeypatch.setattr(system_api, "workspace_controller", controller)
    monkeypatch.setattr(safety_controller, "flag_path", tmp_path / "emergency.flag")
    monkeypatch.setattr(system_api.activity_log, "path", tmp_path / "activity.jsonl")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        preview = await client.post(
            "/v1/workspace/preview-create",
            json={"path": "draft.txt", "content": "A draft"},
        )
        assert preview.status_code == 200
        token = preview.json()["token"]
        assert not (tmp_path / "workspace" / "draft.txt").exists()

        stopped = await client.post("/v1/system/emergency-stop", json={})
        assert stopped.status_code == 200
        blocked = await client.post("/v1/workspace/execute-create", json={"token": token})
        assert blocked.status_code == 423

        resumed = await client.post("/v1/system/resume", json={"confirmed": True})
        assert resumed.status_code == 200
        replay = await client.post("/v1/workspace/execute-create", json={"token": token})
        assert replay.status_code == 409
        assert not (tmp_path / "workspace" / "draft.txt").exists()


def test_workspace_list_is_incremental_and_does_not_follow_symlinks(tmp_path, monkeypatch):
    workspace_root = tmp_path / "workspace"
    workspace_root.mkdir()
    for index in range(50):
        (workspace_root / f"note-{index:02}.txt").write_text("x", encoding="utf-8")

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("not in workspace", encoding="utf-8")
    try:
        (workspace_root / "linked-directory").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pass

    workspace = WorkspaceController(workspace_root, enabled=True)

    def fail_rglob(*args, **kwargs):
        raise AssertionError("list_files must not materialize the full tree with rglob")

    monkeypatch.setattr(type(workspace_root), "rglob", fail_rglob)
    listed = workspace.list_files(limit=3)

    assert len(listed) == 3
    assert all(item["path"].startswith("note-") for item in listed)
    assert all("secret" not in item["path"] for item in listed)
