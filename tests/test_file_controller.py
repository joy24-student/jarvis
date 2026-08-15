import pathlib

from actions import file_controller


def _mock_shortcuts(tmp_path):
    return {
        "desktop": tmp_path / "Desktop",
        "downloads": tmp_path / "Downloads",
        "documents": tmp_path / "Documents",
        "home": tmp_path,
    }


def test_create_file_resolves_shortcut_paths(monkeypatch, tmp_path):
    monkeypatch.setattr("actions.file_controller.get_user_shortcuts", lambda: _mock_shortcuts(tmp_path))
    monkeypatch.setattr("actions.send_message._find_system_file", lambda raw: None)
    (tmp_path / "Desktop").mkdir(parents=True, exist_ok=True)

    result = file_controller.create_file("desktop/test-controller.txt", "hello world")

    assert "File created" in result
    target = tmp_path / "Desktop" / "test-controller.txt"
    assert target.exists()
    assert target.read_text(encoding="utf-8") == "hello world"


def test_read_file_resolves_shortcut_paths(monkeypatch, tmp_path):
    monkeypatch.setattr("actions.file_controller.get_user_shortcuts", lambda: _mock_shortcuts(tmp_path))
    monkeypatch.setattr("actions.send_message._find_system_file", lambda raw: None)

    target = tmp_path / "Downloads"
    target.mkdir(parents=True, exist_ok=True)
    (target / "notes.txt").write_text("sample", encoding="utf-8")

    result = file_controller.read_file("downloads/notes.txt")

    assert result == "sample"


def test_move_and_copy_file_with_source_parameter(monkeypatch, tmp_path):
    monkeypatch.setattr(file_controller, "get_system_folder", lambda name: tmp_path / name.capitalize())
    monkeypatch.setattr("actions.send_message._find_system_file", lambda raw: None)

    src_file = tmp_path / "source.txt"
    src_file.write_text("content", encoding="utf-8")

    dst_dir = tmp_path / "destination"
    dst_dir.mkdir(parents=True, exist_ok=True)

    # Test copy action via file_controller dictionary with 'source'
    copy_res = file_controller.file_controller({
        "action": "copy",
        "source": str(src_file),
        "destination": str(dst_dir)
    })
    assert "Copied" in copy_res
    assert (dst_dir / "source.txt").exists()

    # Test move action via file_controller dictionary with 'source'
    move_dir = tmp_path / "moved"
    move_res = file_controller.file_controller({
        "action": "move",
        "source": str(src_file),
        "destination": str(move_dir)
    })
    assert "Moved" in move_res
    assert not src_file.exists()

