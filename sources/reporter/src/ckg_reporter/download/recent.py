"""Fetch the newest fiscal years' projects from the RePORTER API.

ExPORTER has no file for a fiscal year until NIH publishes it, months
after the year ends (FY2025's file came in July 2026), so the last
year or two are only in the API. ``fetch_recent`` pulls each such year
and writes it into the local directory as one more project file, in
ExPORTER's CSV layout, so the build reads it like the others:

``files/APIPRJ/RePORTER_PRJ_C_FY{year}_API.zip``, sampled with the
directory's rate and salt. It is recorded in ``manifest.json`` (group
``PROJECT``) and served by a mirror like ExPORTER's files. Running it again
replaces them with a fresh pull. Once ExPORTER publishes the year's
file, the build uses that and ignores the API file.

The API's fields are mapped to ExPORTER's columns and written the way
ExPORTER writes them (names in capitals, institutes in alphabetical
order, ExPORTER's funding mechanisms, a contract's full core number).
Some differences remain: NIH assigns spending categories only after the
year ends, the API holds the latest costs and dates where ExPORTER holds
them as of its file, and the API knows other PI profile IDs for some
awards.
"""

import csv
import io
import logging
import os
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timezone

from ckg_utils.download import md5_file
from ckg_utils.progress import Progress

from ..sample import core_project_num, keep_project
from .client import PROJECT, ExporterFile
from .manifest import Manifest


logger = logging.getLogger(__name__)

API_PROJECTS = "APIPRJ"

# ExPORTER's project file header, in its order, for the columns the API has.
PROJECT_HEADER = (
	"APPLICATION_ID", "ACTIVITY", "ADMINISTERING_IC", "APPLICATION_TYPE", "ARRA_FUNDED", "AWARD_NOTICE_DATE",
	"BUDGET_START", "BUDGET_END", "CFDA_CODE", "CORE_PROJECT_NUM", "ED_INST_TYPE", "OPPORTUNITY NUMBER",
	"FULL_PROJECT_NUM", "FUNDING_ICs", "FUNDING_MECHANISM", "FY", "IC_NAME", "NIH_SPENDING_CATS", "ORG_CITY",
	"ORG_COUNTRY", "ORG_DEPT", "ORG_DUNS", "ORG_IPF_CODE", "ORG_NAME", "ORG_STATE", "ORG_ZIPCODE", "PI_IDS",
	"PI_NAMEs", "PROGRAM_OFFICER_NAME", "PROJECT_START", "PROJECT_END", "PROJECT_TITLE", "STUDY_SECTION",
	"STUDY_SECTION_NAME", "SUBPROJECT_ID", "SUPPORT_YEAR", "DIRECT_COST_AMT", "INDIRECT_COST_AMT", "TOTAL_COST",
	"TOTAL_COST_SUB_PROJECT",
)


@dataclass(frozen=True)
class RecentResult:
	"""What ``fetch_recent`` wrote for one fiscal year."""

	fiscal_year: int
	projects: int
	kept_projects: int


def current_fiscal_year(today=None):
	"""NIH's fiscal year on ``today``: it starts on October 1."""
	today = today or date.today()

	return today.year + 1 if today.month >= 10 else today.year


def recent_fiscal_years(manifest, today=None):
	"""The fiscal years after the newest ExPORTER project file in ``manifest``, through the current one."""
	current = current_fiscal_year(today)
	published = [int(record["key"]) for record in manifest.files.values() if record["doc_type"] == "EXPPRJ"]

	if not published:
		return [current]

	return list(range(min(max(published) + 1, current), current + 1))


def fetch_recent(api, root, *, fiscal_years=None, rate=None, salt="", progress=None):
	"""Pull fiscal years' projects from the API into the local directory ``root``.

	Args:
		api: An ``ApiClient``.
		root: Local directory filled by ``fetch_mirror`` (or a new one).
		fiscal_years: The years to pull; by default every year after
			the newest ExPORTER project file in ``root``, through the
			current one (``recent_fiscal_years``).
		rate: Keep this fraction of projects (0 to 1), as the directory
			was sampled; ``None`` keeps every project.
		salt: Salt for the project hash, as for the directory.
		progress: A ``ckg_utils.progress.Progress`` told of the projects
			received.

	Returns:
		A ``RecentResult`` for each year, in order.

	Raises:
		ckg_reporter.download.SampleMismatchError: If ``root`` was filled
			with other sample settings.
		ckg_reporter.download.api.TooManyResultsError: If one day holds
			more projects than one search returns.
	"""
	progress = progress or Progress()

	manifest = Manifest.load(root)
	manifest.check_sample(rate, salt)
	manifest.root.mkdir(parents=True, exist_ok=True)

	years = sorted(fiscal_years) if fiscal_years else recent_fiscal_years(manifest)

	return [_fetch_year(api, manifest, year, rate, salt, progress) for year in years]


def _fetch_year(api, manifest, fiscal_year, rate, salt, progress):
	criteria = {"fiscal_years": [fiscal_year]}
	total = api.count_projects(criteria)

	progress.begin(total, "project", name=f"FY{fiscal_year}")

	try:
		found = api.iter_projects(criteria, progress=progress.step, received=progress.received)
		projects = list({(project["appl_id"], project.get("subproject_id")): project for project in found}.values())
	finally:
		progress.end()

	if len(projects) != total:
		raise ValueError(f"The API listed {total} FY{fiscal_year} projects but returned {len(projects)}; run it again")

	core_index = PROJECT_HEADER.index("CORE_PROJECT_NUM")
	rows = [_project_row(project) for project in projects]
	kept = [row for row in rows if rate is None or (row[core_index] and keep_project(row[core_index], rate, salt))]

	created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
	_write(manifest, PROJECT, API_PROJECTS, fiscal_year, f"RePORTER_PRJ_C_FY{fiscal_year}_API", PROJECT_HEADER, kept, created)

	manifest.save()

	return RecentResult(fiscal_year, len(projects), len(kept))


def _write(manifest, group, doc_type, fiscal_year, stem, header, rows, created):
	"""Write ``rows`` as a zipped CSV in ExPORTER's quoted style and record it."""
	text = io.StringIO(newline="")
	writer = csv.writer(text, quoting=csv.QUOTE_NOTNULL, lineterminator="\r\n")
	writer.writerow(header)
	writer.writerows(rows)

	entry = {
		"file_id": 0,
		"display_name": f"FY {fiscal_year} RePORTER API pull",
		"fy": fiscal_year,
		"to_fy": 0,
		"file_name": f"{stem}.zip",
		"created_date": created,
		"file_size": None,
		"file_type": "CSV",
		"file_group": group,
		"display_order": 100_000 + fiscal_year,
		"doc_type_code": doc_type,
		"doc_key_id": str(fiscal_year),
	}
	file = ExporterFile.from_entry(entry)
	target = manifest.root / file.path
	part = target.with_name(f"{target.name}.part")
	target.parent.mkdir(parents=True, exist_ok=True)

	try:
		with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED) as archive:
			member = zipfile.ZipInfo(f"{stem}.csv", date_time=_zip_time(created))
			member.compress_type = zipfile.ZIP_DEFLATED
			archive.writestr(member, text.getvalue().encode("utf-8"))

		os.replace(part, target)
	finally:
		part.unlink(missing_ok=True)

	size = target.stat().st_size
	entry["file_size"] = f"~{max(1, round(size / 1_000_000))}MB"

	for path in [path for path, record in manifest.files.items() if record["doc_type"] == doc_type and record["key"] == file.key]:
		if path != file.path:
			(manifest.root / path).unlink(missing_ok=True)
			del manifest.files[path]

	manifest.add_file(file, entry=entry, md5=md5_file(target), size=size, rows=len(rows))


def _zip_time(created):
	moment = datetime.strptime(created, "%Y-%m-%dT%H:%M:%S")

	return (moment.year, moment.month, moment.day, moment.hour, moment.minute, moment.second - moment.second % 2)


def _project_row(project):
	"""An API project as a row of ExPORTER's project file (``PROJECT_HEADER``)."""
	organization = project.get("organization") or {}
	admin = project.get("agency_ic_admin") or {}
	split = project.get("project_num_split") or {}
	section = project.get("full_study_section") or {}
	officers = project.get("program_officers") or []
	pis = project.get("principal_investigators") or []
	subproject = project.get("subproject_id")
	amount = project.get("award_amount")

	fundings = "".join(
		f"{name}:{amount}\\"
		for name, amount in sorted(
			(funding.get("abbreviation") or funding.get("code"), _number(funding.get("total_cost")))
			for funding in project.get("agency_ic_fundings") or []
		)
	)
	full_number = project.get("project_num")
	duns = organization.get("org_duns") or ([organization["primary_duns"]] if organization.get("primary_duns") else [])
	institution_type = (project.get("organization_type") or {}).get("name")
	categories = project.get("spending_categories_desc")

	values = {
		"APPLICATION_ID": project.get("appl_id"),
		"ACTIVITY": project.get("activity_code"),
		"ADMINISTERING_IC": admin.get("code"),
		"APPLICATION_TYPE": split.get("appl_type_code") or project.get("award_type"),
		"ARRA_FUNDED": project.get("arra_funded"),
		"AWARD_NOTICE_DATE": _day(project.get("award_notice_date")),
		"BUDGET_START": _day(project.get("budget_start")),
		"BUDGET_END": _day(project.get("budget_end")),
		"CFDA_CODE": project.get("cfda_code"),
		# The API cuts contract numbers short (75N91025C00 for 75N91025C00020).
		"CORE_PROJECT_NUM": core_project_num(full_number) if full_number else project.get("core_project_num"),
		# The API also names kinds of organization ("Research Institutes"),
		# in title case; ExPORTER has only the kinds of school, in capitals.
		"ED_INST_TYPE": institution_type if institution_type and institution_type == institution_type.upper() else None,
		"OPPORTUNITY NUMBER": project.get("opportunity_number"),
		"FULL_PROJECT_NUM": full_number,
		"FUNDING_ICs": fundings or None,
		"FUNDING_MECHANISM": _mechanism(project.get("funding_mechanism"), project.get("activity_code")),
		"FY": project.get("fiscal_year"),
		"IC_NAME": _upper(admin.get("name")),
		"NIH_SPENDING_CATS": ";".join(item.strip() for item in categories.split(";")) if categories else None,
		"ORG_CITY": organization.get("org_city"),
		"ORG_COUNTRY": organization.get("org_country"),
		"ORG_DEPT": organization.get("dept_type"),
		"ORG_DUNS": "; ".join(duns) or None,
		"ORG_IPF_CODE": organization.get("org_ipf_code"),
		"ORG_NAME": organization.get("org_name"),
		"ORG_STATE": organization.get("org_state"),
		"ORG_ZIPCODE": organization.get("org_zipcode"),
		"PI_IDS": ";".join(f"{pi.get('profile_id')}{' (contact)' if pi.get('is_contact_pi') else ''}" for pi in pis) or None,
		"PI_NAMEs": ";".join(f"{_person(pi)}{' (contact)' if pi.get('is_contact_pi') else ''}" for pi in pis) or None,
		"PROGRAM_OFFICER_NAME": _person(officers[0]) if officers else None,
		"PROJECT_START": _day(project.get("project_start_date")),
		"PROJECT_END": _day(project.get("project_end_date")),
		"PROJECT_TITLE": project.get("project_title"),
		"STUDY_SECTION": section.get("srg_code"),
		"STUDY_SECTION_NAME": section.get("name"),
		"SUBPROJECT_ID": subproject,
		"SUPPORT_YEAR": split.get("support_year"),
		"DIRECT_COST_AMT": _number(project.get("direct_cost_amt")),
		"INDIRECT_COST_AMT": _number(project.get("indirect_cost_amt")),
		"TOTAL_COST": _number(amount) if subproject is None else None,
		"TOTAL_COST_SUB_PROJECT": _number(amount) if subproject is not None else None,
	}

	return [None if values[name] in (None, "") else str(values[name]) for name in PROJECT_HEADER]


def _person(person):
	"""A name as ExPORTER writes it: ``LAST, FIRST MIDDLE`` in capitals."""
	first = " ".join(part.strip() for part in (person.get("first_name"), person.get("middle_name")) if part and part.strip())

	return f"{(person.get('last_name') or '').strip()}, {first}".strip(", ").upper()


# The API's funding mechanisms, in ExPORTER's words.
MECHANISMS = {
	"NON-SBIR/STTR": "NON-SBIR/STTR RPGS",
	"SBIR/STTR": "SBIR-STTR RPGS",
	"OTHER": "OTHERS",
}
SBIR_CONTRACT_ACTIVITIES = {"N43", "N44"}


def _mechanism(value, activity):
	if not value:
		return None

	value = value.upper()

	if value == "R AND D CONTRACTS":
		return "SBIR/STTR CONTRACTS" if activity in SBIR_CONTRACT_ACTIVITIES else "NON SBIR/STTR CONTRACTS"

	return MECHANISMS.get(value, value)


def _upper(value):
	return value.upper() if value else value


def _day(value):
	return value[:10] if value else None


def _number(value):
	if value is None:
		return None

	return int(round(float(value)))
