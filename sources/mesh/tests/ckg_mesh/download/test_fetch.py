import gzip

import pytest

from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.mirror import MirrorServer

from ckg_mesh.download import URL_PATH, MeshClient, NotDescriptorFileError, fetch_descriptors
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
	assert client.archive_url(2026) == "https://nlmpubs.nlm.nih.gov/projects/mesh/2026/xmlmesh/desc2026.gz"


def test_fetches_a_past_year_from_its_own_folder(tmp_path):
	# /projects/mesh/ as NLM lays it out once 2027 is current: MESH_FILES
	# has only 2027, and 2026's files are in a folder named for the year.
	mesh = tmp_path / "mesh"
	current = mesh / "MESH_FILES" / "xmlmesh"
	past = mesh / "2026" / "xmlmesh"
	current.mkdir(parents=True)
	past.mkdir(parents=True)
	(current / "desc2027.gz").write_bytes(gzip.compress(SAMPLE.read_bytes()))
	(past / "desc2026.gz").write_bytes(gzip.compress(SAMPLE.read_bytes()))

	with MirrorServer(mesh, prefix="/projects/mesh/") as server:
		client = MeshClient(server.url + "MESH_FILES/", HTTPTransport(min_request_interval=0, max_retries=0))
		year, path = fetch_descriptors(client, tmp_path / "out", year=2026)

	assert (year, path) == (2026, tmp_path / "out" / "xmlmesh" / "desc2026.gz")
	assert path.read_bytes() == (past / "desc2026.gz").read_bytes()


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
	kept = gzip.compress(b"kept")
	path.write_bytes(kept)

	assert fetch_descriptors(client, tmp_path / "out", year=2026) == (2026, path)
	assert path.read_bytes() == kept

	fetch_descriptors(client, tmp_path / "out", year=2026, overwrite=True)
	assert path.read_bytes() != kept


def test_replaces_a_saved_web_page(client, site, tmp_path):
	path = tmp_path / "out" / "xmlmesh" / "desc2027.gz"
	path.parent.mkdir(parents=True)
	path.write_bytes(b"<!doctype html>")

	fetch_descriptors(client, tmp_path / "out", year=2027)

	assert path.read_bytes() == (site / "xmlmesh" / "desc2027.gz").read_bytes()


def test_missing_year(client, tmp_path):
	with pytest.raises(HTTPError):
		fetch_descriptors(client, tmp_path / "out", year=2001)

	assert not list((tmp_path / "out").rglob("*.gz"))


@pytest.mark.parametrize(
	"served",
	[
		b"\n\n<!doctype html>\n<html lang=\"en\"><head><title>NLM</title></head></html>\n",
		gzip.compress(SAMPLE.read_bytes())[:-200],
		gzip.compress(b"<html>not MeSH</html>"),
	],
	ids=["web page", "truncated", "other xml"],
)
def test_rejects_what_is_not_a_descriptor_file(client, site, tmp_path, served):
	(site / "xmlmesh" / "desc2027.gz").write_bytes(served)
	(site / "xmlmesh" / "desc2027.xml").unlink()

	with pytest.raises((NotDescriptorFileError, HTTPError)):
		fetch_descriptors(client, tmp_path / "out", year=2027)

	assert not list((tmp_path / "out").rglob("desc2027*"))


NOT_FOUND_PAGE = b"\n\n<!doctype html>\n<html lang=\"en\"><head><title>NLM URL Not Found</title></head></html>\n"


def test_falls_back_to_the_xml_when_the_gz_is_not_served(client, site, tmp_path):
	# What NLM did for 2027 in December 2026: the .gz listed, a page sent for it.
	(site / "xmlmesh" / "desc2027.gz").write_bytes(NOT_FOUND_PAGE)

	year, path = fetch_descriptors(client, tmp_path / "out", year=2027)

	assert path == tmp_path / "out" / "xmlmesh" / "desc2027.gz"
	assert gzip.decompress(path.read_bytes()) == SAMPLE.read_bytes()
	assert not list(path.parent.glob("*.unchecked"))


def test_falls_back_when_the_gz_is_missing(client, site, tmp_path):
	(site / "xmlmesh" / "desc2027.gz").unlink()

	_, path = fetch_descriptors(client, tmp_path / "out", year=2027)

	assert "D009369" in read_descriptors(path)


def test_rejects_a_page_sent_for_both(client, site, tmp_path):
	(site / "xmlmesh" / "desc2027.gz").write_bytes(NOT_FOUND_PAGE)
	(site / "xmlmesh" / "desc2027.xml").write_bytes(NOT_FOUND_PAGE)

	with pytest.raises(NotDescriptorFileError, match="desc2027.xml"):
		fetch_descriptors(client, tmp_path / "out", year=2027)

	assert not list((tmp_path / "out").rglob("desc2027*"))
