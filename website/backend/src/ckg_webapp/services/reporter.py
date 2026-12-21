"""NIH's dollars per fiscal year, from the RePORTER store.

``reporter.projects`` has one row per award per fiscal year. A center
grant's parts (subprojects) have rows of their own, but their parent's
``total_cost`` and ``funding_ics`` already include them, so only rows
without a ``subproject_id`` are summed: each dollar counts once.

``total_cost`` is what an award got that year. ``funding_ics`` splits it
among the institutes that paid for it, by acronym, such as NCI.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError


STORES = ("reporter",)

DEFAULT_INSTITUTES = 8
MAX_INSTITUTES = 30


@dataclass(frozen=True)
class InstituteSeries:
	name: str
	total: int
	dollars: list[tuple[int, int]]  # fiscal year, dollars


@dataclass(frozen=True)
class DollarsPerYear:
	start_year: int | None
	end_year: int | None
	total: int
	dollars: list[tuple[int, int, int]]  # fiscal year, dollars, awards
	institutes: list[InstituteSeries]
	other_institutes: int  # institutes not listed


def dollars_per_year(cursor, *, start_year=None, end_year=None, limit=DEFAULT_INSTITUTES):
	"""NIH's dollars and awards per fiscal year, and the ``limit`` institutes that paid the most.

	Every fiscal year from ``start_year`` to ``end_year`` gets an entry,
	zeros included; without them the range is the first to the last year
	in the store. Institutes come with the most dollars first.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
	"""
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	where = """
		subproject_id IS NULL
		AND fiscal_year IS NOT NULL
		AND ($start::INTEGER IS NULL OR fiscal_year >= $start)
		AND ($end::INTEGER IS NULL OR fiscal_year <= $end)
	"""
	span_params = {"start": start_year, "end": end_year}

	years = {
		year: (int(dollars or 0), awards)
		for year, dollars, awards in cursor.execute(
			f"""
			SELECT fiscal_year, sum(total_cost), count(*)
			FROM reporter.projects
			WHERE {where}
			GROUP BY fiscal_year
			""",
			span_params,
		).fetchall()
	}

	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE institute_dollars AS
		SELECT fiscal_year, funding.ic AS name, sum(funding.amount) AS dollars
		FROM (
			SELECT fiscal_year, unnest(funding_ics) AS funding
			FROM reporter.projects
			WHERE {where}
		)
		WHERE funding.ic IS NOT NULL AND funding.amount IS NOT NULL
		GROUP BY ALL
		""",
		span_params,
	)

	try:
		institute_count = cursor.execute("SELECT count(DISTINCT name) FROM institute_dollars").fetchone()[0]

		rows = cursor.execute(
			"""
			WITH top AS (
				SELECT name, sum(dollars) AS total
				FROM institute_dollars
				GROUP BY name
				ORDER BY total DESC, name
				LIMIT $limit
			)
			SELECT top.name, top.total, d.fiscal_year, d.dollars
			FROM top
			JOIN institute_dollars AS d ON d.name = top.name
			""",
			{"limit": limit},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS institute_dollars")

	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None else []

	institutes = {}

	for name, total, year, dollars in rows:
		institutes.setdefault(name, (int(total), {}))[1][year] = int(dollars)

	series = [
		InstituteSeries(name=name, total=total, dollars=[(year, by_year.get(year, 0)) for year in span])
		for name, (total, by_year) in institutes.items()
	]
	series.sort(key=lambda item: (-item.total, item.name))

	dollars = [(year, *years.get(year, (0, 0))) for year in span]

	return DollarsPerYear(
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		total=sum(amount for _, amount, _ in dollars),
		dollars=dollars,
		institutes=series,
		other_institutes=institute_count - len(series),
	)
