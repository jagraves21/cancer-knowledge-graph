"""Write rows to a Parquet file through DuckDB."""

import json
import os
from datetime import date, datetime
from pathlib import Path


class ParquetWriter:
	"""Write dict rows to ``path`` with fixed column types.

	Rows are spooled to a newline-delimited JSON file next to ``path``
	and turned into Parquet by DuckDB on ``close``, so memory use stays
	flat however many rows there are. ``path`` is written atomically
	(``<path>.part``, then renamed) and never holds a partial file. A
	writer closed with no rows still writes a valid, empty file with
	the columns. Use as a context manager; an exception aborts and
	removes everything.

	Args:
		path: Output file.
		columns: ``{name: DuckDB type}`` in column order, such as
			``{"pmid": "BIGINT", "mesh": "STRUCT(ui VARCHAR, major BOOLEAN)[]"}``.
			Row keys must match.
		compression: Parquet codec (default ``"zstd"``).
	"""

	def __init__(self, path, columns, *, compression="zstd"):
		self.path = Path(path)
		self.path.parent.mkdir(parents=True, exist_ok=True)
		self.part = self.path.with_name(f"{self.path.name}.part")
		self.spool = self.path.with_name(f"{self.path.name}.rows.jsonl")
		self.columns = dict(columns)
		self.compression = compression
		self.count = 0
		self._names = list(self.columns)
		self._file = self.spool.open("w", encoding="utf-8", newline="\n")

	def write(self, row):
		"""Add one row (a ``dict`` keyed by column name)."""
		if row.keys() != self.columns.keys():
			missing = sorted(self.columns.keys() - row.keys())
			extra = sorted(row.keys() - self.columns.keys())
			raise KeyError(f"Row columns do not match: missing {missing}, unexpected {extra}")

		self._file.write(json.dumps([row[name] for name in self._names], default=_json_value, ensure_ascii=False))
		self._file.write("\n")
		self.count += 1

	def write_all(self, rows):
		for row in rows:
			self.write(row)

	def close(self):
		"""Convert the rows to Parquet and move the file into place."""
		import duckdb

		self._file.close()

		try:
			self.part.unlink(missing_ok=True)

			with duckdb.connect() as connection:
				connection.execute(
					f"COPY ({self._query()}) TO '{_sql(self.part)}' (FORMAT parquet, COMPRESSION {self.compression})"
				)

			os.replace(self.part, self.path)
		finally:
			self.spool.unlink(missing_ok=True)
			self.part.unlink(missing_ok=True)

	def abort(self):
		"""Discard everything written."""
		self._file.close()
		self.spool.unlink(missing_ok=True)
		self.part.unlink(missing_ok=True)

	def _query(self):
		# Each line is a JSON array, read as one JSON value, then cast
		# column by column, so nested lists and structs keep their types.
		casts = ", ".join(
			f"{_extract(index, kind)} AS {_identifier(name)}"
			for index, (name, kind) in enumerate(self.columns.items())
		)

		if self.count == 0:
			nulls = ", ".join(f"CAST(NULL AS {kind}) AS {_identifier(name)}" for name, kind in self.columns.items())

			return f"SELECT {nulls} LIMIT 0"

		return (
			f"SELECT {casts} FROM read_json('{_sql(self.spool)}', format='newline_delimited', "
			f"records=false, columns={{json: 'JSON'}})"
		)

	def __enter__(self):
		return self

	def __exit__(self, exc_type, exc, traceback):
		if exc_type is None:
			self.close()
		else:
			self.abort()


def _extract(index, kind):
	# ->> gives a plain string (NULL for JSON null); a cast of -> would keep the quotes.
	if kind.strip().upper() in ("VARCHAR", "TEXT", "STRING"):
		return f"json ->> {index}"

	return f"CAST(json -> {index} AS {kind})"


def _json_value(value):
	if isinstance(value, (datetime, date)):
		return value.isoformat()

	raise TypeError(f"Cannot write {type(value).__name__} to Parquet")


def _identifier(name):
	return '"' + name.replace('"', '""') + '"'


def _sql(path):
	return str(path).replace("'", "''")
