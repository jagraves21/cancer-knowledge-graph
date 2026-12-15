import datetime

from ckg_pubmed.helpers import (
	HistoryDate,
	get_article_dates,
	get_date_completed,
	get_date_revised,
	get_history,
	get_pub_date,
	get_publication_year,
)
from ckg_pubmed.models import DateParts


def test_pub_date(modern, baseline, revised):
	assert get_pub_date(modern) == DateParts(2024, 3, 1)
	assert get_pub_date(baseline["34135"]) == DateParts(1979, 2)
	assert get_pub_date(baseline["4627"]) == DateParts(1975, season="Summer")
	assert get_pub_date(baseline["111"]) == DateParts(1975)
	assert get_pub_date(revised) == DateParts()


def test_publication_year(modern, baseline, revised):
	assert get_publication_year(modern) == 2024
	assert get_publication_year(baseline["111"]) == 1975
	assert get_publication_year(revised) is None


def test_article_dates(modern, baseline):
	assert get_article_dates(modern) == [datetime.date(2024, 1, 15)]
	assert get_article_dates(baseline["73"]) == []


def test_completed_and_revised(modern, revised):
	assert get_date_completed(modern) == datetime.date(2024, 3, 5)
	assert get_date_revised(modern) == datetime.date(2025, 11, 20)
	assert get_date_completed(revised) is None
	assert get_date_revised(revised) is None


def test_history(modern, revised):
	assert get_history(modern) == [
		HistoryDate("received", datetime.datetime(2023, 10, 2)),
		HistoryDate("entrez", datetime.datetime(2024, 1, 16, 6, 42, 7)),
	]
	assert get_history(revised) == []
