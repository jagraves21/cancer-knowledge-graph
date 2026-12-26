"""The genes tied to a term, on the papers and MeSH tree of conftest.

What PubTator3 ties together, by paper:

	1: Lung and EGFR
	2: Small Cell Lung and TP53, twice, as two kinds of relation; Lung and TP53; Breast and ERBB2
	3: Adenocarcinoma of Lung and EGFR
	4: Breast and ERBB2; Breast and a mouse gene, which has no name in the store
	5: Lung and EGFR, but the paper has no year
	6: Lung Neoplasms and EGFR, but the paper is not indexed with it
	99: Lung and EGFR, but PubMed's store does not have the paper
"""

import duckdb
import pytest

from .conftest import settings_for


TERM_GENES = "/api/v1/genes/term-genes"
GENE_PAPERS = "/api/v1/genes/gene-papers"

NEOPLASMS = "D009369"
LUNG = "D008175"
SMALL_CELL = "D055752"
ADENOCARCINOMA = "D000077192"
BREAST = "D001943"

EGFR = "1956"
TP53 = "7157"
ERBB2 = "2064"

RELATIONS = [
	(1, "associate", LUNG, EGFR),
	(2, "associate", SMALL_CELL, TP53),
	(2, "inhibit", SMALL_CELL, TP53),
	(2, "associate", LUNG, TP53),
	(2, "associate", BREAST, ERBB2),
	(3, "associate", ADENOCARCINOMA, EGFR),
	(4, "associate", BREAST, ERBB2),
	(4, "associate", BREAST, "13866"),
	(5, "associate", LUNG, EGFR),
	(6, "associate", LUNG, EGFR),
	(99, "associate", LUNG, EGFR),
]


def make_pubtator3(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute("CREATE TABLE relations (pmid BIGINT, type VARCHAR, a_type VARCHAR, a_id VARCHAR, b_type VARCHAR, b_id VARCHAR)")
		connection.execute("CREATE TABLE genes (gene_id VARCHAR, symbol VARCHAR, name VARCHAR, gene_type VARCHAR)")

		connection.executemany("INSERT INTO relations VALUES (?, ?, 'Disease', ?, 'Gene', ?)", RELATIONS)
		# A chemical whose ID looks like a gene's.
		connection.execute("INSERT INTO relations VALUES (1, 'treat', 'Chemical', ?, 'Disease', ?)", [TP53, LUNG])
		connection.executemany(
			"INSERT INTO genes VALUES (?, ?, ?, 'protein-coding')",
			[(EGFR, "EGFR", "epidermal growth factor receptor"), (TP53, "TP53", "tumor protein p53"), (ERBB2, "ERBB2", "erb-b2 receptor")],
		)

	return path


@pytest.fixture
def client(stores, tmp_path, client_for):
	return client_for(settings_for(**stores, pubtator3=make_pubtator3(tmp_path / "pubtator3.duckdb")))


def genes(client, term=LUNG, **params):
	body = client.get(TERM_GENES, params={"term": term, **params}).json()
	return body, [(gene["symbol"], gene["total"]) for gene in body["genes"]]


def papers(client, gene=EGFR, term=LUNG, **params):
	body = client.get(GENE_PAPERS, params={"term": term, "gene": gene, **params}).json()
	return body, [paper["pmid"] for paper in body["papers"]]


def test_counts_a_terms_genes_by_year(client):
	body, found = genes(client, NEOPLASMS)

	assert body["term"] == {"ui": NEOPLASMS, "name": "Neoplasms"}
	assert (body["total"], body["with_gene"], body["all_genes"]) == (3, 3, 3)
	assert (body["start_year"], body["end_year"]) == (2019, 2022)
	# As many papers for ERBB2 as papers 2 and 4; the most papers first, then by symbol.
	assert found == [("ERBB2", 2), ("EGFR", 1), ("TP53", 1)]
	assert body["genes"][0]["counts"] == [
		{"year": 2019, "papers": 0},
		{"year": 2020, "papers": 1},
		{"year": 2021, "papers": 0},
		{"year": 2022, "papers": 1},
	]


def test_only_genes_tied_to_the_term_count(client):
	body, found = genes(client)

	# Paper 2 ties ERBB2 to breast cancer, not to lung cancer. A paper with
	# several relations between the two counts once.
	assert found == [("EGFR", 2), ("TP53", 1)]
	assert body["counts"] == [{"year": 2019, "papers": 1}, {"year": 2020, "papers": 2}]
	assert body["genes"][0]["gene_id"] == EGFR
	assert body["genes"][0]["name"] == "epidermal growth factor receptor"


def test_a_gene_of_another_species_does_not_count(client):
	body, found = genes(client, BREAST)

	assert found == [("ERBB2", 1)]
	assert body["all_genes"] == 1


def test_follows_the_filters(client):
	# Paper 2 is also indexed with Lung Neoplasms itself, and ties TP53 to it.
	assert genes(client, include_narrower=False)[1] == [("EGFR", 1), ("TP53", 1)]
	assert genes(client, NEOPLASMS, include_narrower=False)[0]["total"] == 0
	# Papers 2 and 3 have only a narrower term as a main subject.
	assert genes(client, major_only=True)[1] == [("EGFR", 1), ("TP53", 1)]
	assert genes(client, major_only=True, include_narrower=False)[1] == []
	assert genes(client, start_year=2021)[1] == []
	assert genes(client, limit=1)[1] == [("EGFR", 2)]
	assert genes(client, limit=1)[0]["all_genes"] == 2


def test_a_term_without_papers(client):
	body, found = genes(client, "D009371", include_narrower=False)

	assert (body["total"], body["with_gene"], body["start_year"], body["counts"], found) == (0, 0, None, [], [])


def test_lists_a_genes_papers(client):
	body, found = papers(client, TP53)

	assert found == [2]
	assert body["gene"] == {"gene_id": TP53, "symbol": "TP53", "name": "tumor protein p53"}
	assert body["papers"][0] == {
		"pmid": 2,
		"year": 2020,
		"journal": "J",
		"cancers": [{"ui": LUNG, "name": "Lung Neoplasms"}, {"ui": SMALL_CELL, "name": "Small Cell Lung Carcinoma"}],
	}
	assert papers(client, TP53, include_narrower=False)[0]["papers"][0]["cancers"] == [{"ui": LUNG, "name": "Lung Neoplasms"}]


def test_pages_and_filters_a_genes_papers(client):
	assert papers(client, ERBB2, NEOPLASMS)[1] == [4, 2]

	body, found = papers(client, ERBB2, NEOPLASMS, limit=1, offset=1)
	assert (body["total"], body["offset"], found) == (2, 1, [2])

	assert papers(client, ERBB2, NEOPLASMS, start_year=2022, end_year=2022)[1] == [4]
	assert papers(client, ERBB2, NEOPLASMS, offset=5)[0]["total"] == 2
	assert papers(client, ERBB2)[0]["total"] == 0


def test_the_list_is_as_long_as_the_count(client):
	for term in (NEOPLASMS, LUNG, BREAST):
		for gene in genes(client, term)[0]["genes"]:
			assert papers(client, gene["gene_id"], term)[0]["total"] == gene["total"]


@pytest.mark.parametrize(
	("params", "status"),
	[
		({}, 422),
		({"term": "lung"}, 422),
		({"term": LUNG, "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D999999"}, 404),
	],
)
def test_bad_requests(client, params, status):
	assert client.get(TERM_GENES, params=params).status_code == status
	assert client.get(GENE_PAPERS, params={"gene": EGFR, **params}).status_code == status


@pytest.mark.parametrize(("gene", "status"), [("EGFR", 422), ("999", 404), ("13866", 404)])
def test_bad_genes(client, gene, status):
	assert client.get(GENE_PAPERS, params={"term": LUNG, "gene": gene}).status_code == status


def test_limits(client):
	assert client.get(TERM_GENES, params={"term": LUNG, "limit": 51}).status_code == 422
	assert client.get(GENE_PAPERS, params={"term": LUNG, "gene": EGFR, "limit": 101}).status_code == 422


def test_needs_the_pubtator3_store(stores, client_for):
	client = client_for(settings_for(**stores))

	assert client.get(TERM_GENES, params={"term": LUNG}).status_code == 503
	assert client.get(GENE_PAPERS, params={"term": LUNG, "gene": EGFR}).status_code == 503
