from .conftest import settings_for


TERMS = "/api/v1/pubmed/terms"
PER_YEAR = "/api/v1/pubmed/publications-per-year"
TOTALS = "/api/v1/pubmed/papers-per-year"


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
	assert "sample_rate" not in body
	[series] = body["series"]
	assert (series["ui"], series["name"]) == ("D008175", "Lung Neoplasms")
	# 2020: PMID 2 (both terms, counted once) and PMID 3 (C08 branch). PMID 5 has no year.
	assert counts(series) == [(2019, 1), (2020, 2)]
	assert series["total"] == 3


def test_per_year_without_narrower_terms(client):
	[series] = client.get(PER_YEAR, params={"term": "D008175", "include_narrower": "false"}).json()["series"]

	assert counts(series) == [(2019, 1), (2020, 1)]
	assert series["total"] == 2


def test_per_year_defaults_to_every_topic(client):
	assert client.get(PER_YEAR, params={"term": "D008175"}).json()["major_only"] is False


def test_per_year_major_topic_only_with_narrower_terms(client):
	body = client.get(PER_YEAR, params={"term": "D008175", "major_only": "true"}).json()

	assert body["major_only"] is True
	[series] = body["series"]
	# PMID 1 and Lung Neoplasms on PMID 2 are minor; Small Cell (PMID 2) and the C08 adenocarcinoma (PMID 3) are major.
	assert counts(series) == [(2020, 2)]
	assert series["total"] == 2


def test_per_year_major_topic_only_without_narrower_terms(client):
	body = client.get(PER_YEAR, params={"term": "D008175", "major_only": "true", "include_narrower": "false"}).json()

	# Lung Neoplasms itself is major only on PMID 5, which has no year.
	assert body["start_year"] is None
	assert body["series"][0]["total"] == 0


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


# Papers per year (the denominators)


def totals(body):
	return [(item["year"], item["papers"], item["indexed_papers"], item["cancer_papers"]) for item in body["counts"]]


def test_papers_per_year_over_the_whole_database(client):
	body = client.get(TOTALS).json()

	assert (body["start_year"], body["end_year"]) == (2019, 2022)
	# 2020: PMID 3 is cancer through Lung Neoplasms' C08 branch, as in its term count.
	# 2021: PMID 6 is indexed but not cancer; PMID 7 is not indexed. PMID 5 has no year.
	assert totals(body) == [
		(2019, 1, 1, 1),
		(2020, 2, 2, 2),
		(2021, 2, 1, 0),
		(2022, 1, 1, 1),
	]


def test_papers_per_year_major_topic_only(client):
	everything = client.get(TOTALS).json()
	major = client.get(TOTALS, params={"major_only": "true"}).json()

	assert everything["major_only"] is False
	assert major["major_only"] is True
	# 2019: PMID 1's only heading is minor. 2021: PMID 6's only heading is minor.
	assert totals(major) == [
		(2019, 1, 0, 0),
		(2020, 2, 2, 2),
		(2021, 2, 0, 0),
		(2022, 1, 1, 1),
	]


def test_a_major_topic_term_never_outnumbers_its_denominators(client):
	cancer = {item["year"]: item["cancer_papers"] for item in client.get(TOTALS, params={"major_only": "true"}).json()["counts"]}

	for ui in ("D009369", "D008175", "D055752", "D001943"):
		params = {"term": ui, "major_only": "true", "start_year": 2019, "end_year": 2022}

		for item in client.get(PER_YEAR, params=params).json()["series"][0]["counts"]:
			assert item["papers"] <= cancer[item["year"]], (ui, item)


def test_papers_per_year_marks_the_newest_two_years_provisional(client):
	assert client.get(TOTALS).json()["provisional_from"] == 2021
	# Whatever range is asked for: it is about the database, not the request.
	assert client.get(TOTALS, params={"end_year": 2019}).json()["provisional_from"] == 2021


def test_papers_per_year_range_fills_zeros(client):
	body = client.get(TOTALS, params={"start_year": 2017, "end_year": 2019}).json()

	assert (body["start_year"], body["end_year"]) == (2017, 2019)
	assert totals(body) == [(2017, 0, 0, 0), (2018, 0, 0, 0), (2019, 1, 1, 1)]


def test_papers_per_year_range_beyond_the_data(client):
	body = client.get(TOTALS, params={"start_year": 2030}).json()

	assert body["counts"] == []


def test_a_term_never_outnumbers_its_denominators(client):
	cancer = {item["year"]: item["cancer_papers"] for item in client.get(TOTALS).json()["counts"]}

	for ui in ("D009369", "D008175", "D055752", "D001943"):
		for item in client.get(PER_YEAR, params={"term": ui, "start_year": 2019, "end_year": 2022}).json()["series"][0]["counts"]:
			assert item["papers"] <= cancer[item["year"]], (ui, item)


def test_papers_per_year_bad_range_is_422(client):
	response = client.get(TOTALS, params={"start_year": 2020, "end_year": 2010})

	assert response.status_code == 422
	assert response.json()["detail"] == "start_year (2020) is after end_year (2010)"


def test_missing_store_is_503(stores, tmp_path, client_for):
	client = client_for(settings_for(pubmed=stores["pubmed"], mesh=tmp_path / "nowhere.duckdb"))

	for response in (
		client.get(TERMS, params={"q": "lung"}),
		client.get(PER_YEAR, params={"term": "D008175"}),
		client.get(TOTALS),
	):
		assert response.status_code == 503
		assert "'mesh' is unavailable" in response.json()["detail"]
