import json

import duckdb
import pytest
from ckg_utils.progress import Progress

from ckg_pubtator3.builder import TABLES, build
from ckg_pubtator3.download import GENES


CML = "D015464"


def relations(out, where="true"):
	return duckdb.sql(f"SELECT * FROM '{out / 'relations.parquet'}' WHERE {where}").fetchall()


def genes_of(out, pmid):
	return [row[5] for row in relations(out, f"pmid = {pmid} AND b_type = 'Gene'")]


def test_writes_every_table(source, tmp_path):
	out = tmp_path / "build"
	build(source, out)

	assert sorted(path.name for path in out.iterdir() if path.name != ".build.lock") == ["build.json", "genes.parquet", "relations.parquet"]

	for table, columns in TABLES.items():
		described = duckdb.sql(f"DESCRIBE SELECT * FROM '{out / table}.parquet'").fetchall()
		assert [(name, kind) for name, kind, *_ in described] == list(columns.items())


def test_splits_each_side_into_a_type_and_an_id(source, tmp_path):
	build(source, tmp_path)

	assert relations(tmp_path, "pmid IN (1, 8, 9)") == [
		(1, "associate", "Disease", CML, "Gene", "25"),
		(1, "treat", "Chemical", "D000068877", "Disease", CML),
		(8, "cause", "Disease", CML, "ProteinMutation", "RS#:121913459;HGVS:p.T315I;CorrespondingGene:25"),
		(9, "associate", "Disease", "OMIM:259900", "Gene", "189"),
	]


def test_corrects_misread_genes(source, tmp_path):
	build(source, tmp_path)

	# "Ph" names no gene, so its relation is gone; "ER+" and "estrogen receptors." mean ESR1.
	assert genes_of(tmp_path, 2) == ["2099"]


def test_keeps_a_gene_with_other_evidence(source, tmp_path):
	build(source, tmp_path)

	assert genes_of(tmp_path, 3) == ["2069"]
	assert genes_of(tmp_path, 4) == ["2069"]


def test_a_correction_never_repeats_a_relation_or_ties_a_gene_to_itself(source, tmp_path):
	build(source, tmp_path)

	assert relations(tmp_path, "pmid = 5") == [(5, "associate", "Disease", CML, "Gene", "2099")]


def test_a_listed_name_with_a_capital_matches_exactly(source, tmp_path):
	build(source, tmp_path)

	assert genes_of(tmp_path, 6) == []
	assert genes_of(tmp_path, 7) == ["189"]


def test_mesh_filter_keeps_relations_with_a_listed_disease(source, tmp_path):
	result = build(source, tmp_path, mesh_filter=(CML,))
	rows = relations(tmp_path)

	assert result.relations == len(rows) == 8
	assert all(CML in (row[3], row[5]) for row in rows)


def test_genes(source, tmp_path):
	build(source, tmp_path)

	assert duckdb.sql(f"SELECT * FROM '{tmp_path / 'genes.parquet'}'").fetchall() == [
		("25", "ABL1", "ABL proto-oncogene 1, non-receptor tyrosine kinase", "protein-coding"),
		("100", "NEW1", "new gene", None),
		("2099", "ESR1", "estrogen receptor 1", "protein-coding"),
	]


def test_summary(source, tmp_path):
	build(source, tmp_path, mesh_filter=(CML,))
	state = json.loads((tmp_path / "build.json").read_text())

	assert state["summary"].pop("built_utc").endswith("Z")
	assert state["summary"] == {
		"last_modified": "2026-12-20T09:31:38Z",
		"mesh_filter_terms": 1,
		"relations": 8,
		"papers": 7,
		"genes": 3,
		"genes_corrected": 2,
		"genes_left_out": 2,
	}
	assert state["misread"] == [
		{"gene_id": "2069", "symbol": "EREG", "meant_gene_id": "2099", "papers": 2},
		{"gene_id": "189", "symbol": "AGXT", "meant_gene_id": None, "papers": 1},
		{"gene_id": "5053", "symbol": "PAH", "meant_gene_id": None, "papers": 1},
	]


def test_reports_progress(source, tmp_path):
	class Recorder(Progress):
		total = steps = 0

		def begin(self, total, unit="item", name=None):
			self.total = total

		def step(self, amount=1):
			self.steps += amount

	recorder = Recorder()
	build(source, tmp_path, progress=recorder)

	assert recorder.steps == recorder.total > 0


def test_needs_a_fetched_directory(source, tmp_path):
	with pytest.raises(FileNotFoundError, match="fetch.py"):
		build(tmp_path, tmp_path / "build")

	(source / GENES).unlink()

	with pytest.raises(FileNotFoundError, match=GENES):
		build(source, tmp_path / "build")
