from pathlib import Path

import pytest

from ckg_pubmed.parse import read_article_set


FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def baseline():
	"""The real baseline records from fixtures/baseline_articles.xml, by PMID."""
	articles = read_article_set(FIXTURES / "baseline_articles.xml").pubmed_article

	return {article.medline_citation.pmid.value: article for article in articles}


@pytest.fixture(scope="session")
def modern():
	"""The synthetic modern record from fixtures/modern_article.xml."""
	return read_article_set(FIXTURES / "modern_article.xml").pubmed_article[0]


@pytest.fixture(scope="session")
def revised():
	"""The minimal synthetic record from fixtures/update_file.xml."""
	return read_article_set(FIXTURES / "update_file.xml").pubmed_article[0]
