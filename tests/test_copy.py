import queue
from pathlib import Path
from unittest.mock import patch

import pytest

from dexa_tool.config import load_config
from dexa_tool.copy import copy_incoming_files
from dexa_tool.pipeline import format_en_verstuur


def write_config(path: Path, incoming_line: str = "") -> Path:
    config = path / "config.ini"
    config.write_text(
        f"""[PATHS]
watch_dir = {path / "watch"}
done_dir = {path / "done"}
tmp_dir = {path / "tmp"}
log_dir = {path / "log"}
{incoming_line}
[SERVER]
api_url_dicom = https://example.invalid/dicom
api_url_dexa = https://example.invalid/dexa
[SETTINGS]
log = False
""",
        encoding="utf-8",
    )
    return config


def test_copy_moves_files_but_not_directories(tmp_path):
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    (incoming / "scan.dcm").write_bytes(b"dicom")
    (incoming / "data.mdb").write_bytes(b"mdb")
    (incoming / "subdir").mkdir()
    watch = tmp_path / "watch"

    assert copy_incoming_files(incoming, watch) == 2
    assert (watch / "scan.dcm").read_bytes() == b"dicom"
    assert (watch / "data.mdb").read_bytes() == b"mdb"
    assert sorted(p.name for p in incoming.iterdir()) == ["subdir"]


def test_copy_overwrites_existing_file(tmp_path):
    incoming = tmp_path / "incoming"
    watch = tmp_path / "watch"
    incoming.mkdir()
    watch.mkdir()
    (incoming / "scan").write_bytes(b"new")
    (watch / "scan").write_bytes(b"old")

    assert copy_incoming_files(incoming, watch) == 1
    assert not (incoming / "scan").exists()
    assert (watch / "scan").read_bytes() == b"new"


@pytest.mark.parametrize("existing", [False, True])
def test_failed_copy_keeps_source_and_existing_destination(tmp_path, existing):
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    (incoming / "scan").write_bytes(b"dicom")
    watch = tmp_path / "watch"
    watch.mkdir()
    if existing:
        (watch / "scan").write_bytes(b"old")

    def fail_copy(src, dst):
        dst.write(b"partial")
        raise OSError("copy failed")

    with patch("dexa_tool.copy.shutil.copyfileobj", side_effect=fail_copy):
        with pytest.raises(OSError, match="copy failed"):
            copy_incoming_files(incoming, watch)
    assert (incoming / "scan").read_bytes() == b"dicom"
    if existing:
        assert (watch / "scan").read_bytes() == b"old"
    else:
        assert not (watch / "scan").exists()
    assert sorted(p.name for p in watch.iterdir()) == (["scan"] if existing else [])


def test_copy_rejects_same_or_missing_directory(tmp_path):
    with pytest.raises(ValueError):
        copy_incoming_files(tmp_path, tmp_path)
    with pytest.raises(FileNotFoundError):
        copy_incoming_files(tmp_path / "missing", tmp_path / "watch")


def test_config_without_incoming_dir_remains_compatible(tmp_path):
    assert load_config(write_config(tmp_path)).incoming_dir is None


def test_pipeline_copies_before_processing(tmp_path):
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    (incoming / "data.json").write_text("[]", encoding="utf-8")
    config = write_config(tmp_path, f"incoming_dir = {incoming}")
    watch_file = tmp_path / "watch" / "data.json"
    watch_file.parent.mkdir()
    watch_file.write_text("[1]", encoding="utf-8")

    def send(cfg, path):
        assert path == watch_file
        assert path.read_text(encoding="utf-8") == "[]"
        assert not (incoming / path.name).exists()
        return ""

    with patch("dexa_tool.pipeline.post_json", side_effect=send), \
            patch("dexa_tool.pipeline.finalize_file") as finalize:
        assert format_en_verstuur(config) == (1, 0)
    finalize.assert_called_once()


def test_pipeline_stops_and_logs_if_copy_fails(tmp_path):
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    (incoming / "data.json").write_text("[]", encoding="utf-8")
    watch = tmp_path / "watch"
    watch.mkdir()
    (watch / "data.json").write_text("[1]", encoding="utf-8")
    config = write_config(tmp_path, f"incoming_dir = {incoming}")
    messages = queue.Queue()

    with patch("dexa_tool.pipeline.post_json") as send, \
            patch("dexa_tool.copy.shutil.copyfileobj", side_effect=OSError("copy failed")):
        with pytest.raises(OSError, match="copy failed"):
            format_en_verstuur(config, messages)
    send.assert_not_called()
    assert "Kopiëren" in messages.get_nowait()
