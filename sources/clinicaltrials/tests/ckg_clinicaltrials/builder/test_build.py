import json
import sys
import zipfile

import duckdb
import pytest

from ckg_clinicaltrials.builder import TABLES, build
from ckg_clinicaltrials.download import STUDIES_NAME, Manifest, fetch_mirror

from .full_trial import full_trial, withheld_trial


@pytest.fixture
def source(client, site, tmp_path):
	"""A fetched directory with a full trial, a withheld one, and 40 small ones."""
	site.studies = [*site.studies[:40], withheld_trial(), full_trial()]
	fetch_mirror(client, tmp_path / "raw")

	return tmp_path / "raw"


def rows(out, table):
	return duckdb.sql(f"SELECT * FROM '{out / table}.parquet'").fetchall()


def test_writes_every_table(source, tmp_path):
	out = tmp_path / "build"
	result = build(source, out)

	assert (result.trials, result.trial_mesh, result.trial_interventions) == (42, 2, 2)
	assert (result.trial_publications, result.trial_grants, result.invalid) == (2, 4, ())
	assert sorted(path.name for path in out.iterdir() if path.name != ".build.lock") == sorted(["build.json", *(f"{table}.parquet" for table in TABLES)])

	for table, columns in TABLES.items():
		described = duckdb.sql(f"DESCRIBE SELECT * FROM '{out / table}.parquet'").fetchall()
		assert [name for name, *_ in described] == list(columns)

	found = duckdb.sql(f"""
		SELECT start_date::VARCHAR, start_date_month_only, phases, collaborators[1].class, countries
		FROM '{out / "trials"}.parquet' WHERE nct_id = 'NCT00000135'
	""").fetchall()

	assert found == [("2019-05-01", True, ["PHASE1", "PHASE2"], "NIH", ["Canada", "United States"])]


def test_summary(source, tmp_path):
	build(source, tmp_path / "build")
	state = json.loads((tmp_path / "build" / "build.json").read_text())
	summary = state["summary"]

	assert summary.pop("built_utc").endswith("Z")
	assert state["invalid"] == []
	assert summary == {
		"data_timestamp": "2026-12-22T10:00:05",
		"trials": 42,
		"interventional_trials": 1,
		"min_first_posted": "2019-04-03",
		"max_first_posted": "2024-03-05",
		"trial_mesh": 2,
		"trial_interventions": 2,
		"trial_publications": 2,
		"publications": 2,
		"trial_grants": 4,
		"core_projects": 2,
		"sample": None,
		"years": None,
	}


def test_slices_and_workers_do_not_change_the_result(source, tmp_path, monkeypatch):
	build(source, tmp_path / "one")
	monkeypatch.setattr(sys.modules["ckg_clinicaltrials.builder.build"], "SLICE", 10)
	build(source, tmp_path / "sliced")
	build(source, tmp_path / "workers", workers=2)

	for table in TABLES:
		assert rows(tmp_path / "one", table) == rows(tmp_path / "sliced", table) == rows(tmp_path / "workers", table)

	ids = [row[0] for row in rows(tmp_path / "workers", "trials")]

	assert ids == sorted(ids)


def test_leaves_out_and_lists_a_bad_trial(source, tmp_path, caplog):
	path = source / STUDIES_NAME

	with zipfile.ZipFile(path, "a") as archive:
		archive.writestr("99/NCT00000299.json", b"{broken")

	manifest = Manifest.load(source)
	manifest.studies["trials"] += 1
	manifest.save()

	result = build(source, tmp_path / "build")

	assert result.trials == 42
	assert [record["file"] for record in result.invalid] == ["99/NCT00000299.json"]
	assert json.loads((tmp_path / "build" / "build.json").read_text())["invalid"] == list(result.invalid)
	assert "Left out 99/NCT00000299.json" in caplog.text


def test_a_zip_that_does_not_match_the_manifest_is_an_error(source, tmp_path):
	with zipfile.ZipFile(source / STUDIES_NAME, "a") as archive:
		archive.writestr("99/NCT00000299.json", b"{}")

	with pytest.raises(ValueError, match="holds 43 trials, but the manifest records 42"):
		build(source, tmp_path / "build")


def test_needs_a_fetched_directory(tmp_path):
	with pytest.raises(FileNotFoundError, match="fetch.py"):
		build(tmp_path, tmp_path / "build")
