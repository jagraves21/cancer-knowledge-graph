"""The per-file work of a build, run in worker processes.

Both passes number the records of a file the same way (``position``,
from 0, books not counted), so the RDF pass can pick out exactly the
records the consolidate step chose.
"""

import gzip
from contextlib import contextmanager

from ckg_utils.http import HTTPTransport
from ckg_utils.parquet import ParquetWriter
from ckg_utils.rdf import NTriplesWriter

from ..models import PubmedArticle
from ..parse import iter_records
from ..sample import keep_pmid
from .rows import DELETED_COLUMNS, PART_COLUMNS, article_row
from .triples import article_triples


@contextmanager
def open_source(item):
	"""Open an ``InputFile`` for ``iter_records``: a path, or a streamed, gunzipped URL."""
	if not item.is_url:
		yield item.location
		return

	response = HTTPTransport(timeout=120).stream(item.location)

	try:
		with gzip.GzipFile(fileobj=response) as stream:
			yield stream
	finally:
		response.close()


def write_parts(item, articles_path, deleted_path, rate=None, salt=""):
	"""Write an input's article rows and deleted PMIDs to two Parquet files.

	With ``rate``, only articles whose PMID ``keep_pmid(pmid, rate, salt)``
	keeps are written; every record still counts for ``position``.
	Deleted PMIDs are all written.

	Returns:
		``(articles, deleted)``, the numbers of rows written.
	"""
	with (
		ParquetWriter(articles_path, PART_COLUMNS) as articles,
		ParquetWriter(deleted_path, DELETED_COLUMNS) as deleted,
		open_source(item) as source,
	):
		for position, record in enumerate(iter_records(source)):
			if isinstance(record, PubmedArticle):
				row = article_row(record)

				if rate is not None and not keep_pmid(row["pmid"], rate, salt):
					continue

				row["source_file"] = item.name
				row["source_modified"] = item.modified_utc
				row["position"] = position
				articles.write(row)
			else:
				for pmid in record:
					deleted.write({"pmid": int(pmid.value), "source_file": item.name, "position": position})

	return articles.count, deleted.count


def write_rdf(item, positions, path):
	"""Write the triples of the articles at ``positions`` (a set of ints) in an input to ``path``.

	Returns:
		The number of triples written.
	"""
	remaining = len(positions)

	with NTriplesWriter(path) as writer, open_source(item) as source:
		for position, record in enumerate(iter_records(source)):
			if position in positions:
				writer.write_all(article_triples(record))
				remaining -= 1

				if remaining == 0:
					break

	if remaining:
		raise RuntimeError(f"{item.name} changed during the build: {remaining} chosen records were not found")

	return writer.count
