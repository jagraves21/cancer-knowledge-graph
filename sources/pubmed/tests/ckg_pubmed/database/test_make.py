import os
import subprocess
import sys
from pathlib import Path

import pytest

from ckg_pubmed.builder import build, local_inputs
from ckg_pubmed.database import SCHEMA_VERSION, make_database
from ckg_pubmed.download import Manifest

from ..builder.conftest import pubmed_dir  # noqa: F401 (fixture)


duckdb = pytest.importorskip("duckdb")

SCRIPT = Path(__file__).parents[3] / "scripts" / "make_db.py"


@pytest.fixture
def build_dir(pubmed_dir, tmp_path):  # noqa: F811
	out = tmp_path / "build"
	build(local_inputs(pubmed_dir), out)

	return out


def query(path, sql, parameters=None):
	with duckdb.connect(str(path), read_only=True) as connection:
		return connection.execute(sql, parameters or {}).fetchall()


def parquet(build_dir, sql):
	with duckdb.connect() as connection:
		connection.execute(f"CREATE VIEW source AS SELECT * FROM read_parquet('{build_dir / 'articles.parquet'}')")

		return connection.execute(sql).fetchall()


def test_articles_match_the_build(build_dir, tmp_path):
	out = tmp_path / "pubmed.duckdb"
	result = make_database(build_dir, out)

	expected = parquet(build_dir, "SELECT pmid, year, journal, publication_types FROM source ORDER BY pmid")

	assert query(out, "SELECT pmid, year, journal, publication_types FROM articles ORDER BY pmid") == expected
	assert result.articles == len(expected) == 8


def test_mesh_rows_are_one_per_article_and_descriptor(build_dir, tmp_path):
	out = tmp_path / "pubmed.duckdb"
	result = make_database(build_dir, out)

	expected = parquet(
		build_dir,
		"SELECT DISTINCT pmid, m.ui, m.major FROM (SELECT pmid, unnest(mesh) AS m FROM source) ORDER BY ALL",
	)

	assert query(out, "SELECT pmid, ui, major FROM article_mesh ORDER BY ALL") == expected
	assert result.mesh_rows == len(expected) > 0


def test_grants_are_split_out(build_dir, tmp_path):
	out = tmp_path / "pubmed.duckdb"
	result = make_database(build_dir, out)

	expected = parquet(
		build_dir,
		"SELECT pmid, g.id, g.acronym, g.agency, g.country FROM (SELECT pmid, unnest(grants) AS g FROM source) ORDER BY ALL",
	)

	assert query(out, "SELECT pmid, grant_id, acronym, agency, country FROM article_grants ORDER BY ALL") == expected
	assert result.grant_rows == len(expected)


def test_info_records_the_build_and_sample(build_dir, tmp_path):
	out = tmp_path / "pubmed.duckdb"
	make_database(build_dir, out, sample={"rate": 0.1, "salt": "x"})

	[row] = query(
		out,
		"SELECT schema_version, build_dir, articles, min_year <= max_year, sample_rate, sample_salt FROM database_info",
	)

	assert row == (SCHEMA_VERSION, str(build_dir.resolve()), 8, True, 0.1, "x")


def test_info_without_sample_is_null(build_dir, tmp_path):
	out = tmp_path / "pubmed.duckdb"
	make_database(build_dir, out)

	assert query(out, "SELECT sample_rate, sample_salt FROM database_info") == [(None, None)]


def test_replaces_an_existing_file_and_leaves_no_part(build_dir, tmp_path):
	out = tmp_path / "pubmed.duckdb"
	out.write_text("not a database")

	make_database(build_dir, out)

	assert query(out, "SELECT count(*) FROM articles") == [(8,)]
	assert sorted(path.name for path in tmp_path.iterdir() if path.name.startswith("pubmed.duckdb")) == ["pubmed.duckdb"]


def test_missing_build_is_an_error_and_writes_nothing(tmp_path):
	out = tmp_path / "pubmed.duckdb"

	with pytest.raises(FileNotFoundError, match="articles.parquet"):
		make_database(tmp_path / "nowhere", out)

	assert not out.exists()


def test_script_records_the_source_sample(build_dir, pubmed_dir, tmp_path):  # noqa: F811
	manifest = Manifest.load(pubmed_dir)
	manifest.data["sample"] = {"rate": 0.01, "salt": "salt"}
	manifest.save()
	out = tmp_path / "pubmed.duckdb"

	completed = subprocess.run(
		[sys.executable, str(SCRIPT), "--build", str(build_dir), "--source", str(pubmed_dir), "--out", str(out)],
		capture_output=True,
		text=True,
		env={**os.environ, "PYTHONIOENCODING": "utf-8"},
		check=False,
	)

	assert completed.returncode == 0, completed.stderr
	assert "8 articles" in completed.stdout
	assert query(out, "SELECT sample_rate, sample_salt FROM database_info") == [(0.01, "salt")]
