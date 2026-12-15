from datetime import date

import pytest

from ckg_pubmed.download import ESEARCH_LIMIT, EutilsClient, EutilsError

from .fake_eutils import FakeEutils, records_on


DAY = date(2026, 12, 10)


def client(records, **kwargs):
	return EutilsClient(transport=FakeEutils(records, **kwargs), api_key="k", email="e@example.org")


def days(n):
	return [date(2026, 12, day) for day in range(10, 10 + n)]


def test_count_and_search():
	eutils = client({**records_on(DAY, 3), **records_on(date(2026, 12, 20), 2, first=100)})

	assert eutils.count(DAY, DAY) == 3
	assert eutils.search(DAY, date(2026, 12, 31)) == ["1", "2", "3", "100", "101"]


def test_small_range_is_one_query():
	eutils = client(records_on(DAY, 50))

	assert list(eutils.iter_pmids(DAY, date(2026, 12, 14))) == [str(pmid) for pmid in range(1, 51)]
	assert len(eutils.transport.searches) == 2  # one count, one search


def test_large_range_is_split_until_each_part_fits():
	records = {}

	for index, day in enumerate(days(4)):
		records.update(records_on(day, 6000, first=1 + index * 6000))

	eutils = client(records)
	pmids = list(eutils.iter_pmids(days(4)[0], days(4)[-1]))

	assert len(pmids) == 24_000
	assert len(set(pmids)) == 24_000

	searched = {(start, end) for start, end, _, retmax in eutils.transport.searches if retmax}

	assert searched == {(day, day) for day in days(4)}


def test_one_day_over_the_limit_is_an_error():
	eutils = client(records_on(DAY, ESEARCH_LIMIT + 1))

	with pytest.raises(EutilsError, match="use that day's bulk update file"):
		list(eutils.iter_pmids(DAY, DAY))


def test_empty_range():
	eutils = client({})

	assert list(eutils.iter_pmids(DAY, DAY)) == []


def test_end_before_start():
	with pytest.raises(ValueError):
		list(client({}).iter_pmids(DAY, date(2026, 12, 1)))


def test_esearch_error():
	with pytest.raises(EutilsError, match="Invalid query"):
		client({}, error="Invalid query").count(DAY, DAY)


def test_fetch_in_batches():
	eutils = client(records_on(DAY, 450))
	documents = list(eutils.iter_fetch([str(pmid) for pmid in range(1, 451)]))

	assert len(documents) == 3
	assert [len(batch) for batch in eutils.transport.fetches] == [200, 200, 50]


def test_params_include_key_and_contact():
	eutils = client(records_on(DAY, 1))

	assert eutils._params(term="x") == {
		"db": "pubmed",
		"term": "x",
		"api_key": "k",
		"tool": "ckg_pubmed",
		"email": "e@example.org",
	}


def test_default_rate_limits():
	assert EutilsClient().transport.min_request_interval == pytest.approx(0.34)
	assert EutilsClient(api_key="k").transport.min_request_interval == pytest.approx(0.11)
