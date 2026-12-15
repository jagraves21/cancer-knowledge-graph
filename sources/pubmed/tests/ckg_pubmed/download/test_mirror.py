import gzip
import hashlib
import json

import pytest

from ckg_utils.download import ChecksumError, parse_md5
from ckg_utils.mirror import MirrorServer, format_size, parse_listing

from ckg_pubmed.download import BulkClient, Manifest, SampleMismatchError, fetch_mirror
from ckg_pubmed.parse import iter_articles
from ckg_pubmed.sample import keep_pmid

from .recording_progress import RecordingProgress


ALL_DATA = [
	"baseline/pubmed26n0001.xml.gz",
	"baseline/pubmed26n0002.xml.gz",
	"updatefiles/pubmed26n0003.xml.gz",
]


def tree(root):
	return sorted(
		str(path.relative_to(root))
		for path in root.rglob("*")
		if path.is_file()
	)


def test_full_copy_matches_the_site(client, site, tmp_path):
	out = tmp_path / "out"
	result = fetch_mirror(client, out)

	assert result.written == (
		"baseline/pubmed26n0001.xml.gz",
		"baseline/pubmed26n0002.xml.gz",
		"updatefiles/pubmed26n0003.xml.gz",
		"baseline/README.txt",
		"updatefiles/README.txt",
		"updatefiles/pubmed26n0003_stats.html",
	)

	# Same files, same bytes, same index pages as the site (plus the manifest).
	assert tree(out) == sorted([*tree(site), "manifest.json"])

	for path in tree(site):
		assert (out / path).read_bytes() == (site / path).read_bytes(), path


def test_manifest(client, tmp_path):
	out = tmp_path / "out"
	fetch_mirror(client, out)

	data = json.loads((out / "manifest.json").read_text())
	record = data["files"]["updatefiles/pubmed26n0003.xml.gz"]

	assert data["sample"] is None
	assert data["source"] == client.base_url
	assert data["directories"]["updatefiles"] == {"listed": "2026-12-14 14:10"}
	assert record["listed"] == "2026-01-30 14:02"
	assert record["modified_utc"] == "2026-01-30T19:02:00+00:00"
	assert record["md5"] == hashlib.md5((out / "updatefiles/pubmed26n0003.xml.gz").read_bytes()).hexdigest()


def test_rerun_skips_and_resumes(client, tmp_path):
	out = tmp_path / "out"

	first = fetch_mirror(client, out, limit=1, extras=False)
	second = fetch_mirror(client, out, extras=False)

	assert first.written == ("baseline/pubmed26n0001.xml.gz", "updatefiles/pubmed26n0003.xml.gz")
	assert second.written == ("baseline/pubmed26n0002.xml.gz",)
	assert set(second.skipped) == set(first.written)


def test_only_one_directory(client, tmp_path):
	out = tmp_path / "out"
	fetch_mirror(client, out, directories=("updatefiles",), extras=False)

	assert tree(out) == [
		"index.html",
		"manifest.json",
		"updatefiles/index.html",
		"updatefiles/pubmed26n0003.xml.gz",
		"updatefiles/pubmed26n0003.xml.gz.md5",
	]
	assert [entry.name for entry in parse_listing((out / "index.html").read_text())] == ["updatefiles"]


def test_checksum_mismatch(client, site, tmp_path):
	(site / "baseline/pubmed26n0001.xml.gz.md5").write_text("MD5(x)= " + "0" * 32 + "\n")

	with pytest.raises(ChecksumError):
		fetch_mirror(client, tmp_path / "out", directories=("baseline",), limit=1)

	assert not (tmp_path / "out/baseline/pubmed26n0001.xml.gz").exists()


def test_sampled_copy(client, tmp_path):
	out = tmp_path / "out"
	result = fetch_mirror(client, out, rate=0.5, salt="s")

	# Stats pages describe whole files, so a sample leaves them out.
	assert "updatefiles/pubmed26n0003_stats.html" not in result.written

	for path in ALL_DATA:
		target = out / path
		pmids = [article.medline_citation.pmid.value for article in iter_articles(target)]

		assert all(keep_pmid(pmid, 0.5, "s") for pmid in pmids)
		assert parse_md5((out / f"{path}.md5").read_text()) == hashlib.md5(target.read_bytes()).hexdigest()

	manifest = Manifest.load(out)

	assert manifest.sample == {"rate": 0.5, "salt": "s"}
	assert manifest.files["baseline/pubmed26n0001.xml.gz"]["source_articles"] == 7


def test_sample_of_a_bad_download_is_removed(client, site, tmp_path):
	(site / "baseline/pubmed26n0001.xml.gz.md5").write_text("MD5(x)= " + "0" * 32 + "\n")

	with pytest.raises(ChecksumError):
		fetch_mirror(client, tmp_path / "out", directories=("baseline",), limit=1, rate=0.5)

	assert not (tmp_path / "out/baseline/pubmed26n0001.xml.gz").exists()


def test_sample_settings_cannot_change(client, tmp_path):
	out = tmp_path / "out"
	fetch_mirror(client, out, limit=1, rate=0.5)

	with pytest.raises(SampleMismatchError):
		fetch_mirror(client, out, rate=0.1)

	with pytest.raises(SampleMismatchError):
		fetch_mirror(client, out)


def test_index_pages_list_only_local_files(client, tmp_path):
	out = tmp_path / "out"
	fetch_mirror(client, out, directories=("baseline",), limit=1, rate=0.5)

	page = (out / "baseline/index.html").read_text()
	size = (out / "baseline/pubmed26n0001.xml.gz").stat().st_size

	assert "<title>Index of /pubmed/baseline</title>" in page
	assert '<a href="/pubmed/">Parent Directory</a>' in page
	assert [entry.name for entry in parse_listing(page)] == [
		"README.txt",
		"pubmed26n0001.xml.gz",
		"pubmed26n0001.xml.gz.md5",
	]
	assert f"2026-01-29 14:48  {format_size(size)}  " in page


def test_mirror_of_a_mirror(client, tmp_path):
	"""A local copy, served, can stand in for NCBI: a copy of it is identical."""
	first = tmp_path / "first"
	fetch_mirror(client, first, rate=0.5)

	with MirrorServer(first, prefix="/pubmed/") as server:
		second = tmp_path / "second"
		fetch_mirror(BulkClient(server.url, client.transport), second, rate=0.5)

	for path in tree(first):
		if path != "manifest.json":
			assert (second / path).read_bytes() == (first / path).read_bytes(), path


def test_sampled_files_are_valid_gzip(client, tmp_path):
	out = tmp_path / "out"
	fetch_mirror(client, out, rate=0)

	for path in ALL_DATA:
		text = gzip.decompress((out / path).read_bytes()).decode()

		assert text.endswith("</PubmedArticleSet>\n")


def test_progress_counts_files_and_bytes_as_served(client, site, tmp_path):
	progress = RecordingProgress()
	fetch_mirror(client, tmp_path / "whole", progress=progress)

	assert (progress.total, progress.unit, progress.steps, progress.ended) == (3, "file", 3, True)
	assert progress.items == {path: (site / path).stat().st_size for path in ALL_DATA}

	sampled = RecordingProgress()
	fetch_mirror(client, tmp_path / "sampled", rate=0.5, progress=sampled)

	assert sampled.items == progress.items


def test_progress_counts_only_files_still_to_fetch(client, tmp_path):
	out = tmp_path / "out"
	fetch_mirror(client, out, limit=1, extras=False)

	progress = RecordingProgress()
	fetch_mirror(client, out, extras=False, progress=progress)

	assert (progress.total, progress.steps) == (1, 1)
	assert list(progress.items) == ["baseline/pubmed26n0002.xml.gz"]


def test_progress_ends_on_error(client, site, tmp_path):
	(site / "baseline/pubmed26n0001.xml.gz.md5").write_text("MD5(x)= " + "0" * 32 + "\n")
	progress = RecordingProgress()

	with pytest.raises(ChecksumError):
		fetch_mirror(client, tmp_path / "out", limit=1, progress=progress)

	assert progress.ended
	assert progress.steps == 0
