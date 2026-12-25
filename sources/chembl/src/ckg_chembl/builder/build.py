"""Write Parquet tables from a local ChEMBL directory (filled by ``fetch``).

The output directory holds ChEMBL data only, keyed by ChEMBL's own IDs.
``rows.TABLES`` lists every column:

- ``drugs.parquet``: one row per approved drug.
- ``drug_names.parquet``: one row per drug and name.
- ``drug_indications.parquet``: one row per drug and disease it is
  approved for, with the disease's MeSH UI.
- ``indication_refs.parquet``: one row per piece of evidence for one of
  those: a label, a regulator's page, or a trial.
- ``build.json``: a ``summary`` of what the files were made from.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ckg_utils.io import write_text_atomic
from ckg_utils.parquet import ParquetWriter
from ckg_utils.progress import Progress

from ..download.client import INDICATIONS, MOLECULES
from ..download.manifest import MANIFEST_NAME, Manifest
from .rows import DRUG_INDICATIONS, DRUG_NAMES, DRUGS, INDICATION_REFS, TABLES, drug_rows, indication_rows


STATE_NAME = "build.json"


@dataclass(frozen=True)
class BuildResult:
	"""What ``build`` wrote: the rows of each table."""

	drugs: int
	drug_names: int
	drug_indications: int
	indication_refs: int


def build(source, out, *, progress=None):
	"""Write the Parquet files and ``build.json`` for the directory ``source`` to ``out``.

	Each file is written to a temporary name and moved into place, and
	``build.json`` is written last. Its ``summary`` holds ``built_utc``
	(ISO 8601, UTC), ``release`` and ``release_date`` (ChEMBL's), the
	rows of each table, and ``diseases`` (distinct MeSH UIs).

	Args:
		source: A directory filled by ``fetch``.
		out: Output directory; created if needed.
		progress: A ``ckg_utils.progress.Progress`` told of each Parquet
			file written.

	Returns:
		A ``BuildResult``.

	Raises:
		FileNotFoundError: If ``source`` was not filled by ``fetch``.
		ValueError: If pages are missing from ``source``.
	"""
	source = Path(source)
	out = Path(out)
	progress = progress or Progress()

	if not (source / MANIFEST_NAME).is_file():
		raise FileNotFoundError(f"{source} has no {MANIFEST_NAME}; fill it with fetch.py first")

	manifest = Manifest.load(source)
	tables = {table: [] for table in TABLES}

	for resource, convert in ((MOLECULES, drug_rows), (INDICATIONS, indication_rows)):
		for record in manifest.read(resource):
			for table, rows in convert(record).items():
				tables[table] += rows

	out.mkdir(parents=True, exist_ok=True)
	progress.begin(len(TABLES), "file", name="Writing")

	try:
		for table, columns in TABLES.items():
			with ParquetWriter(out / f"{table}.parquet", columns) as writer:
				writer.write_all(tables[table])

			progress.step()
	finally:
		progress.end()

	counts = {table: len(rows) for table, rows in tables.items()}
	summary = {
		"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
		"release": manifest.release,
		"release_date": manifest.data["release_date"],
		**counts,
		"diseases": len({row["mesh_ui"] for row in tables[DRUG_INDICATIONS] if row["mesh_ui"]}),
	}
	write_text_atomic(out / STATE_NAME, json.dumps({"summary": summary}, indent="\t", sort_keys=True) + "\n", newline="")

	return BuildResult(
		drugs=counts[DRUGS],
		drug_names=counts[DRUG_NAMES],
		drug_indications=counts[DRUG_INDICATIONS],
		indication_refs=counts[INDICATION_REFS],
	)
