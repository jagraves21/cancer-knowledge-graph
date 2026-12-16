"""A small local PubMed directory, as fetch.py would leave it, built from the fixtures."""

import gzip
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ckg_utils.download import md5_file

from ckg_pubmed.download import Manifest


FIXTURES = Path(__file__).parents[1] / "fixtures"

# A later update that revises the modern article (PMID 99000001).
REVISED_TITLE = "A corrected title."


def revised_modern():
	"""The modern article as a later update would carry it: version 3, new title."""
	text = (FIXTURES / "modern_article.xml").read_text(encoding="utf-8")
	text = text.replace('<PMID Version="2">99000001</PMID>', '<PMID Version="3">99000001</PMID>', 1)
	text = re.sub(r"<ArticleTitle>.*?</ArticleTitle>", f"<ArticleTitle>{REVISED_TITLE}</ArticleTitle>", text, count=1)

	return text.encode("utf-8")


FILES = {
	"baseline/pubmed26n0001.xml.gz": ("baseline_articles.xml", datetime(2026, 1, 29, 19, 48, tzinfo=timezone.utc)),
	"baseline/pubmed26n0002.xml.gz": ("modern_article.xml", datetime(2026, 1, 29, 19, 49, tzinfo=timezone.utc)),
	"updatefiles/pubmed26n0003.xml.gz": ("update_file.xml", datetime(2026, 1, 30, 19, 2, tzinfo=timezone.utc)),
}


def write_file(root, path, data, modified_utc):
	target = root / path
	target.parent.mkdir(parents=True, exist_ok=True)
	target.write_bytes(gzip.compress(data, mtime=0))

	manifest = Manifest.load(root)
	manifest.add_file(path, modified_utc=modified_utc, md5=md5_file(target))
	manifest.save()


@pytest.fixture
def pubmed_dir(tmp_path):
	root = tmp_path / "pubmed"

	for path, (fixture, modified_utc) in FILES.items():
		write_file(root, path, (FIXTURES / fixture).read_bytes(), modified_utc)

	return root
