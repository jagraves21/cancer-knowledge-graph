import pytest

from ckg_utils.io import write_text_atomic


def test_writes_and_creates_parents(tmp_path):
	path = tmp_path / "a" / "b" / "file.txt"

	assert write_text_atomic(path, "hello\n") == path
	assert path.read_text(encoding="utf-8") == "hello\n"
	assert not (path.parent / "file.txt.part").exists()


def test_replaces_existing(tmp_path):
	path = tmp_path / "file.txt"
	path.write_text("old", encoding="utf-8")

	write_text_atomic(str(path), "new")

	assert path.read_text(encoding="utf-8") == "new"


def test_newline_passthrough(tmp_path):
	path = tmp_path / "file.txt"

	write_text_atomic(path, "a\r\nb\n", newline="")

	assert path.read_bytes() == b"a\r\nb\n"


def test_failure_keeps_old_file_and_removes_part(tmp_path):
	path = tmp_path / "file.txt"
	path.write_text("old", encoding="utf-8")

	with pytest.raises(UnicodeEncodeError):
		write_text_atomic(path, "café", encoding="ascii")

	assert path.read_text(encoding="utf-8") == "old"
	assert not (tmp_path / "file.txt.part").exists()
