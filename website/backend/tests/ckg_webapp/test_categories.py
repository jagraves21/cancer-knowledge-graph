"""NIH's own cancer categories, on a small RePORTER store.

Awards (application ID: fiscal year, project, total cost, categories):

	1: FY2008, A, 100, Cancer** and Lung Cancer
	2: FY2020, A, 1000, Cancer and Lung Cancer
	3: FY2020, A, a part of award 2 (NULL total), Cancer and Lung Cancer
	4: FY2021, B, 500, Cancer, Colo-Rectal Cancer, and Diabetes
	5: FY2024, B, 700, Cancer and Colorectal Cancer
	6: FY2024, C, 300, Diabetes
	7: FY2024, D, no total, Breast Cancer
"""

import duckdb
import pytest

from .conftest import settings_for


CATEGORIES = "/api/v1/reporter/cancer-categories"

PROJECTS = [
	(1, 2008, "A", None, 100, ["Cancer**", "Lung Cancer"]),
	(2, 2020, "A", None, 1000, ["Cancer", "Lung Cancer"]),
	(3, 2020, "A", "0001", None, ["Cancer", "Lung Cancer"]),
	(4, 2021, "B", None, 500, ["Cancer", "Colo-Rectal Cancer", "Diabetes"]),
	(5, 2024, "B", None, 700, ["Cancer", "Colorectal Cancer"]),
	(6, 2024, "C", None, 300, ["Diabetes"]),
	(7, 2024, "D", None, None, ["Breast Cancer"]),
]


def make_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE projects (application_id BIGINT, fiscal_year SMALLINT, core_project_num VARCHAR, "
			"subproject_id VARCHAR, total_cost BIGINT, spending_categories VARCHAR[])"
		)
		connection.executemany("INSERT INTO projects VALUES (?, ?, ?, ?, ?, ?)", PROJECTS)

	return path


@pytest.fixture
def client(tmp_path, client_for):
	return client_for(settings_for(reporter=make_reporter(tmp_path / "reporter.duckdb")))


def rows_of(body):
	return [(item["name"], item["first_year"], item["dollars"], item["awards"]) for item in body["categories"]]


def test_cancer_categories(client):
	body = client.get(CATEGORIES, params={"start_year": 2008, "end_year": 2024}).json()

	assert (body["start_year"], body["end_year"]) == (2008, 2024)
	assert rows_of(body) == [
		("Cancer", 2008, 2300, 2),
		("Colorectal Cancer", 2021, 1200, 1),
		("Lung Cancer", 2008, 1100, 1),
	]

	cancer = body["categories"][0]

	assert cancer["names"] == ["Cancer", "Cancer**"] and cancer["ui"] == "D009369"


def test_a_span(client):
	body = client.get(CATEGORIES, params={"start_year": 2021, "end_year": 2023}).json()

	assert rows_of(body) == [("Cancer", 2008, 500, 1), ("Colorectal Cancer", 2021, 500, 1)]


def test_the_default_span_is_the_newest_five_years(client):
	body = client.get(CATEGORIES).json()

	assert (body["start_year"], body["end_year"]) == (2020, 2024)
	assert rows_of(body) == [
		("Cancer", 2008, 2200, 2),
		("Colorectal Cancer", 2021, 1200, 1),
		("Lung Cancer", 2008, 1000, 1),
	]


def test_bad_requests(client):
	assert client.get(CATEGORIES, params={"start_year": 2024, "end_year": 2020}).status_code == 422
	assert client.get(CATEGORIES, params={"start_year": 2020}).status_code == 422


def test_needs_the_reporter_store(stores, client_for):
	response = client_for(settings_for(**stores)).get(CATEGORIES)

	assert response.status_code == 503
