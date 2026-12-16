"""Append rows to a Parquet file in batches."""

import os
from pathlib import Path


class ParquetWriter:
	"""Write dict rows to ``path`` with a fixed ``pyarrow`` schema.

	Rows are buffered and written as a row group every ``batch_size``
	rows. The file goes to ``<path>.part`` and is renamed on ``close``,
	so ``path`` never holds a partial file; a writer closed with no rows
	still writes a valid, empty file with the schema. Use as a context
	manager; an exception aborts and removes the part.

	Args:
		path: Output file.
		schema: A ``pyarrow.Schema``. Row keys must match its fields.
		batch_size: Rows per row group.
		compression: Parquet codec (default ``"zstd"``).
	"""

	def __init__(self, path, schema, *, batch_size=50_000, compression="zstd"):
		import pyarrow as pa
		import pyarrow.parquet as pq

		self._pa = pa
		self.path = Path(path)
		self.path.parent.mkdir(parents=True, exist_ok=True)
		self.part = self.path.with_name(f"{self.path.name}.part")
		self.schema = schema
		self.batch_size = batch_size
		self.count = 0
		self._rows = []
		self._writer = pq.ParquetWriter(self.part, schema, compression=compression)

	def write(self, row):
		"""Add one row (a ``dict`` keyed by field name)."""
		self._rows.append(row)
		self.count += 1

		if len(self._rows) >= self.batch_size:
			self._flush()

	def write_all(self, rows):
		for row in rows:
			self.write(row)

	def close(self):
		"""Write any buffered rows and move the file into place."""
		self._flush()
		self._writer.close()
		os.replace(self.part, self.path)

	def abort(self):
		"""Discard everything written."""
		self._rows = []

		try:
			self._writer.close()
		finally:
			self.part.unlink(missing_ok=True)

	def _flush(self):
		if not self._rows:
			return

		table = self._pa.Table.from_pylist(self._rows, schema=self.schema)
		self._writer.write_table(table)
		self._rows = []

	def __enter__(self):
		return self

	def __exit__(self, exc_type, exc, traceback):
		if exc_type is None:
			self.close()
		else:
			self.abort()
