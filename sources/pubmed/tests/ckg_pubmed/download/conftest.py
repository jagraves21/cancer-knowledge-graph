"""A fake NCBI bulk site, served locally, built from the test fixtures."""

import gzip
from datetime import datetime
from pathlib import Path

import pytest

from ckg_utils.download import format_md5_sidecar, md5_file
from ckg_utils.http import HTTPTransport
from ckg_utils.mirror import ListingEntry, MirrorServer, render_index, sort_entries

from ckg_pubmed.download import NCBI_FOOTER, BulkClient


FIXTURES = Path(__file__).parents[1] / "fixtures"

# What the fake site lists, as {directory: {name: listed time}}.
LISTED = {
	"baseline": {
		"README.txt": datetime(2026, 1, 30, 9, 54),
		"pubmed26n0001.xml.gz": datetime(2026, 1, 29, 14, 48),
		"pubmed26n0002.xml.gz": datetime(2026, 1, 29, 14, 49),
	},
	"updatefiles": {
		"README.txt": datetime(2026, 1, 30, 10, 13),
		"pubmed26n0003.xml.gz": datetime(2026, 1, 30, 14, 2),
		"pubmed26n0003_stats.html": datetime(2026, 1, 30, 14, 2),
	},
}

DIRECTORY_LISTED = {
	"baseline": datetime(2026, 1, 30, 7, 54),
	"updatefiles": datetime(2026, 12, 14, 14, 10),
}


def _write_site(root):
	contents = {
		"baseline/README.txt": b"baseline readme\n",
		"baseline/pubmed26n0001.xml.gz": gzip.compress((FIXTURES / "baseline_articles.xml").read_bytes(), mtime=0),
		"baseline/pubmed26n0002.xml.gz": gzip.compress((FIXTURES / "modern_article.xml").read_bytes(), mtime=0),
		"updatefiles/README.txt": b"updates readme\n",
		"updatefiles/pubmed26n0003.xml.gz": gzip.compress((FIXTURES / "update_file.xml").read_bytes(), mtime=0),
		"updatefiles/pubmed26n0003_stats.html": b"<html>stats</html>\n",
	}

	for path, data in contents.items():
		target = root / path
		target.parent.mkdir(parents=True, exist_ok=True)
		target.write_bytes(data)

		if path.endswith(".xml.gz"):
			(root / f"{path}.md5").write_text(format_md5_sidecar(target.name, md5_file(target)))

	for directory, names in LISTED.items():
		entries = []

		for path in sorted((root / directory).iterdir()):
			listed = names.get(path.name) or names[path.name.removesuffix(".md5")]
			entries.append(ListingEntry(path.name, listed, path.stat().st_size))

		page = render_index(f"Index of /pubmed/{directory}", sort_entries(entries), "/pubmed/", NCBI_FOOTER)
		(root / directory / "index.html").write_text(page)

	directories = [ListingEntry(name, listed, None, is_dir=True) for name, listed in DIRECTORY_LISTED.items()]
	page = render_index("Index of /pubmed", sort_entries(directories), "/", NCBI_FOOTER)
	(root / "index.html").write_text(page)


@pytest.fixture
def site(tmp_path):
	"""The fake site's root directory."""
	root = tmp_path / "site"
	_write_site(root)

	return root


@pytest.fixture
def server(site):
	with MirrorServer(site, prefix="/pubmed/") as server:
		yield server


@pytest.fixture
def client(server):
	transport = HTTPTransport(min_request_interval=0, retry_delay=0, max_retries=0, timeout=5)

	return BulkClient(server.url, transport)
