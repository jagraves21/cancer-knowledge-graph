import gzip
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ckg_mesh.database import SCHEMA_VERSION, make_database
from ckg_mesh.parse import MeshParseError

from ..conftest import SAMPLE


duckdb = pytest.importorskip("duckdb")

SCRIPT = Path(__file__).parents[3] / "scripts" / "make_db.py"


@pytest.fixture
def desc_file(tmp_path):
	"""The sample records as fetch.py names them: desc2027.gz."""
	path = tmp_path / "desc2027.gz"
	path.write_bytes(gzip.compress(SAMPLE.read_bytes(), mtime=0))

	return path


def query(path, sql, parameters=None):
	with duckdb.connect(str(path), read_only=True) as connection:
		return connection.execute(sql, parameters or {}).fetchall()


def test_descriptors_match_the_file(descriptors, desc_file, tmp_path):
	out = tmp_path / "mesh.duckdb"
	result = make_database(desc_file, out)

	expected = sorted((item.ui, item.name, item.descriptor_class) for item in descriptors.values())

	assert query(out, "SELECT ui, name, descriptor_class FROM descriptors ORDER BY ui") == expected
	assert result.descriptors == len(descriptors)


def test_tree_numbers_have_parents(descriptors, desc_file, tmp_path):
	out = tmp_path / "mesh.duckdb"
	result = make_database(desc_file, out)

	rows = query(out, "SELECT ui, tree_number, parent FROM tree_numbers ORDER BY tree_number")
	expected = sorted((item.ui, number) for item in descriptors.values() for number in item.tree_numbers)

	assert sorted((ui, number) for ui, number, _ in rows) == expected
	assert result.tree_numbers == len(expected)
	assert ("D009369", "C04", None) in rows
	assert ("D009370", "C04.557", "C04") in rows


def test_descriptor_in_several_places_has_a_row_each(desc_file, tmp_path):
	out = tmp_path / "mesh.duckdb"
	make_database(desc_file, out)

	numbers = query(out, "SELECT tree_number FROM tree_numbers WHERE ui = 'D008175' ORDER BY ALL")

	assert numbers == [("C04.588.894.797.520",), ("C08.381.540",), ("C08.785.520",)]


def test_everything_under_c04(descriptors, desc_file, tmp_path):
	out = tmp_path / "mesh.duckdb"
	make_database(desc_file, out)

	found = query(
		out,
		"SELECT DISTINCT ui FROM tree_numbers WHERE tree_number = 'C04' OR tree_number LIKE 'C04.%' ORDER BY ui",
	)
	expected = sorted(
		item.ui
		for item in descriptors.values()
		if any(number == "C04" or number.startswith("C04.") for number in item.tree_numbers)
	)

	assert [ui for (ui,) in found] == expected


def test_info_records_the_file_and_year(desc_file, tmp_path):
	out = tmp_path / "mesh.duckdb"
	result = make_database(desc_file, out)

	[row] = query(out, "SELECT schema_version, source_file, mesh_year, descriptors, tree_numbers FROM database_info")

	assert row == (SCHEMA_VERSION, "desc2027.gz", 2027, result.descriptors, result.tree_numbers)
	assert result.mesh_year == 2027


def test_year_is_null_when_the_name_has_none(tmp_path):
	out = tmp_path / "mesh.duckdb"
	result = make_database(SAMPLE, out)

	assert result.mesh_year is None
	assert query(out, "SELECT mesh_year FROM database_info") == [(None,)]


def test_replaces_an_existing_file_and_leaves_no_part(desc_file, tmp_path):
	out = tmp_path / "out" / "mesh.duckdb"
	out.parent.mkdir()
	out.write_text("not a database")

	make_database(desc_file, out)

	assert query(out, "SELECT count(*) > 0 FROM descriptors") == [(True,)]
	assert [path.name for path in out.parent.iterdir()] == ["mesh.duckdb"]


def test_invalid_file_is_an_error_and_writes_nothing(tmp_path):
	bad = tmp_path / "desc2027.xml"
	bad.write_text("<DescriptorRecordSet><DescriptorRecord>")
	out = tmp_path / "mesh.duckdb"

	with pytest.raises(MeshParseError):
		make_database(bad, out)

	assert not out.exists()


def test_script(desc_file, tmp_path):
	out = tmp_path / "mesh.duckdb"

	completed = subprocess.run(
		[sys.executable, str(SCRIPT), "--in", str(desc_file), "--out", str(out)],
		capture_output=True,
		text=True,
		env={**os.environ, "PYTHONIOENCODING": "utf-8"},
		check=False,
	)

	assert completed.returncode == 0, completed.stderr
	assert "(MeSH 2027)" in completed.stdout
	assert out.is_file()
