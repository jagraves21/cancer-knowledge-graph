"""An in-memory stand-in for E-utilities, used as the client's transport."""

import re
from datetime import date, datetime
from pathlib import Path


FIXTURES = Path(__file__).parents[1] / "fixtures"

_TEMPLATE = re.search(
	r"<PubmedArticle>.*?</PubmedArticle>",
	(FIXTURES / "update_file.xml").read_text(),
	re.DOTALL,
).group(0)

DOCTYPE = (
	'<!DOCTYPE PubmedArticleSet PUBLIC "-//NLM//DTD PubMedArticle, 1st January 2025//EN" '
	'"https://dtd.nlm.nih.gov/ncbi/pubmed/out/pubmed_250101.dtd">'
)


class FakeEutils:
	"""Answers ESearch and EFetch from ``records``, a ``{pmid: date modified}`` dict.

	Like the real service, ESearch refuses offsets past 10,000.
	"""

	def __init__(self, records, error=None):
		self.records = records
		self.error = error
		self.searches = []
		self.fetches = []
		self.fetched_bytes = 0

	def get(self, url, params=None):
		assert url.endswith("esearch.fcgi")
		assert params["db"] == "pubmed"

		if self.error:
			return f"<eSearchResult><ERROR>{self.error}</ERROR></eSearchResult>".encode()

		start = _day(params["mindate"])
		end = _day(params["maxdate"])
		retstart = int(params["retstart"])
		retmax = int(params["retmax"])

		assert retstart + retmax <= 10_000, "ESearch cannot page past 10,000"

		self.searches.append((start, end, retstart, retmax))

		matches = sorted(
			(pmid for pmid, day in self.records.items() if start <= day <= end),
			key=int,
		)
		ids = "".join(f"<Id>{pmid}</Id>" for pmid in matches[retstart:retstart + retmax])

		return f"<eSearchResult><Count>{len(matches)}</Count><IdList>{ids}</IdList></eSearchResult>".encode()

	def post(self, url, params=None, received=None):
		assert url.endswith("efetch.fcgi")

		pmids = params["id"].split(",")
		self.fetches.append(pmids)

		articles = "\n".join(_TEMPLATE.replace("99000002", pmid) for pmid in pmids if pmid in self.records)

		document = (
			f'<?xml version="1.0" encoding="utf-8"?>\n{DOCTYPE}\n'
			f"<PubmedArticleSet>\n{articles}\n</PubmedArticleSet>\n"
		).encode()
		self.fetched_bytes += len(document)

		if received is not None:
			received(len(document))

		return document


def _day(text):
	return datetime.strptime(text, "%Y/%m/%d").date()


def records_on(day, count, first=1):
	"""``count`` records modified on ``day`` (a ``date``), with PMIDs from ``first``."""
	assert isinstance(day, date)

	return {str(pmid): day for pmid in range(first, first + count)}
