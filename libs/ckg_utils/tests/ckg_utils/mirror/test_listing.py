import os
from datetime import datetime

import pytest

from ckg_utils.mirror import (
	ListingEntry,
	format_size,
	parse_listing,
	parse_size,
	render_listing,
)


NCBI_STYLE_PAGE = """
<html>
<head><title>Index of /pubmed/baseline</title></head>
<body>
<h1>Index of /pubmed/baseline</h1>
<pre>Name                     Last modified      Size  <hr><a href="/pubmed/">Parent Directory</a>                              -
<a href="README.txt">README.txt</a>               2025-12-10 09:01  2.1K
<a href="pubmed26n0001.xml.gz">pubmed26n0001.xml.gz</a>     2025-12-15 14:09   19M
<a href="pubmed26n0001.xml.gz.md5">pubmed26n0001.xml.gz.md5</a> 2025-12-15 14:09   60
<a href="old/">old/</a>                     2024-01-02 03:04    -
<hr></pre>
<a href="https://www.hhs.gov/vulnerability-disclosure-policy/index.html">HHS Vulnerability Disclosure</a>
</body>
</html>
"""


@pytest.mark.parametrize(
	"value, expected",
	[
		("60", 60),
		("2.1K", int(2.1 * 1024)),
		("19M", 19 * 1024 ** 2),
		("1g", 1024 ** 3),
		("-", None),
		("junk", None),
	],
)
def test_parse_size(value, expected):
	assert parse_size(value) == expected


@pytest.mark.parametrize(
	"size, expected",
	[(0, "0"), (1023, "1023"), (1024, "1.0K"), (19 * 1024 ** 2, "19.0M"), (1024 ** 6, "1024.0P")],
)
def test_format_size(size, expected):
	assert format_size(size) == expected


def test_parse_ncbi_style_listing():
	entries = parse_listing(NCBI_STYLE_PAGE)

	assert [entry.name for entry in entries] == [
		"README.txt",
		"pubmed26n0001.xml.gz",
		"pubmed26n0001.xml.gz.md5",
		"old",
	]

	data = entries[1]
	assert data.modified == datetime(2025, 12, 15, 14, 9)
	assert data.size == 19 * 1024 ** 2
	assert not data.is_dir

	assert entries[3] == ListingEntry(
		name="old",
		modified=datetime(2024, 1, 2, 3, 4),
		size=None,
		is_dir=True,
	)


def test_parse_empty_page():
	assert parse_listing("<html></html>") == []


def test_render_then_parse_round_trip(tmp_path):
	(tmp_path / "b.xml.gz").write_bytes(b"x" * 2048)
	(tmp_path / "a file.txt").write_bytes(b"hi")
	(tmp_path / "sub").mkdir()

	mtime = datetime(2025, 6, 1, 12, 30).timestamp()
	os.utime(tmp_path / "b.xml.gz", (mtime, mtime))

	page = render_listing(tmp_path, url_path="/pubmed/baseline/")
	entries = parse_listing(page)

	assert "<title>Index of /pubmed/baseline/</title>" in page
	assert [entry.name for entry in entries] == ["sub", "a file.txt", "b.xml.gz"]
	assert entries[0].is_dir
	assert entries[1].size == 2
	assert entries[2].size == 2048
	assert entries[2].modified == datetime(2025, 6, 1, 12, 30)
