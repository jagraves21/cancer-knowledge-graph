from datetime import date

import pytest

from ckg_utils.http import HTTPTransport
from ckg_reporter.download import ApiClient, TooManyResultsError
from ckg_reporter.download import api as api_module

from .fake_api import FakeApi, project


def client(fake):
	return ApiClient(fake.url, HTTPTransport(min_request_interval=0, retry_delay=0, max_retries=0))


@pytest.fixture
def small_pages(monkeypatch):
	monkeypatch.setattr(api_module, "PAGE_SIZE", 3)
	monkeypatch.setattr(api_module, "MAX_RESULTS", 5)


def test_pages_through_a_search(small_pages):
	projects = [project(number, 2026, "2026-09-12T17:04:08") for number in range(1, 5)]

	with FakeApi(projects) as fake:
		found = list(client(fake).iter_projects({"fiscal_years": [2026]}, until=date(2026, 12, 18)))

	assert [item["appl_id"] for item in found] == [1, 2, 3, 4]
	assert all(request.get("sort_field") == "appl_id" for request in fake.requests if "offset" in request and request["limit"] > 1)


def test_splits_a_search_over_the_limit_by_day(small_pages):
	days = ["2025-12-13", "2026-05-02", "2026-09-05", "2026-09-12"]
	projects = [project(number, 2026, f"{days[number % 4]}T23:59:59") for number in range(1, 13)]

	with FakeApi(projects) as fake:
		found = list(client(fake).iter_projects({"fiscal_years": [2026]}, until=date(2026, 12, 18)))

	assert sorted(item["appl_id"] for item in found) == list(range(1, 13))


def test_too_many_on_one_day(small_pages):
	projects = [project(number, 2026, "2026-09-12T17:04:08") for number in range(1, 7)]

	with FakeApi(projects) as fake, pytest.raises(TooManyResultsError, match="added on 2026-09-12"):
		list(client(fake).iter_projects({"fiscal_years": [2026]}, until=date(2026, 12, 18)))
