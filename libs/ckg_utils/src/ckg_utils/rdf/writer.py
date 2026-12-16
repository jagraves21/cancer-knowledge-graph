"""Stream triples to an N-Triples file, gzipped when the name ends in ``.gz``."""

import gzip
import os
from pathlib import Path

from .terms import IRI


class NTriplesWriter:
	"""Write triples to ``path``, one per line.

	The file is written to ``<path>.part`` and renamed on ``close``, so
	``path`` never holds a partial file. A ``.gz`` path is gzipped with
	a fixed header time, so the same triples give identical bytes.
	Use as a context manager; an exception aborts and removes the part.
	"""

	def __init__(self, path, *, compresslevel=6):
		self.path = Path(path)
		self.path.parent.mkdir(parents=True, exist_ok=True)
		self.part = self.path.with_name(f"{self.path.name}.part")
		self.count = 0

		raw = self.part.open("wb")

		if self.path.suffix == ".gz":
			self._raw = raw
			self._stream = gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=compresslevel, mtime=0)
		else:
			self._raw = None
			self._stream = raw

	def write(self, subject, predicate, object):
		"""Write one triple. ``subject`` and ``predicate`` must be ``IRI`` objects."""
		if not isinstance(subject, IRI) or not isinstance(predicate, IRI):
			raise TypeError("Subject and predicate must be IRIs")

		self._stream.write(f"{subject.n3()} {predicate.n3()} {object.n3()} .\n".encode("utf-8"))
		self.count += 1

	def write_all(self, triples):
		"""Write every ``(subject, predicate, object)`` in ``triples``."""
		for triple in triples:
			self.write(*triple)

	def close(self):
		"""Finish the file and move it into place."""
		self._close_streams()
		os.replace(self.part, self.path)

	def abort(self):
		"""Discard everything written."""
		self._close_streams()
		self.part.unlink(missing_ok=True)

	def _close_streams(self):
		if self._stream.closed:
			return

		self._stream.close()

		if self._raw is not None:
			self._raw.close()

	def __enter__(self):
		return self

	def __exit__(self, exc_type, exc, traceback):
		if exc_type is None:
			self.close()
		else:
			self.abort()
