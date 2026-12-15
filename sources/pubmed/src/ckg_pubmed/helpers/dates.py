"""Publication, completion, revision and history dates."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class HistoryDate:
	"""A dated event in the record's history, such as ``status="entrez"``."""

	status: str
	when: datetime


def get_pub_date(article):
	"""Return the journal issue's publication date as ``DateParts``.

	The year is always known except for rare records whose
	``MedlineDate`` text has no four-digit year.
	"""
	return article.medline_citation.article.journal.journal_issue.pub_date.to_parts()


def get_publication_year(article):
	"""Return the publication year as an int, or ``None``."""
	return get_pub_date(article).year


def get_article_dates(article):
	"""Return the electronic publication dates (``ArticleDate``) as ``datetime.date`` values."""
	return [date.to_date() for date in article.medline_citation.article.article_date]


def get_date_completed(article):
	"""Return the date NLM completed indexing, or ``None``."""
	date = article.medline_citation.date_completed

	return date.to_date() if date is not None else None


def get_date_revised(article):
	"""Return the date the record was last revised, or ``None``."""
	date = article.medline_citation.date_revised

	return date.to_date() if date is not None else None


def get_history(article):
	"""Return the record's history dates, in order."""
	pubmed_data = article.pubmed_data

	if pubmed_data is None or pubmed_data.history is None:
		return []

	return [
		HistoryDate(status=date.pub_status, when=date.to_datetime())
		for date in pubmed_data.history
	]
