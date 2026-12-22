import json
import urllib.error
import urllib.request

import pytest

from ckg_reporter.download import ExporterMirrorServer

from ..conftest import PATENT_CSV


def post(url, body):
	request = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json"})

	with urllib.request.urlopen(request) as response:
		return json.loads(response.read())


def test_lists_a_group_newest_first(site):
	with ExporterMirrorServer(site.root) as server:
		listed = post(server.url + "services/exporter/allFilesInfo", b'{"file_group": "PROJECT"}')

	assert [item["file_name"] for item in listed] == [
		"RePORTER_PRJ_C_FY2024.zip",
		"RePORTER_PRJ_C_FY2023.zip",
		"RePORTER_PRJFUNDING_C_FY1985_FY1999.zip",
	]


def test_unknown_group_lists_nothing(site):
	with ExporterMirrorServer(site.root) as server:
		assert post(server.url + "services/exporter/allFilesInfo", b'{"file_group": "PATENT"}') == []


def test_bad_list_request(site):
	with ExporterMirrorServer(site.root) as server, pytest.raises(urllib.error.HTTPError) as error:
		post(server.url + "services/exporter/allFilesInfo", b"{}")

	assert error.value.code == 400


def test_serves_a_file(site):
	with ExporterMirrorServer(site.root) as server:
		with urllib.request.urlopen(server.url + "services/exporter/DownloadFromDocService?DocType=EXPPL&KeyId=2024") as response:
			body = response.read()

	assert body == (site.root / "files/EXPPL/RePORTER_PUBLNK_C_2024.zip").read_bytes()


@pytest.mark.parametrize("path", ["services/exporter/DownloadFromDocService?DocType=EXPPL&KeyId=1900", "other"])
def test_missing_file(site, path):
	with ExporterMirrorServer(site.root) as server, pytest.raises(urllib.error.HTTPError) as error:
		urllib.request.urlopen(server.url + path)

	assert error.value.code == 404


def test_needs_a_manifest(tmp_path):
	with pytest.raises(FileNotFoundError, match="manifest.json"):
		ExporterMirrorServer(tmp_path)


@pytest.mark.parametrize("path", ["services/exporter/GetGroupDetails", "services/exporter/getGroupDetails"])
def test_describes_a_whole_file_group(site, path):
	site.add_whole("PATENT", PATENT_CSV, created="2026-12-21T08:00:00Z")

	with ExporterMirrorServer(site.root) as server:
		patents = post(server.url + path, b'{"file_group": "PATENT"}')
		studies = post(server.url + path, b'{"file_group": "CLINICALSTUDY"}')

	assert patents["created_date"] == "2026-12-21T08:00:00Z" and patents["file_size"] == "3"
	assert studies["created_date"] is None


def test_serves_a_csv(site):
	site.add_whole("PATENT", PATENT_CSV)

	with ExporterMirrorServer(site.root) as server:
		with urllib.request.urlopen(server.url + "services/exporter/DownloadFromDocService?DocType=EXPPAT&KeyId=1") as response:
			assert response.headers["Content-Type"] == "text/csv"
			assert response.read().decode("utf-8") == PATENT_CSV
