"""The drugs approved for a term, on the small MeSH tree of conftest.

Drugs, with their indications (cancer: where ChEMBL has it from) and FDA approvals:

	GEFITINIB (1), and its salt (2)  Lung: DailyMed; Small Cell Lung: FDA, listed on the salt
	                                 NDA 2003-05-05 as IRESSA, by the salt's name, and NDA 2015-07-13
	PEMBROLIZUMAB (3)                Lung: EMA; BLA 2014-09-04, as pembrolizumab-abcd
	OLDSTATIN (4)                    Neoplasms: ATC L01; only a generic (ANDA) at the FDA
	SCLEROSTAT (5)                   Neoplasms: ATC L03, for multiple sclerosis
	TRIALMAB (6)                     Lung: ClinicalTrials only
	CELLCEL (7)                      Lung: FDA; no year, not in Drugs@FDA
	GEFTWIN (8)                      Lung: FDA; ChEMBL also calls it GEFITINIB, wrongly
	MISSING (9)                      Lung: FDA, but not one of ChEMBL's approved drugs

What they act on: gefitinib EGFR, listed for it and for its salt; pembrolizumab PDCD1; geftwin a
family of two genes, a mouse gene, and DNA; cellcel nothing known; oldstatin a microbe's gene.
"""

import duckdb
import pytest

from .conftest import settings_for


TERM_DRUGS = "/api/v1/drugs/term-drugs"
PER_YEAR = "/api/v1/drugs/approvals-per-year"
TARGETS = "/api/v1/drugs/term-targets"

NEOPLASMS = "D009369"
LUNG = "D008175"
SMALL_CELL = "D055752"

DRUGS = [
	("C1", "C1", "GEFITINIB", "Small molecule", 2002),
	("C2", "C1", "GEFITINIB HYDROCHLORIDE", "Small molecule", 2002),
	("C3", "C3", "PEMBROLIZUMAB", "Antibody", 2015),
	("C4", "C4", "OLDSTATIN", "Unknown", 1960),
	("C5", "C5", "SCLEROSTAT", "Protein", 1996),
	("C6", "C6", "TRIALMAB", "Antibody", 2010),
	("C7", "C7", "CELLCEL", "Cell", None),
	("C8", "C8", "GEFTWIN", "Small molecule", 2020),
]

INDICATIONS = [
	(1, "C1", "C1", LUNG, [("DailyMed", "x"), ("ClinicalTrials", "NCT00000001")]),
	(2, "C2", "C1", SMALL_CELL, [("FDA", "x")]),
	(3, "C3", "C3", LUNG, [("EMA", "x")]),
	(4, "C4", "C4", NEOPLASMS, [("ATC", "L01XX01")]),
	(5, "C5", "C5", NEOPLASMS, [("ATC", "L03AX13")]),
	(6, "C6", "C6", LUNG, [("ClinicalTrials", "NCT00000002")]),
	(7, "C7", "C7", LUNG, [("FDA", "x")]),
	(8, "C8", "C8", LUNG, [("FDA", "x")]),
	(9, "C9", "C9", LUNG, [("FDA", "x")]),
]

APPLICATIONS = [
	("000001", "NDA", "2003-05-05", "IRESSA", ["GEFITINIB HYDROCHLORIDE"]),
	("000002", "NDA", "2015-07-13", "IRESSA NEW", ["GEFITINIB"]),
	("000003", "BLA", "2014-09-04", "KEYTRUDA", ["PEMBROLIZUMAB-ABCD"]),
	("000004", "ANDA", "1990-01-01", "OLDSTATIN", ["OLDSTATIN"]),
	("000005", "NDA", None, "GEFTWIN", ["GEFTWIN"]),
]


DRUG_TARGETS = [
	(1, "C1", "C1", "EGFR inhibitor", "Homo sapiens", "EGFR"),
	(2, "C2", "C1", "EGFR inhibitor", "Homo sapiens", "EGFR"),
	(3, "C3", "C3", "PD-1 inhibitor", "Homo sapiens", "PDCD1"),
	(4, "C4", "C4", "Ribosome inhibitor", "Escherichia coli", "rplA"),
	(5, "C8", "C8", "Tubulin inhibitor", "Homo sapiens", "TUBB"),
	(5, "C8", "C8", "Tubulin inhibitor", "Homo sapiens", "TUBA1A"),
	(6, "C8", "C8", "Mouse protein inhibitor", "Mus musculus", "Egfr"),
	(7, "C8", "C8", "DNA inhibitor", None, None),
	(8, "C8", "C8", "EGFR inhibitor", "Homo sapiens", "EGFR"),
]


def make_chembl(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE drugs (chembl_id VARCHAR, parent_chembl_id VARCHAR, name VARCHAR, molecule_type VARCHAR, first_approval INTEGER)"
		)
		connection.execute("CREATE TABLE drug_names (chembl_id VARCHAR, parent_chembl_id VARCHAR, name VARCHAR, types VARCHAR[])")
		connection.execute("CREATE TABLE drug_indications (drugind_id BIGINT, chembl_id VARCHAR, parent_chembl_id VARCHAR, mesh_ui VARCHAR)")
		connection.execute("CREATE TABLE indication_refs (drugind_id BIGINT, type VARCHAR, ref_id VARCHAR)")

		connection.execute(
			"CREATE TABLE drug_targets (mec_id BIGINT, chembl_id VARCHAR, parent_chembl_id VARCHAR, mechanism VARCHAR, "
			"organism VARCHAR, gene_symbol VARCHAR)"
		)
		connection.executemany("INSERT INTO drug_targets VALUES (?, ?, ?, ?, ?, ?)", DRUG_TARGETS)
		connection.executemany("INSERT INTO drugs VALUES (?, ?, ?, ?, ?)", DRUGS)
		connection.executemany("INSERT INTO drug_names VALUES (?, ?, ?, ['PREFERRED'])", [drug[:3] for drug in DRUGS])
		connection.execute("INSERT INTO drug_names VALUES ('C8', 'C8', 'Gefitinib', ['OTHER'])")

		for number, chembl_id, parent, ui, refs in INDICATIONS:
			connection.execute("INSERT INTO drug_indications VALUES (?, ?, ?, ?)", [number, chembl_id, parent, ui])
			connection.executemany("INSERT INTO indication_refs VALUES (?, ?, ?)", [(number, *ref) for ref in refs])

	return path


def make_drugsfda(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute("CREATE TABLE applications (appl_no VARCHAR, appl_type VARCHAR, first_approved DATE)")
		connection.execute("CREATE TABLE products (appl_no VARCHAR, product_no VARCHAR, drug_name VARCHAR, active_ingredients VARCHAR[])")

		for number, kind, day, brand, ingredients in APPLICATIONS:
			connection.execute("INSERT INTO applications VALUES (?, ?, ?)", [number, kind, day])
			connection.execute("INSERT INTO products VALUES (?, '001', ?, ?)", [number, brand, ingredients])

	return path


@pytest.fixture
def drug_stores(stores, tmp_path):
	return {**stores, "chembl": make_chembl(tmp_path / "chembl.duckdb"), "drugsfda": make_drugsfda(tmp_path / "drugsfda.duckdb")}


@pytest.fixture
def client(drug_stores, client_for):
	return client_for(settings_for(**drug_stores))


def get(client, term=LUNG, **params):
	body = client.get(TERM_DRUGS, params={"term": term, **params}).json()
	return body, [(drug["name"], drug["year"]) for drug in body["drugs"]]


def test_lists_a_terms_drugs_latest_first(client):
	body, drugs = get(client)

	assert body["term"] == {"ui": LUNG, "name": "Lung Neoplasms"}
	assert (body["total"], body["undated"], body["fda_available"]) == (4, 1, True)
	# Not the one with only a trial, nor the one ChEMBL does not call approved.
	assert drugs == [("GEFTWIN", 2020), ("PEMBROLIZUMAB", 2014), ("GEFITINIB", 2003), ("CELLCEL", None)]


def test_the_fdas_date_comes_before_chembls(client):
	drugs = {drug["name"]: drug for drug in get(client)[0]["drugs"]}

	# By the name of its salt, and the first of its two approvals.
	assert drugs["GEFITINIB"]["fda"] == {"date": "2003-05-05", "appl_no": "000001", "brand": "IRESSA"}
	# Without the letters the FDA adds to a biologic's name.
	assert drugs["PEMBROLIZUMAB"]["fda"]["brand"] == "KEYTRUDA"
	# Another drug's main name is not taken as this one's.
	assert drugs["GEFTWIN"]["fda"] is None


def test_a_salts_cancers_are_the_drugs(client):
	drug = next(drug for drug in get(client)[0]["drugs"] if drug["name"] == "GEFITINIB")

	assert drug["chembl_id"] == "C1"
	assert drug["cancers"] == [{"ui": LUNG, "name": "Lung Neoplasms"}, {"ui": SMALL_CELL, "name": "Small Cell Lung Carcinoma"}]


def test_drug_classes_count_only_for_cancer_drugs(client):
	body, drugs = get(client, NEOPLASMS, include_narrower=False)

	# A generic is not a new drug, so the year is ChEMBL's.
	assert drugs == [("OLDSTATIN", 1960)]
	assert body["drugs"][0]["fda"] is None
	assert body["drugs"][0]["kind"] is None
	assert get(client, NEOPLASMS)[0]["total"] == 5


def test_follows_the_filters_and_the_page(client):
	assert get(client, include_narrower=False)[0]["drugs"][2]["cancers"] == [{"ui": LUNG, "name": "Lung Neoplasms"}]
	assert get(client, SMALL_CELL)[1] == [("GEFITINIB", 2003)]
	assert get(client, start_year=2010)[1] == [("GEFTWIN", 2020), ("PEMBROLIZUMAB", 2014)]
	assert get(client, end_year=2014)[1] == [("PEMBROLIZUMAB", 2014), ("GEFITINIB", 2003)]

	body, drugs = get(client, limit=2, offset=1)
	assert (body["total"], body["offset"], drugs) == (4, 1, [("PEMBROLIZUMAB", 2014), ("GEFITINIB", 2003)])


def test_without_drugsfda_the_years_are_chembls(drug_stores, client_for):
	del drug_stores["drugsfda"]
	body, drugs = get(client_for(settings_for(**drug_stores)))

	assert body["fda_available"] is False
	assert drugs == [("GEFTWIN", 2020), ("PEMBROLIZUMAB", 2015), ("GEFITINIB", 2002), ("CELLCEL", None)]


def test_a_term_without_drugs(client):
	assert get(client, "D001943")[0]["total"] == 0


def test_approvals_per_year_have_the_same_drugs(client):
	body = client.get(PER_YEAR, params={"term": LUNG}).json()

	assert body["term"] == {"ui": LUNG, "name": "Lung Neoplasms"}
	assert (body["total"], body["undated"], body["fda_available"]) == (4, 1, True)
	assert body["years"] == [
		{"year": 2003, "drugs": ["GEFITINIB"]},
		{"year": 2014, "drugs": ["PEMBROLIZUMAB"]},
		{"year": 2020, "drugs": ["GEFTWIN"]},
	]

	body = client.get(PER_YEAR, params={"term": LUNG, "start_year": 2010, "end_year": 2015}).json()
	assert (body["total"], [item["year"] for item in body["years"]]) == (1, [2014])


def targets(client, term=LUNG, **params):
	body = client.get(TARGETS, params={"term": term, **params}).json()
	return body, {drug["name"]: [(target["mechanism"], target["genes"]) for target in drug["targets"]] for drug in body["drugs"]}


def test_drugs_with_the_genes_they_act_on(client):
	body, drugs = targets(client)

	assert body["term"] == {"ui": LUNG, "name": "Lung Neoplasms"}
	assert (body["total"], body["fda_available"]) == (4, True)
	# Latest first. A drug and its salt act on a gene once, and only human genes count.
	assert list(drugs.items()) == [
		("GEFTWIN", [("EGFR inhibitor", ["EGFR"]), ("Tubulin inhibitor", ["TUBA1A", "TUBB"])]),
		("PEMBROLIZUMAB", [("PD-1 inhibitor", ["PDCD1"])]),
		("GEFITINIB", [("EGFR inhibitor", ["EGFR"])]),
	]


def test_drugs_with_genes_are_as_in_the_list_of_drugs(client):
	listed = {drug["chembl_id"]: drug for drug in get(client)[0]["drugs"]}

	for drug in targets(client)[0]["drugs"]:
		del drug["targets"]
		assert drug == listed[drug["chembl_id"]]


def test_drugs_with_genes_follow_the_term(client):
	assert list(targets(client, SMALL_CELL)[1]) == ["GEFITINIB"]
	assert targets(client, NEOPLASMS, include_narrower=False)[0]["drugs"] == []
	assert targets(client, "D001943")[0]["total"] == 0


def test_a_chembl_store_without_targets(drug_stores, client_for):
	with duckdb.connect(str(drug_stores["chembl"])) as connection:
		connection.execute("DROP TABLE drug_targets")

	client = client_for(settings_for(**drug_stores))
	response = client.get(TARGETS, params={"term": LUNG})

	assert response.status_code == 503
	assert "no drug_targets table" in response.json()["detail"]
	assert get(client)[0]["total"] == 4


@pytest.mark.parametrize("params", [{}, {"term": "lung"}])
def test_targets_need_a_term(client, params):
	assert client.get(TARGETS, params=params).status_code == 422
	assert client.get(TARGETS, params={"term": "D999999"}).status_code == 404


@pytest.mark.parametrize("route", [TERM_DRUGS, PER_YEAR])
@pytest.mark.parametrize(
	("params", "status"),
	[
		({}, 422),
		({"term": "lung"}, 422),
		({"term": LUNG, "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D999999"}, 404),
	],
)
def test_bad_requests(client, route, params, status):
	assert client.get(route, params=params).status_code == status


@pytest.mark.parametrize("limit", [0, 101])
def test_limits(client, limit):
	assert client.get(TERM_DRUGS, params={"term": LUNG, "limit": limit}).status_code == 422


@pytest.mark.parametrize("route", [TERM_DRUGS, PER_YEAR, TARGETS])
def test_needs_the_chembl_store(stores, client_for, route):
	assert client_for(settings_for(**stores)).get(route, params={"term": LUNG}).status_code == 503
