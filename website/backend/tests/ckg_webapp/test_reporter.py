"""NIH's dollars per fiscal year, on a small RePORTER store.

Awards (application ID: fiscal year, total cost, institutes):

	1: FY2020, 1000, NCI 1000
	2: FY2020, 600, NHLBI 400 and NCI 200
	3: FY2020, a part of award 1 (NULL total, NCI 300), already in award 1
	4: FY2022, 500, NIA 500
	5: FY2022, no total and no institutes
"""

import duckdb
import pytest

from .conftest import settings_for


DOLLARS = "/api/v1/reporter/dollars-per-year"

PROJECTS = [
	(1, 2020, None, 1000, [("NCI", 1000)]),
	(2, 2020, None, 600, [("NHLBI", 400), ("NCI", 200)]),
	(3, 2020, "0001", None, [("NCI", 300)]),
	(4, 2022, None, 500, [("NIA", 500)]),
	(5, 2022, None, None, []),
]


def make_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE projects (application_id BIGINT, fiscal_year SMALLINT, subproject_id VARCHAR, "
			"total_cost BIGINT, funding_ics STRUCT(ic VARCHAR, amount BIGINT)[])"
		)

		for application_id, year, subproject, total, fundings in PROJECTS:
			connection.execute(
				"INSERT INTO projects VALUES (?, ?, ?, ?, ?)",
				[application_id, year, subproject, total, [{"ic": ic, "amount": amount} for ic, amount in fundings]],
			)

	return path


@pytest.fixture
def client(tmp_path, client_for):
	return client_for(settings_for(reporter=make_reporter(tmp_path / "reporter.duckdb")))


def test_dollars_per_year(client):
	body = client.get(DOLLARS).json()

	assert (body["start_year"], body["end_year"], body["total"]) == (2020, 2022, 2100)
	assert body["dollars"] == [
		{"fiscal_year": 2020, "dollars": 1600, "awards": 2},
		{"fiscal_year": 2021, "dollars": 0, "awards": 0},
		{"fiscal_year": 2022, "dollars": 500, "awards": 2},
	]
	assert [(item["name"], item["total"]) for item in body["institutes"]] == [("NCI", 1200), ("NIA", 500), ("NHLBI", 400)]
	assert body["institutes"][0]["dollars"] == [
		{"fiscal_year": 2020, "dollars": 1200},
		{"fiscal_year": 2021, "dollars": 0},
		{"fiscal_year": 2022, "dollars": 0},
	]
	assert body["other_institutes"] == 0


def test_limit_and_range(client):
	body = client.get(DOLLARS, params={"start_year": 2021, "end_year": 2023, "limit": 1}).json()

	assert [item["fiscal_year"] for item in body["dollars"]] == [2021, 2022, 2023]
	assert body["total"] == 500
	assert [item["name"] for item in body["institutes"]] == ["NIA"]
	assert body["other_institutes"] == 0

	body = client.get(DOLLARS, params={"limit": 1}).json()

	assert [item["name"] for item in body["institutes"]] == ["NCI"] and body["other_institutes"] == 2


def test_an_empty_range(client):
	body = client.get(DOLLARS, params={"start_year": 1990, "end_year": 1990}).json()

	assert body["dollars"] == [{"fiscal_year": 1990, "dollars": 0, "awards": 0}]
	assert body["institutes"] == [] and body["total"] == 0


def test_bad_requests(client):
	assert client.get(DOLLARS, params={"start_year": 2022, "end_year": 2020}).status_code == 422
	assert client.get(DOLLARS, params={"limit": 0}).status_code == 422


def test_needs_the_reporter_store(stores, client_for):
	response = client_for(settings_for(**stores)).get(DOLLARS)

	assert response.status_code == 503
	assert "reporter" in response.json()["detail"]
