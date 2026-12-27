import json
import shutil

import pytest
from ckg_utils.http import HTTPError
from ckg_utils.progress import Progress

from ckg_chembl.download import RESOURCES, IncompleteError, Manifest, fetch
from ckg_chembl.download.client import TARGETS

from ..conftest import cut_short, molecule


class RecordingProgress(Progress):
	"""Adds up the steps and the bytes received."""

	def __init__(self):
		self.steps = 0
		self.bytes = 0

	def step(self, amount=1):
		self.steps += amount

	def received(self, amount):
		self.bytes += amount


def names(root):
	return sorted(path.name for path in root.iterdir())


def test_copies_every_record(site, tmp_path):
	result = fetch(site.client, tmp_path)
	manifest = Manifest.load(tmp_path)

	assert (result.written, result.release) == (True, "ChEMBL_37")
	assert result.records == {"molecule": 250, "drug_indication": 120, "mechanism": 62, "target": 61}
	assert names(tmp_path) == ["ChEMBL_37", "manifest.json"]
	assert names(tmp_path / "ChEMBL_37" / "molecule") == ["000000.json", "000100.json", "000200.json"]
	assert len(manifest.read(RESOURCES[0])) == 250
	assert "CHEMBL160" not in {target["target_chembl_id"] for target in manifest.read(TARGETS)}
	assert manifest.data["source"] == "http://site.test/"


def test_progress_counts_pages_and_bytes(site, tmp_path):
	progress = RecordingProgress()
	fetch(site.client, tmp_path, workers=1, progress=progress)

	assert progress.steps == 8
	assert progress.bytes == site.page_bytes > 0


def test_does_nothing_until_there_is_a_new_release(site, tmp_path):
	fetch(site.client, tmp_path)
	site.pages.clear()

	assert not fetch(site.client, tmp_path).written
	assert site.pages == []

	site.release = "ChEMBL_38"
	site.records["molecule"][1].append(molecule(999))

	assert fetch(site.client, tmp_path).records["molecule"] == 251
	assert names(tmp_path) == ["ChEMBL_38", "manifest.json"]


def test_a_copy_without_targets_gets_only_what_it_lacks(site, tmp_path):
	fetch(site.client, tmp_path)
	manifest = Manifest.load(tmp_path)

	for name in ("mechanism", "target"):
		del manifest.records[name]
		shutil.rmtree(tmp_path / "ChEMBL_37" / name)

	manifest.save()
	site.pages.clear()

	assert fetch(site.client, tmp_path).written
	assert {name for name, _ in site.pages} == {"mechanism", "target"}
	assert len(Manifest.load(tmp_path).read(TARGETS)) == 61


def test_a_target_the_site_lacks_is_an_error(site, tmp_path):
	site.records["target"][1].pop(0)

	with pytest.raises(IncompleteError, match="holds 60 records of target"):
		fetch(site.client, tmp_path)

	assert Manifest.load(tmp_path).release is None


def test_goes_on_where_it_stopped(site, tmp_path):
	def fail(path, params):
		if params and params["offset"] == 200:
			raise HTTPError("HTTP request failed with HTTP status 404", status=404)

	site.fail = fail

	with pytest.raises(HTTPError):
		fetch(site.client, tmp_path, workers=1)

	assert names(tmp_path) == ["ChEMBL_37"]
	kept = len(site.pages)
	assert kept >= 2

	site.fail = lambda path, params: None
	site.pages.clear()

	assert fetch(site.client, tmp_path).written
	assert len(site.pages) == 8 - kept


def test_a_failed_update_keeps_the_older_release(site, tmp_path):
	fetch(site.client, tmp_path)
	site.release = "ChEMBL_38"

	def fail(path, params):
		if params and params["limit"] > 1:
			cut_short()

	site.fail = fail

	with pytest.raises(HTTPError, match="whole reply"):
		fetch(site.client, tmp_path)

	manifest = Manifest.load(tmp_path)

	assert manifest.release == "ChEMBL_37"
	assert len(manifest.read(RESOURCES[1])) == 120


def test_tries_a_page_again_when_the_connection_drops(site, tmp_path):
	failures = iter([True, True])
	site.fail = lambda path, params: cut_short() if next(failures, False) else None

	assert fetch(site.client, tmp_path).written


def test_a_list_that_moved_is_fetched_again(site, tmp_path):
	# The same record twice, as when the site's order changes between pages.
	records = site.records["molecule"][1]
	good = list(records)
	records[-1] = records[0]

	with pytest.raises(IncompleteError, match="run it again"):
		fetch(site.client, tmp_path)

	records[:] = good

	assert fetch(site.client, tmp_path).records["molecule"] == 250


def test_a_release_during_the_download_is_an_error(site, tmp_path):
	def fail(path, params):
		if params and params["limit"] > 1:
			site.release = "ChEMBL_38"

	site.fail = fail

	with pytest.raises(IncompleteError, match="changed its release"):
		fetch(site.client, tmp_path)


def test_overwrite_fetches_every_page(site, tmp_path):
	fetch(site.client, tmp_path)
	page = tmp_path / "ChEMBL_37" / "molecule" / "000000.json"
	page.write_text("[]")

	fetch(site.client, tmp_path, overwrite=True)

	assert len(json.loads(page.read_text())) == 100


def test_a_release_that_is_not_a_name_is_an_error(site, tmp_path):
	site.release = "../elsewhere"

	with pytest.raises(ValueError, match="not a release name"):
		fetch(site.client, tmp_path)
