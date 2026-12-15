import gzip
from pathlib import Path

import pytest

from ckg_pubmed.files import ArticleSetWriter
from ckg_pubmed.parse import iter_deleted_pmids, iter_records, read_article_set


FIXTURES = Path(__file__).parents[1] / "fixtures"


def copy(source, target, **kwargs):
	with ArticleSetWriter(target, **kwargs) as writer:
		for record in iter_records(source):
			if record.tag == "PubmedArticle":
				writer.write(record.element)
			else:
				writer.add_deleted(pmid.value for pmid in record)

	return writer


def pmids(path):
	return [article.medline_citation.pmid.value for article in read_article_set(path).pubmed_article]


def test_round_trip(tmp_path):
	target = tmp_path / "out.xml.gz"
	writer = copy(FIXTURES / "baseline_articles.xml", target)

	assert writer.articles == 7
	assert pmids(target) == ["73", "111", "116", "602", "4627", "23306", "34135"]
	assert not target.with_name("out.xml.gz.part").exists()


def test_deleted_pmids_written_last(tmp_path):
	target = tmp_path / "out.xml.gz"
	copy(FIXTURES / "update_file.xml", target)

	assert list(iter_deleted_pmids(target)) == ["111", "99000004"]
	assert gzip.decompress(target.read_bytes()).endswith(b"</DeleteCitation>\n</PubmedArticleSet>\n")


def test_output_is_reproducible(tmp_path):
	first = copy(FIXTURES / "modern_article.xml", tmp_path / "a.xml.gz").path.read_bytes()
	second = copy(FIXTURES / "modern_article.xml", tmp_path / "b.xml.gz").path.read_bytes()

	assert first == second


def test_keeps_mathml_prefix_and_doctype(tmp_path):
	target = tmp_path / "out.xml.gz"
	copy(FIXTURES / "modern_article.xml", target, doctype="<!DOCTYPE PubmedArticleSet SYSTEM \"x.dtd\">")

	text = gzip.decompress(target.read_bytes()).decode()

	assert '<!DOCTYPE PubmedArticleSet SYSTEM "x.dtd">' in text
	assert "<mml:math" in text
	assert "ns0" not in text


def test_error_removes_partial_file(tmp_path):
	target = tmp_path / "out.xml.gz"

	with pytest.raises(RuntimeError):
		with ArticleSetWriter(target):
			raise RuntimeError("boom")

	assert list(tmp_path.iterdir()) == []
