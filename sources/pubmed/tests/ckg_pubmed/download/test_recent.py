import json
from datetime import date, datetime, timezone

import pytest

from ckg_utils.download import md5_file, parse_md5

from ckg_pubmed.download import EutilsClient, SampleMismatchError, fetch_mirror, fetch_recent
from ckg_pubmed.parse import iter_articles
from ckg_pubmed.sample import keep_pmid

from .fake_eutils import FakeEutils, records_on
from .recording_progress import RecordingProgress


NOW = datetime(2026, 12, 15, 8, 30, 5, tzinfo=timezone.utc)
START = date(2026, 12, 14)
END = date(2026, 12, 15)


def eutils(records):
	return EutilsClient(transport=FakeEutils(records))


def test_writes_one_file_with_sidecar_and_manifest(tmp_path):
	records = {**records_on(START, 3, first=10), **records_on(END, 2, first=40)}
	path = fetch_recent(eutils(records), tmp_path, START, END, now=NOW)

	assert path == tmp_path / "recent/pubmed-recent-20261214-20261215-20261215T083005Z.xml.gz"
	assert [article.medline_citation.pmid.value for article in iter_articles(path)] == ["10", "11", "12", "40", "41"]
	assert parse_md5((tmp_path / "recent" / f"{path.name}.md5").read_text()) == md5_file(path)

	record = json.loads((tmp_path / "manifest.json").read_text())["files"][f"recent/{path.name}"]

	assert record["modified_utc"] == "2026-12-15T08:30:05+00:00"
	assert record["listed"] is None
	assert record["articles"] == 5
	assert (record["start"], record["end"]) == ("2026-12-14", "2026-12-15")


def test_nothing_changed(tmp_path):
	assert fetch_recent(eutils({}), tmp_path, START, END, now=NOW) is None
	assert not (tmp_path / "recent").exists()


def test_sampled_with_the_mirrors_rule(tmp_path):
	records = records_on(START, 200)
	client = eutils(records)
	path = fetch_recent(client, tmp_path, START, END, rate=0.25, salt="s", now=NOW)

	expected = [pmid for pmid in sorted(records, key=int) if keep_pmid(pmid, 0.25, "s")]

	assert [article.medline_citation.pmid.value for article in iter_articles(path)] == expected
	assert sum(len(batch) for batch in client.transport.fetches) == len(expected)


def test_must_match_the_mirrors_sample(client, tmp_path):
	fetch_mirror(client, tmp_path, limit=1, rate=0.5)

	with pytest.raises(SampleMismatchError):
		fetch_recent(eutils(records_on(START, 5)), tmp_path, START, END, now=NOW)

	assert fetch_recent(eutils(records_on(START, 50)), tmp_path, START, END, rate=0.5, now=NOW) is not None


def test_progress_counts_pmids_and_bytes_per_batch(tmp_path):
	records = records_on(START, 450, first=1000)
	progress = RecordingProgress()

	client = eutils(records)

	fetch_recent(client, tmp_path, START, END, now=NOW, progress=progress)

	assert (progress.total, progress.unit, progress.steps, progress.ended) == (450, "PMID", 450, True)
	assert progress.bytes == client.transport.fetched_bytes > 0
