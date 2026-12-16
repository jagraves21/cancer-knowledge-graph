"""Write a DuckDB database from a MeSH descriptor file (``desc{year}.gz`` or ``.xml``).

The database holds MeSH data only, keyed by descriptor UI. Tables:

- ``descriptors``: one row per descriptor, its UI, preferred name and
  ``DescriptorClass``.
- ``tree_numbers``: one row per descriptor and tree number, with the
  parent tree number (``NULL`` at the top of a category). A descriptor
  can sit in several places in the tree; check tags sit in none.
  Sorted by ``tree_number``, so "everything under C04" is a range scan.
- ``database_info``: one row describing what the file was made from.
"""

import os
import re
from dataclasses import dataclass
from pathlib import Path

from ..parse import iter_descriptors
from ..tree import parent


# Bump when a table or column changes.
SCHEMA_VERSION = 1

_YEAR = re.compile(r"^desc(\d{4})\b")


@dataclass(frozen=True)
class DatabaseResult:
	"""What ``make_database`` wrote."""

	descriptors: int
	tree_numbers: int
	mesh_year: int | None


def make_database(source, out):
	"""Write ``out`` from the descriptor file ``source``.

	The file is written as ``<out>.part`` and moved into place at the
	end, so ``out`` is either the old database or the complete new one,
	never a partial file.

	Args:
		source: Path to ``desc{year}.gz`` or ``.xml`` (gzip or not). The
			MeSH year is taken from its name when it has one.
		out: The database file to write; replaced if it exists.

	Returns:
		A ``DatabaseResult``.

	Raises:
		MeshParseError: If the file is not valid MeSH descriptor XML.
		OSError: If it cannot be read.
	"""
	import duckdb

	source = Path(source)
	out = Path(out)

	descriptors = {"ui": [], "name": [], "descriptor_class": []}
	trees = {"ui": [], "tree_number": [], "parent": []}

	for descriptor in iter_descriptors(source):
		descriptors["ui"].append(descriptor.ui)
		descriptors["name"].append(descriptor.name)
		descriptors["descriptor_class"].append(descriptor.descriptor_class)

		for number in descriptor.tree_numbers:
			trees["ui"].append(descriptor.ui)
			trees["tree_number"].append(number)
			trees["parent"].append(parent(number))

	match = _YEAR.match(source.name)
	mesh_year = int(match.group(1)) if match else None

	out.parent.mkdir(parents=True, exist_ok=True)
	part = out.with_name(f"{out.name}.part")
	_remove(part)

	try:
		with duckdb.connect(str(part)) as connection:
			connection.execute(
				"""
				CREATE TABLE descriptors AS
				SELECT unnest($ui) AS ui, unnest($name) AS name, unnest($descriptor_class) AS descriptor_class
				ORDER BY ui
				""",
				descriptors,
			)
			connection.execute("ALTER TABLE descriptors ADD PRIMARY KEY (ui)")
			connection.execute(
				"""
				CREATE TABLE tree_numbers AS
				SELECT unnest($ui) AS ui, unnest($tree_number) AS tree_number, unnest($parent) AS parent
				ORDER BY tree_number
				""",
				trees,
			)
			connection.execute(
				"""
				CREATE TABLE database_info AS
				SELECT
					$schema_version::INTEGER AS schema_version,
					now()::TIMESTAMPTZ AS created_utc,
					$source_file::VARCHAR AS source_file,
					$mesh_year::INTEGER AS mesh_year,
					(SELECT count(*) FROM descriptors) AS descriptors,
					(SELECT count(*) FROM tree_numbers) AS tree_numbers
				""",
				{"schema_version": SCHEMA_VERSION, "source_file": source.name, "mesh_year": mesh_year},
			)
			connection.execute("CHECKPOINT")

		os.replace(part, out)
		Path(f"{out}.wal").unlink(missing_ok=True)
	finally:
		_remove(part)

	return DatabaseResult(
		descriptors=len(descriptors["ui"]),
		tree_numbers=len(trees["ui"]),
		mesh_year=mesh_year,
	)


def _remove(path):
	Path(path).unlink(missing_ok=True)
	Path(f"{path}.wal").unlink(missing_ok=True)
