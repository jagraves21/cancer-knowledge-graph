import gzip
import io
from pathlib import Path

import pytest

from ckg_pubmed.models import DeleteCitation, PubmedArticle
from ckg_pubmed.parse import (
	PubMedParseError,
	iter_articles,
	iter_deleted_pmids,
	iter_records,
	read_article_set,
)


FIXTURES = Path(__file__).parents[1] / "fixtures"
BASELINE = FIXTURES / "baseline_articles.xml"
UPDATE = FIXTURES / "update_file.xml"

BASELINE_PMIDS = ["73", "111", "116", "602", "4627", "23306", "34135"]


def pmids(articles):
	return [article.medline_citation.pmid.value for article in articles]


class TestIterArticles:
	def test_path(self):
		assert pmids(iter_articles(BASELINE)) == BASELINE_PMIDS

	def test_gzip_bytes(self):
		assert pmids(iter_articles(gzip.compress(BASELINE.read_bytes()))) == BASELINE_PMIDS

	def test_stream(self):
		assert pmids(iter_articles(io.BytesIO(BASELINE.read_bytes()))) == BASELINE_PMIDS

	def test_gzip_file(self, tmp_path):
		path = tmp_path / "pubmed26n0001.xml.gz"
		path.write_bytes(gzip.compress(BASELINE.read_bytes()))

		assert pmids(iter_articles(path)) == BASELINE_PMIDS

	def test_records_are_cleared_after_use(self):
		articles = iter_articles(BASELINE)
		first = next(articles)

		assert first.medline_citation.pmid.value == "73"

		next(articles)

		assert len(first.element) == 0

	def test_skips_books(self):
		assert pmids(iter_articles(UPDATE)) == ["99000002"]


def test_iter_records_in_file_order():
	records = list(iter_records(UPDATE))

	assert [type(record) for record in records] == [PubmedArticle, DeleteCitation]


def test_iter_deleted_pmids():
	assert list(iter_deleted_pmids(UPDATE)) == ["111", "99000004"]
	assert list(iter_deleted_pmids(BASELINE)) == []


def test_read_article_set_keeps_everything():
	article_set = read_article_set(UPDATE)

	assert pmids(article_set.pubmed_article) == ["99000002"]
	assert len(article_set.pubmed_book_article) == 1
	assert [pmid.value for pmid in article_set.delete_citation] == ["111", "99000004"]


@pytest.mark.parametrize("reader", [lambda source: list(iter_records(source)), read_article_set])
def test_malformed_xml(reader):
	with pytest.raises(PubMedParseError, match="Invalid PubMed XML in <bytes>"):
		reader(b"<PubmedArticleSet><PubmedArticle></PubmedArticleSet>")
