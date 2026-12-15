import os
from datetime import datetime
from pathlib import Path

import pytest

from ckg_utils.mirror import (
	ListingEntry,
	directory_entries,
	format_size,
	parse_listing,
	parse_size,
	render_index,
	render_listing,
	sort_entries,
)


FIXTURES = Path(__file__).parent / "fixtures"

NCBI_FOOTER = (
	'<a href="https://www.hhs.gov/vulnerability-disclosure-policy/index.html">'
	"HHS Vulnerability Disclosure</a>\n"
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
	[
		# Sizes and labels taken from ftp.ncbi.nlm.nih.gov/pubmed/ listings.
		(60, " 60 "),
		(582, "582 "),
		(4599, "4.5K"),
		(13837691, " 13M"),
		(19683003, " 19M"),
		(44629574, " 43M"),
		# Boundaries of apr_strfsize.
		(0, "  0 "),
		(972, "972 "),
		(973, "1.0K"),
		(1024, "1.0K"),
		(10188, "9.9K"),
		(10189, " 10K"),
		(10240, " 10K"),
		(996147, "973K"),
		(996352, "1.0M"),
		(1024 ** 3, "1.0G"),
		(None, "  - "),
	],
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

	assert "<title>Index of /pubmed/baseline</title>" in page
	assert '<a href="/pubmed/">Parent Directory</a>' in page
	assert page.endswith(" </body>\n</html>\n")
	assert [entry.name for entry in entries] == ["sub", "a file.txt", "b.xml.gz"]
	assert entries[0].is_dir
	assert entries[1].size == 2
	assert entries[2].size == 2048
	assert entries[2].modified == datetime(2025, 6, 1, 12, 30)


@pytest.mark.parametrize(
	"name, title, parent",
	[
		("ncbi_pubmed.html", "Index of /pubmed", "/"),
		("ncbi_pubmed_baseline.html", "Index of /pubmed/baseline", "/pubmed/"),
		("ncbi_pubmed_updatefiles.html", "Index of /pubmed/updatefiles", "/pubmed/"),
	],
)
def test_render_index_matches_ncbi_byte_for_byte(name, title, parent):
	"""Pages saved from ftp.ncbi.nlm.nih.gov (some rows dropped) re-render identically."""
	page = (FIXTURES / name).read_text()

	assert render_index(title, parse_listing(page), parent_href=parent, footer=NCBI_FOOTER) == page


def test_render_index_name_column_width():
	short = render_index("Index of /x", [ListingEntry("a", datetime(2026, 1, 2, 3, 4), 60)])
	long_name = "n" * 30
	wide = render_index("Index of /x", [ListingEntry(long_name, datetime(2026, 1, 2, 3, 4), 60)])

	assert "<pre>Name" + " " * 20 + "Last modified" in short
	assert '<a href="a">a</a>' + " " * 23 + "2026-01-02 03:04   60   " in short
	assert "<pre>Name" + " " * 27 + "Last modified" in wide
	assert f"{long_name}</a> 2026-01-02 03:04" in wide


def test_render_index_without_parent():
	page = render_index("Index of /", [], parent_href=None)

	assert "Parent Directory" not in page
	assert "<hr>\n<hr></pre>" in page


def test_render_index_escapes():
	page = render_index("Index of /a&b", [ListingEntry("x y&z.txt", datetime(2026, 1, 1), 1)])

	assert "<title>Index of /a&amp;b</title>" in page
	assert '<a href="x%20y%26z.txt">x y&amp;z.txt</a>' in page


def test_sort_entries():
	entries = [
		ListingEntry("b.txt", None, 1),
		ListingEntry("README.txt", None, 1),
		ListingEntry("sub", None, None, is_dir=True),
		ListingEntry("A", None, None, is_dir=True),
	]

	assert [entry.name for entry in sort_entries(entries)] == ["A", "sub", "README.txt", "b.txt"]


def test_directory_entries(tmp_path):
	(tmp_path / "f.gz").write_bytes(b"x" * 100)
	(tmp_path / "d").mkdir()

	mtime = datetime(2025, 6, 1, 12, 30, 45).timestamp()
	os.utime(tmp_path / "f.gz", (mtime, mtime))

	assert directory_entries(tmp_path)[1] == ListingEntry("f.gz", datetime(2025, 6, 1, 12, 30), 100)
	assert directory_entries(tmp_path)[0].is_dir
