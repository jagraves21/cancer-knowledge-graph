"""Write Parquet files from a MeSH descriptor file (``desc{year}.gz`` or ``.xml``).

The output directory holds MeSH data only, keyed by descriptor UI:

- ``descriptors.parquet``: one row per descriptor, its UI, preferred
  name, ``DescriptorClass`` and the year it joined MeSH. Sorted by ``ui``.
- ``tree_numbers.parquet``: one row per descriptor and tree number, with
  the parent tree number (``NULL`` at the top of a category). A
  descriptor can sit in several places in the tree; check tags sit in
  none. Sorted by ``tree_number``.
- ``build.json``: a ``summary`` of what the files were made from.
"""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ckg_utils.io import write_text_atomic
from ckg_utils.parquet import ParquetWriter

from ..parse import iter_descriptors
from ..tree import parent


STATE_NAME = "build.json"
DESCRIPTORS_NAME = "descriptors.parquet"
TREE_NUMBERS_NAME = "tree_numbers.parquet"

DESCRIPTOR_COLUMNS = {"ui": "VARCHAR", "name": "VARCHAR", "descriptor_class": "VARCHAR", "year_introduced": "SMALLINT"}
TREE_NUMBER_COLUMNS = {"ui": "VARCHAR", "tree_number": "VARCHAR", "parent": "VARCHAR"}

_YEAR = re.compile(r"^desc(\d{4})\b")


@dataclass(frozen=True)
class BuildResult:
	"""What ``build`` wrote."""

	descriptors: int
	tree_numbers: int
	mesh_year: int | None


def build(source, out):
	"""Write the Parquet files and ``build.json`` for ``source`` to ``out``.

	The whole file is read before anything is written, so a file that
	does not parse leaves ``out`` as it was. Each file is written to a
	temporary name and moved into place, and ``build.json`` is written
	last.

	``build.json`` holds a ``summary``: ``built_utc`` (ISO 8601, UTC),
	``source_file``, ``mesh_year`` (from the file name, or ``null``),
	``descriptors``, and ``tree_numbers``.

	Args:
		source: Path to ``desc{year}.gz`` or ``.xml`` (gzip or not). The
			MeSH year is taken from its name when it has one.
		out: Output directory; created if needed.

	Returns:
		A ``BuildResult``.

	Raises:
		MeshParseError: If the file is not valid MeSH descriptor XML.
		OSError: If it cannot be read or the output cannot be written.
	"""
	source = Path(source)
	out = Path(out)

	descriptors = []
	trees = []

	for descriptor in iter_descriptors(source):
		descriptors.append(
			{
				"ui": descriptor.ui,
				"name": descriptor.name,
				"descriptor_class": descriptor.descriptor_class,
				"year_introduced": descriptor.year_introduced,
			}
		)

		for number in descriptor.tree_numbers:
			trees.append({"ui": descriptor.ui, "tree_number": number, "parent": parent(number)})

	descriptors.sort(key=lambda row: row["ui"])
	trees.sort(key=lambda row: (row["tree_number"], row["ui"]))

	match = _YEAR.match(source.name)
	mesh_year = int(match.group(1)) if match else None

	out.mkdir(parents=True, exist_ok=True)

	with ParquetWriter(out / DESCRIPTORS_NAME, DESCRIPTOR_COLUMNS) as writer:
		writer.write_all(descriptors)

	with ParquetWriter(out / TREE_NUMBERS_NAME, TREE_NUMBER_COLUMNS) as writer:
		writer.write_all(trees)

	summary = {
		"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
		"source_file": source.name,
		"mesh_year": mesh_year,
		"descriptors": len(descriptors),
		"tree_numbers": len(trees),
	}
	text = json.dumps({"summary": summary}, indent="\t", sort_keys=True) + "\n"
	write_text_atomic(out / STATE_NAME, text, newline="")

	return BuildResult(descriptors=len(descriptors), tree_numbers=len(trees), mesh_year=mesh_year)
