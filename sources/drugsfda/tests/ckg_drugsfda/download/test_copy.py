import http.client
import json

import pytest
from ckg_utils.http import HTTPError

from ckg_drugsfda.download import DrugsClient, UnexpectedFileError, fetch

from ..conftest import drugs_zip


def names(root):
	return sorted(path.name for path in root.iterdir())


def test_copies_the_zip(client, site, tmp_path):
	result = fetch(client, tmp_path)
	manifest = json.loads((tmp_path / "manifest.json").read_text())

	assert (result.written, result.last_modified, result.size) == (True, "2026-12-22T12:31:34Z", len(site.body))
	assert (tmp_path / "drugsatfda.zip").read_bytes() == site.body
	assert site.urls == ["http://site.test/media/89850/download"]
	assert manifest["source"] == site.urls[0]
	assert manifest["zip"]["last_modified"] == "2026-12-22T12:31:34Z"
	assert names(tmp_path) == ["drugsatfda.zip", "manifest.json"]


def test_reads_an_unchanged_zip_only_once(client, site, tmp_path):
	fetch(client, tmp_path)
	again = fetch(client, tmp_path)

	assert (again.written, again.size) == (False, len(site.body))
	assert site.sent == 0
	assert fetch(client, tmp_path, overwrite=True).written


def test_the_fdas_servers_may_disagree_by_seconds(client, site, tmp_path):
	fetch(client, tmp_path)

	for modified in ("Tue, 22 Dec 2026 12:31:31 GMT", "Tue, 22 Dec 2026 12:31:39 GMT"):
		site.modified = modified
		assert not fetch(client, tmp_path).written


def test_a_newer_zip_replaces_the_copy(client, site, tables, tmp_path):
	fetch(client, tmp_path)
	tables["Applications"].append("999999\tNDA\t\tNEW")
	site.body = drugs_zip(tables)
	site.modified = "Wed, 23 Dec 2026 12:30:00 GMT"

	assert fetch(client, tmp_path).last_modified == "2026-12-23T12:30:00Z"
	assert (tmp_path / "drugsatfda.zip").read_bytes() == site.body


def test_downloads_every_time_when_the_site_gives_no_time(client, site, tmp_path):
	site.modified = None

	assert fetch(client, tmp_path).last_modified is None
	assert fetch(client, tmp_path).written


@pytest.mark.parametrize("damage", ["page", "short", "table"])
def test_a_bad_download_leaves_the_older_copy(client, site, tables, tmp_path, damage):
	fetch(client, tmp_path)
	before = (tmp_path / "drugsatfda.zip").read_bytes()
	del tables["Products"]
	site.modified = "Wed, 23 Dec 2026 12:30:00 GMT"
	site.body = {"page": b"<html>Sorry</html>", "short": before[:-200], "table": drugs_zip(tables)}[damage]

	with pytest.raises(UnexpectedFileError, match="without Products.txt" if damage == "table" else "whole ZIP"):
		fetch(client, tmp_path)

	assert (tmp_path / "drugsatfda.zip").read_bytes() == before
	assert names(tmp_path) == ["drugsatfda.zip", "manifest.json"]


def test_a_dropped_connection_is_an_http_error(client, site, tmp_path, monkeypatch):
	stream = site.stream

	def cut(url):
		response = stream(url)

		def read(size=-1):
			raise http.client.IncompleteRead(b"")

		response.read = read

		return response

	monkeypatch.setattr(site, "stream", cut)

	with pytest.raises(HTTPError, match="failed"):
		fetch(client, tmp_path)

	assert names(tmp_path) == []


@pytest.mark.network
def test_the_real_site(tmp_path):
	result = fetch(DrugsClient(), tmp_path)

	assert result.written and result.last_modified
	assert not fetch(DrugsClient(), tmp_path).written
