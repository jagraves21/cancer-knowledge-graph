"""Write Parquet tables from a local ClinicalTrials.gov directory (filled by ``fetch_mirror``).

The output directory holds ClinicalTrials.gov data only, keyed by the
site's own IDs. ``rows.TABLES`` lists every column:

- ``trials.parquet``: one row per trial.
- ``trial_mesh.parquet``: one row per trial and MeSH term, for its
  conditions and its treatments, with the site's name for the term.
- ``trial_interventions.parquet``: one row per trial and treatment, in
  the sponsor's words.
- ``trial_publications.parquet``: one row per trial and PMID.
- ``trial_grants.parquet``: one row per trial and grant or contract.
- ``build.json``: a ``summary`` of what the files were made from, and
  the trials left ``invalid``.

The ZIP is read in slices by worker processes, each writing its rows to
Parquet parts, which DuckDB then sorts into the finished files. Every
run reads everything again.
"""

import json
import logging
import multiprocessing
import os
import tempfile
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from ckg_utils.io import write_text_atomic
from ckg_utils.parquet import ParquetWriter
from ckg_utils.progress import Progress

from ..download.manifest import MANIFEST_NAME, Manifest
from ..parse import read_trial
from .rows import SORT, TABLES, TRIAL_GRANTS, TRIAL_INTERVENTIONS, TRIAL_MESH, TRIAL_PUBLICATIONS, TRIALS, trial_rows


logger = logging.getLogger(__name__)

STATE_NAME = "build.json"

# Trials in a slice: small enough for the progress bar to move.
SLICE = 20_000


@dataclass(frozen=True)
class BuildResult:
	"""What ``build`` wrote: the rows of each table, and the trials left out."""

	trials: int
	trial_mesh: int
	trial_interventions: int
	trial_publications: int
	trial_grants: int
	invalid: tuple = ()


def build(source, out, *, workers=1, progress=None):
	"""Write the Parquet files and ``build.json`` for the directory ``source`` to ``out``.

	Each file is written to a temporary name and moved into place, and
	``build.json`` is written last. Its ``summary`` holds ``built_utc``
	(ISO 8601, UTC), ``data_timestamp`` (the site's time for the data),
	``trials``, ``interventional_trials``, ``min_first_posted`` and
	``max_first_posted``, ``trial_publications`` and ``publications``
	(rows and distinct PMIDs), ``trial_grants`` and ``core_projects``
	(rows and distinct core project numbers), ``sample``
	(``{"rate": ..., "salt": ...}``, or ``null``), and ``years``
	(``{"first": ..., "last": ...}``, or ``null`` for all).

	A file in the ZIP that cannot be read as a trial is left out of
	every table. Each is logged as a warning and listed under
	``invalid`` in ``build.json``.

	Args:
		source: A directory filled by ``fetch_mirror``.
		out: Output directory; created if needed.
		workers: Processes for reading the trials.
		progress: A ``ckg_utils.progress.Progress`` told of each slice
			of trials read, then of each Parquet file written.

	Returns:
		A ``BuildResult``.

	Raises:
		FileNotFoundError: If ``source`` was not filled by ``fetch_mirror``.
		ValueError: If the ZIP does not hold as many trials as the
			manifest records.
	"""
	import duckdb

	source = Path(source)
	out = Path(out)
	progress = progress or Progress()

	if not (source / MANIFEST_NAME).is_file():
		raise FileNotFoundError(f"{source} has no {MANIFEST_NAME}; fill it with fetch.py first")

	manifest = Manifest.load(source)

	if manifest.studies is None or not manifest.path.is_file():
		raise FileNotFoundError(f"{source} has no {manifest.path.name}; fetch it again with fetch.py")

	with zipfile.ZipFile(manifest.path) as archive:
		count = len(archive.namelist())

	if count != manifest.studies["trials"]:
		raise ValueError(f"{manifest.path} holds {count} trials, but the manifest records {manifest.studies['trials']}")

	out.mkdir(parents=True, exist_ok=True)

	with tempfile.TemporaryDirectory(prefix=".build-", dir=out) as work:
		work = Path(work)
		invalid = _read(manifest.path, work, count, workers, progress)

		with duckdb.connect() as connection:
			connection.execute(f"SET temp_directory = '{_sql_text(work / 'spill')}'")
			_write(connection, work, out, progress)
			rows, summary = _summary(connection, manifest, out)

	for record in invalid:
		logger.warning("Left out %s: %s", record["file"], record["error"])

	state = {"summary": summary, "invalid": invalid}
	write_text_atomic(out / STATE_NAME, json.dumps(state, indent="\t", sort_keys=True) + "\n", newline="")

	return BuildResult(**rows, invalid=tuple(invalid))


def _read(path, work, count, workers, progress):
	"""Write every trial's rows to Parquet parts in ``work``; return the trials left out."""
	starts = range(0, count, SLICE)
	jobs = [(str(path), str(work), start, SLICE) for start in starts]
	invalid = {}

	progress.begin(count, "trial", name="Reading")

	try:
		if workers <= 1 or len(jobs) <= 1:
			for job in jobs:
				invalid[job[2]] = _read_slice(*job)
				progress.step(min(SLICE, count - job[2]))
		else:
			# spawn, not fork: DuckDB's threads in this process make fork unsafe.
			context = multiprocessing.get_context("spawn")

			with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
				futures = {pool.submit(_read_slice, *job): job[2] for job in jobs}

				try:
					for future in as_completed(futures):
						start = futures[future]
						invalid[start] = future.result()
						progress.step(min(SLICE, count - start))
				except BaseException:
					for future in futures:
						future.cancel()

					raise
	finally:
		progress.end()
		_open_archive.cache_clear()

	return [record for start in starts for record in invalid[start]]


@lru_cache(maxsize=1)
def _open_archive(path):
	# Listing 600,000 files takes seconds, so a worker does it once.
	return zipfile.ZipFile(path)


def _read_slice(path, work, start, size):
	"""Write the rows of ``size`` trials from ``start`` on; return ``{"file", "error"}`` for each left out."""
	archive = _open_archive(path)
	invalid = []
	writers = {
		table: ParquetWriter(Path(work) / f"{table}.{start:08d}.parquet", columns)
		for table, columns in TABLES.items()
	}

	try:
		for name in archive.namelist()[start:start + size]:
			try:
				rows = trial_rows(read_trial(archive, name))
			except (ValueError, KeyError, TypeError, AttributeError) as error:
				invalid.append({"file": name, "error": f"{type(error).__name__}: {error}"})
				continue

			for table, values in rows.items():
				writers[table].write_all(values)
	except BaseException:
		for writer in writers.values():
			writer.abort()

		raise

	for writer in writers.values():
		writer.close()

	return invalid


def _write(connection, work, out, progress):
	"""Sort each table's parts into its finished file."""
	progress.begin(len(TABLES), "file", name="Writing")

	try:
		for table in TABLES:
			target = out / f"{table}.parquet"
			part = target.with_name(f"{target.name}.part")

			try:
				connection.execute(
					f"COPY (SELECT * FROM read_parquet('{_sql_text(work / table)}.*.parquet') ORDER BY {SORT[table]}) "
					f"TO '{_sql_text(part)}' (FORMAT parquet, COMPRESSION zstd)"
				)
				os.replace(part, target)
			finally:
				part.unlink(missing_ok=True)

			progress.step()
	finally:
		progress.end()


def _summary(connection, manifest, out):
	"""Count the finished files: ``{table: rows}``, and the summary for ``build.json``."""

	def one(table, columns):
		return connection.execute(f"SELECT {columns} FROM read_parquet('{_sql_text(out / table)}.parquet')").fetchone()

	rows = {table: one(table, "count(*)")[0] for table in TABLES}
	interventional, first, last = one(
		TRIALS, "count(*) FILTER (study_type = 'INTERVENTIONAL'), min(first_posted), max(first_posted)"
	)

	return rows, {
		"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
		"data_timestamp": manifest.studies["data_timestamp"],
		"trials": rows[TRIALS],
		"interventional_trials": interventional,
		"min_first_posted": first.isoformat() if first else None,
		"max_first_posted": last.isoformat() if last else None,
		"trial_mesh": rows[TRIAL_MESH],
		"trial_interventions": rows[TRIAL_INTERVENTIONS],
		"trial_publications": rows[TRIAL_PUBLICATIONS],
		"publications": one(TRIAL_PUBLICATIONS, "count(DISTINCT pmid)")[0],
		"trial_grants": rows[TRIAL_GRANTS],
		"core_projects": one(TRIAL_GRANTS, "count(DISTINCT core_project_num)")[0],
		"sample": manifest.sample,
		"years": manifest.years,
	}


def _sql_text(path):
	return str(path).replace("'", "''")
