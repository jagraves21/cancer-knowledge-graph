import pytest

from ckg_pubmed.builder import load_mesh_filter

from ckg_mesh.filters import format_mesh_filter, write_mesh_filter
from ckg_mesh.models import Descriptor
from ckg_mesh.tree import descriptors_under


def test_format():
	text = format_mesh_filter(
		[Descriptor("D009369", "Neoplasms", ("C04",)), Descriptor("D1", "Odd #name\nsplit")],
		header=["Header", ""],
	)

	assert text == "# Header\n#\nD009369  # Neoplasms\nD1  # Odd #name split\n"


def test_pubmed_build_reads_what_is_written(descriptors, tmp_path):
	path = tmp_path / "neoplasms.txt"
	found = descriptors_under(descriptors, ["C04"])

	write_mesh_filter(path, found, header=["Everything under C04"])

	assert load_mesh_filter(path) == tuple(sorted(d.ui for d in found))
	assert not (tmp_path / "neoplasms.txt.part").exists()


def test_refuses_an_empty_list(tmp_path):
	with pytest.raises(ValueError):
		write_mesh_filter(tmp_path / "empty.txt", [])

	assert not (tmp_path / "empty.txt").exists()
