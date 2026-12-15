from datetime import datetime, timezone

import pytest

from ckg_utils.http import HTTPError

from ckg_pubmed.download import BulkFile, to_utc

from .conftest import LISTED


def test_list_files(client):
	files = client.list_files("baseline")

	assert [file.name for file in files] == ["pubmed26n0001.xml.gz", "pubmed26n0002.xml.gz"]
	assert files[0].listed == LISTED["baseline"]["pubmed26n0001.xml.gz"]
	assert files[0].path == "baseline/pubmed26n0001.xml.gz"
	assert files[0].number == 1


def test_list_directory_includes_everything(client):
	names = [file.name for file in client.list_directory("updatefiles")]

	assert names == [
		"README.txt",
		"pubmed26n0003.xml.gz",
		"pubmed26n0003.xml.gz.md5",
		"pubmed26n0003_stats.html",
	]


def test_list_root(client):
	assert [file.name for file in client.list_directory()] == ["baseline/", "updatefiles/"]


def test_get_md5(client):
	file = client.list_files("baseline")[0]
	text, digest = client.get_md5(file)

	assert text.startswith("MD5(pubmed26n0001.xml.gz)= ")
	assert len(digest) == 32


def test_open(client, site):
	file = client.list_files("updatefiles")[0]

	with client.open(file) as stream:
		assert stream.read() == (site / file.path).read_bytes()


def test_missing_directory(client):
	with pytest.raises(HTTPError):
		client.list_files("nope")


@pytest.mark.parametrize(
	("listed", "utc"),
	[
		# NCBI lists New York time: EST in winter, EDT in summer.
		(datetime(2026, 1, 30, 14, 2), datetime(2026, 1, 30, 19, 2, tzinfo=timezone.utc)),
		(datetime(2026, 7, 1, 9, 0), datetime(2026, 7, 1, 13, 0, tzinfo=timezone.utc)),
		(None, None),
	],
)
def test_to_utc(listed, utc):
	assert to_utc(listed) == utc
	assert BulkFile("baseline", "x", listed, None).modified_utc == utc


def test_number_of_other_files():
	assert BulkFile("baseline", "README.txt", None, None).number is None
