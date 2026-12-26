import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ckg_mesh.builder import build
from ckg_mesh.parse import MeshParseError

from ..conftest import SAMPLE


duckdb = pytest.importorskip("duckdb")

SCRIPT = Path(__file__).parents[3] / "scripts" / "build.py"


@pytest.fixture
def desc_file(tmp_path):
	"""The sample records as fetch.py names them: desc2027.gz."""
	path = tmp_path / "desc2027.gz"
	path.write_bytes(gzip.compress(SAMPLE.read_bytes(), mtime=0))

	return path


def rows(path):
	"""Every row of a Parquet file, in file order."""
	with duckdb.connect() as connection:
		return connection.execute(f"SELECT * FROM read_parquet('{path}')").fetchall()


def summary(out):
	return json.loads((out / "build.json").read_text(encoding="utf-8"))["summary"]


def test_descriptors_match_the_file(descriptors, desc_file, tmp_path):
	out = tmp_path / "out"
	result = build(desc_file, out)

	expected = sorted((item.ui, item.name, item.descriptor_class, item.year_introduced) for item in descriptors.values())

	assert rows(out / "descriptors.parquet") == expected
	assert ("D009369", "Neoplasms", "1", 1966) in expected
	assert result.descriptors == len(descriptors)


def test_tree_numbers_are_sorted_and_have_parents(descriptors, desc_file, tmp_path):
	out = tmp_path / "out"
	result = build(desc_file, out)

	found = rows(out / "tree_numbers.parquet")
	expected = sorted((item.ui, number) for item in descriptors.values() for number in item.tree_numbers)

	assert sorted((ui, number) for ui, number, _ in found) == expected
	assert [number for _, number, _ in found] == sorted(number for _, number, _ in found)
	assert result.tree_numbers == len(expected)
	assert ("D009369", "C04", None) in found
	assert ("D009370", "C04.557", "C04") in found


def test_descriptor_in_several_places_has_a_row_each(desc_file, tmp_path):
	out = tmp_path / "out"
	build(desc_file, out)

	numbers = [number for ui, number, _ in rows(out / "tree_numbers.parquet") if ui == "D008175"]

	assert numbers == ["C04.588.894.797.520", "C08.381.540", "C08.785.520"]


def test_build_json_records_the_file_and_year(desc_file, tmp_path):
	out = tmp_path / "out"
	result = build(desc_file, out)

	info = summary(out)

	assert info["source_file"] == "desc2027.gz"
	assert info["mesh_year"] == 2027
	assert (info["descriptors"], info["tree_numbers"]) == (result.descriptors, result.tree_numbers)
	assert info["built_utc"].endswith("Z")
	assert result.mesh_year == 2027


def test_year_is_null_when_the_name_has_none(tmp_path):
	out = tmp_path / "out"
	result = build(SAMPLE, out)

	assert result.mesh_year is None
	assert summary(out)["mesh_year"] is None


def test_rerun_replaces_the_files_and_leaves_no_temporary_files(desc_file, tmp_path):
	out = tmp_path / "out"
	build(desc_file, out)
	build(desc_file, out)

	assert sorted(path.name for path in out.iterdir()) == ["build.json", "descriptors.parquet", "tree_numbers.parquet"]


def test_invalid_file_is_an_error_and_writes_nothing(tmp_path):
	bad = tmp_path / "desc2027.xml"
	bad.write_text("<DescriptorRecordSet><DescriptorRecord>")
	out = tmp_path / "out"

	with pytest.raises(MeshParseError):
		build(bad, out)

	assert not out.exists()


def test_script(desc_file, tmp_path):
	out = tmp_path / "out"

	completed = subprocess.run(
		[sys.executable, str(SCRIPT), "--in", str(desc_file), "--out", str(out)],
		capture_output=True,
		text=True,
		env={**os.environ, "PYTHONIOENCODING": "utf-8"},
		check=False,
	)

	assert completed.returncode == 0, completed.stderr
	assert "(MeSH 2027)" in completed.stdout
	assert summary(out)["mesh_year"] == 2027
