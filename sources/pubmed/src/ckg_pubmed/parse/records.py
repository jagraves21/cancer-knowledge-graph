"""Read PubmedArticle and DeleteCitation records from PubMed XML.

Bulk files hold tens of thousands of articles, so the ``iter_*``
functions stream: each record is a view over an element that is cleared
and dropped as soon as the caller asks for the next one. Take what you
need from a record before moving on, and do not keep the view.

``read_article_set`` parses a whole document into memory instead, for
small inputs such as test fixtures or an E-utilities response.

Every function accepts what ``ckg_utils.io.open_input`` accepts: a path,
``bytes``, or a binary stream, gzip-compressed or not.
"""

import xml.etree.ElementTree as ET

from ckg_utils.io import open_input

from ..models import DeleteCitation, PubmedArticle, PubmedArticleSet
from .exceptions import PubMedParseError


RECORD_VIEWS = {
	PubmedArticle.tag: PubmedArticle,
	DeleteCitation.tag: DeleteCitation,
}


def iter_records(source):
	"""Yield a ``PubmedArticle`` or ``DeleteCitation`` view for each record, in file order.

	Book records (``PubmedBookArticle``) are skipped.

	Raises:
		PubMedParseError: If the XML is not well-formed.
	"""
	with open_input(source) as stream:
		try:
			yield from _iter_records(stream)
		except ET.ParseError as error:
			raise PubMedParseError(f"Invalid PubMed XML in {_name(source)}: {error}") from error


def iter_articles(source):
	"""Yield a ``PubmedArticle`` view for each article, in file order."""
	for record in iter_records(source):
		if isinstance(record, PubmedArticle):
			yield record


def iter_deleted_pmids(source):
	"""Yield the PMID of each ``DeleteCitation`` entry, as a string."""
	for record in iter_records(source):
		if isinstance(record, DeleteCitation):
			for pmid in record:
				yield pmid.value


def read_article_set(source):
	"""Parse a whole document and return its ``PubmedArticleSet`` view.

	Nothing is cleared, so views stay valid. Use this for small inputs
	only; stream bulk files with ``iter_records``.

	Raises:
		PubMedParseError: If the XML is not well-formed.
	"""
	with open_input(source) as stream:
		try:
			root = ET.parse(stream).getroot()
		except ET.ParseError as error:
			raise PubMedParseError(f"Invalid PubMed XML in {_name(source)}: {error}") from error

	return PubmedArticleSet(root)


def _iter_records(stream):
	depth = 0
	root = None

	for event, element in ET.iterparse(stream, events=("start", "end")):
		if event == "start":
			if root is None:
				root = element

			depth += 1
			continue

		depth -= 1

		# Records are direct children of the root element.
		if depth != 1:
			continue

		view = RECORD_VIEWS.get(element.tag)

		if view is not None:
			yield view(element)

		element.clear()
		root.remove(element)


def _name(source):
	if isinstance(source, (bytes, bytearray)):
		return "<bytes>"

	return str(getattr(source, "name", source))
