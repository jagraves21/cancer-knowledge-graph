import pytest

from ckg_utils.http import HTTPError, HTTPTransport

from ckg_clinicaltrials.download import STUDIES_NAME, TrialsClient, TrialsMirrorServer, fetch_mirror


def local_client(server):
	return TrialsClient(server.url, HTTPTransport(min_request_interval=0, max_retries=0, accept_gzip=True))


def test_a_copy_can_be_copied_and_sampled(client, tmp_path):
	fetch_mirror(client, tmp_path / "raw")

	with TrialsMirrorServer(tmp_path / "raw") as server:
		mirror = local_client(server)

		assert mirror.data_timestamp() == client.data_timestamp()

		fetch_mirror(mirror, tmp_path / "copy")
		fetch_mirror(mirror, tmp_path / "from_mirror", rate=0.3)

	fetch_mirror(client, tmp_path / "from_site", rate=0.3)

	def content(name):
		return (tmp_path / name / STUDIES_NAME).read_bytes()

	assert content("copy") == content("raw")
	assert content("from_mirror") == content("from_site")


def test_a_sampled_mirror_counts_its_own_trials(client, tmp_path):
	kept = fetch_mirror(client, tmp_path, rate=0.3).trials

	with TrialsMirrorServer(tmp_path) as server:
		assert local_client(server).count_studies() == kept


def test_a_mirror_cannot_search(client, tmp_path):
	fetch_mirror(client, tmp_path / "raw")

	with TrialsMirrorServer(tmp_path / "raw") as server:
		with pytest.raises(HTTPError) as error:
			fetch_mirror(local_client(server), tmp_path / "years", first_year=2024)

	assert error.value.status == 404


def test_needs_a_filled_directory(tmp_path):
	with pytest.raises(FileNotFoundError, match="fetch.py"):
		TrialsMirrorServer(tmp_path)
