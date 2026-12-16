from datetime import datetime, timezone

import pytest

from ckg_utils.parquet import ParquetWriter


duckdb = pytest.importorskip("duckdb")

COLUMNS = {
	"id": "BIGINT",
	"name": "VARCHAR",
	"tags": "VARCHAR[]",
	"mesh": "STRUCT(ui VARCHAR, major BOOLEAN)[]",
	"small": "SMALLINT",
	"when": "TIMESTAMPTZ",
}


def read(path, columns="* EXCLUDE (\"when\"), epoch(\"when\") AS epoch"):
	with duckdb.connect() as connection:
		cursor = connection.execute(f"SELECT {columns} FROM read_parquet('{path}')")
		names = [column[0] for column in cursor.description]

		return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def test_writes_rows_with_their_types(tmp_path):
	path = tmp_path / "out.parquet"
	when = datetime(2026, 1, 29, 19, 48, tzinfo=timezone.utc)
	rows = [
		{"id": 1, "name": 'quote " and é\n', "tags": ["a", None], "mesh": [{"ui": "D1", "major": True}], "small": None, "when": when},
		{"id": 2, "name": None, "tags": [], "mesh": [], "small": 3, "when": None},
	]

	with ParquetWriter(path, COLUMNS) as writer:
		writer.write_all(rows)

	assert writer.count == 2
	assert read(path) == [
		{"id": 1, "name": 'quote " and é\n', "tags": ["a", None], "mesh": [{"ui": "D1", "major": True}], "small": None, "epoch": when.timestamp()},
		{"id": 2, "name": None, "tags": [], "mesh": [], "small": 3, "epoch": None},
	]
	assert sorted(p.name for p in tmp_path.iterdir()) == ["out.parquet"]


def test_column_types(tmp_path):
	path = tmp_path / "out.parquet"

	with ParquetWriter(path, COLUMNS) as writer:
		writer.write({"id": 1, "name": "x", "tags": [], "mesh": [], "small": 1, "when": None})

	with duckdb.connect() as connection:
		types = {row[0]: row[1] for row in connection.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").fetchall()}

	assert types == {
		"id": "BIGINT",
		"name": "VARCHAR",
		"tags": "VARCHAR[]",
		"mesh": "STRUCT(ui VARCHAR, major BOOLEAN)[]",
		"small": "SMALLINT",
		"when": "TIMESTAMP WITH TIME ZONE",
	}


def test_empty_file_has_columns(tmp_path):
	path = tmp_path / "empty.parquet"

	with ParquetWriter(path, COLUMNS):
		pass

	assert read(path) == []

	with duckdb.connect() as connection:
		names = [row[0] for row in connection.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").fetchall()]

	assert names == list(COLUMNS)


def test_mismatched_row_is_refused(tmp_path):
	with ParquetWriter(tmp_path / "out.parquet", {"id": "BIGINT"}) as writer:
		with pytest.raises(KeyError, match="unexpected"):
			writer.write({"id": 1, "extra": 2})


def test_error_leaves_nothing(tmp_path):
	with pytest.raises(RuntimeError):
		with ParquetWriter(tmp_path / "out.parquet", COLUMNS) as writer:
			writer.write({"id": 1, "name": None, "tags": [], "mesh": [], "small": None, "when": None})
			raise RuntimeError

	assert list(tmp_path.iterdir()) == []
