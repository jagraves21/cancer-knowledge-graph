"""One NIH project, by core project number, from the RePORTER and PubMed stores.

A core project number, such as ``R01CA288849``, names a project across
all its fiscal years. ``reporter.projects`` has a row per award per
fiscal year; the project's title, people, and organization are taken
from its newest year, and its dollars per year are summed as
``dollars_per_year`` does, leaving out the parts of center grants. Its
papers are those ``reporter.project_publications`` lists, with their
year and journal when the PubMed store has them.
"""

from dataclasses import dataclass
from datetime import date

from ..exceptions import NotFoundError


DEFAULT_PROJECT_PAPERS = 25
MAX_PROJECT_PAPERS = 100


@dataclass(frozen=True)
class ProjectYear:
	fiscal_year: int
	dollars: int
	award: str | None  # the full project number that year, such as 5R01CA288849-02


@dataclass(frozen=True)
class ProjectPaper:
	pmid: int
	year: int | None  # None when the PubMed store does not have the paper
	journal: str | None
	in_pubmed: bool


@dataclass(frozen=True)
class Project:
	core_project_num: str
	application_id: int | None  # the newest award, for RePORTER's project page
	title: str | None
	activity: str | None
	institute: str | None  # the administering institute's full name
	organization: str | None
	city: str | None
	state: str | None
	country: str | None
	investigators: list[str]
	project_start: date | None
	project_end: date | None
	total: int
	years: list[ProjectYear]  # oldest first, years without dollars included
	papers_total: int  # papers RePORTER lists for the project
	papers_in_pubmed: int  # of those, papers the PubMed store has
	offset: int
	papers: list[ProjectPaper]  # newest first, papers not in PubMed last


def project(cursor, core_project_num, *, limit=DEFAULT_PROJECT_PAPERS, offset=0):
	"""The project ``core_project_num``, with a page of its papers.

	Raises:
		NotFoundError: neither ``reporter.projects`` nor
			``reporter.project_publications`` has the project.
	"""
	params = {"number": core_project_num}

	summary = cursor.execute(
		"""
		SELECT application_id, title, activity, ic_name, org_name, org_city, org_state, org_country,
			pi_names, project_start, project_end
		FROM reporter.projects
		WHERE core_project_num = $number AND subproject_id IS NULL
		ORDER BY fiscal_year DESC NULLS LAST, application_id DESC
		LIMIT 1
		""",
		params,
	).fetchone()

	years = cursor.execute(
		"""
		SELECT fiscal_year, coalesce(sum(total_cost), 0), arg_max(full_project_num, application_id)
		FROM reporter.projects
		WHERE core_project_num = $number AND subproject_id IS NULL AND fiscal_year IS NOT NULL
		GROUP BY fiscal_year
		ORDER BY fiscal_year
		""",
		params,
	).fetchall()

	papers_total, papers_in_pubmed = cursor.execute(
		"""
		SELECT count(DISTINCT l.pmid), count(DISTINCT p.pmid)
		FROM reporter.project_publications AS l
		LEFT JOIN pubmed.articles AS p USING (pmid)
		WHERE l.core_project_num = $number
		""",
		params,
	).fetchone()

	if summary is None and not papers_total:
		raise NotFoundError(f"Not an NIH project in the RePORTER store: {core_project_num}")

	papers = cursor.execute(
		"""
		SELECT DISTINCT l.pmid, p.year, p.journal, p.pmid IS NOT NULL AS in_pubmed
		FROM reporter.project_publications AS l
		LEFT JOIN pubmed.articles AS p USING (pmid)
		WHERE l.core_project_num = $number
		ORDER BY in_pubmed DESC, p.year DESC NULLS LAST, l.pmid DESC
		LIMIT $limit OFFSET $offset
		""",
		{**params, "limit": limit, "offset": offset},
	).fetchall()

	(application_id, title, activity, institute, organization, city, state, country, investigators, start, end) = (
		summary if summary is not None else (None,) * 11
	)

	by_year = {year: (int(dollars), award) for year, dollars, award in years}
	span = range(min(by_year), max(by_year) + 1) if by_year else []

	return Project(
		core_project_num=core_project_num,
		application_id=application_id,
		title=title,
		activity=activity,
		institute=institute,
		organization=organization,
		city=city,
		state=state,
		country=country,
		investigators=list(investigators or []),
		project_start=start,
		project_end=end,
		total=sum(dollars for dollars, _ in by_year.values()),
		years=[ProjectYear(fiscal_year=year, dollars=by_year.get(year, (0, None))[0], award=by_year.get(year, (0, None))[1]) for year in span],
		papers_total=papers_total,
		papers_in_pubmed=papers_in_pubmed,
		offset=offset,
		papers=[ProjectPaper(pmid=pmid, year=year, journal=journal, in_pubmed=found) for pmid, year, journal, found in papers],
	)
