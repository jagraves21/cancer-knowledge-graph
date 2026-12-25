import json

import duckdb
import pytest

from ckg_drugsfda.builder import TABLES, build
from ckg_drugsfda.download import fetch

from ..conftest import drugs_zip


def query(out, table, columns, where="true"):
	return duckdb.sql(f"SELECT {columns} FROM '{out / table}.parquet' WHERE {where}").fetchall()


def test_writes_every_table(source, tmp_path):
	out = tmp_path / "build"
	result = build(source, out)

	assert (result.applications, result.products, result.submissions, result.invalid) == (4, 4, 7, ())
	assert sorted(path.name for path in out.iterdir()) == ["applications.parquet", "build.json", "products.parquet", "submissions.parquet"]

	for table, columns in TABLES.items():
		described = duckdb.sql(f"DESCRIBE SELECT * FROM '{out / table}.parquet'").fetchall()
		assert [(name, kind) for name, kind, *_ in described] == list(columns.items())


def test_first_approved_is_the_earliest_original_approval(source, tmp_path):
	build(source, tmp_path)

	# Neither a tentative approval nor an approval with no known date gives one.
	assert query(tmp_path, "applications", "appl_no, first_approved::VARCHAR") == [
		("021335", "2001-05-10"),
		("021588", "2003-04-18"),
		("060904", None),
		("209334", None),
	]


def test_products(source, tmp_path):
	build(source, tmp_path)

	assert query(tmp_path, "products", "* EXCLUDE strength") == [
		("021335", "001", "GLEEVEC", ["IMATINIB MESYLATE"], "CAPSULE", "ORAL", "Discontinued"),
		("021335", "002", "GLEEVEC", ["IMATINIB MESYLATE"], "CAPSULE", "ORAL", "Discontinued"),
		("021588", "001", "GLEEVEC", ["IMATINIB MESYLATE"], "TABLET", "ORAL", "Prescription"),
		("060904", "001", "MIXTURE", ["ALCOHOL", "DEXTROSE"], "VIAL", None, None),
	]


def test_submissions(source, tmp_path):
	build(source, tmp_path)
	columns = "submission_type, submission_no, class_code, review_priority, orphan"

	assert query(tmp_path, "submissions", columns, "appl_no = '021335'") == [
		("ORIG", 1, "TYPE 1", "PRIORITY", False),
		("ORIG", 2, "TYPE 1", "STANDARD", False),
		("SUPPL", 4, "EFFICACY", "PRIORITY", True),
		("SUPPL", 10, "EFFICACY", "PRIORITY", False),
	]


def test_summary(source, tmp_path):
	build(source, tmp_path)
	state = json.loads((tmp_path / "build.json").read_text())

	assert state["summary"].pop("built_utc").endswith("Z")
	assert state == {
		"invalid": [],
		"summary": {
			"last_modified": "2026-12-22T12:31:34Z",
			"applications": 4,
			"products": 4,
			"submissions": 7,
			"approved_applications": 2,
			"min_first_approved": "2001-05-10",
			"max_first_approved": "2003-04-18",
		},
	}


def test_leaves_out_and_lists_bad_lines(client, site, tables, tmp_path, caplog):
	tables["Submissions"].append("021588\t2\tSUPPL\tten\tAP\t2004-01-01 00:00:00\t\t")
	tables["Applications"].append("000001\tNDA")
	site.body = drugs_zip(tables)
	fetch(client, tmp_path / "raw")
	result = build(tmp_path / "raw", tmp_path / "build")

	assert (result.applications, result.submissions) == (4, 7)
	assert [(record["file"], record["where"]) for record in result.invalid] == [
		("Submissions.txt", "row 8"),
		("Applications.txt", "line 6"),
	]
	assert "Left out Submissions.txt, row 8" in caplog.text


def test_needs_a_fetched_directory(tmp_path):
	with pytest.raises(FileNotFoundError, match="fetch.py"):
		build(tmp_path, tmp_path / "build")
