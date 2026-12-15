from pathlib import Path

import pytest

from ckg_utils.rdf import literal

from ckg_pubmed.builder import article_triples
from ckg_pubmed.builder.vocab import CKG, DCTERMS, FABIO, article_iri
from ckg_pubmed.parse import iter_articles


FIXTURES = Path(__file__).parents[1] / "fixtures"


def n_triples(article):
	return "".join(" ".join(term.n3() for term in triple) + " .\n" for triple in article_triples(article))


def test_modern_article_matches_golden_file(modern):
	assert n_triples(modern) == (FIXTURES / "modern_article.nt").read_text(encoding="utf-8")


def test_minimal_record(revised):
	triples = set(article_triples(revised))
	subject = article_iri("99000002")

	# MedlineDate "Winter" has no year, and there is no journal ID.
	assert not any(predicate in (DCTERMS.issued, FABIO.hasPublicationYear) for _, predicate, _ in triples)
	assert not any(predicate == DCTERMS.isPartOf for _, predicate, _ in triples)
	assert (subject, CKG.citationStatus, literal("PubMed-not-MEDLINE")) in triples


def test_real_articles_parse_with_rdflib():
	rdflib = pytest.importorskip("rdflib")
	text = "".join(n_triples(article) for article in iter_articles(FIXTURES / "baseline_articles.xml"))
	graph = rdflib.Graph().parse(data=text, format="nt")

	articles = set(graph.subjects(rdflib.RDF.type, rdflib.URIRef(str(FABIO.JournalArticle))))
	assert len(articles) == 7
	assert len(graph) == text.count("\n")


def test_golden_file_parses_with_rdflib():
	rdflib = pytest.importorskip("rdflib")
	graph = rdflib.Graph().parse(FIXTURES / "modern_article.nt", format="nt")
	subject = rdflib.URIRef("https://pubmed.ncbi.nlm.nih.gov/99000001")

	assert graph.value(subject, rdflib.URIRef(str(CKG.retractedBy))) == rdflib.URIRef(
		"https://pubmed.ncbi.nlm.nih.gov/99000005"
	)
	assert str(graph.value(subject, rdflib.URIRef(str(FABIO.hasPublicationYear)))) == "2024"
