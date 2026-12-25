"""Find and fetch recently changed PubMed records through E-utilities.

Use this only for small, targeted pulls, such as the day or two since
the last bulk update file. The whole corpus comes from the bulk files;
NCBI asks that E-utilities not be used for bulk downloads.

ESearch can return at most the first 10,000 PMIDs of a query, however
it is paged. ``iter_pmids`` therefore counts a date range first and, if
it is too large, splits it in half and tries each half, down to single
days. Dates are whole days, the finest unit ESearch's date filters take.
"""

import xml.etree.ElementTree as ET
from datetime import timedelta

from ckg_utils.http import HTTPTransport


EUTILS_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"

# The most PMIDs ESearch returns for one query (retstart + retmax).
ESEARCH_LIMIT = 10_000

FETCH_BATCH_SIZE = 200

# NCBI allows 3 requests a second without an API key and 10 with one.
INTERVAL_WITHOUT_KEY = 0.34
INTERVAL_WITH_KEY = 0.11

ALL_RECORDS = "all[sb]"


class EutilsError(RuntimeError):
	"""Raised when E-utilities returns an error, or a query cannot be split small enough."""


class EutilsClient:
	"""A small PubMed E-utilities client.

	Args:
		base_url: E-utilities root URL.
		transport: A ``ckg_utils.http.HTTPTransport``; by default one
			rate-limited to NCBI's limit for the presence of ``api_key``.
		api_key: NCBI API key, if any.
		tool: Tool name NCBI asks clients to send.
		email: Contact email NCBI asks clients to send, if any.
	"""

	def __init__(self, base_url=EUTILS_URL, transport=None, api_key=None, tool="ckg_pubmed", email=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.api_key = api_key
		self.tool = tool
		self.email = email

		interval = INTERVAL_WITH_KEY if api_key else INTERVAL_WITHOUT_KEY
		self.transport = transport or HTTPTransport(min_request_interval=interval)

	def count(self, start, end, term=ALL_RECORDS, datetype="mdat"):
		"""Return how many records match ``term`` with ``datetype`` between two dates (inclusive)."""
		root = self._esearch(start, end, term, datetype, retstart=0, retmax=0)

		return int(_required_text(root, "Count"))

	def search(self, start, end, term=ALL_RECORDS, datetype="mdat"):
		"""Return the PMIDs for a date range that holds at most ``ESEARCH_LIMIT`` records."""
		pmids = []
		retstart = 0

		while True:
			root = self._esearch(start, end, term, datetype, retstart=retstart, retmax=ESEARCH_LIMIT - retstart)
			batch = [element.text for element in root.iterfind("IdList/Id")]
			pmids.extend(batch)

			total = int(_required_text(root, "Count"))

			if not batch or len(pmids) >= min(total, ESEARCH_LIMIT):
				return pmids

			retstart = len(pmids)

	def iter_pmids(self, start, end, term=ALL_RECORDS, datetype="mdat"):
		"""Yield every PMID matching ``term`` between two dates (inclusive), splitting the range as needed.

		``datetype`` is ``"mdat"`` (modified, the default, which includes
		new records), ``"edat"`` (added to PubMed) or ``"pdat"``
		(published).

		Raises:
			EutilsError: If a single day has more than ``ESEARCH_LIMIT``
				records; use that day's bulk update file instead.
		"""
		if end < start:
			raise ValueError(f"end {end} is before start {start}")

		count = self.count(start, end, term, datetype)

		if count == 0:
			return

		if count <= ESEARCH_LIMIT:
			yield from self.search(start, end, term, datetype)
			return

		if start == end:
			raise EutilsError(
				f"{count} records changed on {start}, more than ESearch can list "
				f"({ESEARCH_LIMIT}); use that day's bulk update file"
			)

		middle = start + timedelta(days=(end - start).days // 2)

		yield from self.iter_pmids(start, middle, term, datetype)
		yield from self.iter_pmids(middle + timedelta(days=1), end, term, datetype)

	def fetch(self, pmids, *, received=None):
		"""Return the PubMed XML (a ``PubmedArticleSet`` document) for up to a few hundred PMIDs.

		``received``, if given, is called with the size of the reply in bytes.
		"""
		return self.transport.post(
			self.base_url + "efetch.fcgi",
			params=self._params(id=",".join(pmids), retmode="xml"),
			received=received,
		)

	def iter_fetch(self, pmids, batch_size=FETCH_BATCH_SIZE):
		"""Yield one PubMed XML document per batch of ``batch_size`` PMIDs."""
		for _, document in self.iter_fetch_batches(pmids, batch_size):
			yield document

	def iter_fetch_batches(self, pmids, batch_size=FETCH_BATCH_SIZE, *, received=None):
		"""Yield ``(batch, document)`` for each batch of ``batch_size`` PMIDs; ``received`` is as for ``fetch``."""
		pmids = list(pmids)

		for offset in range(0, len(pmids), batch_size):
			batch = pmids[offset:offset + batch_size]

			yield batch, self.fetch(batch, received=received)

	def _esearch(self, start, end, term, datetype, retstart, retmax):
		data = self.transport.get(
			self.base_url + "esearch.fcgi",
			params=self._params(
				term=term,
				datetype=datetype,
				mindate=start.strftime("%Y/%m/%d"),
				maxdate=end.strftime("%Y/%m/%d"),
				retstart=retstart,
				retmax=retmax,
				retmode="xml",
			),
		)

		root = ET.fromstring(data)
		error = root.findtext("ERROR")

		if error:
			raise EutilsError(f"ESearch error: {error}")

		return root

	def _params(self, **params):
		params = {"db": "pubmed", **params}

		for name in ("api_key", "tool", "email"):
			value = getattr(self, name)

			if value:
				params[name] = value

		return params


def _required_text(root, path):
	text = root.findtext(path)

	if text is None:
		raise EutilsError(f"ESearch response has no <{path}>")

	return text
