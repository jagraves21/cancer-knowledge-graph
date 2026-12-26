"""Write Parquet tables from a local PubTator3 directory (filled by ``fetch``).

The output directory holds PubTator3 data only, keyed by the IDs it
uses. ``TABLES`` lists every column:

- ``relations.parquet``: one row per relation found in a paper's title
  and abstract, such as a gene associated with a disease. Sorted by
  ``pmid``.
- ``genes.parquet``: the symbol and name of every human gene, from NCBI
  Gene.
- ``build.json``: a ``summary`` of what the files were made from, and
  the ``misread`` genes that were corrected.

PubTator3 reads some names as the wrong gene (see ``misread``). Its
relations do not say which words a gene came from, but its file of genes
does, so the build looks the words up there. The files are read by DuckDB.
"""

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ckg_utils.io import write_text_atomic
from ckg_utils.progress import Progress

from ..download import FILES, GENE_INFO, GENES, MANIFEST_NAME, RELATIONS, Manifest
from .misread import load_misread_names


STATE_NAME = "build.json"

# Every table's columns, with their DuckDB types.
TABLES = {
	"relations": {
		"pmid": "BIGINT",
		"type": "VARCHAR",
		"a_type": "VARCHAR",
		"a_id": "VARCHAR",
		"b_type": "VARCHAR",
		"b_id": "VARCHAR",
	},
	"genes": {
		"gene_id": "VARCHAR",
		"symbol": "VARCHAR",
		"name": "VARCHAR",
		"gene_type": "VARCHAR",
	},
}

# The files have no quoting: a quote mark is part of the value.
READ_OPTIONS = "delim = '\\t', quote = '', escape = '', auto_detect = false"

# Punctuation PubTator3 leaves on the end of some names, such as "HER2+" and "HuR.".
TRAILING = r"[\s.,;:)+-]+$"


@dataclass(frozen=True)
class BuildResult:
	"""What ``build`` wrote: the rows of each table, and what became of misread genes.

	``genes_corrected`` and ``genes_left_out`` count a gene once per paper.
	"""

	relations: int
	genes: int
	genes_corrected: int
	genes_left_out: int


def build(source, out, *, mesh_filter=None, progress=None):
	"""Write the Parquet files and ``build.json`` for the directory ``source`` to ``out``.

	Each file is written to a temporary name and moved into place, and
	``build.json`` is written last.

	A gene is taken as misread in a paper when every name PubTator3 read
	as that gene there is on the list of misread names, unless a curated
	source (NCBI's gene2pubmed or GeneRIF) also ties the paper to the
	gene. If the names mean one other gene, the relation is given to it;
	if not, the relation is left out.

	Args:
		source: A directory filled by ``fetch``.
		out: Output directory; created if needed. The build also needs
			room there for temporary files.
		mesh_filter: MeSH UIs (from ``ckg_utils.filters.load_mesh_filter``);
			only relations with a disease among them are kept.
		progress: A ``ckg_utils.progress.Progress`` told of each step.

	Returns:
		A ``BuildResult``.

	Raises:
		FileNotFoundError: If ``source`` was not filled by ``fetch``.
		duckdb.Error: If DuckDB cannot read a file.
	"""
	import duckdb

	source = Path(source)
	out = Path(out)
	progress = progress or Progress()
	manifest = _manifest(source)
	out.mkdir(parents=True, exist_ok=True)

	with tempfile.TemporaryDirectory(prefix=".build-", dir=out) as work:
		con = duckdb.connect(str(Path(work) / "build.duckdb"))
		progress.begin(5, "step", name="Building")

		try:
			con.execute("SET preserve_insertion_order = false")
			_load_relations(con, source / RELATIONS, mesh_filter)
			progress.step()
			_load_misread(con, source / GENES)
			progress.step()
			_correct_relations(con)
			progress.step()
			_write(con, "SELECT * FROM corrected ORDER BY ALL", out / "relations.parquet")
			progress.step()
			_write(con, _genes_query(source / GENE_INFO), out / "genes.parquet")
			progress.step()
			summary = _summary(con, manifest, out, mesh_filter)
			misread = _misread_counts(con)
		finally:
			progress.end()
			con.close()

	state = {"summary": summary, "misread": misread}
	write_text_atomic(out / STATE_NAME, json.dumps(state, indent="\t", sort_keys=True) + "\n", newline="")

	return BuildResult(**{name: summary[name] for name in ("relations", "genes", "genes_corrected", "genes_left_out")})


def _manifest(source):
	if not (source / MANIFEST_NAME).is_file():
		raise FileNotFoundError(f"{source} has no {MANIFEST_NAME}; fill it with fetch.py first")

	manifest = Manifest.load(source)

	for name in FILES:
		if name not in manifest.files or not manifest.path(name).is_file():
			raise FileNotFoundError(f"{source} has no {name}; fetch it again with fetch.py")

	return manifest


def _load_relations(con, path, mesh_filter):
	"""Fill ``relations`` with each relation, its two sides split into a type and an ID."""
	con.execute("CREATE TEMP TABLE wanted (ui VARCHAR)")
	where = ""

	if mesh_filter is not None:
		con.execute("INSERT INTO wanted SELECT unnest(?)", [list(mesh_filter)])
		where = """
			WHERE (a_type = 'Disease' AND a_id IN (SELECT ui FROM wanted))
				OR (b_type = 'Disease' AND b_id IN (SELECT ui FROM wanted))
		"""

	con.execute(f"""
		CREATE TABLE relations AS
		SELECT * FROM (
			SELECT pmid, type, {_side('a')}, {_side('b')}
			FROM read_csv('{_sql(path)}', {READ_OPTIONS}, header = false,
				columns = {{pmid: 'BIGINT', type: 'VARCHAR', a: 'VARCHAR', b: 'VARCHAR'}})
		)
		{where}
	""")


def _side(name):
	"""Split ``Disease|MESH:D015464`` into ``Disease`` and ``D015464``; other IDs keep their prefix."""
	return (
		f"split_part({name}, '|', 1) AS {name}_type, "
		f"regexp_replace(substr({name}, strpos({name}, '|') + 1), '^MESH:', '') AS {name}_id"
	)


def _load_misread(con, path):
	"""Fill ``misread`` with each paper's misread genes, and the gene meant, if there is one."""
	con.execute("CREATE TEMP TABLE names (gene_id VARCHAR, text VARCHAR, meant_gene_id VARCHAR)")
	con.executemany(
		"INSERT INTO names VALUES (?, ?, ?)",
		[(name.gene_id, name.text, name.meant_gene_id) for name in load_misread_names()],
	)
	# Read the few rows needed into a table of their own, by a plain list of IDs. DuckDB guesses that the compressed
	# file is tiny, so reading it as part of a join makes it hold most of the file in memory.
	genes = ", ".join(f"'{_sql(gene)}'" for gene in sorted({name.gene_id for name in load_misread_names()}))
	con.execute(f"""
		CREATE TABLE mentions AS
		SELECT pmid, gene_id, texts, coalesce(resource, '') AS resource
		FROM read_csv('{_sql(path)}', {READ_OPTIONS}, header = false, columns = {{
			pmid: 'BIGINT', type: 'VARCHAR', gene_id: 'VARCHAR', texts: 'VARCHAR', resource: 'VARCHAR'
		}})
		WHERE gene_id IN ({genes})
	""")
	con.execute(f"""
		CREATE TABLE misread AS
		WITH kept AS (
			SELECT * FROM mentions
			SEMI JOIN (
				SELECT pmid, a_id AS gene_id FROM relations WHERE a_type = 'Gene'
				UNION SELECT pmid, b_id FROM relations WHERE b_type = 'Gene'
			) USING (pmid, gene_id)
		),
		words AS (
			SELECT pmid, gene_id, regexp_matches(resource, 'gene2pubmed|generif') AS curated,
				regexp_replace(trim(unnest(string_split(texts, '|'))), '{TRAILING}', '') AS text
			FROM kept
		),
		matched AS (
			SELECT words.pmid, words.gene_id, words.curated, names.text IS NOT NULL AS listed, names.meant_gene_id
			FROM words LEFT JOIN names
				ON names.gene_id = words.gene_id AND (names.text = words.text OR names.text = lower(words.text))
			WHERE words.text != ''
		)
		SELECT pmid, gene_id, CASE
			WHEN count(*) = count(meant_gene_id) AND count(DISTINCT meant_gene_id) = 1 THEN min(meant_gene_id)
		END AS meant_gene_id
		FROM matched
		GROUP BY pmid, gene_id
		HAVING bool_and(listed) AND NOT bool_or(curated)
	""")


def _correct_relations(con):
	"""Fill ``corrected``: the relations with the gene meant in place of each misread one.

	A relation whose misread gene stands for no gene is left out, and so
	is one that now ties a gene to itself or repeats another.
	"""
	con.execute("""
		CREATE TABLE corrected AS
		SELECT DISTINCT relations.pmid, type,
			a_type, CASE WHEN a.pmid IS NULL THEN a_id ELSE a.meant_gene_id END AS a_id,
			b_type, CASE WHEN b.pmid IS NULL THEN b_id ELSE b.meant_gene_id END AS b_id
		FROM relations
		LEFT JOIN misread AS a ON a_type = 'Gene' AND a.pmid = relations.pmid AND a.gene_id = a_id
		LEFT JOIN misread AS b ON b_type = 'Gene' AND b.pmid = relations.pmid AND b.gene_id = b_id
		WHERE (a.pmid IS NULL OR a.meant_gene_id IS NOT NULL)
			AND (b.pmid IS NULL OR b.meant_gene_id IS NOT NULL)
			AND NOT (
				(a.pmid IS NOT NULL OR b.pmid IS NOT NULL)
				AND a_type = b_type
				AND coalesce(a.meant_gene_id, a_id) = coalesce(b.meant_gene_id, b_id)
			)
	""")


def _genes_query(path):
	"""Every human gene; NCBI writes ``-`` for a value it does not have."""
	return f"""
		SELECT "GeneID" AS gene_id, "Symbol" AS symbol,
			coalesce(nullif("Full_name_from_nomenclature_authority", '-'), nullif("description", '-')) AS name,
			nullif("type_of_gene", '-') AS gene_type
		FROM read_csv('{_sql(path)}', delim = '\t', quote = '', escape = '', header = true, all_varchar = true)
		ORDER BY gene_id::BIGINT
	"""


def _write(con, query, path):
	"""Write a query's rows to ``path`` as Parquet, atomically, with the types of ``TABLES``."""
	part = path.with_name(f"{path.name}.part")
	columns = ", ".join(f"{name}::{kind} AS {name}" for name, kind in TABLES[path.stem].items())

	try:
		con.execute("SET preserve_insertion_order = true")
		con.execute(f"COPY (SELECT {columns} FROM ({query})) TO '{_sql(part)}' (FORMAT parquet, COMPRESSION zstd)")
		os.replace(part, path)
	finally:
		part.unlink(missing_ok=True)


def _summary(con, manifest, out, mesh_filter):
	"""Describe the finished files, for ``build.json``."""
	relations, papers = con.execute("SELECT count(*), count(DISTINCT pmid) FROM corrected").fetchone()
	genes = con.execute(f"SELECT count(*) FROM '{_sql(out / 'genes.parquet')}'").fetchone()[0]
	corrected, left_out = con.execute(
		"SELECT count(meant_gene_id), count(*) - count(meant_gene_id) FROM misread"
	).fetchone()

	return {
		"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
		"last_modified": manifest.files[RELATIONS]["last_modified"],
		"mesh_filter_terms": None if mesh_filter is None else len(mesh_filter),
		"relations": relations,
		"papers": papers,
		"genes": genes,
		"genes_corrected": corrected,
		"genes_left_out": left_out,
	}


def _misread_counts(con):
	"""How many papers each misread gene was corrected in, for ``build.json``."""
	symbols = {name.gene_id: name.symbol for name in load_misread_names()}
	rows = con.execute("""
		SELECT gene_id, meant_gene_id, count(*) AS papers FROM misread
		GROUP BY ALL ORDER BY papers DESC, gene_id, meant_gene_id
	""").fetchall()

	return [
		{"gene_id": gene, "symbol": symbols[gene], "meant_gene_id": meant, "papers": papers}
		for gene, meant, papers in rows
	]


def _sql(path):
	return str(path).replace("'", "''")
