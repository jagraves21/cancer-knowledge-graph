import csv
import io
import zipfile
from datetime import date

import pytest

from ckg_utils.http import HTTPTransport
from ckg_utils.progress import Progress
from ckg_reporter.builder import PROJECTS_NAME, build
from ckg_reporter.download import ApiClient, Manifest, SampleMismatchError, current_fiscal_year, fetch_recent, recent_fiscal_years
from ckg_reporter.download.recent import PROJECT_HEADER
from ckg_reporter.sample import keep_project

from ..conftest import Site, entry, project_csv
from .fake_api import FakeApi, project


class RecordingProgress(Progress):
	"""Adds up the steps and the bytes received."""

	def __init__(self):
		self.steps = 0
		self.bytes = 0

	def step(self, amount=1):
		self.steps += amount

	def received(self, amount):
		self.bytes += amount


def client(fake):
	return ApiClient(fake.url, HTTPTransport(min_request_interval=0, retry_delay=0, max_retries=0))


def read_rows(path):
	with zipfile.ZipFile(path) as archive:
		text = archive.read(archive.namelist()[0]).decode("utf-8")

	return list(csv.DictReader(io.StringIO(text, newline="")))


@pytest.mark.parametrize(("today", "year"), [(date(2026, 9, 30), 2026), (date(2026, 10, 1), 2027), (date(2027, 1, 5), 2027)])
def test_current_fiscal_year(today, year):
	assert current_fiscal_year(today) == year


def test_recent_years_follow_the_newest_exporter_file(tmp_path):
	site = Site(tmp_path / "site")
	site.add(entry("PROJECT", "EXPPRJ", 2025, "P.zip"), {"P.csv": project_csv(2025, count=1)})

	assert recent_fiscal_years(Manifest.load(site.root), date(2026, 12, 18)) == [2026, 2027]
	assert recent_fiscal_years(Manifest(tmp_path / "empty"), date(2026, 12, 18)) == [2027]


def test_progress_counts_projects_and_bytes(tmp_path):
	progress = RecordingProgress()

	with FakeApi([project(number, 2026, "2026-09-12T17:04:08") for number in range(1, 4)]) as fake:
		fetch_recent(client(fake), tmp_path / "out", fiscal_years=[2026], progress=progress)

	assert progress.steps == 3
	# The first reply is the total, asked for before the bar starts.
	assert progress.bytes == sum(fake.sent[1:]) > 0


def test_writes_the_year_in_exporters_layout(tmp_path):
	projects = [
		project(1, 2026, "2026-09-12T17:04:08"),
		project(2, 2026, "2026-09-12T17:04:08", core="75N91025C00", project_num="75N91025C00020-0-1", funding_mechanism="R and D Contracts", activity_code="N01"),
		project(3, 2025, "2025-09-12T17:04:08"),
	]

	with FakeApi(projects) as fake:
		results = fetch_recent(client(fake), tmp_path / "out", fiscal_years=[2026])

	assert [(result.fiscal_year, result.projects, result.kept_projects) for result in results] == [(2026, 2, 2)]

	record = Manifest.load(tmp_path / "out").files["files/APIPRJ/RePORTER_PRJ_C_FY2026_API.zip"]
	assert (record["group"], record["key"], record["rows"]) == ("PROJECT", "2026", 2)

	rows = read_rows(tmp_path / "out" / "files/APIPRJ/RePORTER_PRJ_C_FY2026_API.zip")
	assert list(rows[0]) == list(PROJECT_HEADER)

	first = rows[0]
	assert first["FUNDING_ICs"] == "NCATS:100\\NCI:900\\"
	assert first["PI_IDS"] == "1;2 (contact)"
	assert first["PI_NAMEs"] == "SMITH, ANN B;DOE, CARL (contact)"
	assert first["PROGRAM_OFFICER_NAME"] == "LEE, PAT"
	assert first["IC_NAME"] == "NATIONAL CANCER INSTITUTE"
	assert first["FUNDING_MECHANISM"] == "NON-SBIR/STTR RPGS"
	assert first["ORG_DUNS"] == "123; 456"
	assert (first["AWARD_NOTICE_DATE"], first["TOTAL_COST"], first["TOTAL_COST_SUB_PROJECT"]) == ("2026-09-11", "1000", "")

	contract = rows[1]
	assert contract["CORE_PROJECT_NUM"] == "75N91025C00020"
	assert contract["FUNDING_MECHANISM"] == "NON SBIR/STTR CONTRACTS"


def test_samples_with_the_directory_settings(tmp_path):
	projects = [project(number, 2026, "2026-09-12T17:04:08") for number in range(1, 41)]

	with FakeApi(projects) as fake:
		result = fetch_recent(client(fake), tmp_path / "out", fiscal_years=[2026], rate=0.3, salt="s")[0]

		with pytest.raises(SampleMismatchError):
			fetch_recent(client(fake), tmp_path / "out", fiscal_years=[2026], rate=0.5)

	kept = {row["CORE_PROJECT_NUM"] for row in read_rows(tmp_path / "out" / "files/APIPRJ/RePORTER_PRJ_C_FY2026_API.zip")}
	assert kept == {f"R01CA{number:06d}" for number in range(1, 41) if keep_project(f"R01CA{number:06d}", 0.3, "s")}
	assert result.kept_projects == len(kept) and result.projects == 40


def test_a_second_pull_replaces_the_first(tmp_path):
	with FakeApi([project(1, 2026, "2026-09-12T17:04:08")]) as fake:
		fetch_recent(client(fake), tmp_path / "out", fiscal_years=[2026])

	with FakeApi([project(1, 2026, "2026-09-12T17:04:08"), project(2, 2026, "2026-10-03T17:04:08")]) as fake:
		fetch_recent(client(fake), tmp_path / "out", fiscal_years=[2026])

	manifest = Manifest.load(tmp_path / "out")
	assert [record["rows"] for record in manifest.files.values()] == [2]


def test_build_uses_the_pull_until_exporter_has_the_year(tmp_path):
	site = Site(tmp_path / "dir")
	site.add(entry("PROJECT", "EXPPRJ", 2025, "RePORTER_PRJ_C_FY2025.zip"), {"P.csv": project_csv(2025, count=3)})

	with FakeApi([project(1, 2026, "2026-09-12T17:04:08"), project(2, 2025, "2025-09-12T17:04:08")]) as fake:
		fetch_recent(client(fake), site.root, fiscal_years=[2025, 2026])

	result = build(site.root, tmp_path / "out")

	# FY2025 from ExPORTER's file (3 rows), FY2026 from the API (1 row); the FY2025 pull is left out.
	assert result.projects == 4
	assert (result.min_fiscal_year, result.max_fiscal_year) == (2025, 2026)

	import duckdb

	sources = duckdb.sql(f"SELECT DISTINCT source_file FROM read_parquet('{tmp_path / 'out' / PROJECTS_NAME}') ORDER BY 1").fetchall()
	assert sources == [("files/APIPRJ/RePORTER_PRJ_C_FY2026_API.zip",), ("files/EXPPRJ/RePORTER_PRJ_C_FY2025.zip",)]
