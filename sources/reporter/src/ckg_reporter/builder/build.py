"""Write Parquet files from a local ExPORTER directory (filled by ``fetch_mirror``).

The output directory holds RePORTER data only, keyed by NIH's own IDs:

- ``projects.parquet``: one row per award (application) per fiscal
  year, typed and cleaned (see ``PROJECT_COLUMNS``). For FY1985 to
  FY1999 the costs come from NIH's corrected funding file where it has
  the application. Sorted by ``fiscal_year`` and ``application_id``.
- ``project_publications.parquet``: one row per paper and core project
  number, from the link tables, without duplicates. Sorted by ``pmid``.

Files ``fetch_recent`` wrote from the API count too: a fiscal year's
API pull stands in for ExPORTER's file until that file is present.
- ``build.json``: a ``summary`` of what the files were made from.

The CSV files are read by DuckDB. Column names changed over the years
(``FOA_NUMBER`` became ``OPPORTUNITY NUMBER``, and costs split into
direct and indirect from FY2006), so each file's header is mapped to
one set of names and columns a year lacks are ``NULL``.
"""

import csv
import io
import json
import os
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ckg_utils.io import write_text_atomic

from ..download.manifest import MANIFEST_NAME, Manifest
from .institutes import INSTITUTE_NAMES


STATE_NAME = "build.json"
PROJECTS_NAME = "projects.parquet"
PROJECT_PUBLICATIONS_NAME = "project_publications.parquet"

PROJECT_FILES = "EXPPRJ"
FUNDING_FILES = "EXPFND"
LINK_FILES = "EXPPL"
# Files fetch_recent writes from the RePORTER API, in ExPORTER's layout.
API_PROJECT_FILES = "APIPRJ"

# Output columns of projects.parquet, as DuckDB types.
PROJECT_COLUMNS = {
	"application_id": "BIGINT",
	"fiscal_year": "SMALLINT",
	"core_project_num": "VARCHAR",
	"full_project_num": "VARCHAR",
	"subproject_id": "VARCHAR",
	"activity": "VARCHAR",
	"application_type": "VARCHAR",
	"funding_mechanism": "VARCHAR",
	"administering_ic": "VARCHAR",
	"ic_name": "VARCHAR",
	"funding_ics": "STRUCT(ic VARCHAR, amount BIGINT)[]",
	"total_cost": "BIGINT",
	"direct_cost": "BIGINT",
	"indirect_cost": "BIGINT",
	"total_cost_sub_project": "BIGINT",
	"arra_funded": "BOOLEAN",
	"award_notice_date": "DATE",
	"budget_start": "DATE",
	"budget_end": "DATE",
	"project_start": "DATE",
	"project_end": "DATE",
	"title": "VARCHAR",
	"spending_categories": "VARCHAR[]",
	"pi_ids": "VARCHAR[]",
	"pi_names": "VARCHAR[]",
	"contact_pi_id": "VARCHAR",
	"program_officer": "VARCHAR",
	"org_name": "VARCHAR",
	"org_dept": "VARCHAR",
	"org_city": "VARCHAR",
	"org_state": "VARCHAR",
	"org_country": "VARCHAR",
	"org_duns": "VARCHAR",
	"org_ipf_code": "VARCHAR",
	"ed_inst_type": "VARCHAR",
	"study_section": "VARCHAR",
	"opportunity_number": "VARCHAR",
	"cfda_code": "VARCHAR",
	"source_file": "VARCHAR",
}

PUBLICATION_COLUMNS = {"pmid": "BIGINT", "core_project_num": "VARCHAR"}

# Other spellings of a column in older files, under its newest name.
ALIASES = {"FOA_NUMBER": "OPPORTUNITY_NUMBER"}

# Every CSV is read as text, with ExPORTER's quoting.
READ_OPTIONS = "header = true, all_varchar = true, delim = ',', quote = '\"', escape = '\"'"


@dataclass(frozen=True)
class BuildResult:
	"""What ``build`` wrote."""

	projects: int
	project_publications: int
	min_fiscal_year: int | None
	max_fiscal_year: int | None


def build(source, out):
	"""Write the Parquet files and ``build.json`` for the directory ``source`` to ``out``.

	Each file is written to a temporary name and moved into place, and
	``build.json`` is written last. Every run reads every file again:
	the whole of ExPORTER's projects builds in minutes.

	``build.json`` holds a ``summary``: ``built_utc`` (ISO 8601, UTC),
	``projects``, ``core_projects``, ``min_fiscal_year``,
	``max_fiscal_year``, ``total_cost`` (the sum of ``total_cost``),
	``project_publications``, ``publications`` (distinct PMIDs),
	``newest_source_created`` (the newest ``created_date`` NIH gave an
	input file), and ``sample`` (``{"rate": ..., "salt": ...}``, or
	``null`` for a full copy). It also lists the input ``files``, each
	with its ``created`` date and MD5.

	Args:
		source: A directory filled by ``fetch_mirror``.
		out: Output directory; created if needed.

	Returns:
		A ``BuildResult``.

	Raises:
		FileNotFoundError: If ``source`` has no ``manifest.json``.
		ValueError: If it holds no project files, or a file's rows do
			not match the count ``fetch_mirror`` recorded.
		duckdb.Error: If DuckDB cannot read a file.
	"""
	import duckdb

	source = Path(source)
	out = Path(out)
	if not (source / MANIFEST_NAME).is_file():
		raise FileNotFoundError(f"{source} has no {MANIFEST_NAME}; fill it with fetch.py first")

	manifest = Manifest.load(source)

	inputs = _inputs(manifest)

	if not inputs[PROJECT_FILES]:
		raise ValueError(f"{source} holds no project files (files/{PROJECT_FILES}/)")

	out.mkdir(parents=True, exist_ok=True)

	with tempfile.TemporaryDirectory(prefix=".build-", dir=out) as work:
		work = Path(work)
		con = duckdb.connect(str(work / "build.duckdb"))
		con.execute(f"SET temp_directory = '{_sql_text(str(work / 'spill'))}'")

		try:
			_load_projects(con, source, inputs[PROJECT_FILES], work)
			_load_funding(con, source, inputs[FUNDING_FILES], work)
			_load_links(con, source, inputs[LINK_FILES], work)

			_write(con, _projects_query(), out / PROJECTS_NAME)
			_write(con, "SELECT * FROM links ORDER BY pmid, core_project_num", out / PROJECT_PUBLICATIONS_NAME)

			summary = _summary(con, manifest, inputs, out / PROJECTS_NAME)
		finally:
			con.close()

	state = {
		"summary": summary,
		"files": {
			path: {"created": record["created"], "md5": record.get("md5")}
			for kind in (PROJECT_FILES, FUNDING_FILES, LINK_FILES)
			for path, record in inputs[kind]
		},
	}
	write_text_atomic(out / STATE_NAME, json.dumps(state, indent="\t", sort_keys=True) + "\n", newline="")

	return BuildResult(
		projects=summary["projects"],
		project_publications=summary["project_publications"],
		min_fiscal_year=summary["min_fiscal_year"],
		max_fiscal_year=summary["max_fiscal_year"],
	)


def _inputs(manifest):
	"""Input files by kind. An API pull of a fiscal year counts as a project file
	until ExPORTER's own file for that year is present, and is then left out."""
	kinds = {
		PROJECT_FILES: PROJECT_FILES,
		API_PROJECT_FILES: PROJECT_FILES,
		FUNDING_FILES: FUNDING_FILES,
		LINK_FILES: LINK_FILES,
	}
	inputs = {PROJECT_FILES: [], FUNDING_FILES: [], LINK_FILES: []}
	present = [(path, record) for path, record in sorted(manifest.files.items()) if (manifest.root / path).is_file()]
	published_years = {record["key"] for _, record in present if record["doc_type"] == PROJECT_FILES}

	for path, record in present:
		kind = kinds.get(record["doc_type"])

		if kind is None or (record["doc_type"] == API_PROJECT_FILES and record["key"] in published_years):
			continue

		inputs[kind].append((path, record))

	return inputs


def _extract(manifest_root, path, work):
	"""Extract a ZIP's CSV members into ``work``; return their paths."""
	target = work / "csv" / Path(path).stem
	target.mkdir(parents=True, exist_ok=True)
	extracted = []

	with zipfile.ZipFile(manifest_root / path) as archive:
		for info in archive.infolist():
			if info.is_dir() or not info.filename.lower().endswith(".csv"):
				continue

			member = target / Path(info.filename).name

			with archive.open(info) as source, member.open("wb") as handle:
				shutil.copyfileobj(source, handle)

			extracted.append(member)

	return extracted


def _header(path):
	"""The CSV's column names, normalised: upper case, spaces as ``_``, older names renamed."""
	with path.open(encoding="utf-8", errors="replace", newline="") as handle:
		names = next(csv.reader(io.StringIO(handle.readline())), [])

	normal = [name.strip().upper().replace(" ", "_") for name in names]

	return names, [ALIASES.get(name, name) for name in normal]


def _select_columns(path, wanted):
	"""``SELECT`` items that give every name in ``wanted`` from this file, ``NULL`` where it lacks one."""
	names, normal = _header(path)
	found = dict(zip(normal, names, strict=True))

	return ", ".join(
		f'"{_sql_ident(found[name])}" AS {name}' if name in found else f"NULL::VARCHAR AS {name}"
		for name in wanted
	)


RAW_PROJECT_FIELDS = (
	"APPLICATION_ID", "FY", "CORE_PROJECT_NUM", "FULL_PROJECT_NUM", "SUBPROJECT_ID", "ACTIVITY",
	"APPLICATION_TYPE", "FUNDING_MECHANISM", "ADMINISTERING_IC", "IC_NAME", "FUNDING_ICS", "TOTAL_COST",
	"DIRECT_COST_AMT", "INDIRECT_COST_AMT", "TOTAL_COST_SUB_PROJECT", "ARRA_FUNDED", "AWARD_NOTICE_DATE",
	"BUDGET_START", "BUDGET_END", "PROJECT_START", "PROJECT_END", "PROJECT_TITLE", "NIH_SPENDING_CATS",
	"PI_IDS", "PI_NAMES", "PROGRAM_OFFICER_NAME", "ORG_NAME", "ORG_DEPT", "ORG_CITY", "ORG_STATE",
	"ORG_COUNTRY", "ORG_DUNS", "ORG_IPF_CODE", "ED_INST_TYPE", "STUDY_SECTION", "OPPORTUNITY_NUMBER",
	"CFDA_CODE",
)

RAW_FUNDING_FIELDS = ("APPLICATION_ID", "FUNDING_ICS", "ORG_DUNS", "TOTAL_COST", "TOTAL_COST_SUB_PROJECT")


def _load_projects(con, root, files, work):
	columns = ", ".join(f"{name} VARCHAR" for name in RAW_PROJECT_FIELDS)
	con.execute(f"CREATE TABLE raw_projects ({columns}, source_file VARCHAR)")

	for path, record in files:
		before = _count(con, "raw_projects")

		for member in _extract(root, path, work):
			select = _select_columns(member, RAW_PROJECT_FIELDS)
			con.execute(
				f"INSERT INTO raw_projects SELECT {select}, ? "
				f"FROM read_csv('{_sql_text(str(member))}', {READ_OPTIONS})",
				[path],
			)
			member.unlink()

		_check_rows(path, record, _count(con, "raw_projects") - before)


def _load_funding(con, root, files, work):
	columns = ", ".join(f"{name} VARCHAR" for name in RAW_FUNDING_FIELDS)
	con.execute(f"CREATE TABLE raw_funding ({columns})")

	for path, record in files:
		before = _count(con, "raw_funding")

		for member in _extract(root, path, work):
			select = _select_columns(member, RAW_FUNDING_FIELDS)
			con.execute(f"INSERT INTO raw_funding SELECT {select} FROM read_csv('{_sql_text(str(member))}', {READ_OPTIONS})")
			member.unlink()

		_check_rows(path, record, _count(con, "raw_funding") - before)


def _load_links(con, root, files, work):
	con.execute("CREATE TABLE raw_links (PMID VARCHAR, PROJECT_NUMBER VARCHAR)")

	for path, record in files:
		before = _count(con, "raw_links")

		for member in _extract(root, path, work):
			select = _select_columns(member, ("PMID", "PROJECT_NUMBER"))
			con.execute(f"INSERT INTO raw_links SELECT {select} FROM read_csv('{_sql_text(str(member))}', {READ_OPTIONS})")
			member.unlink()

		_check_rows(path, record, _count(con, "raw_links") - before)

	con.execute("""
		CREATE TABLE links AS
		SELECT DISTINCT TRY_CAST(trim(PMID) AS BIGINT) AS pmid, trim(PROJECT_NUMBER) AS core_project_num
		FROM raw_links
		WHERE TRY_CAST(trim(PMID) AS BIGINT) IS NOT NULL AND nullif(trim(PROJECT_NUMBER), '') IS NOT NULL
	""")


def _check_rows(path, record, read):
	"""Fail if DuckDB read another number of rows than ``fetch_mirror`` counted (sampled files only)."""
	expected = record.get("rows")

	if expected is not None and expected != read:
		raise ValueError(f"{path}: read {read} rows, but the manifest records {expected}")


def _count(con, table):
	return con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# Text to a typed value. ExPORTER writes dates as 2024-06-03,
# 2005-09-23T00:00:00, or 9/15/2005, and lists end with separators.
def _date(column):
	return (
		f"CASE WHEN {column} LIKE '%/%' THEN TRY_STRPTIME(trim({column}), '%m/%d/%Y')::DATE "
		f"ELSE TRY_CAST(left(trim({column}), 10) AS DATE) END"
	)


def _money(column):
	return f"TRY_CAST(round(TRY_CAST(trim({column}) AS DOUBLE)) AS BIGINT)"


def _text(column):
	return f"nullif(trim({column}), '')"


def _list(column, separator):
	return (
		f"list_filter(list_transform(string_split(coalesce({column}, ''), '{separator}'), "
		f"lambda item: trim(replace(item, '(contact)', ''))), lambda item: item <> '')"
	)


def _funding_ics(column):
	# "NCI:166666\NIAAA:99000\" or "GM:320000\NR:321638": institute and amount.
	# Each institute gets today's acronym (INSTITUTE_NAMES), and an institute
	# named twice in one award, such as "CA" and "NCI", is listed once, where
	# it first appears, with its amounts added up.
	names = "MAP {" + ", ".join(f"'{_sql_text(old)}': '{_sql_text(new)}'" for old, new in sorted(INSTITUTE_NAMES.items())) + "}"
	items = (
		f"list_transform(list_filter(string_split(coalesce({column}, ''), '\\'), lambda item: trim(item) <> ''), "
		f"lambda item: {{'ic': coalesce({names}[trim(split_part(item, ':', 1))], trim(split_part(item, ':', 1))), "
		f"'amount': TRY_CAST(round(TRY_CAST(trim(split_part(item, ':', 2)) AS DOUBLE)) AS BIGINT)}})"
	)

	return (
		f"list_transform(list_filter({items}, lambda first, i: list_position(list_transform({items}, lambda x: x.ic), first.ic) = i), "
		f"lambda first: {{'ic': first.ic, 'amount': list_sum(list_transform(list_filter({items}, lambda x: x.ic = first.ic), lambda x: x.amount))::BIGINT}})"
	)


def _contact_pi(column):
	# The PI whose ID carries "(contact)", or the only PI.
	items = f"list_filter(string_split(coalesce({column}, ''), ';'), lambda item: trim(item) <> '')"

	return (
		f"coalesce(trim(replace(list_filter({items}, lambda item: item LIKE '%(contact)%')[1], '(contact)', '')), "
		f"CASE WHEN len({items}) = 1 THEN trim({items}[1]) END)"
	)


def _projects_query():
	return f"""
		WITH funding AS (
			SELECT *
			FROM raw_funding
			QUALIFY row_number() OVER (PARTITION BY trim(APPLICATION_ID)) = 1
		)
		SELECT
			TRY_CAST(trim(p.APPLICATION_ID) AS BIGINT) AS application_id,
			TRY_CAST(trim(p.FY) AS SMALLINT) AS fiscal_year,
			{_text("p.CORE_PROJECT_NUM")} AS core_project_num,
			{_text("p.FULL_PROJECT_NUM")} AS full_project_num,
			{_text("p.SUBPROJECT_ID")} AS subproject_id,
			{_text("p.ACTIVITY")} AS activity,
			{_text("p.APPLICATION_TYPE")} AS application_type,
			{_text("p.FUNDING_MECHANISM")} AS funding_mechanism,
			{_text("p.ADMINISTERING_IC")} AS administering_ic,
			{_text("p.IC_NAME")} AS ic_name,
			{_funding_ics("CASE WHEN f.APPLICATION_ID IS NULL THEN p.FUNDING_ICS ELSE f.FUNDING_ICS END")} AS funding_ics,
			{_money("CASE WHEN f.APPLICATION_ID IS NULL THEN p.TOTAL_COST ELSE f.TOTAL_COST END")} AS total_cost,
			{_money("p.DIRECT_COST_AMT")} AS direct_cost,
			{_money("p.INDIRECT_COST_AMT")} AS indirect_cost,
			{_money("CASE WHEN f.APPLICATION_ID IS NULL THEN p.TOTAL_COST_SUB_PROJECT ELSE f.TOTAL_COST_SUB_PROJECT END")} AS total_cost_sub_project,
			CASE upper(trim(p.ARRA_FUNDED)) WHEN 'Y' THEN true WHEN 'N' THEN false END AS arra_funded,
			{_date("p.AWARD_NOTICE_DATE")} AS award_notice_date,
			{_date("p.BUDGET_START")} AS budget_start,
			{_date("p.BUDGET_END")} AS budget_end,
			{_date("p.PROJECT_START")} AS project_start,
			{_date("p.PROJECT_END")} AS project_end,
			{_text("p.PROJECT_TITLE")} AS title,
			{_list("p.NIH_SPENDING_CATS", ";")} AS spending_categories,
			{_list("p.PI_IDS", ";")} AS pi_ids,
			{_list("p.PI_NAMES", ";")} AS pi_names,
			{_contact_pi("p.PI_IDS")} AS contact_pi_id,
			{_text("p.PROGRAM_OFFICER_NAME")} AS program_officer,
			{_text("p.ORG_NAME")} AS org_name,
			{_text("p.ORG_DEPT")} AS org_dept,
			{_text("p.ORG_CITY")} AS org_city,
			{_text("p.ORG_STATE")} AS org_state,
			{_text("p.ORG_COUNTRY")} AS org_country,
			{_text("coalesce(nullif(trim(f.ORG_DUNS), ''), p.ORG_DUNS)")} AS org_duns,
			{_text("p.ORG_IPF_CODE")} AS org_ipf_code,
			{_text("p.ED_INST_TYPE")} AS ed_inst_type,
			{_text("p.STUDY_SECTION")} AS study_section,
			{_text("p.OPPORTUNITY_NUMBER")} AS opportunity_number,
			{_text("p.CFDA_CODE")} AS cfda_code,
			p.source_file
		FROM raw_projects AS p
		LEFT JOIN funding AS f ON trim(f.APPLICATION_ID) = trim(p.APPLICATION_ID)
		ORDER BY fiscal_year, application_id
	"""


def _write(con, query, path):
	"""Write the query's rows to ``path`` as Parquet, atomically."""
	part = path.with_name(f"{path.name}.part")

	try:
		con.execute(f"COPY ({query}) TO '{_sql_text(str(part))}' (FORMAT parquet, COMPRESSION zstd)")
		os.replace(part, path)
	finally:
		part.unlink(missing_ok=True)


def _summary(con, manifest, inputs, projects_path):
	projects = con.execute(f"""
		SELECT count(*), count(DISTINCT core_project_num), min(fiscal_year), max(fiscal_year), sum(total_cost)
		FROM read_parquet('{_sql_text(str(projects_path))}')
	""").fetchone()
	links = con.execute("SELECT count(*), count(DISTINCT pmid) FROM links").fetchone()
	created = [record["created"] for kind in inputs.values() for _, record in kind]

	return {
		"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
		"projects": projects[0],
		"core_projects": projects[1],
		"min_fiscal_year": projects[2],
		"max_fiscal_year": projects[3],
		"total_cost": int(projects[4]) if projects[4] is not None else None,
		"project_publications": links[0],
		"publications": links[1],
		"newest_source_created": max(created) if created else None,
		"sample": manifest.sample,
	}


def _sql_text(text):
	return text.replace("'", "''")


def _sql_ident(name):
	return name.replace('"', '""')
