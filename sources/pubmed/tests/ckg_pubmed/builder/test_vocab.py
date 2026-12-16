import pytest

from ckg_utils.rdf import IRI

from ckg_pubmed.builder.vocab import agency_iri, article_iri, fragment_iri, journal_iri, language_iri, mesh_iri, orcid_iri


def test_iris():
	article = article_iri("99000001")

	assert article == IRI("https://pubmed.ncbi.nlm.nih.gov/99000001")
	assert fragment_iri(article, "mesh", 3) == IRI("https://pubmed.ncbi.nlm.nih.gov/99000001#mesh-3")
	assert journal_iri("0255562") == IRI("https://www.ncbi.nlm.nih.gov/nlmcatalog/0255562")
	assert mesh_iri("D009369") == IRI("http://id.nlm.nih.gov/mesh/D009369")
	assert agency_iri("NCI NIH HHS") == IRI("urn:ckg:pubmed:agency:NCI%20NIH%20HHS")
	assert agency_iri("Wellcome Trust/UK") == IRI("urn:ckg:pubmed:agency:Wellcome%20Trust%2FUK")


def test_language_iri():
	assert language_iri("eng") == IRI("http://id.loc.gov/vocabulary/iso639-2/eng")
	assert language_iri(" ENG ") == IRI("http://id.loc.gov/vocabulary/iso639-2/eng")
	assert language_iri("english") is None


@pytest.mark.parametrize("value", [
	"0000-0002-1825-0097",
	"0000000218250097",
	"https://orcid.org/0000-0002-1825-0097",
	"http://orcid.org/0000-0002-1825-0097",
	"0000-0002-1825-009 7",
])
def test_orcid_forms(value):
	assert orcid_iri(value) == IRI("https://orcid.org/0000-0002-1825-0097")


def test_orcid_checksum_x():
	assert orcid_iri("0000-0001-5109-370x") == IRI("https://orcid.org/0000-0001-5109-370X")


def test_not_an_orcid():
	assert orcid_iri("n/a") is None
