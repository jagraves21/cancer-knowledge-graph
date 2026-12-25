"""Write Parquet tables from a local Drugs@FDA directory (filled by ``fetch``).

The output directory holds Drugs@FDA data only, keyed by the FDA's own
application numbers. ``rows.TABLES`` lists every column:

- ``applications.parquet``: one row per application to market a drug.
- ``products.parquet``: one row per product (a strength and form) of an
  application.
- ``submissions.parquet``: one row per submission: the original
  application and each supplement to it.
- ``build.json``: a ``summary`` of what the files were made from, and
  the lines left ``invalid``.
"""

import json
import logging
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ckg_utils.io import write_text_atomic
from ckg_utils.parquet import ParquetWriter
from ckg_utils.progress import Progress

from ..download.manifest import MANIFEST_NAME, Manifest
from .rows import APPLICATIONS, PRODUCTS, SUBMISSIONS, TABLES, Reader


logger = logging.getLogger(__name__)

STATE_NAME = "build.json"


@dataclass(frozen=True)
class BuildResult:
	"""What ``build`` wrote: the rows of each table, and the lines left out."""

	applications: int
	products: int
	submissions: int
	invalid: tuple = ()


def build(source, out, *, progress=None):
	"""Write the Parquet files and ``build.json`` for the directory ``source`` to ``out``.

	Each file is written to a temporary name and moved into place, and
	``build.json`` is written last. Its ``summary`` holds ``built_utc``
	and ``last_modified`` (when the FDA wrote the ZIP), both ISO 8601 in
	UTC, the rows of each table, ``approved_applications``, and
	``min_first_approved`` and ``max_first_approved``.

	A line that cannot be read is left out. Each is logged as a warning
	and listed under ``invalid`` in ``build.json``.

	Args:
		source: A directory filled by ``fetch``.
		out: Output directory; created if needed.
		progress: A ``ckg_utils.progress.Progress`` told of each Parquet
			file written.

	Returns:
		A ``BuildResult``.

	Raises:
		FileNotFoundError: If ``source`` was not filled by ``fetch``.
		ValueError: If a table lacks a column this package needs.
	"""
	source = Path(source)
	out = Path(out)
	progress = progress or Progress()

	if not (source / MANIFEST_NAME).is_file():
		raise FileNotFoundError(f"{source} has no {MANIFEST_NAME}; fill it with fetch.py first")

	manifest = Manifest.load(source)

	if manifest.zip is None or not manifest.path.is_file():
		raise FileNotFoundError(f"{source} has no {manifest.path.name}; fetch it again with fetch.py")

	with zipfile.ZipFile(manifest.path) as archive:
		reader = Reader(archive)
		tables = reader.rows()

	out.mkdir(parents=True, exist_ok=True)
	progress.begin(len(TABLES), "file", name="Writing")

	try:
		for table, columns in TABLES.items():
			with ParquetWriter(out / f"{table}.parquet", columns) as writer:
				writer.write_all(tables[table])

			progress.step()
	finally:
		progress.end()

	for record in reader.invalid:
		logger.warning("Left out %s, %s: %s", record["file"], record["where"], record["error"])

	state = {"summary": _summary(manifest, tables), "invalid": reader.invalid}
	write_text_atomic(out / STATE_NAME, json.dumps(state, indent="\t", sort_keys=True) + "\n", newline="")

	return BuildResult(
		applications=len(tables[APPLICATIONS]),
		products=len(tables[PRODUCTS]),
		submissions=len(tables[SUBMISSIONS]),
		invalid=tuple(reader.invalid),
	)


def _summary(manifest, tables):
	"""Describe the finished files, for ``build.json``."""
	approved = [row["first_approved"] for row in tables[APPLICATIONS] if row["first_approved"]]

	return {
		"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
		"last_modified": manifest.zip["last_modified"],
		**{table: len(rows) for table, rows in tables.items()},
		"approved_applications": len(approved),
		"min_first_approved": min(approved).isoformat() if approved else None,
		"max_first_approved": max(approved).isoformat() if approved else None,
	}
