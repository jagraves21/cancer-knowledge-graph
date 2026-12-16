"""Write a DuckDB database from a build's ``articles.parquet``.

The database holds PubMed data only, keyed by native IDs (PMID, MeSH
UI, grant ID); it knows nothing about MeSH names or the MeSH tree.
Tables:

- ``articles``: one row per article, the scalar and list columns of
  ``articles.parquet`` (MeSH headings and grants are split out below).
- ``article_mesh``: one row per article and MeSH descriptor, with the
  major-topic flag. Sorted by ``ui`` so lookups by descriptor are fast.
- ``article_grants``: one row per article and grant.
- ``database_info``: one row describing what the file was made from.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from ..builder import ARTICLES_NAME


# Bump when a table or column changes.
SCHEMA_VERSION = 1

_ARTICLE_COLUMNS = (
	"pmid",
	"pmid_version",
	"year",
	"journal_nlm_id",
	"journal",
	"citation_status",
	"languages",
	"publication_types",
	"chemicals",
	"supplementary_concepts",
	"source_file",
	"source_modified",
)


@dataclass(frozen=True)
class DatabaseResult:
	"""What ``make_database`` wrote."""

	articles: int
	mesh_rows: int
	grant_rows: int


def make_database(build_dir, out, *, sample=None):
	"""Write ``out`` from ``build_dir/articles.parquet``.

	The file is written as ``<out>.part`` and moved into place at the
	end, so ``out`` is either the old database or the complete new one,
	never a partial file.

	Args:
		build_dir: A directory written by ``ckg_pubmed.builder.build``.
		out: The database file to write; replaced if it exists.
		sample: The fetch's sample settings, ``{"rate": ..., "salt": ...}``
			(``Manifest.sample``), or ``None`` when unknown or a full copy.

	Returns:
		A ``DatabaseResult``.

	Raises:
		FileNotFoundError: If ``build_dir`` has no ``articles.parquet``.
	"""
	import duckdb

	build_dir = Path(build_dir)
	out = Path(out)
	articles = build_dir / ARTICLES_NAME

	if not articles.is_file():
		raise FileNotFoundError(f"No {ARTICLES_NAME} in {build_dir}; run scripts/build.py first")

	out.parent.mkdir(parents=True, exist_ok=True)
	part = out.with_name(f"{out.name}.part")
	_remove(part)

	try:
		with duckdb.connect(str(part)) as connection:
			connection.execute(f"CREATE TEMP VIEW source AS SELECT * FROM read_parquet('{_sql(articles)}')")
			_create_tables(connection)
			_write_info(connection, build_dir, sample)
			result = DatabaseResult(
				articles=_count(connection, "articles"),
				mesh_rows=_count(connection, "article_mesh"),
				grant_rows=_count(connection, "article_grants"),
			)
			connection.execute("CHECKPOINT")

		os.replace(part, out)
		Path(f"{out}.wal").unlink(missing_ok=True)
	finally:
		_remove(part)

	return result


def _create_tables(connection):
	columns = ", ".join(_ARTICLE_COLUMNS)

	connection.execute(f"CREATE TABLE articles AS SELECT {columns} FROM source ORDER BY pmid")
	connection.execute("ALTER TABLE articles ADD PRIMARY KEY (pmid)")

	connection.execute(
		"""
		CREATE TABLE article_mesh AS
		SELECT DISTINCT pmid, heading.ui AS ui, heading.major AS major
		FROM (SELECT pmid, unnest(mesh) AS heading FROM source)
		WHERE heading.ui IS NOT NULL
		ORDER BY ui, pmid
		"""
	)

	connection.execute(
		"""
		CREATE TABLE article_grants AS
		SELECT pmid, g.id AS grant_id, g.acronym AS acronym, g.agency AS agency, g.country AS country
		FROM (SELECT pmid, unnest(grants) AS g FROM source)
		ORDER BY pmid, grant_id
		"""
	)


def _write_info(connection, build_dir, sample):
	sample = sample or {}

	connection.execute(
		"""
		CREATE TABLE database_info AS
		SELECT
			$schema_version::INTEGER AS schema_version,
			now()::TIMESTAMPTZ AS created_utc,
			$build_dir::VARCHAR AS build_dir,
			(SELECT count(*) FROM articles) AS articles,
			(SELECT min(year) FROM articles) AS min_year,
			(SELECT max(year) FROM articles) AS max_year,
			(SELECT max(source_modified) FROM articles) AS newest_source_modified,
			$sample_rate::DOUBLE AS sample_rate,
			$sample_salt::VARCHAR AS sample_salt
		""",
		{
			"schema_version": SCHEMA_VERSION,
			"build_dir": str(build_dir.resolve()),
			"sample_rate": sample.get("rate"),
			"sample_salt": sample.get("salt"),
		},
	)


def _count(connection, table):
	return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def _sql(path):
	return str(path).replace("'", "''")


def _remove(path):
	Path(path).unlink(missing_ok=True)
	Path(f"{path}.wal").unlink(missing_ok=True)
