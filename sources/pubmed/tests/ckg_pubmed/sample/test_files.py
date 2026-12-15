import gzip
import io
from pathlib import Path

from ckg_pubmed.parse import iter_articles, iter_deleted_pmids
from ckg_pubmed.sample import SampleResult, keep_pmid, sample_stream


FIXTURES = Path(__file__).parents[1] / "fixtures"


def stream(name):
	return io.BytesIO((FIXTURES / name).read_bytes())


def test_full_rate_keeps_everything(tmp_path):
	result = sample_stream(stream("update_file.xml"), tmp_path / "out.xml.gz", rate=1)

	assert result == SampleResult(articles=1, kept_articles=1, deleted=2, kept_deleted=2)
	assert list(iter_deleted_pmids(tmp_path / "out.xml.gz")) == ["111", "99000004"]


def test_keeps_exactly_the_hashed_pmids(tmp_path):
	all_pmids = ["73", "111", "116", "602", "4627", "23306", "34135"]

	for salt in ("", "a", "b", "c"):
		target = tmp_path / f"{salt}.xml.gz"
		result = sample_stream(stream("baseline_articles.xml"), target, rate=0.5, salt=salt)

		expected = [pmid for pmid in all_pmids if keep_pmid(pmid, 0.5, salt)]
		written = [article.medline_citation.pmid.value for article in iter_articles(target)]

		assert written == expected
		assert result.articles == 7
		assert result.kept_articles == len(expected)


def test_deletions_follow_the_same_rule(tmp_path):
	result = sample_stream(stream("update_file.xml"), tmp_path / "out.xml.gz", rate=0.5, salt="x")

	expected = [pmid for pmid in ["111", "99000004"] if keep_pmid(pmid, 0.5, "x")]

	assert list(iter_deleted_pmids(tmp_path / "out.xml.gz")) == expected
	assert result.kept_deleted == len(expected)


def test_copies_doctype(tmp_path):
	sample_stream(stream("baseline_articles.xml"), tmp_path / "out.xml.gz", rate=0)

	text = gzip.decompress((tmp_path / "out.xml.gz").read_bytes()).decode()

	assert 'PUBLIC "-//NLM//DTD PubMedArticle, 1st January 2025//EN"' in text
