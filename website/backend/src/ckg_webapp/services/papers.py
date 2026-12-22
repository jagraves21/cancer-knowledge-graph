"""A term's papers that NIH projects list, with those projects, from the PubMed and RePORTER stores.

A paper is the term's when one of its MeSH terms is the term, or with
narrower terms one at or below it, as on the other pages. It is listed
when some project in ``reporter.project_publications`` lists it; each
project comes with its title, activity code, the institute that paid
the most for it (by acronym, from ``funding_ics``), its organization,
fiscal years, and dollars, summed as ``dollars_per_year`` does.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError
from .pubmed import narrower_terms_sql


DEFAULT_PAPERS = 25
MAX_PAPERS = 100


@dataclass(frozen=True)
class PaperGrant:
	core_project_num: str
	title: str | None  # from the project's newest fiscal year
	activity: str | None
	institute: str | None  # the institute that paid the most for it, by acronym
	organization: str | None
	first_year: int | None  # first and last fiscal year with dollars
	last_year: int | None
	dollars: int  # over every fiscal year in the store


@dataclass(frozen=True)
class TermPaper:
	pmid: int
	year: int | None
	journal: str | None
	grants: list[PaperGrant]  # most dollars first


@dataclass(frozen=True)
class TermPapers:
	ui: str
	name: str
	include_narrower: bool
	major_only: bool
	start_year: int | None
	end_year: int | None
	total: int  # the term's papers in the range that a project lists
	offset: int
	papers: list[TermPaper]  # newest first


def term_papers(
	cursor,
	ui,
	*,
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	limit=DEFAULT_PAPERS,
	offset=0,
):
	"""The term's papers that NIH projects list, newest first, ``limit`` from ``offset``.

	Papers with no year are left out when a range is given.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE listed_papers AS
		WITH expanded AS ({narrower_terms_sql(include_narrower)}),
		term_papers AS (
			SELECT DISTINCT a.pmid
			FROM pubmed.article_mesh AS a
			JOIN expanded AS e ON e.narrower = a.ui
			WHERE NOT $major_only OR a.major
		)
		SELECT p.pmid, p.year, p.journal
		FROM pubmed.articles AS p
		JOIN term_papers USING (pmid)
		WHERE p.pmid IN (SELECT pmid FROM reporter.project_publications)
			AND ($start::INTEGER IS NULL OR p.year >= $start)
			AND ($end::INTEGER IS NULL OR p.year <= $end)
		""",
		{"uis": [ui], "major_only": major_only, "start": start_year, "end": end_year},
	)

	try:
		total = cursor.execute("SELECT count(*) FROM listed_papers").fetchone()[0]

		papers = cursor.execute(
			"""
			SELECT pmid, year, journal
			FROM listed_papers
			ORDER BY year DESC NULLS LAST, pmid DESC
			LIMIT $limit OFFSET $offset
			""",
			{"limit": limit, "offset": offset},
		).fetchall()

		grants = cursor.execute(
			"""
			WITH page AS (SELECT unnest($pmids) AS pmid),
			links AS (
				SELECT DISTINCT l.pmid, l.core_project_num
				FROM reporter.project_publications AS l
				JOIN page USING (pmid)
			),
			awards AS (
				SELECT *
				FROM reporter.projects
				WHERE subproject_id IS NULL
					AND core_project_num IN (SELECT core_project_num FROM links)
			),
			summary AS (
				SELECT
					core_project_num,
					arg_max(title, fiscal_year) AS title,
					arg_max(activity, fiscal_year) AS activity,
					arg_max(org_name, fiscal_year) AS organization,
					min(fiscal_year) FILTER (WHERE total_cost IS NOT NULL) AS first_year,
					max(fiscal_year) FILTER (WHERE total_cost IS NOT NULL) AS last_year,
					coalesce(sum(total_cost), 0) AS dollars
				FROM awards
				GROUP BY core_project_num
			),
			institutes AS (
				SELECT core_project_num, funding.ic AS ic, sum(funding.amount) AS amount
				FROM (SELECT core_project_num, unnest(funding_ics) AS funding FROM awards)
				WHERE funding.ic IS NOT NULL AND funding.amount IS NOT NULL
				GROUP BY ALL
			),
			top_institutes AS (
				-- The institute that paid the most; on a tie, the first by acronym.
				SELECT core_project_num, ic AS institute
				FROM institutes
				QUALIFY row_number() OVER (PARTITION BY core_project_num ORDER BY amount DESC, ic) = 1
			)
			SELECT l.pmid, l.core_project_num, s.title, s.activity, t.institute, s.organization,
				s.first_year, s.last_year, coalesce(s.dollars, 0)
			FROM links AS l
			LEFT JOIN summary AS s USING (core_project_num)
			LEFT JOIN top_institutes AS t USING (core_project_num)
			ORDER BY l.pmid, coalesce(s.dollars, 0) DESC, l.core_project_num
			""",
			{"pmids": [pmid for pmid, _, _ in papers]},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS listed_papers")

	by_paper = {}

	for pmid, number, title, activity, institute, organization, first, last, dollars in grants:
		by_paper.setdefault(pmid, []).append(
			PaperGrant(
				core_project_num=number,
				title=title,
				activity=activity,
				institute=institute,
				organization=organization,
				first_year=first,
				last_year=last,
				dollars=int(dollars),
			)
		)

	return TermPapers(
		ui=ui,
		name=row[0],
		include_narrower=include_narrower,
		major_only=major_only,
		start_year=start_year,
		end_year=end_year,
		total=total,
		offset=offset,
		papers=[
			TermPaper(pmid=pmid, year=year, journal=journal, grants=by_paper.get(pmid, []))
			for pmid, year, journal in papers
		],
	)
