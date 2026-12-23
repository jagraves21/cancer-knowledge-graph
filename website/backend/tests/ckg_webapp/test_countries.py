"""The countries a term's clinical trials run in, on the mesh store of conftest.

Trials (NCT ID: start, condition, countries), all interventional:

	1: 2020, Lung, United States and China
	2: 2020, Small Cell Lung, United States
	3: 2022, Lung, China, whose name ends in a space here
	4: 2022, Lung, no sites
	5: 2022, Breast, France
"""

import duckdb
import pytest

from .conftest import settings_for
from .test_trials import make_trials


TERM_COUNTRIES = "/api/v1/clinicaltrials/term-countries"

LUNG = "D008175"
BREAST = "D001943"

TRIALS = [
	("NCT00000001", "INTERVENTIONAL", "2020-03-01", [(LUNG, "condition")]),
	("NCT00000002", "INTERVENTIONAL", "2020-03-01", [("D055752", "condition"), (LUNG, "condition")]),
	("NCT00000003", "INTERVENTIONAL", "2022-03-01", [("D055752", "condition")]),
	("NCT00000004", "INTERVENTIONAL", "2022-03-01", [(LUNG, "condition")]),
	("NCT00000005", "INTERVENTIONAL", "2022-03-01", [(BREAST, "condition")]),
]

COUNTRIES = {
	"NCT00000001": ["United States", "China"],
	"NCT00000002": ["United States"],
	"NCT00000003": ["China "],
	"NCT00000005": ["France"],
}


@pytest.fixture
def client(stores, client_for, tmp_path):
	path = make_trials(tmp_path / "clinicaltrials.duckdb", trials=TRIALS, details={})

	with duckdb.connect(str(path)) as connection:
		connection.execute("ALTER TABLE trials ADD COLUMN countries VARCHAR[]")

		for nct_id, countries in COUNTRIES.items():
			connection.execute("UPDATE trials SET countries = ? WHERE nct_id = ?", [countries, nct_id])

	return client_for(settings_for(mesh=stores["mesh"], clinicaltrials=path))


def countries(body):
	return [
		(item["name"], item["total"], {count["year"]: count["trials"] for count in item["counts"]})
		for item in body["countries"]
	]


def test_a_trial_counts_for_each_of_its_countries(client):
	body = client.get(TERM_COUNTRIES, params={"term": LUNG}).json()

	assert (body["start_year"], body["end_year"], body["provisional_from"]) == (2020, 2022, 2025)
	assert (body["total"], body["with_country"], body["several_countries"]) == (4, 3, 1)
	assert body["counts"] == [{"year": 2020, "trials": 2}, {"year": 2021, "trials": 0}, {"year": 2022, "trials": 2}]
	assert countries(body) == [
		("China", 2, {2020: 1, 2021: 0, 2022: 1}),
		("United States", 2, {2020: 2, 2021: 0, 2022: 0}),
	]
	assert body["other_countries"] == 0


def test_the_limit_leaves_the_rest_counted(client):
	body = client.get(TERM_COUNTRIES, params={"term": LUNG, "limit": 1}).json()

	assert [name for name, _, _ in countries(body)] == ["China"]
	assert body["other_countries"] == 1


def test_options(client):
	broad = client.get(TERM_COUNTRIES, params={"term": LUNG, "include_narrower": False}).json()
	late = client.get(TERM_COUNTRIES, params={"term": LUNG, "start_year": 2021, "end_year": 2022}).json()

	assert (broad["total"], broad["with_country"]) == (3, 2)
	assert countries(late) == [("China", 1, {2021: 0, 2022: 1})]


def test_a_term_without_trials(client):
	body = client.get(TERM_COUNTRIES, params={"term": LUNG, "end_year": 2010}).json()

	assert (body["total"], body["with_country"], body["countries"]) == (0, 0, [])


@pytest.mark.parametrize(
	("params", "status"),
	[
		({}, 422),
		({"term": "lung"}, 422),
		({"term": LUNG, "limit": 0}, 422),
		({"term": LUNG, "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D999999"}, 404),
	],
)
def test_errors(client, params, status):
	assert client.get(TERM_COUNTRIES, params=params).status_code == status
