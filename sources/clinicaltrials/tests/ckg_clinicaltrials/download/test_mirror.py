import json

import pytest
from ckg_utils.progress import Progress

from ckg_clinicaltrials.download import (
	STUDIES_NAME,
	DataChangedError,
	Manifest,
	SelectionMismatchError,
	fetch_mirror,
)
from ckg_clinicaltrials.sample import UnexpectedFileError, keep_trial

from ..conftest import encode, study, studies_zip, read_zip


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


def test_copies_the_whole_zip(client, site, tmp_path):
	result = fetch_mirror(client, tmp_path)
	record = json.loads((tmp_path / "manifest.json").read_text())

	assert (result.written, result.trials) == (True, 200)
	assert (tmp_path / STUDIES_NAME).read_bytes() == studies_zip(site.studies)
	assert record["sample"] is None and record["years"] is None
	assert record["source"] == "http://site.test/"
	assert record["studies"]["data_timestamp"] == "2026-12-22T10:00:05"
	assert record["studies"]["trials"] == 200
	assert names(tmp_path) == [STUDIES_NAME, "manifest.json"]


def test_downloads_again_only_for_newer_data(client, site, tmp_path):
	fetch_mirror(client, tmp_path)

	assert not fetch_mirror(client, tmp_path).written
	assert site.downloads == 1

	# A day later one trial is gone.
	site.timestamp = "2026-12-23T10:00:05"
	del site.studies[0]
	result = fetch_mirror(client, tmp_path)

	assert (result.written, result.trials) == (True, 199)
	assert "00/NCT00000000.json" not in read_zip(tmp_path / STUDIES_NAME)

	assert fetch_mirror(client, tmp_path, overwrite=True).written


def test_downloads_again_when_the_zip_is_gone(client, tmp_path):
	fetch_mirror(client, tmp_path)
	(tmp_path / STUDIES_NAME).unlink()

	assert fetch_mirror(client, tmp_path).written


def test_samples(client, tmp_path):
	result = fetch_mirror(client, tmp_path, rate=0.2, salt="x")
	manifest = Manifest.load(tmp_path)

	assert result.trials == sum(keep_trial(f"NCT{number:08d}", 0.2, "x") for number in range(200))
	assert len(read_zip(tmp_path / STUDIES_NAME)) == result.trials
	assert manifest.sample == {"rate": 0.2, "salt": "x"}
	assert manifest.studies["source_trials"] == 200
	assert names(tmp_path) == [STUDIES_NAME, "manifest.json"]


def test_years_come_from_the_search_in_the_same_layout(client, site, tmp_path):
	result = fetch_mirror(client, tmp_path, first_year=2024, last_year=2024)

	assert result.trials == 100
	assert site.downloads == 0
	assert Manifest.load(tmp_path).years == {"first": 2024, "last": 2024}

	files = read_zip(tmp_path / STUDIES_NAME)

	assert len(files) == 100
	assert files["01/NCT00000001.json"] == encode(study(1, 2024))


def test_progress_of_years_counts_pages_and_bytes(client, tmp_path):
	progress = RecordingProgress()
	fetch_mirror(client, tmp_path, first_year=2024, last_year=2024, progress=progress)

	assert progress.steps == 1
	assert progress.bytes == len(encode({"studies": [study(number, 2024) for number in range(1, 200, 2)]}))


def test_years_can_be_sampled(client, tmp_path):
	result = fetch_mirror(client, tmp_path, first_year=2024, rate=0.2)

	assert result.trials == sum(keep_trial(f"NCT{number:08d}", 0.2) for number in range(1, 200, 2))


@pytest.mark.parametrize("other", [{"rate": 0.1}, {"first_year": 2024}, {"rate": 0.2, "salt": "x"}, {}])
def test_a_directory_keeps_its_selection(client, tmp_path, other):
	fetch_mirror(client, tmp_path, rate=0.2)

	with pytest.raises(SelectionMismatchError):
		fetch_mirror(client, tmp_path, **other)


def test_rejects_a_bad_rate_before_downloading(client, site, tmp_path):
	with pytest.raises(ValueError):
		fetch_mirror(client, tmp_path, rate=2)

	assert site.downloads == 0


@pytest.mark.parametrize("rate", [None, 0.5])
def test_a_bad_download_leaves_the_older_copy(client, site, tmp_path, rate):
	fetch_mirror(client, tmp_path, rate=rate)
	before = (tmp_path / STUDIES_NAME).read_bytes()
	site.timestamp = "2026-12-23T10:00:05"

	for body in (b"<html>Maintenance", studies_zip(site.studies)[:-500]):
		site.body = body

		with pytest.raises(UnexpectedFileError, match="did not send a whole ZIP"):
			fetch_mirror(client, tmp_path, rate=rate)

	assert (tmp_path / STUDIES_NAME).read_bytes() == before
	assert Manifest.load(tmp_path).studies["data_timestamp"] == "2026-12-22T10:00:05"
	assert names(tmp_path) == [STUDIES_NAME, "manifest.json"]


def test_a_corrupt_member_is_found(client, site, tmp_path):
	body = bytearray(studies_zip(site.studies))
	body[60] ^= 0xFF
	site.body = bytes(body)

	with pytest.raises(UnexpectedFileError):
		fetch_mirror(client, tmp_path)


def test_a_wrong_count_is_an_error(client, site, tmp_path):
	site.total = 201

	with pytest.raises(DataChangedError, match="201 trials but sent 200"):
		fetch_mirror(client, tmp_path)

	assert names(tmp_path) == []


def test_new_data_during_the_download_is_an_error(client, site, tmp_path):
	def rebuild():
		site.timestamp = "2026-12-23T10:00:05"

	site.on_download = rebuild

	with pytest.raises(DataChangedError, match="run it again"):
		fetch_mirror(client, tmp_path)
