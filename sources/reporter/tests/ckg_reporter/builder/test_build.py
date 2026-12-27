import json
import zipfile
from datetime import date

import duckdb
import pytest

from ckg_reporter.builder import (
	CLINICAL_STUDIES_NAME,
	PATENTS_NAME,
	PROJECT_COLUMNS,
	PROJECT_PUBLICATIONS_NAME,
	PROJECTS_NAME,
	STATE_NAME,
	build,
)
from ckg_reporter.download import ExporterClient, ExporterMirrorServer, Manifest, fetch_mirror
from ckg_utils.http import HTTPTransport
from ckg_utils.progress import Progress

from ..conftest import PATENT_CSV, STUDY_CSV, Site, entry


# FY1990 in the older layout: FOA_NUMBER, no direct or indirect costs, dates as 9/15/1990.
OLD_HEADER = "APPLICATION_ID,ACTIVITY,ADMINISTERING_IC,APPLICATION_TYPE,ARRA_FUNDED,AWARD_NOTICE_DATE,BUDGET_START,CORE_PROJECT_NUM,FOA_NUMBER,FULL_PROJECT_NUM,FUNDING_ICs,FY,NIH_SPENDING_CATS,ORG_NAME,PI_IDS,PI_NAMEs,PROJECT_START,PROJECT_TITLE,TOTAL_COST,TOTAL_COST_SUB_PROJECT\r\n"
OLD_ROWS = (
	'101,R01,CA,1,,1990-02-14T00:00:00,9/1/1990,R01CA000001,PA-90-01,1R01CA000001-01,NCI:1000\\,1990,,"UNIV, A",111;,"SMITH, JOHN;",09/15/1989,"A ""quoted"" title",1000,\r\n'
	"102,P01,HL,5,,,,P01HL000002,,5P01HL000002-03,NHLBI:500\\NCI:250\\,1990,,UNIV B,222;333;,\"DOE, J;ROE, R;\",,Center,750,\r\n"
)

# FY2024 in the newer layout, quoted, with direct and indirect costs and a contact PI.
NEW_HEADER = '"APPLICATION_ID","ACTIVITY","ADMINISTERING_IC","ARRA_FUNDED","AWARD_NOTICE_DATE","CORE_PROJECT_NUM","OPPORTUNITY NUMBER","FULL_PROJECT_NUM","FUNDING_ICs","FUNDING_MECHANISM","FY","NIH_SPENDING_CATS","ORG_IPF_CODE","ORG_NAME","PI_IDS","PI_NAMEs","PROJECT_TITLE","DIRECT_COST_AMT","INDIRECT_COST_AMT","TOTAL_COST","TOTAL_COST_SUB_PROJECT"\r\n'
NEW_ROWS = (
	'"201","R01","CA","N","2024-06-03","R01CA000001","PAR-24-001","5R01CA000001-35","CA:300\\","Research Projects","2024","Cancer;Lung;","9999","UNIV A","444;111 (contact)","ROE, R;SMITH, JOHN (contact)","Line one\r\nline two","200","100","300",\r\n'
	'"202","U01","CA","N",,"U01CA000003",,"5U01CA000003-02",,"Research Projects","2024",,,"UNIV C","555","LONE, PI","Sub",,,,"50"\r\n'
	'"203","R01","CA","N",,"R01CA000004",,"5R01CA000004-02","DCT:40\\NCCAM:10\\CA:60\\XYZ:5\\","Research Projects","2024",,,"UNIV D","666","SOLO, PI","Names",,,"115",\r\n'
)

FUNDING = "APPLICATION_ID,FULL_PROJECT_NUM,FUNDING_ICS,FY,ORG_DUNS,SUBPROJECT_ID,TOTAL_COST,TOTAL_COST_SUB_PROJECT\r\n101,1R01CA000001-01,NCI:1200\\,1990,123456789,,1200,\r\n"

LINKS_A = '"PMID","PROJECT_NUMBER"\r\n"30000001","R01CA000001"\r\n"30000002","P01HL000002"\r\n'
LINKS_B = '"PMID","PROJECT_NUMBER"\r\n"30000001","R01CA000001"\r\n"30000003","U01CA000003"\r\n'


@pytest.fixture
def source(tmp_path):
	site = Site(tmp_path / "site")
	site.add(entry("PROJECT", "EXPPRJ", 1990, "RePORTER_PRJ_C_FY1990.zip"), {"RePORTER_PRJ_C_FY1990.csv": OLD_HEADER + OLD_ROWS})
	site.add(entry("PROJECT", "EXPPRJ", 2024, "RePORTER_PRJ_C_FY2024.zip", created="2025-07-07T14:50:33"), {"RePORTER_PRJ_C_FY2024.csv": NEW_HEADER + NEW_ROWS})
	site.add(
		entry("PROJECT", "EXPFND", 1985, "RePORTER_PRJFUNDING_C_FY1985_FY1999.zip", to_year=1999, order=1),
		{"RePORTER_PRJFUNDING_C_FY1990.csv": FUNDING},
	)
	site.add(entry("LINK", "EXPPL", 2023, "RePORTER_PUBLNK_C_2023.zip"), {"RePORTER_PUBLNK_C_2023.csv": LINKS_A})
	site.add(entry("LINK", "EXPPL", 2024, "RePORTER_PUBLNK_C_2024.zip"), {"RePORTER_PUBLNK_C_2024.csv": LINKS_B})
	site.add_whole("CLINICALSTUDY", STUDY_CSV)
	site.add_whole("PATENT", PATENT_CSV)

	return site.root


def rows(path, order):
	relation = duckdb.sql(f"SELECT * FROM read_parquet('{path}') ORDER BY {order}")

	return [dict(zip(relation.columns, values, strict=True)) for values in relation.fetchall()]


def test_projects(source, tmp_path):
	result = build(source, tmp_path / "out")
	projects = {row["application_id"]: row for row in rows(tmp_path / "out" / PROJECTS_NAME, "application_id")}

	assert (result.projects, result.min_fiscal_year, result.max_fiscal_year) == (5, 1990, 2024)
	assert list(projects[101]) == list(PROJECT_COLUMNS)

	old = projects[101]
	assert old["fiscal_year"] == 1990 and old["core_project_num"] == "R01CA000001"
	assert old["award_notice_date"] == date(1990, 2, 14)
	assert old["budget_start"] == date(1990, 9, 1) and old["project_start"] == date(1989, 9, 15)
	assert old["opportunity_number"] == "PA-90-01"
	assert old["title"] == 'A "quoted" title'
	assert old["direct_cost"] is None
	assert old["pi_ids"] == ["111"] and old["pi_names"] == ["SMITH, JOHN"] and old["contact_pi_id"] == "111"
	assert old["spending_categories"] == []
	assert old["source_file"] == "files/EXPPRJ/RePORTER_PRJ_C_FY1990.zip"

	assert projects[102]["funding_ics"] == [{"ic": "NHLBI", "amount": 500}, {"ic": "NCI", "amount": 250}]
	assert projects[102]["pi_ids"] == ["222", "333"] and projects[102]["contact_pi_id"] is None

	new = projects[201]
	assert new["funding_ics"] == [{"ic": "NCI", "amount": 300}]
	assert (new["direct_cost"], new["indirect_cost"], new["total_cost"]) == (200, 100, 300)
	assert new["spending_categories"] == ["Cancer", "Lung"]
	assert new["pi_ids"] == ["444", "111"] and new["contact_pi_id"] == "111"
	assert new["pi_names"] == ["ROE, R", "SMITH, JOHN"]
	assert new["title"] == "Line one\r\nline two"
	assert new["arra_funded"] is False and new["org_ipf_code"] == "9999"

	assert projects[202]["total_cost"] is None and projects[202]["total_cost_sub_project"] == 50
	assert projects[202]["funding_ics"] == [] and projects[202]["contact_pi_id"] == "555"


class RecordingProgress(Progress):
	"""Keeps each phase as ``[name, total, steps]``, and whether the last one ended."""

	def __init__(self):
		self.phases = []
		self.ended = False

	def begin(self, total, unit="item", name=None):
		self.phases.append([name, total, 0])
		self.ended = False

	def step(self, amount=1):
		self.phases[-1][2] += amount

	def end(self):
		self.ended = True


def test_progress_counts_files_read_and_written(source, tmp_path):
	progress = RecordingProgress()
	build(source, tmp_path / "out", progress=progress)

	# Two project files, one funding, two links, one of clinical studies, and one of patents.
	assert progress.phases == [["Reading", 7, 7], ["Writing", 4, 4]]
	assert progress.ended


def test_progress_ends_after_an_error(source, tmp_path):
	(source / "files" / "EXPPRJ" / "RePORTER_PRJ_C_FY2024.zip").write_bytes(b"not a zip")
	progress = RecordingProgress()

	with pytest.raises(zipfile.BadZipFile):
		build(source, tmp_path / "out", progress=progress)

	assert progress.phases == [["Reading", 7, 1]]
	assert progress.ended


def test_one_name_per_institute(source, tmp_path):
	build(source, tmp_path / "out")
	project = rows(tmp_path / "out" / PROJECTS_NAME, "application_id")[-1]

	# A division and a code become the institute's acronym and are added up
	# where the institute first appears; a former name becomes today's; an
	# unknown name is kept.
	assert project["funding_ics"] == [{"ic": "NCI", "amount": 100}, {"ic": "NCCIH", "amount": 10}, {"ic": "XYZ", "amount": 5}]


def test_corrected_funding_replaces_old_costs(source, tmp_path):
	build(source, tmp_path / "out")
	project = rows(tmp_path / "out" / PROJECTS_NAME, "application_id")[0]

	assert project["total_cost"] == 1200
	assert project["funding_ics"] == [{"ic": "NCI", "amount": 1200}]
	assert project["org_duns"] == "123456789"


def test_project_publications_without_duplicates(source, tmp_path):
	result = build(source, tmp_path / "out")

	assert rows(tmp_path / "out" / PROJECT_PUBLICATIONS_NAME, "pmid, core_project_num") == [
		{"pmid": 30000001, "core_project_num": "R01CA000001"},
		{"pmid": 30000002, "core_project_num": "P01HL000002"},
		{"pmid": 30000003, "core_project_num": "U01CA000003"},
	]
	assert result.project_publications == 3


def test_clinical_studies(source, tmp_path):
	result = build(source, tmp_path / "out")

	# The repeat and the row without a project are left out; the rest is as NIH wrote it.
	assert rows(tmp_path / "out" / CLINICAL_STUDIES_NAME, "nct_id") == [
		{"core_project_num": "R01CA000001", "nct_id": "NCT00000102", "study_title": 'A "quoted" study', "study_status": "COMPLETED"},
		{"core_project_num": "P01HL000002", "nct_id": "NCT00000104", "study_title": "Two lines\nof title", "study_status": "RECRUITING"},
	]
	assert result.clinical_studies == 2


def test_patents(source, tmp_path):
	result = build(source, tmp_path / "out")

	# A patent can name several projects; an ID loses the tab NIH wrote before it.
	assert rows(tmp_path / "out" / PATENTS_NAME, "patent_id, core_project_num") == [
		{"patent_id": "1148459", "core_project_num": "R01CA000001", "patent_title": "FORMULATIONS", "patent_org_name": "OHIO STATE UNIVERSITY"},
		{"patent_id": "9446125", "core_project_num": "P01HL000002", "patent_title": "ANTIBODIES", "patent_org_name": "UNIV, A"},
		{"patent_id": "9446125", "core_project_num": "R01CA000001", "patent_title": "ANTIBODIES", "patent_org_name": "UNIV, A"},
	]
	assert result.patents == 3


def test_without_clinical_studies_or_patents(tmp_path):
	site = Site(tmp_path / "site")
	site.add(entry("PROJECT", "EXPPRJ", 2024, "P.zip"), {"P.csv": NEW_HEADER + NEW_ROWS})
	result = build(site.root, tmp_path / "out")

	assert (result.clinical_studies, result.patents) == (0, 0)
	assert rows(tmp_path / "out" / PATENTS_NAME, "patent_id") == []
	assert duckdb.sql(f"DESCRIBE SELECT * FROM read_parquet('{tmp_path / 'out' / CLINICAL_STUDIES_NAME}')").fetchall()[1][0] == "nct_id"


def test_build_json(source, tmp_path):
	build(source, tmp_path / "out")
	state = json.loads((tmp_path / "out" / STATE_NAME).read_text())

	summary = state["summary"]
	assert summary["projects"] == 5 and summary["core_projects"] == 4  # R01CA000001 runs in 1990 and 2024
	assert summary["total_cost"] == 1200 + 750 + 300 + 115
	assert summary["publications"] == 3 and summary["project_publications"] == 3
	assert summary["newest_source_created"] == "2025-07-07T14:50:33"
	assert summary["sample"] is None
	assert set(state["files"]) == set(Manifest.load(source).files)
	assert (summary["clinical_studies"], summary["nct_ids"], summary["patents"], summary["patent_ids"]) == (2, 2, 3, 2)
	assert sorted(path.name for path in (tmp_path / "out").iterdir() if path.name != ".build.lock") == sorted(
		[STATE_NAME, PROJECT_PUBLICATIONS_NAME, PROJECTS_NAME, CLINICAL_STUDIES_NAME, PATENTS_NAME]
	)


def test_build_of_a_sample(tmp_path, site):
	transport = HTTPTransport(min_request_interval=0, retry_delay=0, max_retries=0)

	with ExporterMirrorServer(site.root) as server:
		fetch_mirror(ExporterClient(server.url, transport), tmp_path / "sample", rate=0.3, salt="s")

	manifest = Manifest.load(tmp_path / "sample")
	result = build(tmp_path / "sample", tmp_path / "out")
	expected = sum(record.get("rows", 0) for path, record in manifest.files.items() if "EXPPRJ" in path)

	assert result.projects == expected
	assert json.loads((tmp_path / "out" / STATE_NAME).read_text())["summary"]["sample"] == {"rate": 0.3, "salt": "s"}


def test_row_count_mismatch_is_an_error(source, tmp_path):
	manifest = Manifest.load(source)
	manifest.files["files/EXPPRJ/RePORTER_PRJ_C_FY2024.zip"]["rows"] = 5
	manifest.save()

	with pytest.raises(ValueError, match="read 3 rows, but the manifest records 5"):
		build(source, tmp_path / "out")


def test_needs_a_manifest(tmp_path):
	with pytest.raises(FileNotFoundError, match="manifest.json"):
		build(tmp_path, tmp_path / "out")


def test_needs_project_files(tmp_path):
	site = Site(tmp_path / "site")
	site.add(entry("LINK", "EXPPL", 2024, "L.zip"), {"L.csv": LINKS_A})

	with pytest.raises(ValueError, match="no project files"):
		build(site.root, tmp_path / "out")
