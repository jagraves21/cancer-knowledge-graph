from .conftest import make_mesh, make_pubmed, settings_for


TERMS = "/api/v1/pubmed/terms"
PER_YEAR = "/api/v1/pubmed/publications-per-year"


def counts(series):
	return [(item["year"], item["papers"]) for item in series["counts"]]


# Term search


def test_search_finds_cancer_terms_only(client):
	body = client.get(TERMS, params={"q": "lung"}).json()

	# "Lung" (an organ) and "Adenocarcinoma of Lung" (not under C04 here) are left out.
	assert body["query"] == "lung"
	assert [term["name"] for term in body["terms"]] == ["Lung Neoplasms", "Small Cell Lung Carcinoma"]


def test_search_counts_narrower_terms_and_papers_without_a_year(client):
	terms = {term["ui"]: term for term in client.get(TERMS, params={"q": "lung"}).json()["terms"]}

	# PMIDs 1, 2, 5 directly, 2 again through Small Cell, 3 through the C08 branch.
	assert terms["D008175"]["papers"] == 4
	assert terms["D008175"]["tree_numbers"] == ["C04.588.894.797.520", "C08.381.540"]
	assert terms["D055752"]["papers"] == 1


def test_search_is_case_insensitive_and_puts_prefix_matches_first(client):
	names = [term["name"] for term in client.get(TERMS, params={"q": "NEOPLASMS"}).json()["terms"]]

	assert names[:2] == ["Neoplasms", "Neoplasms by Site"]
	assert set(names[2:]) == {"Breast Neoplasms", "Lung Neoplasms"}


def test_empty_search_lists_the_most_studied(client):
	terms = client.get(TERMS).json()["terms"]
	papers = [term["papers"] for term in terms]

	assert papers == sorted(papers, reverse=True)
	assert {term["ui"] for term in terms} == {"D009369", "D009371", "D001943", "D008175", "D055752"}


def test_search_limit(client):
	assert len(client.get(TERMS, params={"limit": 2}).json()["terms"]) == 2
	assert client.get(TERMS, params={"limit": 0}).status_code == 422
	assert client.get(TERMS, params={"limit": 101}).status_code == 422


def test_search_treats_wildcards_as_text(client):
	assert client.get(TERMS, params={"q": "%"}).json()["terms"] == []
	assert client.get(TERMS, params={"q": "_"}).json()["terms"] == []


# Publications per year


def test_per_year_with_narrower_terms(client):
	body = client.get(PER_YEAR, params={"term": "D008175"}).json()

	assert (body["start_year"], body["end_year"]) == (2019, 2020)
	assert body["include_narrower"] is True
	assert body["sample_rate"] == 0.1
	[series] = body["series"]
	assert (series["ui"], series["name"]) == ("D008175", "Lung Neoplasms")
	# 2020: PMID 2 (both terms, counted once) and PMID 3 (C08 branch). PMID 5 has no year.
	assert counts(series) == [(2019, 1), (2020, 2)]
	assert series["total"] == 3


def test_per_year_without_narrower_terms(client):
	[series] = client.get(PER_YEAR, params={"term": "D008175", "include_narrower": "false"}).json()["series"]

	assert counts(series) == [(2019, 1), (2020, 1)]
	assert series["total"] == 2


def test_several_terms_share_a_range_with_zeros(client):
	body = client.get(PER_YEAR, params={"term": ["D008175", "D001943"]}).json()

	assert (body["start_year"], body["end_year"]) == (2019, 2022)
	lung, breast = body["series"]
	assert counts(lung) == [(2019, 1), (2020, 2), (2021, 0), (2022, 0)]
	assert counts(breast) == [(2019, 0), (2020, 0), (2021, 0), (2022, 1)]


def test_series_keep_request_order_and_drop_repeats(client):
	body = client.get(PER_YEAR, params={"term": ["D001943", "D008175", "D001943"]}).json()

	assert [series["ui"] for series in body["series"]] == ["D001943", "D008175"]


def test_year_range(client):
	body = client.get(PER_YEAR, params={"term": "D008175", "start_year": 2018, "end_year": 2019}).json()

	assert (body["start_year"], body["end_year"]) == (2018, 2019)
	assert counts(body["series"][0]) == [(2018, 0), (2019, 1)]
	assert body["series"][0]["total"] == 1


def test_term_without_papers_in_range(client):
	body = client.get(PER_YEAR, params={"term": "D001943", "end_year": 2020}).json()

	assert body["start_year"] is None
	assert body["series"][0]["counts"] == []
	assert body["series"][0]["total"] == 0


def test_unknown_term_is_404(client):
	response = client.get(PER_YEAR, params={"term": ["D008175", "D999999"]})

	assert response.status_code == 404
	assert response.json()["detail"] == "Not a MeSH descriptor: D999999"


def test_bad_requests_are_422(client):
	assert client.get(PER_YEAR).status_code == 422
	assert client.get(PER_YEAR, params={"term": "lung"}).status_code == 422
	assert client.get(PER_YEAR, params={"term": [f"D{n}" for n in range(11)]}).status_code == 422

	response = client.get(PER_YEAR, params={"term": "D008175", "start_year": 2020, "end_year": 2010})

	assert response.status_code == 422
	assert response.json()["detail"] == "start_year (2020) is after end_year (2010)"


def test_full_pubmed_has_no_sample_rate(tmp_path, client_for):
	client = client_for(
		settings_for(
			pubmed=make_pubmed(tmp_path / "pubmed.duckdb", sample_rate=None),
			mesh=make_mesh(tmp_path / "mesh.duckdb"),
		)
	)

	assert client.get(PER_YEAR, params={"term": "D008175"}).json()["sample_rate"] is None


def test_missing_store_is_503(stores, tmp_path, client_for):
	client = client_for(settings_for(pubmed=stores["pubmed"], mesh=tmp_path / "nowhere.duckdb"))

	for response in (client.get(TERMS, params={"q": "lung"}), client.get(PER_YEAR, params={"term": "D008175"})):
		assert response.status_code == 503
		assert "'mesh' is unavailable" in response.json()["detail"]
