import hashlib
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
        "sha256": hashlib.sha256(b"A local note").hexdigest(),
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


def test_workspace_search_is_bounded_and_returns_line_matches(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    first = workspace.preview_create("notes/one.txt", "alpha\nSTATIC is local\nomega")
    workspace.execute_create(first.token)
    second = workspace.preview_create("notes/two.txt", "static appears here\nnothing")
    workspace.execute_create(second.token)

    matches = workspace.search_text("STATIC")
    assert len(matches) == 2
    assert {item["path"] for item in matches} == {"notes/one.txt", "notes/two.txt"}
    assert all(item["line"] in {2, 1} for item in matches)
    assert all(len(item["excerpt"]) <= 240 for item in matches)


def test_workspace_search_rejects_invalid_limits_and_empty_query(tmp_path):
    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    with pytest.raises(WorkspaceError):
        workspace.search_text(" ")
    with pytest.raises(WorkspaceError):
        workspace.search_text("x", limit=101)


def test_workspace_edit_requires_matching_hash_and_preview_confirmation(tmp_path):
    import hashlib

    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    target = tmp_path / "workspace" / "notes.txt"
    target.parent.mkdir()
    original = "Original text"
    target.write_text(original, encoding="utf-8")
    digest = hashlib.sha256(original.encode("utf-8")).hexdigest()

    preview = workspace.preview_edit("notes.txt", "Updated text", expected_sha256=digest)
    assert preview.original_content == original
    assert preview.proposed_content == "Updated text"
    assert target.read_text(encoding="utf-8") == original
    result = workspace.execute_edit(preview.token)
    assert result["edited"] is True
    assert target.read_text(encoding="utf-8") == "Updated text"
    with pytest.raises(WorkspaceError, match="invalid, expired, or already used"):
        workspace.execute_edit(preview.token)


def test_workspace_edit_rejects_stale_content_and_preserves_changed_file(tmp_path):
    import hashlib

    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    target = tmp_path / "workspace" / "notes.txt"
    target.parent.mkdir()
    target.write_text("Original", encoding="utf-8")
    digest = hashlib.sha256(b"Original").hexdigest()
    preview = workspace.preview_edit("notes.txt", "STATIC edit", expected_sha256=digest)
    target.write_text("Changed by user", encoding="utf-8")

    with pytest.raises(WorkspaceError, match="changed after preview"):
        workspace.execute_edit(preview.token)
    assert target.read_text(encoding="utf-8") == "Changed by user"


def test_workspace_edit_rejects_binary_file(tmp_path):
    import hashlib

    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    target = tmp_path / "workspace" / "binary.bin"
    target.parent.mkdir()
    target.write_bytes(b"\xff\x00")
    digest = hashlib.sha256(b"\xff\x00").hexdigest()
    with pytest.raises(WorkspaceError, match="UTF-8 text"):
        workspace.preview_edit("binary.bin", "replacement", expected_sha256=digest)


def test_workspace_emergency_stop_invalidates_edit_preview(tmp_path):
    import hashlib

    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    target = tmp_path / "workspace" / "note.txt"
    target.parent.mkdir()
    target.write_text("before", encoding="utf-8")
    digest = hashlib.sha256(b"before").hexdigest()
    preview = workspace.preview_edit("note.txt", "after", expected_sha256=digest)
    workspace.emergency_stop()
    workspace.reset_stop()
    with pytest.raises(WorkspaceError, match="invalid, expired, or already used"):
        workspace.execute_edit(preview.token)
    assert target.read_text(encoding="utf-8") == "before"


@pytest.mark.asyncio
async def test_workspace_api_search_and_confirmed_edit(tmp_path, monkeypatch: pytest.MonkeyPatch):
    import hashlib

    from static_core import workspace_api
    from static_core.api import app

    root = tmp_path / "workspace"
    root.mkdir()
    target = root / "notes.txt"
    target.write_text("STATIC original text", encoding="utf-8")
    controller = WorkspaceController(root, enabled=True)
    monkeypatch.setattr(workspace_api, "workspace_controller", controller)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        searched = await client.post("/v1/workspace/search", json={"query": "static"})
        assert searched.status_code == 200
        assert searched.json()["matches"][0]["path"] == "notes.txt"

        digest = hashlib.sha256(b"STATIC original text").hexdigest()
        preview = await client.post(
            "/v1/workspace/preview-edit",
            json={
                "path": "notes.txt",
                "content": "STATIC revised text",
                "expected_sha256": digest,
            },
        )
        assert preview.status_code == 200
        assert preview.json()["original_content"] == "STATIC original text"
        assert preview.json()["proposed_content"] == "STATIC revised text"
        assert target.read_text(encoding="utf-8") == "STATIC original text"

        executed = await client.post(
            "/v1/workspace/execute-edit",
            json={"token": preview.json()["token"]},
        )
        assert executed.status_code == 200
        assert executed.json()["edited"] is True
        assert target.read_text(encoding="utf-8") == "STATIC revised text"


def test_workspace_preview_tokens_cannot_cross_create_and_edit_operations(tmp_path):
    import hashlib

    workspace = WorkspaceController(tmp_path / "workspace", enabled=True)
    create_preview = workspace.preview_create("new.txt", "new")
    with pytest.raises(WorkspaceError, match="does not match"):
        workspace.execute_edit(create_preview.token)
    assert workspace.execute_create(create_preview.token)["created"] is True

    target = tmp_path / "workspace" / "existing.txt"
    target.write_text("old", encoding="utf-8")
    digest = hashlib.sha256(b"old").hexdigest()
    edit_preview = workspace.preview_edit("existing.txt", "new", expected_sha256=digest)
    with pytest.raises(WorkspaceError, match="does not match"):
        workspace.execute_create(edit_preview.token)
    assert workspace.execute_edit(edit_preview.token)["edited"] is True


@pytest.mark.asyncio
async def test_assistant_workspace_preview_supports_bounded_commands_and_confirmed_edits(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    import hashlib

    from static_core import workspace_api
    from static_core.api import app

    root = tmp_path / "workspace"
    root.mkdir()
    target = root / "notes.txt"
    target.write_text("STATIC original text", encoding="utf-8")
    controller = WorkspaceController(root, enabled=True)
    monkeypatch.setattr(workspace_api, "workspace_controller", controller)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        searched = await client.post(
            "/v1/workspace/assistant-preview",
            json={"text": "Search workspace for STATIC"},
        )
        assert searched.status_code == 200
        assert searched.json()["operation"] == "search"
        assert searched.json()["execution_started"] is False

        read = await client.post(
            "/v1/workspace/assistant-preview",
            json={"text": "Read workspace file notes.txt"},
        )
        assert read.status_code == 200
        assert read.json()["result"]["content"] == "STATIC original text"

        case_target = root / "CaseNote.txt"
        case_target.write_text("Case is preserved", encoding="utf-8")
        case_read = await client.post(
            "/v1/workspace/assistant-preview",
            json={"text": "Read workspace file CaseNote.txt"},
        )
        assert case_read.status_code == 200
        assert case_read.json()["result"]["path"] == "CaseNote.txt"

        digest = hashlib.sha256(b"STATIC original text").hexdigest()
        preview = await client.post(
            "/v1/workspace/assistant-preview",
            json={
                "text": "Edit workspace file notes.txt",
                "content": "STATIC revised text",
                "expected_sha256": digest,
            },
        )
        assert preview.status_code == 200
        assert preview.json()["operation"] == "edit"
        assert preview.json()["preview_only"] is True
        assert preview.json()["permission_granted"] is False
        assert target.read_text(encoding="utf-8") == "STATIC original text"

        executed = await client.post(
            "/v1/workspace/execute-edit",
            json={"token": preview.json()["preview"]["token"]},
        )
        assert executed.status_code == 200
        assert executed.json()["edited"] is True
        assert target.read_text(encoding="utf-8") == "STATIC revised text"

        compound = await client.post(
            "/v1/workspace/assistant-preview",
            json={"text": "read workspace file notes.txt and delete everything"},
        )
        assert compound.status_code == 422
