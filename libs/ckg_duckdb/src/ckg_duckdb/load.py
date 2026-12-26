"""Write a DuckDB file with one table per Parquet file."""

import json
import os
import re
import shutil
from pathlib import Path

import duckdb


INFO_TABLE = "database_info"

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load_tables(tables, out_path, *, info=None, overwrite=False):
	"""Write a DuckDB file with one table per entry of ``tables``.

	The file is written to ``<out_path>.part`` and moved into place, so a
	reader never sees a half-written database.

	Args:
		tables: ``{table name: Parquet file}``, such as
			``{"descriptors": Path("data/mesh/build2027/descriptors.parquet")}``.
			Names are letters, digits, and ``_``, not starting with a digit.
		out_path: The DuckDB file to write.
		info: A ``dict`` written as the one-row ``database_info`` table, one
			column per key; nested values are kept as structs and lists.
			``None`` writes no ``database_info`` table.
		overwrite: Replace ``out_path`` if it exists.

	Returns:
		The table names, in the order of ``tables``, then ``database_info``
		when ``info`` is given.

	Raises:
		FileExistsError: ``out_path`` exists and ``overwrite`` is false.
		FileNotFoundError: A Parquet file does not exist.
		ValueError: ``tables`` is empty, a name is not a valid table name,
			or a name is ``database_info`` while ``info`` is given.
		duckdb.Error: DuckDB cannot read a file, for example one that is
			not Parquet.
	"""
	tables = {name: Path(path) for name, path in tables.items()}
	out_path = Path(out_path)

	_check(tables, out_path, info=info, overwrite=overwrite)

	out_path.parent.mkdir(parents=True, exist_ok=True)
	part = out_path.with_name(f"{out_path.name}.part")
	info_file = out_path.with_name(f"{out_path.name}.info.json")
	_remove(part)

	try:
		with duckdb.connect(str(part)) as connection:
			for name, path in tables.items():
				connection.execute(f'CREATE TABLE "{name}" AS SELECT * FROM read_parquet(\'{_sql(path)}\')')

			if info is not None:
				info_file.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
				connection.execute(
					f"CREATE TABLE {INFO_TABLE} AS SELECT * FROM read_json('{_sql(info_file)}', format = 'unstructured')"
				)

		os.replace(part, out_path)
	finally:
		_remove(part)
		info_file.unlink(missing_ok=True)

	names = list(tables)

	if info is not None:
		names.append(INFO_TABLE)

	return names


def load_files(paths, out_path, *, info=None, overwrite=False):
	"""Load Parquet files, each as a table named after its stem.

	``data/mesh/build2027/descriptors.parquet`` becomes ``descriptors``.
	See ``load_tables`` for the other arguments and the return value.

	Raises:
		ValueError: Two paths have the same stem. Otherwise as
			``load_tables``.
	"""
	tables = {}

	for path in map(Path, paths):
		if path.stem in tables:
			raise ValueError(f"Two files would be table {path.stem}: {tables[path.stem]} and {path}")

		tables[path.stem] = path

	return load_tables(tables, out_path, info=info, overwrite=overwrite)


def load(build_dir, out_path, *, overwrite=False):
	"""Load a source's build directory.

	Every ``*.parquet`` directly in ``build_dir`` becomes a table named
	after the file, and the ``summary`` in ``build_dir/build.json``
	becomes ``database_info``. Subdirectories, such as ``rdf/``, and
	other files are ignored.

	Returns:
		The table names: the Parquet files sorted by name, then
		``database_info``.

	Raises:
		FileNotFoundError: ``build_dir`` has no ``build.json``.
		ValueError: ``build.json`` has no ``summary`` object, or
			``build_dir`` has no Parquet files. Otherwise as ``load_files``.
	"""
	build_dir = Path(build_dir)
	summary = read_summary(build_dir)

	if summary is None:
		raise FileNotFoundError(f"No build.json in {build_dir}")

	return load_files(parquet_files(build_dir), out_path, info=summary, overwrite=overwrite)


def parquet_files(directory):
	"""The ``*.parquet`` files directly in ``directory``, sorted by name.

	Raises:
		ValueError: There are none.
	"""
	directory = Path(directory)
	paths = sorted(path for path in directory.glob("*.parquet") if path.is_file())

	if not paths:
		raise ValueError(f"No Parquet files in {directory}")

	return paths


def read_summary(build_dir):
	"""The ``summary`` object in ``build_dir/build.json``, or ``None`` if there is no ``build.json``.

	Raises:
		ValueError: ``build.json`` is not JSON or has no ``summary`` object.
	"""
	build_json = Path(build_dir) / "build.json"

	if not build_json.is_file():
		return None

	try:
		summary = json.loads(build_json.read_text(encoding="utf-8")).get("summary")
	except (json.JSONDecodeError, AttributeError) as error:
		raise ValueError(f"{build_json} is not a JSON object: {error}") from error

	if not isinstance(summary, dict):
		raise ValueError(f"{build_json} has no summary object")

	return summary


def _check(tables, out_path, *, info, overwrite):
	if not tables:
		raise ValueError("No tables to load")

	for name, path in tables.items():
		if not _NAME.match(name):
			raise ValueError(f"Not a valid table name: {name!r} (letters, digits, and _, not starting with a digit)")

		if info is not None and name == INFO_TABLE:
			raise ValueError(f"A table cannot be named {INFO_TABLE} when info is given")

		if not path.is_file():
			raise FileNotFoundError(f"No file at {path}")

	if info is not None and not isinstance(info, dict):
		raise ValueError("info must be a dict")

	if out_path.exists() and not overwrite:
		raise FileExistsError(f"{out_path} exists; pass overwrite to replace it")


def _remove(part):
	"""Remove a DuckDB file, its write-ahead log, and its directory of temporary files."""
	part.unlink(missing_ok=True)
	part.with_name(f"{part.name}.wal").unlink(missing_ok=True)
	shutil.rmtree(part.with_name(f"{part.name}.tmp"), ignore_errors=True)


def _sql(value):
	"""``value`` as the inside of a single-quoted SQL string."""
	return str(value).replace("'", "''")
