import pytest

from ckg_clinicaltrials.download import TrialsClient

from ..conftest import nct_id


def test_reads_the_time_and_count(client):
	assert client.data_timestamp() == "2026-12-22T10:00:05"
	assert client.count_studies() == 200


def test_download_url():
	assert TrialsClient("http://site.test").download_url == "http://site.test/api/v2/studies/download?format=json.zip"


def test_pages_through_a_range_of_years(client, site):
	pages = list(client.iter_posted(2024, 2024, page_size=30))

	assert [len(page) for page in pages] == [30, 30, 30, 10]
	assert len({nct_id(study) for page in pages for study in page}) == 100
	assert site.searches[0]["filter.advanced"] == "AREA[StudyFirstPostDate]RANGE[2024-01-01,2024-12-31]"
	assert client.count_posted(2024, 2024) == 100


def test_either_year_may_be_left_open(client):
	assert client.count_posted(first_year=2024) == 100
	assert client.count_posted(last_year=2023) == 100
	assert client.count_posted() == 200


def test_rejects_years_in_the_wrong_order(client):
	with pytest.raises(ValueError, match="is after"):
		client.count_posted(2024, 2020)


def test_says_what_came_instead_of_json(client, site, monkeypatch):
	monkeypatch.setattr(site, "get", lambda url, params=None, received=None: b"<html>Maintenance")

	with pytest.raises(ValueError, match="Maintenance"):
		client.data_timestamp()


@pytest.mark.network
def test_the_real_site_answers():
	client = TrialsClient()

	assert client.data_timestamp() > "2026"
	assert client.count_studies() > 600_000
	assert client.count_posted(2024, 2024) > 40_000
	assert len(next(client.iter_posted(2024, 2024, page_size=2))) == 2
