"""Build the all-papers table and the RDF graph from PubMed's files.

The output directory holds:

- ``parts/{stem}.articles.parquet`` and ``parts/{stem}.deleted.parquet``:
  every record of each input, as read.
- ``parts/{stem}.invalid.json``: the articles of each input that do not
  match the PubMed DTD and were left out (see ``files.write_parts``).
- ``articles.parquet``: one row per PMID from its newest input, with
  deleted PMIDs dropped. ``source_file`` says which input won.
- ``article_mesh.parquet``: one row per article and MeSH descriptor
  (``pmid``, ``ui``, ``major``), the ``mesh`` column of
  ``articles.parquet`` unnested.
- ``latest.parquet``: the index behind it, PMID to the input and
  record position that won.
- ``rdf/{stem}.nt.gz``: triples for the articles whose newest record is
  in that input and that pass the MeSH filter.
- ``build.json``: what each part was made from, so a rerun redoes only
  what changed, and a ``summary`` of the whole build (see ``build``).
  Running the build again after new update files arrive is how a
  build is updated.
"""

import hashlib
import json
import logging
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ckg_utils.io import work_directory, write_text_atomic
from ckg_utils.progress import Progress

from ..sample import keep_pmid
from .files import write_parts, write_rdf


logger = logging.getLogger(__name__)

# Bump when the triples for the same record change, to rewrite every RDF part.
MAPPING_VERSION = 1

STATE_NAME = "build.json"
ARTICLES_NAME = "articles.parquet"
ARTICLE_MESH_NAME = "article_mesh.parquet"
LATEST_NAME = "latest.parquet"
PARTS = "parts"
RDF = "rdf"


@dataclass(frozen=True)
class BuildResult:
	"""What a build did."""

	parsed: int
	parse_skipped: int
	articles: int
	rdf_written: int
	rdf_skipped: int
	rdf_removed: int
	rdf_articles: int
	invalid: tuple = ()


def build(inputs, out, *, sample=None, rate=None, salt="", mesh_filter=None, workers=1, progress=None):
	"""Build ``out`` from ``inputs`` (``InputFile`` objects, oldest first).

	``build.json`` gets a ``summary`` of the result, so the files can be
	described without reading the fetch directory: ``built_utc``,
	``mapping_version``, ``articles``, ``min_year``, ``max_year``,
	``newest_source_modified`` (ISO 8601 times), and ``sample``.

	Args:
		inputs: From ``local_inputs`` or ``remote_inputs``.
		out: Output directory.
		sample: The fetch's sample settings, ``{"rate": ..., "salt": ...}``
			(``Manifest.sample``), or ``None`` for a full copy. Recorded in
			the summary so readers can label sample counts as such.
		rate: Keep only the PMIDs that ``fetch.py`` would keep at this
			rate (0 to 1) and ``salt``, as each file is read. ``None``
			keeps every record. When given, ``{"rate": rate, "salt": salt}``
			is recorded as the sample instead of ``sample``. Changing
			either one makes the next run read every file again.
		salt: The salt for ``rate``.
		mesh_filter: MeSH UIs (from ``load_mesh_filter``); only articles
			with one of them as a descriptor go into the RDF. ``None``
			puts every article in.
		workers: Processes for the per-file passes.
		progress: A ``ckg_utils.progress.Progress``.

	Articles that do not match the PubMed DTD are left out of every
	output. Each one is logged as a warning, and ``BuildResult.invalid``
	lists them all, from every input, including inputs that a rerun did
	not read again.

	Returns:
		A ``BuildResult``.
	"""
	out = Path(out)
	progress = progress or Progress()

	if rate is not None:
		keep_pmid(0, rate, salt)  # raises ValueError for a rate outside 0 to 1
		sample = {"rate": rate, "salt": salt}

	state = _load_state(out)

	(out / PARTS).mkdir(parents=True, exist_ok=True)
	(out / RDF).mkdir(parents=True, exist_ok=True)

	by_stem = {item.stem: item for item in inputs}
	_remove_stale(out, state, by_stem)

	# Pass 1: read every input that changed into Parquet parts.
	def part_key(item):
		return item.key if rate is None else f"{item.key}|rate={rate!r}|salt={salt!r}"

	todo = [
		item for item in inputs
		if state["parts"].get(item.stem) != part_key(item)
		or not _articles_part(out, item).is_file()
		or not _deleted_part(out, item).is_file()
	]

	# A file read again gets a new list; drop the old one so a failed read leaves none behind.
	for item in todo:
		_invalid_part(out, item).unlink(missing_ok=True)

	def parsed(item, _result):
		state["parts"][item.stem] = part_key(item)
		_save_state(out, state)

	_run(
		write_parts,
		[
			(item, (item, _articles_part(out, item), _deleted_part(out, item), _invalid_part(out, item), rate, salt))
			for item in todo
		],
		workers,
		progress,
		"Reading",
		parsed,
	)

	invalid = _invalid_records(out, inputs)

	for record in invalid:
		logger.warning(
			"Left out %s: PMID %s (record %s) does not match the PubMed DTD: %s",
			record["file"], record["pmid"], record["position"], record["error"],
		)

	# Consolidate: the newest record of each PMID, deletions applied.
	progress.begin(1, "step", name="Consolidating")

	try:
		with work_directory(out, "build") as work:
			articles = _consolidate(out, inputs, work)
			selected = _select(out, mesh_filter, work)

		progress.step()
	finally:
		progress.end()

	# Pass 2: write RDF for the inputs whose chosen records changed.
	written = 0
	removed = 0
	rdf_articles = 0
	jobs = []

	for item in inputs:
		positions = selected.get(item.name, ())
		target = _rdf_part(out, item)
		rdf_articles += len(positions)

		if not positions:
			if target.exists() or item.stem in state["rdf"]:
				target.unlink(missing_ok=True)
				state["rdf"].pop(item.stem, None)
				removed += 1

			continue

		fingerprint = _fingerprint(item, positions)

		if state["rdf"].get(item.stem) == fingerprint and target.is_file():
			continue

		jobs.append((item, fingerprint, (item, set(positions), target)))

	_save_state(out, state)

	def rdf_done(job, _result):
		nonlocal written

		item, fingerprint = job
		state["rdf"][item.stem] = fingerprint
		_save_state(out, state)
		written += 1

	_run(
		write_rdf,
		[((item, fingerprint), args) for item, fingerprint, args in jobs],
		workers,
		progress,
		"Writing RDF",
		rdf_done,
	)

	state["summary"] = _summary(out, sample)
	_save_state(out, state)

	rdf_total = sum(1 for item in inputs if selected.get(item.name))

	return BuildResult(
		parsed=len(todo),
		parse_skipped=len(inputs) - len(todo),
		articles=articles,
		rdf_written=written,
		rdf_skipped=rdf_total - written,
		rdf_removed=removed,
		rdf_articles=rdf_articles,
		invalid=tuple(invalid),
	)


def _run(function, jobs, workers, progress, name, done):
	"""Run ``function(*args)`` for each ``(tag, args)``, calling ``done(tag, result)`` as each finishes."""
	progress.begin(len(jobs), "file", name=name)

	try:
		if workers <= 1 or len(jobs) <= 1:
			for tag, args in jobs:
				done(tag, function(*args))
				progress.step()

			return

		# spawn, not fork: DuckDB's threads in this process make fork unsafe.
		context = multiprocessing.get_context("spawn")

		with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
			futures = {pool.submit(function, *args): tag for tag, args in jobs}

			try:
				for future in as_completed(futures):
					done(futures[future], future.result())
					progress.step()
			except BaseException:
				for future in futures:
					future.cancel()

				raise
	finally:
		progress.end()


def _consolidate(out, inputs, work):
	"""Write ``articles.parquet``, ``article_mesh.parquet``, and ``latest.parquet``; return the number of articles."""
	import duckdb

	if not inputs:
		raise ValueError("No inputs to build from")

	articles = [str(_articles_part(out, item)) for item in inputs]
	deleted = [str(_deleted_part(out, item)) for item in inputs]
	ranks = [(item.name, rank) for rank, item in enumerate(inputs)]

	with duckdb.connect() as connection:
		_spill_to(connection, work)
		connection.execute("CREATE TEMP TABLE ranks (source_file VARCHAR, rank BIGINT)")
		connection.executemany("INSERT INTO ranks VALUES (?, ?)", ranks)
		connection.execute(
			"""
			CREATE TEMP TABLE latest AS
			SELECT pmid, arg_max(struct_pack(source_file, position, deleted), rank * 1000000000 + position) AS event
			FROM (
				SELECT pmid, source_file, position, false AS deleted FROM read_parquet($articles)
				UNION ALL
				SELECT pmid, source_file, position, true AS deleted FROM read_parquet($deleted)
			)
			JOIN ranks USING (source_file)
			GROUP BY pmid
			""",
			{"articles": articles, "deleted": deleted},
		)

		_copy(
			connection,
			"""
			SELECT a.* EXCLUDE (position)
			FROM read_parquet($articles) AS a
			JOIN latest AS l
				ON a.pmid = l.pmid
				AND a.source_file = l.event.source_file
				AND a.position = l.event.position
			WHERE NOT l.event.deleted
			ORDER BY a.pmid
			""",
			out / ARTICLES_NAME,
			{"articles": articles},
		)
		_copy(
			connection,
			f"""
			SELECT pmid, m.ui AS ui, m.major AS major
			FROM (SELECT pmid, unnest(mesh) AS m FROM read_parquet('{_sql_path(out / ARTICLES_NAME)}'))
			ORDER BY pmid, ui
			""",
			out / ARTICLE_MESH_NAME,
		)
		_copy(
			connection,
			"""
			SELECT pmid, event.source_file AS source_file, event.position AS position
			FROM latest
			WHERE NOT event.deleted
			ORDER BY pmid
			""",
			out / LATEST_NAME,
		)

		return connection.execute("SELECT count(*) FROM latest WHERE NOT event.deleted").fetchone()[0]


def _spill_to(connection, work):
	"""Have DuckDB put what does not fit in memory in ``work``, not in the directory the script was started from."""
	connection.execute(f"SET temp_directory = '{_sql_path(work / 'spill')}'")


def _copy(connection, query, target, parameters=None):
	"""Write a query's rows to a Parquet file, atomically."""
	part = target.with_name(f"{target.name}.part")
	part.unlink(missing_ok=True)

	connection.execute(
		f"COPY ({query}) TO '{_sql_path(part)}' (FORMAT parquet, COMPRESSION zstd)",
		parameters or {},
	)
	os.replace(part, target)


def _select(out, mesh_filter, work):
	"""Return ``{source_file: sorted positions}`` of the articles that go into the RDF."""
	import duckdb

	where = ""
	parameters = {}

	if mesh_filter is not None:
		where = "WHERE list_has_any(list_transform(a.mesh, lambda m: m.ui), $uis)"
		parameters["uis"] = list(mesh_filter)

	with duckdb.connect() as connection:
		_spill_to(connection, work)
		rows = connection.execute(
			f"""
			SELECT l.source_file, l.position
			FROM read_parquet('{_sql_path(out / LATEST_NAME)}') AS l
			JOIN read_parquet('{_sql_path(out / ARTICLES_NAME)}') AS a USING (pmid)
			{where}
			ORDER BY l.source_file, l.position
			""",
			parameters,
		).fetchall()

	chosen = {}

	for source_file, position in rows:
		chosen.setdefault(source_file, []).append(position)

	return chosen


def _summary(out, sample):
	"""Describe the finished ``articles.parquet`` for ``build.json``."""
	import duckdb

	with duckdb.connect() as connection:
		articles, min_year, max_year, newest = connection.execute(
			f"""
			SELECT count(*), min(year), max(year), max(source_modified)
			FROM read_parquet('{_sql_path(out / ARTICLES_NAME)}')
			"""
		).fetchone()

	return {
		"built_utc": _iso(datetime.now(timezone.utc)),
		"mapping_version": MAPPING_VERSION,
		"articles": articles,
		"min_year": min_year,
		"max_year": max_year,
		"newest_source_modified": _iso(newest),
		"sample": dict(sample) if sample else None,
	}


def _iso(moment):
	"""An aware time as ISO 8601 in UTC, such as ``2026-01-02T03:04:05Z``."""
	if moment is None:
		return None

	return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fingerprint(item, positions):
	"""Changes whenever the RDF part for ``item`` would: new contents, a new choice of records, or a new mapping."""
	digest = hashlib.sha256()
	digest.update(f"{MAPPING_VERSION}\n{item.key}\n".encode())
	digest.update(",".join(map(str, positions)).encode())

	return digest.hexdigest()


def _remove_stale(out, state, by_stem):
	"""Delete the parts of inputs that are gone (such as an older baseline year)."""
	for kind in ("parts", "rdf"):
		for stem in list(state[kind]):
			if stem not in by_stem:
				del state[kind][stem]

	for path in (out / PARTS).glob("*.*"):
		if path.name.split(".", 1)[0] not in by_stem:
			path.unlink()

	for path in (out / RDF).glob("*.nt.gz"):
		if path.name.removesuffix(".nt.gz") not in by_stem:
			path.unlink()

	_save_state(out, state)


def _articles_part(out, item):
	return out / PARTS / f"{item.stem}.articles.parquet"


def _deleted_part(out, item):
	return out / PARTS / f"{item.stem}.deleted.parquet"


def _invalid_part(out, item):
	return out / PARTS / f"{item.stem}.invalid.json"


def _invalid_records(out, inputs):
	"""The articles left out of every input, in input order; an input with no list has none."""
	records = []

	for item in inputs:
		path = _invalid_part(out, item)

		if path.is_file():
			records.extend(json.loads(path.read_text(encoding="utf-8")))

	return records


def _rdf_part(out, item):
	return out / RDF / f"{item.stem}.nt.gz"


def _sql_path(path):
	return str(path).replace("'", "''")


def _load_state(out):
	path = Path(out) / STATE_NAME

	if path.exists():
		state = json.loads(path.read_text(encoding="utf-8"))
	else:
		state = {}

	state.setdefault("parts", {})
	state.setdefault("rdf", {})

	return state


def _save_state(out, state):
	text = json.dumps(state, indent="\t", sort_keys=True) + "\n"
	write_text_atomic(Path(out) / STATE_NAME, text, newline="")
