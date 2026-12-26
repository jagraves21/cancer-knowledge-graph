import json

import pytest
from ckg_utils.http import HTTPError

from ckg_pubtator3.download import FILES, GENE_INFO, GENES, RELATIONS, PubTatorClient, UnexpectedFileError, fetch

from ..conftest import gz


NEWER = "Mon, 21 Dec 2026 09:00:00 GMT"


def names(root):
	return sorted(path.name for path in root.iterdir())


def test_copies_every_file(client, site, tmp_path):
	result = fetch(client, tmp_path)
	manifest = json.loads((tmp_path / "manifest.json").read_text())

	assert (result.written, result.unchanged) == (tuple(FILES), ())
	assert result.size == sum(len(body) for body in site.bodies.values())
	assert site.urls[0] == "http://site.test/pub/lu/PubTator3/relation2pubtator3.gz"
	assert manifest["files"][RELATIONS]["last_modified"] == "2026-12-20T09:31:38Z"
	assert names(tmp_path) == sorted([*FILES, "manifest.json"])

	for name, body in site.bodies.items():
		assert (tmp_path / name).read_bytes() == body


def test_downloads_only_what_is_newer(client, site, tmp_path):
	fetch(client, tmp_path)
	site.modified[GENE_INFO] = NEWER
	site.bodies[GENE_INFO] = gz(["new"])
	result = fetch(client, tmp_path)

	assert (result.written, result.unchanged) == ((GENE_INFO,), (RELATIONS, GENES))
	assert (tmp_path / GENE_INFO).read_bytes() == site.bodies[GENE_INFO]
	assert fetch(client, tmp_path).written == ()
	assert fetch(client, tmp_path, overwrite=True).written == tuple(FILES)


def test_downloads_every_time_when_the_site_gives_no_time(client, site, tmp_path):
	site.modified[GENES] = None
	fetch(client, tmp_path)

	assert fetch(client, tmp_path).written == (GENES,)


@pytest.mark.parametrize("damage", ["page", "short"])
def test_a_bad_download_leaves_the_older_copy(client, site, tmp_path, damage):
	fetch(client, tmp_path)
	before = site.bodies[GENES]
	site.modified[GENES] = NEWER
	site.bodies[GENES] = {"page": b"<html>Sorry</html>", "short": before[:-6]}[damage]

	with pytest.raises(UnexpectedFileError, match="whole gzip file"):
		fetch(client, tmp_path)

	assert (tmp_path / GENES).read_bytes() == before
	assert names(tmp_path) == sorted([*FILES, "manifest.json"])


def test_a_stopped_run_keeps_the_files_it_finished(client, site, tmp_path, monkeypatch):
	stream = site.stream

	def cut(url):
		response = stream(url)

		if url.endswith(GENES):
			def read(size=-1):
				raise ConnectionResetError("reset")

			response.read = read

		return response

	monkeypatch.setattr(site, "stream", cut)

	with pytest.raises(HTTPError, match="failed"):
		fetch(client, tmp_path)

	assert names(tmp_path) == ["manifest.json", RELATIONS]
	monkeypatch.undo()
	assert fetch(client, tmp_path).unchanged == (RELATIONS,)


@pytest.mark.network
def test_the_real_site_has_every_file():
	client = PubTatorClient()

	for name in FILES:
		with client.open(name) as response:
			assert response.headers["Last-Modified"]
			assert response.read(2) == b"\x1f\x8b"
