import pytest

from ckg_pubmed.builder import load_mesh_filter


def test_reads_uis_and_ignores_comments(tmp_path):
	path = tmp_path / "filter.txt"
	path.write_text("# Neoplasms\nD009369  # Neoplasms\n\n  D000818\nD009369\n", encoding="utf-8")

	assert load_mesh_filter(path) == ("D000818", "D009369")


@pytest.mark.parametrize("text", ["Neoplasms\n", "# nothing\n", ""])
def test_rejects_bad_files(tmp_path, text):
	path = tmp_path / "filter.txt"
	path.write_text(text, encoding="utf-8")

	with pytest.raises(ValueError):
		load_mesh_filter(path)
