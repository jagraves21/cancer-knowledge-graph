import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from ckg_duckdb import INFO_TABLE, load, load_files, load_tables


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


class TestScript:
	def run(self, *args):
		return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)

	def test_in(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		result = self.run("--in", build_dir, "--out", out)

		assert result.returncode == 0, result.stderr
		assert "3 tables" in result.stdout
		assert tables_in(out) == [INFO_TABLE, "descriptors", "tree_numbers"]

	def test_files(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		result = self.run("--out", out, build_dir / "descriptors.parquet")

		assert result.returncode == 0, result.stderr
		assert tables_in(out) == ["descriptors"]

	def test_table(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		result = self.run("--out", out, "--table", f"names={build_dir / 'descriptors.parquet'}")

		assert result.returncode == 0, result.stderr
		assert tables_in(out) == ["names"]

	def test_needs_exactly_one_form(self, build_dir, tmp_path):
		result = self.run("--in", build_dir, "--out", tmp_path / "out.duckdb", build_dir / "descriptors.parquet")

		assert result.returncode != 0
		assert "exactly one" in result.stderr

	def test_reports_errors(self, build_dir, tmp_path):
		out = tmp_path / "out.duckdb"
		out.write_text("keep", encoding="utf-8")
		result = self.run("--in", build_dir, "--out", out)

		assert result.returncode == 1
		assert result.stderr.startswith("Error:")
