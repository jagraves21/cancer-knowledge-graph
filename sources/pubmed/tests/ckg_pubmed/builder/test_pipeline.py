import gzip
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ckg_utils.http import HTTPTransport
from ckg_utils.mirror import MirrorServer

from ckg_pubmed.builder import MAPPING_VERSION, BuildInputError, build, local_inputs, remote_inputs
from ckg_pubmed.download import BulkClient, Manifest
from ckg_pubmed.sample import keep_pmid

from ..download.recording_progress import RecordingProgress
from .conftest import FIXTURES, REVISED_TITLE, revised_modern, write_file


duckdb = pytest.importorskip("duckdb")
rdflib = pytest.importorskip("rdflib")

SCRIPT = Path(__file__).parents[3] / "scripts" / "build.py"
BASELINE_PMIDS = [73, 111, 116, 602, 4627, 23306, 34135]


def articles(out):
	# Timestamps come back as epoch seconds: duckdb 1.x needs pytz to return them as datetimes.
	query = f"SELECT * REPLACE (epoch(source_modified) AS source_modified) FROM read_parquet('{out / 'articles.parquet'}')"

	with duckdb.connect() as connection:
		cursor = connection.execute(query)
		names = [column[0] for column in cursor.description]
		rows = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

	return {row["pmid"]: row for row in rows}


def graph(out):
	result = rdflib.Graph()

	for path in sorted((out / "rdf").glob("*.nt.gz")):
		result.parse(data=gzip.decompress(path.read_bytes()).decode("utf-8"), format="nt")

	return result


def titles(out):
	query = "SELECT ?s ?t WHERE { ?s <http://purl.org/dc/terms/title> ?t ; a <http://purl.org/spar/fabio/JournalArticle> }"

	return {str(subject).rsplit("/", 1)[-1]: str(title) for subject, title in graph(out).query(query)}


def test_inputs_are_ordered_by_time(pubmed_dir):
	inputs = local_inputs(pubmed_dir)

	assert [item.name for item in inputs] == [
		"baseline/pubmed26n0001.xml.gz",
		"baseline/pubmed26n0002.xml.gz",
		"updatefiles/pubmed26n0003.xml.gz",
	]
	assert inputs[0].stem == "pubmed26n0001"


def test_build_applies_updates_and_deletes(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	result = build(local_inputs(pubmed_dir), out)

	rows = articles(out)

	# 111 is deleted by the update file; 99000002 arrives with it; books are skipped.
	assert sorted(rows) == sorted([pmid for pmid in BASELINE_PMIDS if pmid != 111] + [99000001, 99000002])
	assert rows[99000002]["source_file"] == "updatefiles/pubmed26n0003.xml.gz"
	assert rows[73]["source_modified"] == datetime(2026, 1, 29, 19, 48, tzinfo=timezone.utc).timestamp()
	assert result.articles == 8
	assert (result.parsed, result.parse_skipped) == (3, 0)
	assert (result.rdf_written, result.rdf_articles) == (3, 8)

	assert sorted(titles(out)) == sorted(str(pmid) for pmid in rows)
	assert sorted(path.name for path in (out / "rdf").iterdir()) == [
		"pubmed26n0001.nt.gz",
		"pubmed26n0002.nt.gz",
		"pubmed26n0003.nt.gz",
	]


def test_rerun_redoes_only_what_changed(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out)

	before = {path.name: path.read_bytes() for path in (out / "rdf").iterdir()}
	again = build(local_inputs(pubmed_dir), out)

	assert (again.parsed, again.parse_skipped, again.rdf_written, again.rdf_skipped) == (0, 3, 0, 3)

	# A newer update revises 99000001: only its new file and the file that held it change.
	write_file(pubmed_dir, "updatefiles/pubmed26n0004.xml.gz", revised_modern(), datetime(2026, 2, 1, tzinfo=timezone.utc))
	update = build(local_inputs(pubmed_dir), out)

	assert (update.parsed, update.parse_skipped) == (1, 3)
	assert (update.rdf_written, update.rdf_removed) == (1, 1)
	assert not (out / "rdf/pubmed26n0002.nt.gz").exists()
	assert (out / "rdf/pubmed26n0001.nt.gz").read_bytes() == before["pubmed26n0001.nt.gz"]

	assert titles(out)["99000001"] == REVISED_TITLE
	assert articles(out)[99000001]["pmid_version"] == 3
	assert len(articles(out)) == 8


def test_mesh_filter_limits_the_rdf_only(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	result = build(local_inputs(pubmed_dir), out, mesh_filter=("D000818", "D009369"))

	assert len(articles(out)) == 8
	assert sorted(titles(out)) == ["116", "73", "99000001"]
	assert result.rdf_articles == 3
	assert not (out / "rdf/pubmed26n0003.nt.gz").exists()

	# Dropping the filter adds the rest; files whose choice did not change are kept.
	wider = build(local_inputs(pubmed_dir), out)

	assert (wider.rdf_written, wider.rdf_skipped) == (2, 1)
	assert len(titles(out)) == 8


def test_parallel_build_matches_serial(pubmed_dir, tmp_path):
	build(local_inputs(pubmed_dir), tmp_path / "serial")
	build(local_inputs(pubmed_dir), tmp_path / "parallel", workers=2)

	for name in ("pubmed26n0001.nt.gz", "pubmed26n0002.nt.gz", "pubmed26n0003.nt.gz"):
		assert (tmp_path / "serial/rdf" / name).read_bytes() == (tmp_path / "parallel/rdf" / name).read_bytes()

	assert articles(tmp_path / "serial") == articles(tmp_path / "parallel")


def test_removed_inputs_are_cleaned_up(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out)

	manifest = json.loads((pubmed_dir / "manifest.json").read_text())
	del manifest["files"]["updatefiles/pubmed26n0003.xml.gz"]
	(pubmed_dir / "manifest.json").write_text(json.dumps(manifest))

	build(local_inputs(pubmed_dir), out)

	assert not (out / "parts/pubmed26n0003.articles.parquet").exists()
	assert not (out / "rdf/pubmed26n0003.nt.gz").exists()
	assert 111 in articles(out)
	assert "pubmed26n0003" not in json.loads((out / "build.json").read_text())["parts"]


def test_progress_reports_each_phase(pubmed_dir, tmp_path):
	progress = RecordingProgress()
	build(local_inputs(pubmed_dir), tmp_path / "out", progress=progress)

	assert progress.ended
	assert progress.steps == 3 + 1 + 3


def test_recent_files_count_as_newest(pubmed_dir, tmp_path):
	write_file(pubmed_dir, "recent/pubmed-recent-20260201-20260202-20260202T100000Z.xml.gz", revised_modern(), datetime(2026, 2, 2, 10, tzinfo=timezone.utc))
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out)

	assert articles(out)[99000001]["source_file"].startswith("recent/")


def test_mixed_baseline_years_are_refused(pubmed_dir):
	write_file(pubmed_dir, "baseline/pubmed25n0001.xml.gz", (FIXTURES / "modern_article.xml").read_bytes(), datetime(2025, 1, 1, tzinfo=timezone.utc))

	with pytest.raises(BuildInputError, match="baseline years"):
		local_inputs(pubmed_dir)


def test_missing_manifest(tmp_path):
	with pytest.raises(BuildInputError, match="manifest"):
		local_inputs(tmp_path)


def test_missing_file(pubmed_dir):
	(pubmed_dir / "baseline/pubmed26n0002.xml.gz").unlink()

	with pytest.raises(BuildInputError, match="not on disk"):
		local_inputs(pubmed_dir)


def test_build_from_a_url_matches_local(pubmed_dir, tmp_path):
	with MirrorServer(pubmed_dir) as server:
		inputs = remote_inputs(BulkClient(server.url, HTTPTransport(min_request_interval=0, timeout=5)))
		build(inputs, tmp_path / "remote", workers=2)

	build(local_inputs(pubmed_dir), tmp_path / "local")

	assert [item.name for item in inputs] == [item.name for item in local_inputs(pubmed_dir)]

	for name in ("pubmed26n0001.nt.gz", "pubmed26n0002.nt.gz", "pubmed26n0003.nt.gz"):
		assert (tmp_path / "remote/rdf" / name).read_bytes() == (tmp_path / "local/rdf" / name).read_bytes()


def summary(out):
	return json.loads((out / "build.json").read_text())["summary"]


def test_build_json_summarizes_the_build(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out)

	result = summary(out)
	rows = articles(out)
	years = [row["year"] for row in rows.values() if row["year"] is not None]
	newest = max(row["source_modified"] for row in rows.values())

	assert result["articles"] == len(rows)
	assert (result["min_year"], result["max_year"]) == (min(years), max(years))
	assert result["newest_source_modified"] == datetime.fromtimestamp(newest, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
	assert result["mapping_version"] == MAPPING_VERSION
	assert result["sample"] is None
	assert result["built_utc"].endswith("Z")


def test_build_json_records_the_sample(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out, sample={"rate": 0.1, "salt": "x"})

	assert summary(out)["sample"] == {"rate": 0.1, "salt": "x"}


def test_rerun_updates_the_summary(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out)

	state = json.loads((out / "build.json").read_text())
	del state["summary"]
	(out / "build.json").write_text(json.dumps(state))

	build(local_inputs(pubmed_dir), out, sample={"rate": 0.5, "salt": "y"})

	assert summary(out)["sample"] == {"rate": 0.5, "salt": "y"}


def test_script_records_the_fetch_sample(pubmed_dir, tmp_path):
	manifest = Manifest.load(pubmed_dir)
	manifest.data["sample"] = {"rate": 0.25, "salt": "salt"}
	manifest.save()
	out = tmp_path / "out"

	subprocess.run(
		[sys.executable, str(SCRIPT), "--in", str(pubmed_dir), "--out", str(out), "--workers", "1", "--no-progress"],
		check=True,
		capture_output=True,
	)

	assert summary(out)["sample"] == {"rate": 0.25, "salt": "salt"}


def test_article_mesh_unnests_the_mesh_column(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out)

	with duckdb.connect() as connection:
		expected = connection.execute(
			f"SELECT pmid, m.ui, m.major FROM (SELECT pmid, unnest(mesh) AS m FROM read_parquet('{out / 'articles.parquet'}')) ORDER BY pmid, m.ui"
		).fetchall()
		actual = connection.execute(f"SELECT pmid, ui, major FROM read_parquet('{out / 'article_mesh.parquet'}')").fetchall()
		columns = connection.execute(f"DESCRIBE SELECT * FROM read_parquet('{out / 'article_mesh.parquet'}')").fetchall()

	assert actual == expected
	assert len(actual) > len({row[0] for row in actual})
	assert [(name, kind) for name, kind, *_ in columns] == [("pmid", "BIGINT"), ("ui", "VARCHAR"), ("major", "BOOLEAN")]


def test_rate_keeps_the_fetch_sample(pubmed_dir, tmp_path):
	build(local_inputs(pubmed_dir), tmp_path / "full")
	full = articles(tmp_path / "full")
	out = tmp_path / "half"
	result = build(local_inputs(pubmed_dir), out, rate=0.5, salt="s")

	expected = {pmid for pmid in full if keep_pmid(pmid, 0.5, "s")}

	assert 0 < len(expected) < len(full)
	assert set(articles(out)) == expected
	assert result.articles == len(expected)
	assert summary(out)["sample"] == {"rate": 0.5, "salt": "s"}
	assert sorted(titles(out)) == sorted(str(pmid) for pmid in expected)


def test_changing_the_rate_reads_every_file_again(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	build(local_inputs(pubmed_dir), out, rate=0.5)

	assert build(local_inputs(pubmed_dir), out, rate=0.5).parsed == 0
	assert build(local_inputs(pubmed_dir), out, rate=0.5, salt="other").parsed == 3
	assert build(local_inputs(pubmed_dir), out).parsed == 3


def test_build_from_a_mirror_with_no_update_files_yet(pubmed_dir, tmp_path):
	for path in (pubmed_dir / "updatefiles").iterdir():
		path.unlink()

	(pubmed_dir / "updatefiles").rmdir()

	with MirrorServer(pubmed_dir) as server:
		inputs = remote_inputs(BulkClient(server.url, HTTPTransport(min_request_interval=0, timeout=5)))

	assert [item.name for item in inputs] == ["baseline/pubmed26n0001.xml.gz", "baseline/pubmed26n0002.xml.gz"]


def empty_publication_types(pubmed_dir):
	"""Give PMID 99000001 in pubmed26n0002 an empty PublicationTypeList, which the DTD forbids."""
	xml = (FIXTURES / "modern_article.xml").read_text()
	xml = re.sub(r"<PublicationTypeList>.*?</PublicationTypeList>", "<PublicationTypeList/>", xml, count=1, flags=re.DOTALL)
	write_file(pubmed_dir, "baseline/pubmed26n0002.xml.gz", xml.encode(), datetime(2026, 1, 29, 19, 49, tzinfo=timezone.utc))


LEFT_OUT = {
	"file": "baseline/pubmed26n0002.xml.gz",
	"pmid": 99000001,
	"position": 0,
	"error": "Required element missing: <PublicationTypeList>/<PublicationType>",
}


def test_an_article_that_breaks_the_dtd_is_left_out(pubmed_dir, tmp_path, caplog):
	build(local_inputs(pubmed_dir), tmp_path / "clean")
	empty_publication_types(pubmed_dir)
	out = tmp_path / "out"

	result = build(local_inputs(pubmed_dir), out)

	assert result.invalid == (LEFT_OUT,)
	assert set(articles(out)) == set(articles(tmp_path / "clean")) - {99000001}
	assert "Left out baseline/pubmed26n0002.xml.gz: PMID 99000001 (record 0)" in caplog.text

	# A rerun reads nothing again but still reports it.
	rerun = build(local_inputs(pubmed_dir), out)

	assert rerun.parsed == 0
	assert rerun.invalid == (LEFT_OUT,)


def test_a_left_out_article_outside_the_sample_is_not_listed(pubmed_dir, tmp_path):
	empty_publication_types(pubmed_dir)

	assert build(local_inputs(pubmed_dir), tmp_path / "out", rate=0).invalid == ()


def test_script_writes_a_log_every_run(pubmed_dir, tmp_path):
	out = tmp_path / "out"
	command = [sys.executable, str(SCRIPT), "--in", str(pubmed_dir), "--out", str(out), "--workers", "2", "--no-progress"]

	clean = subprocess.run(command, check=True, capture_output=True, text=True)
	(log,) = (out / "logs").glob("build_*.log")

	assert re.fullmatch(r"build_\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d\.log", log.name)
	assert f"Log: {log}" in clean.stdout
	assert log.read_text().endswith("Papers left out: 0\n\nfile\tpmid\tposition\terror\n")

	log.unlink()
	empty_publication_types(pubmed_dir)
	result = subprocess.run(command, check=True, capture_output=True, text=True)
	(log,) = (out / "logs").glob("build_*.log")
	text = log.read_text()

	assert "Traceback" not in result.stderr
	assert "WARNING Left out baseline/pubmed26n0002.xml.gz: PMID 99000001" in result.stderr
	assert "Left out 1 articles that do not match the PubMed DTD." in result.stdout
	assert f"Input:           {pubmed_dir}\n" in text
	assert "Result:          finished\n" in text
	assert text.endswith(
		"Papers left out: 1\n\nfile\tpmid\tposition\terror\n"
		"baseline/pubmed26n0002.xml.gz\t99000001\t0\t"
		"Required element missing: <PublicationTypeList>/<PublicationType>\n"
	)


def test_script_writes_a_log_when_the_build_fails(tmp_path):
	out = tmp_path / "out"
	result = subprocess.run(
		[sys.executable, str(SCRIPT), "--in", str(tmp_path / "missing"), "--out", str(out), "--no-progress"],
		capture_output=True,
		text=True,
	)
	(log,) = (out / "logs").glob("build_*.log")

	assert result.returncode == 1
	assert f"Log: {log}" in result.stderr
	assert log.read_text().splitlines()[-1].startswith("Result:   failed: No manifest.json")


def test_rate_out_of_range(pubmed_dir, tmp_path):
	with pytest.raises(ValueError):
		build(local_inputs(pubmed_dir), tmp_path / "out", rate=1.5)


def test_limit_keeps_the_lowest_numbered_files(pubmed_dir):
	names = [item.name for item in local_inputs(pubmed_dir, limit=1)]

	assert names == ["baseline/pubmed26n0001.xml.gz", "updatefiles/pubmed26n0003.xml.gz"]

	with MirrorServer(pubmed_dir) as server:
		remote = remote_inputs(BulkClient(server.url, HTTPTransport(min_request_interval=0, timeout=5)), limit=1)

	assert [item.name for item in remote] == names

	with pytest.raises(ValueError):
		local_inputs(pubmed_dir, limit=0)


def test_script_takes_limit_and_rate(pubmed_dir, tmp_path):
	out = tmp_path / "out"

	subprocess.run(
		[
			sys.executable, str(SCRIPT), "--in", str(pubmed_dir), "--out", str(out),
			"--limit", "1", "--rate", "0.5", "--salt", "s", "--workers", "1", "--no-progress",
		],
		check=True,
		capture_output=True,
	)

	assert summary(out)["sample"] == {"rate": 0.5, "salt": "s"}
	assert sorted(path.name for path in (out / "parts").glob("*.articles.parquet")) == [
		"pubmed26n0001.articles.parquet",
		"pubmed26n0003.articles.parquet",
	]

