import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from ckg_duckdb import INFO_TABLE, load, load_files, load_tables, parquet_files, read_summary


SCRIPT = Path(__file__).parents[2] / "scripts" / "load.py"


def write_parquet(path, query):
	path.parent.mkdir(parents=True, exist_ok=True)

	with duckdb.connect() as connection:
		connection.execute(f"COPY ({query}) TO '{path}' (FORMAT parquet)")

	return path


@pytest.fixture
def build_dir(tmp_path):
	"""A build directory like a source's: two Parquet files, an rdf/ folder, and build.json."""
	build = tmp_path / "build"
	write_parquet(build / "descriptors.parquet", "SELECT * FROM (VALUES ('D009369', 'Neoplasms'), ('D008175', 'Lung Neoplasms')) AS t(ui, name)")
	write_parquet(build / "tree_numbers.parquet", "SELECT 'D009369' AS ui, 'C04' AS tree_number, NULL::VARCHAR AS parent")
	write_parquet(build / "rdf" / "ignored.parquet", "SELECT 1 AS x")
	(build / "notes.txt").write_text("ignored", encoding="utf-8")
	summary = {"built_utc": "2026-12-16T06:00:00Z", "mesh_year": 2027, "descriptors": 2, "sample": {"rate": 0.1, "salt": ""}}
	(build / "build.json").write_text(json.dumps({"parts": {}, "summary": summary}), encoding="utf-8")

	return build


def tables_in(path):
	with duckdb.connect(str(path), read_only=True) as connection:
		return sorted(row[0] for row in connection.execute("SELECT table_name FROM information_schema.tables").fetchall())


def query(path, sql):
	with duckdb.connect(str(path), read_only=True) as connection:
		return connection.execute(sql).fetchall()


class TestLoadTables:
	def test_names_the_tables(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		names = load_tables({"names": build_dir / "descriptors.parquet", "tree": build_dir / "tree_numbers.parquet"}, out)

		assert names == ["names", "tree"]
		assert tables_in(out) == ["names", "tree"]
		assert query(out, "SELECT ui, name FROM names ORDER BY ui") == [("D008175", "Lung Neoplasms"), ("D009369", "Neoplasms")]

	def test_writes_info_as_one_row(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		names = load_tables({"names": build_dir / "descriptors.parquet"}, out, info={"mesh_year": 2027, "sample": {"rate": 0.1}})

		assert names == ["names", INFO_TABLE]
		assert query(out, f"SELECT mesh_year, sample.rate FROM {INFO_TABLE}") == [(2027, 0.1)]

	def test_leaves_no_temporary_files(self, build_dir, tmp_path):
		out = tmp_path / "db" / "out.duckdb"
		load_tables({"names": build_dir / "descriptors.parquet"}, out, info={"a": 1})

		assert sorted(path.name for path in out.parent.iterdir()) == ["out.duckdb"]

	def test_refuses_to_overwrite(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		out.write_text("keep", encoding="utf-8")

		with pytest.raises(FileExistsError):
			load_tables({"names": build_dir / "descriptors.parquet"}, out)

		assert out.read_text(encoding="utf-8") == "keep"

	def test_overwrites_when_asked(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		load_tables({"old": build_dir / "descriptors.parquet"}, out)
		load_tables({"new": build_dir / "descriptors.parquet"}, out, overwrite=True)

		assert tables_in(out) == ["new"]

	@pytest.mark.parametrize("name", ["1st", "has space", "semi;colon", ""])
	def test_rejects_bad_names(self, build_dir, tmp_path, name):
		with pytest.raises(ValueError, match="valid table name"):
			load_tables({name: build_dir / "descriptors.parquet"}, tmp_path / "out.duckdb")

	def test_rejects_info_table_name_when_info_is_given(self, build_dir, tmp_path):
		with pytest.raises(ValueError, match=INFO_TABLE):
			load_tables({INFO_TABLE: build_dir / "descriptors.parquet"}, tmp_path / "out.duckdb", info={"a": 1})

	def test_allows_info_table_name_without_info(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		load_tables({INFO_TABLE: build_dir / "descriptors.parquet"}, out)

		assert tables_in(out) == [INFO_TABLE]

	def test_rejects_no_tables(self, tmp_path):
		with pytest.raises(ValueError, match="No tables"):
			load_tables({}, tmp_path / "out.duckdb")

	def test_rejects_a_missing_file(self, tmp_path):
		with pytest.raises(FileNotFoundError):
			load_tables({"names": tmp_path / "missing.parquet"}, tmp_path / "out.duckdb")

	def test_failure_leaves_nothing_behind(self, tmp_path):
		not_parquet = tmp_path / "bad.parquet"
		not_parquet.write_text("not parquet", encoding="utf-8")
		out = tmp_path / "db" / "out.duckdb"

		with pytest.raises(duckdb.Error):
			load_tables({"bad": not_parquet}, out)

		assert list(out.parent.iterdir()) == []


class TestLoadFiles:
	def test_names_tables_after_stems(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		names = load_files([build_dir / "tree_numbers.parquet", build_dir / "descriptors.parquet"], out)

		assert names == ["tree_numbers", "descriptors"]

	def test_rejects_duplicate_stems(self, build_dir, tmp_path):
		other = write_parquet(tmp_path / "other" / "descriptors.parquet", "SELECT 1 AS x")

		with pytest.raises(ValueError, match="Two files"):
			load_files([build_dir / "descriptors.parquet", other], tmp_path / "out.duckdb")


class TestLoad:
	def test_loads_a_build_directory(self, build_dir, tmp_path):
		out = tmp_path / "mesh.duckdb"
		names = load(build_dir, out)

		assert names == ["descriptors", "tree_numbers", INFO_TABLE]
		assert tables_in(out) == [INFO_TABLE, "descriptors", "tree_numbers"]
		assert query(out, f"SELECT mesh_year, descriptors, sample.rate FROM {INFO_TABLE}") == [(2027, 2, 0.1)]

	def test_needs_build_json(self, build_dir, tmp_path):
		(build_dir / "build.json").unlink()

		with pytest.raises(FileNotFoundError, match="build.json"):
			load(build_dir, tmp_path / "out.duckdb")

	def test_needs_a_summary(self, build_dir, tmp_path):
		(build_dir / "build.json").write_text(json.dumps({"parts": {}}), encoding="utf-8")

		with pytest.raises(ValueError, match="summary"):
			load(build_dir, tmp_path / "out.duckdb")

	def test_needs_parquet_files(self, build_dir, tmp_path):
		for path in build_dir.glob("*.parquet"):
			path.unlink()

		with pytest.raises(ValueError, match="No Parquet"):
			load(build_dir, tmp_path / "out.duckdb")


class TestHalves:
	def test_parquet_files_are_sorted_and_not_recursive(self, build_dir):
		assert [path.name for path in parquet_files(build_dir)] == ["descriptors.parquet", "tree_numbers.parquet"]

	def test_read_summary_without_build_json(self, tmp_path):
		assert read_summary(tmp_path) is None

	def test_read_summary(self, build_dir):
		assert read_summary(build_dir)["mesh_year"] == 2027


class TestScript:
	def run(self, *args):
		return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)

	def test_directory(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		result = self.run(build_dir, "--out", out)

		assert result.returncode == 0, result.stderr
		assert "3 tables" in result.stdout
		assert tables_in(out) == [INFO_TABLE, "descriptors", "tree_numbers"]

	def test_files(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		result = self.run(build_dir / "descriptors.parquet", "--out", out)

		assert result.returncode == 0, result.stderr
		assert tables_in(out) == ["descriptors"]

	def test_mixed(self, build_dir, tmp_path):
		other = write_parquet(tmp_path / "other" / "extra.parquet", "SELECT 1 AS x")
		out = tmp_path / "out.duckdb"
		result = self.run(build_dir, other, "--out", out)

		assert result.returncode == 0, result.stderr
		assert tables_in(out) == [INFO_TABLE, "descriptors", "extra", "tree_numbers"]

	def test_directory_without_build_json(self, build_dir, tmp_path):
		(build_dir / "build.json").unlink()
		out = tmp_path / "out.duckdb"
		result = self.run(build_dir, "--out", out)

		assert result.returncode == 0, result.stderr
		assert tables_in(out) == ["descriptors", "tree_numbers"]

	def test_two_build_json_files(self, build_dir, tmp_path):
		second = tmp_path / "second"
		write_parquet(second / "other.parquet", "SELECT 1 AS x")
		(second / "build.json").write_text(json.dumps({"summary": {"a": 1}}), encoding="utf-8")
		result = self.run(build_dir, second, "--out", tmp_path / "out.duckdb")

		assert result.returncode == 1
		assert "Two directories have a build.json" in result.stderr

	def test_same_table_twice(self, build_dir, tmp_path):
		result = self.run(build_dir, build_dir / "descriptors.parquet", "--out", tmp_path / "out.duckdb")

		assert result.returncode == 1
		assert "Two files" in result.stderr

	def test_missing_path(self, tmp_path):
		result = self.run(tmp_path / "missing", "--out", tmp_path / "out.duckdb")

		assert result.returncode == 1
		assert "No file or directory" in result.stderr

	def test_empty_directory(self, tmp_path):
		(tmp_path / "empty").mkdir()
		result = self.run(tmp_path / "empty", "--out", tmp_path / "out.duckdb")

		assert result.returncode == 1
		assert "No Parquet files" in result.stderr

	def test_refuses_to_overwrite(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		out.write_text("keep", encoding="utf-8")
		result = self.run(build_dir, "--out", out)

		assert result.returncode == 1
		assert result.stderr.startswith("Error:")
		assert out.read_text(encoding="utf-8") == "keep"


def test_removes_what_a_killed_load_left(build_dir, tmp_path):
	out = tmp_path / "mesh.duckdb"
	spill = tmp_path / "mesh.duckdb.part.tmp"
	spill.mkdir()
	(spill / "duckdb_temp_1_0_owner").write_bytes(b"")
	(tmp_path / "mesh.duckdb.part").write_bytes(b"half a file")

	load(build_dir, out)

	assert sorted(path.name for path in tmp_path.iterdir()) == ["build", "mesh.duckdb"]
