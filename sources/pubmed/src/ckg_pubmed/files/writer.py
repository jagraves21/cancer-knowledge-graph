"""Write a gzipped ``PubmedArticleSet`` one record at a time."""

import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

from .doctype import DEFAULT_DOCTYPE


MATHML_NAMESPACE = "http://www.w3.org/1998/Math/MathML"

# Keep PubMed's "mml:" prefix when MathML is written back out.
ET.register_namespace("mml", MATHML_NAMESPACE)


class ArticleSetWriter:
	"""Write ``PubmedArticle`` elements, then any deleted PMIDs, to a ``.xml.gz`` file.

	The file is written to ``<path>.part`` and moved into place by
	``close``, so ``path`` never holds a partial file. The gzip header
	carries no timestamp, so the same records always give the same
	bytes (and the same MD5). Use as a context manager; on an error the
	partial file is removed.

	Args:
		path: Output path, normally ending in ``.xml.gz``.
		doctype: DOCTYPE line to write, normally copied from the input.
	"""

	def __init__(self, path, doctype=DEFAULT_DOCTYPE):
		self.path = Path(path)
		self.path.parent.mkdir(parents=True, exist_ok=True)

		self._part = self.path.with_name(f"{self.path.name}.part")
		self._raw = self._part.open("wb")
		self._gzip = gzip.GzipFile(filename="", mode="wb", fileobj=self._raw, mtime=0)

		self._deleted = []
		self.articles = 0

		self._write(f'<?xml version="1.0" encoding="utf-8"?>\n{doctype or DEFAULT_DOCTYPE}\n<PubmedArticleSet>\n')

	def write(self, element):
		"""Write one record element (normally a ``PubmedArticle``), keeping its formatting."""
		self._write(ET.tostring(element, encoding="unicode"))
		self.articles += 1

	def add_deleted(self, pmids):
		"""Record PMIDs for the ``DeleteCitation`` block written at the end."""
		self._deleted.extend(pmids)

	@property
	def deleted(self):
		"""The PMIDs recorded for deletion so far."""
		return tuple(self._deleted)

	def close(self):
		"""Finish the document and move it to ``path``."""
		if self._deleted:
			pmids = "".join(f'\n    <PMID Version="1">{pmid}</PMID>' for pmid in self._deleted)
			self._write(f"<DeleteCitation>{pmids}\n  </DeleteCitation>\n")

		self._write("</PubmedArticleSet>\n")
		self._gzip.close()
		self._raw.close()
		self._part.replace(self.path)

	def abort(self):
		"""Discard the partial file."""
		self._gzip.close()
		self._raw.close()
		self._part.unlink(missing_ok=True)

	def _write(self, text):
		self._gzip.write(text.encode("utf-8"))

	def __enter__(self):
		return self

	def __exit__(self, exc_type, exc, traceback):
		if exc_type is None:
			self.close()
		else:
			self.abort()
