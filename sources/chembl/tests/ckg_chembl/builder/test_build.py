import json

import duckdb
import pytest

from ckg_chembl.builder import TABLES, build
from ckg_chembl.download import Manifest


def test_writes_every_table(source, tmp_path):
	out = tmp_path / "build"
	result = build(source, out)

	assert (result.drugs, result.drug_indications, result.indication_refs) == (250, 120, 360)
	assert sorted(path.name for path in out.iterdir()) == sorted(["build.json", *(f"{table}.parquet" for table in TABLES)])

	for table, columns in TABLES.items():
		described = duckdb.sql(f"DESCRIBE SELECT * FROM '{out / table}.parquet'").fetchall()
		assert [(name, kind) for name, kind, *_ in described] == list(columns.items())


def test_a_name_leads_to_a_disease(source, tmp_path):
	build(source, tmp_path)

	assert duckdb.sql(f"""
		SELECT DISTINCT mesh_ui
		FROM '{tmp_path}/drug_names.parquet' JOIN '{tmp_path}/drug_indications.parquet' USING (parent_chembl_id)
		WHERE upper(name) = 'GLEEVEC'
	""").fetchall() == [("D015464",)]


def test_a_drug_leads_to_its_genes(source, tmp_path):
	build(source, tmp_path)

	assert duckdb.sql(f"""
		SELECT DISTINCT gene_symbol
		FROM '{tmp_path}/drug_names.parquet' JOIN '{tmp_path}/drug_targets.parquet' USING (parent_chembl_id)
		WHERE upper(name) = 'GLEEVEC' AND organism = 'Homo sapiens'
		ORDER BY ALL
	""").fetchall() == [("ABL1",), ("BCR",)]


def test_summary(source, tmp_path):
	build(source, tmp_path)
	summary = json.loads((tmp_path / "build.json").read_text())["summary"]

	assert summary.pop("built_utc").endswith("Z")
	assert summary == {
		"release": "ChEMBL_37",
		"release_date": "2026-05-01",
		"drugs": 250,
		"drug_names": 251,
		"drug_indications": 120,
		"indication_refs": 360,
		"drug_targets": 123,
		"diseases": 1,
		"genes": 2,
	}


def test_needs_a_fetched_directory(source, tmp_path):
	with pytest.raises(FileNotFoundError, match="fetch.py"):
		build(tmp_path, tmp_path / "build")


def test_a_copy_without_targets_is_an_error(source, tmp_path):
	manifest = Manifest.load(source)
	del manifest.records["target"]
	manifest.save()

	with pytest.raises(ValueError, match="has no target records; fetch them with fetch.py"):
		build(source, tmp_path / "build")


def test_missing_pages_are_an_error(source, tmp_path):
	(source / "ChEMBL_37" / "molecule" / "000100.json").unlink()

	with pytest.raises(ValueError, match="holds 150 records of molecule, but the manifest records 250"):
		build(source, tmp_path / "build")
