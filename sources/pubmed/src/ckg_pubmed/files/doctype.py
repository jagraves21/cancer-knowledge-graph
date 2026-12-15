"""Read and check the DOCTYPE line of a PubMed XML file.

PubMed files name their DTD in the DOCTYPE, for example::

	<!DOCTYPE PubmedArticleSet PUBLIC "-//NLM//DTD PubMedArticle, 1st January 2025//EN"
		"https://dtd.nlm.nih.gov/ncbi/pubmed/out/pubmed_250101.dtd">

The generated views in ``ckg_pubmed.models`` follow one DTD. A file
that names a different one still parses, but may hold elements the
views do not know, so ``check_dtd`` warns about it.
"""

import re
import warnings


SUPPORTED_DTDS = frozenset({"pubmed_250101.dtd"})

DEFAULT_DOCTYPE = (
	'<!DOCTYPE PubmedArticleSet PUBLIC "-//NLM//DTD PubMedArticle, 1st January 2025//EN" '
	'"https://dtd.nlm.nih.gov/ncbi/pubmed/out/pubmed_250101.dtd">'
)

# How much of a file to read when looking for its DOCTYPE.
HEAD_SIZE = 4096

_DOCTYPE_PATTERN = re.compile(rb"<!DOCTYPE\s[^>]*>")
_DTD_PATTERN = re.compile(r'"([^"]*\.dtd)"\s*>$')


class UnsupportedDTDWarning(UserWarning):
	"""A file names a DTD that the generated views were not made from."""


def find_doctype(head):
	"""Return the DOCTYPE declaration in the start of a document, as text, or ``None``."""
	match = _DOCTYPE_PATTERN.search(head)

	return match.group(0).decode("utf-8") if match else None


def dtd_name(doctype):
	"""Return the DTD's file name from a DOCTYPE, such as ``"pubmed_250101.dtd"``, or ``None``."""
	if doctype is None:
		return None

	match = _DTD_PATTERN.search(doctype)

	return match.group(1).rsplit("/", 1)[-1] if match else None


def check_dtd(doctype, source=None):
	"""Warn with ``UnsupportedDTDWarning`` if ``doctype`` names a DTD other than a supported one.

	Returns:
		The DTD's file name, or ``None`` if the DOCTYPE names none.
	"""
	name = dtd_name(doctype)

	if name is not None and name not in SUPPORTED_DTDS:
		where = f" in {source}" if source is not None else ""

		warnings.warn(
			f"{name}{where} is not a supported PubMed DTD "
			f"({', '.join(sorted(SUPPORTED_DTDS))}); regenerate the models",
			UnsupportedDTDWarning,
			stacklevel=2,
		)

	return name


class PeekedStream:
	"""A binary stream whose first bytes were already read, replayed before the rest."""

	def __init__(self, head, stream):
		self._head = head
		self._stream = stream

	def read(self, size=-1):
		if not self._head:
			return self._stream.read(size)

		if size is None or size < 0:
			data, self._head = self._head + self._stream.read(), b""
			return data

		data, self._head = self._head[:size], self._head[size:]

		return data


def peek_doctype(stream):
	"""Read the DOCTYPE from the start of ``stream`` without consuming it.

	Returns:
		``(doctype, stream)``: the DOCTYPE text or ``None``, and a stream
		to read the whole document from.
	"""
	head = stream.read(HEAD_SIZE)

	return find_doctype(head), PeekedStream(head, stream)
