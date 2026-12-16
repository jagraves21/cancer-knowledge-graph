import gzip

import pytest

from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.mirror import MirrorServer

from ckg_mesh.download import URL_PATH, MeshClient, fetch_descriptors
from ckg_mesh.parse import read_descriptors

from ..conftest import SAMPLE


@pytest.fixture
def site(tmp_path):
	"""A MESH_FILES directory with two years of descriptors and other files, as NLM lays it out."""
	root = tmp_path / "site"
	xmlmesh = root / "xmlmesh"
	(xmlmesh / "DTD").mkdir(parents=True)

	for year in (2026, 2027):
		(xmlmesh / f"desc{year}.gz").write_bytes(gzip.compress(SAMPLE.read_bytes()))
		(xmlmesh / f"desc{year}.xml").write_bytes(SAMPLE.read_bytes())
		(xmlmesh / f"supp{year}.gz").write_bytes(b"")

	(xmlmesh / "supp.gz").write_bytes(b"")

	return root


@pytest.fixture
def client(site):
	with MirrorServer(site, prefix=URL_PATH) as server:
		yield MeshClient(server.url, HTTPTransport(min_request_interval=0, max_retries=0))


def test_lists_descriptor_years(client):
	assert client.list_years() == [2026, 2027]
	assert client.latest_year() == 2027


def test_url_paths_match_nlm():
	client = MeshClient()

	assert client.descriptor_url(2027) == (
		"https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/desc2027.gz"
	)


def test_fetches_the_newest_year(client, site, tmp_path):
	out = tmp_path / "out"
	year, path = fetch_descriptors(client, out)

	assert year == 2027
	assert path == out / "xmlmesh" / "desc2027.gz"
	assert path.read_bytes() == (site / "xmlmesh" / "desc2027.gz").read_bytes()
	assert "D009369" in read_descriptors(path)


def test_keeps_a_file_already_present(client, tmp_path):
	path = tmp_path / "out" / "xmlmesh" / "desc2026.gz"
	path.parent.mkdir(parents=True)
	path.write_bytes(b"kept")

	assert fetch_descriptors(client, tmp_path / "out", year=2026) == (2026, path)
	assert path.read_bytes() == b"kept"

	fetch_descriptors(client, tmp_path / "out", year=2026, overwrite=True)
	assert path.read_bytes() != b"kept"


def test_missing_year(client, tmp_path):
	with pytest.raises(HTTPError):
		fetch_descriptors(client, tmp_path / "out", year=2001)

	assert not list((tmp_path / "out").rglob("*.gz"))
