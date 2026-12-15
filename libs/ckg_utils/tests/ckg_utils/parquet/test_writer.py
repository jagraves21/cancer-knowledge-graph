import pytest

from ckg_utils.parquet import ParquetWriter


pa = pytest.importorskip("pyarrow")
pq = pytest.importorskip("pyarrow.parquet")

SCHEMA = pa.schema([
	("id", pa.int64()),
	("tags", pa.list_(pa.string())),
	("mesh", pa.list_(pa.struct([("ui", pa.string()), ("major", pa.bool_())]))),
])


def test_writes_rows_in_batches(tmp_path):
	path = tmp_path / "out.parquet"
	rows = [{"id": n, "tags": [str(n)], "mesh": [{"ui": f"D{n}", "major": n % 2 == 0}]} for n in range(5)]

	with ParquetWriter(path, SCHEMA, batch_size=2) as writer:
		writer.write_all(rows)

	table = pq.read_table(path)
	assert writer.count == 5
	assert table.to_pylist() == rows
	assert pq.ParquetFile(path).num_row_groups == 3
	assert not (tmp_path / "out.parquet.part").exists()


def test_empty_file_has_schema(tmp_path):
	path = tmp_path / "empty.parquet"

	with ParquetWriter(path, SCHEMA):
		pass

	table = pq.read_table(path)
	assert table.num_rows == 0
	assert table.schema.equals(SCHEMA)


def test_error_leaves_nothing(tmp_path):
	with pytest.raises(RuntimeError):
		with ParquetWriter(tmp_path / "out.parquet", SCHEMA) as writer:
			writer.write({"id": 1, "tags": [], "mesh": []})
			raise RuntimeError

	assert list(tmp_path.iterdir()) == []
