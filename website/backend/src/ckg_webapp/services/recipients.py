"""Where a cancer term's NIH dollars go: organizations, states, countries, and investigators.

A term's dollars are traced through papers as in ``term_dollars``: each
fiscal year, a project's dollars are shared among the papers it lists,
and each paper's share among its cancer terms. Here the term's part of
each award goes to the award's organization, its state and country, or
its principal investigators.

ExPORTER's location columns need a little care, all handled here:

- An organization's name changes over the years (MD Anderson's became
  ``UNIVERSITY OF TX MD ANDERSON CAN CTR`` in FY2006), so organizations
  are told apart by NIH's own ID for them (``org_ipf_code``). That ID is
  only recorded from FY2006, so an older award takes the ID most often
  recorded with its organization's name, then the ID its project has in
  later years, and only then its name. Each organization is shown with
  its most recent name among the term's awards.
- NIH's own labs (intramural awards, activity codes starting with Z)
  have no country and no state. Their country is the United States;
  their state is left unknown, since the labs are in several states.
- ``org_state`` also holds the territories, such as PR and GU, which
  count as states here.

An award with several principal investigators shares its dollars among
them equally.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError
from .reporter import _term_projects


SPLITS = ("organization", "state", "country", "investigator")

DEFAULT_RECIPIENTS = 20
MAX_RECIPIENTS = 100

UNITED_STATES = "UNITED STATES"

# An investigator is new in the first fiscal year they lead any NIH award
# in the store. Before the store has this many years, a PI's first year in
# it is often not their first, so those years get no count.
NEW_INVESTIGATOR_LOOKBACK = 5

# The states, DC, and territories, by the USPS codes ExPORTER writes.
US_STATES = {
	"AL": "Alabama",
	"AK": "Alaska",
	"AZ": "Arizona",
	"AR": "Arkansas",
	"CA": "California",
	"CO": "Colorado",
	"CT": "Connecticut",
	"DE": "Delaware",
	"DC": "District of Columbia",
	"FL": "Florida",
	"GA": "Georgia",
	"HI": "Hawaii",
	"ID": "Idaho",
	"IL": "Illinois",
	"IN": "Indiana",
	"IA": "Iowa",
	"KS": "Kansas",
	"KY": "Kentucky",
	"LA": "Louisiana",
	"ME": "Maine",
	"MD": "Maryland",
	"MA": "Massachusetts",
	"MI": "Michigan",
	"MN": "Minnesota",
	"MS": "Mississippi",
	"MO": "Missouri",
	"MT": "Montana",
	"NE": "Nebraska",
	"NV": "Nevada",
	"NH": "New Hampshire",
	"NJ": "New Jersey",
	"NM": "New Mexico",
	"NY": "New York",
	"NC": "North Carolina",
	"ND": "North Dakota",
	"OH": "Ohio",
	"OK": "Oklahoma",
	"OR": "Oregon",
	"PA": "Pennsylvania",
	"RI": "Rhode Island",
	"SC": "South Carolina",
	"SD": "South Dakota",
	"TN": "Tennessee",
	"TX": "Texas",
	"UT": "Utah",
	"VT": "Vermont",
	"VA": "Virginia",
	"WA": "Washington",
	"WV": "West Virginia",
	"WI": "Wisconsin",
	"WY": "Wyoming",
	"AS": "American Samoa",
	"FM": "Micronesia",
	"GU": "Guam",
	"MH": "Marshall Islands",
	"MP": "Northern Mariana Islands",
	"PR": "Puerto Rico",
	"PW": "Palau",
	"VI": "U.S. Virgin Islands",
}

# The term's awards in the range, with the term's part of their dollars
# and the country, intramural awards counted as the United States's.
_TERM_AWARDS = """
	CREATE OR REPLACE TEMP TABLE term_awards AS
	SELECT
		p.fiscal_year,
		p.core_project_num,
		p.total_cost * t.fraction AS dollars,
		p.org_name,
		p.org_ipf_code,
		p.org_city,
		p.org_state,
		coalesce(p.org_country, CASE WHEN p.activity LIKE 'Z%' THEN 'UNITED STATES' END) AS org_country,
		p.pi_ids,
		p.pi_names
	FROM reporter.projects AS p
	JOIN term_projects AS t USING (core_project_num)
	WHERE p.subproject_id IS NULL
		AND p.fiscal_year IS NOT NULL
		AND p.total_cost IS NOT NULL
		AND ($start::INTEGER IS NULL OR p.fiscal_year >= $start)
		AND ($end::INTEGER IS NULL OR p.fiscal_year <= $end)
"""

# Each award's organization: its own ID, the ID most recorded with its
# name, its project's latest ID, or else its name.
_ORGANIZATIONS = """
	WITH name_codes AS (
		SELECT org_name, org_ipf_code AS code
		FROM reporter.projects
		WHERE org_ipf_code IS NOT NULL
			AND org_name IN (SELECT org_name FROM term_awards WHERE org_ipf_code IS NULL)
		GROUP BY org_name, org_ipf_code
		QUALIFY row_number() OVER (PARTITION BY org_name ORDER BY count(*) DESC, org_ipf_code) = 1
	),
	project_codes AS (
		SELECT core_project_num, org_ipf_code AS code
		FROM reporter.projects
		WHERE org_ipf_code IS NOT NULL
			AND core_project_num IN (SELECT core_project_num FROM term_awards WHERE org_ipf_code IS NULL)
		QUALIFY row_number() OVER (PARTITION BY core_project_num ORDER BY fiscal_year DESC, org_ipf_code) = 1
	),
	keyed AS (
		SELECT
			coalesce(a.org_ipf_code, n.code, c.code, 'name:' || a.org_name) AS key,
			-- The latest award, then one with its own ID, then by project and name, so ties always break the same way.
			(a.fiscal_year, a.org_ipf_code IS NOT NULL, a.core_project_num, a.org_name) AS latest,
			a.*
		FROM term_awards AS a
		LEFT JOIN name_codes AS n ON n.org_name = a.org_name
		LEFT JOIN project_codes AS c ON c.core_project_num = a.core_project_num
		WHERE a.org_name IS NOT NULL
	)
	SELECT
		key,
		arg_max(org_name, latest) AS name,
		sum(dollars) AS dollars,
		count(DISTINCT core_project_num) AS projects,
		arg_max(org_city, latest) AS city,
		arg_max(org_state, latest) AS state,
		arg_max(org_country, latest) AS country,
		NULL AS organization
	FROM keyed
	GROUP BY key
"""

_PLACES = """
	SELECT
		{column} AS key,
		{column} AS name,
		sum(dollars) AS dollars,
		count(DISTINCT core_project_num) AS projects,
		NULL AS city,
		NULL AS state,
		NULL AS country,
		NULL AS organization
	FROM term_awards
	WHERE {column} IS NOT NULL {extra}
	GROUP BY {column}
"""

# Each award's PIs, with an equal share of its dollars.
_INVESTIGATOR_SHARES = """
	SELECT fiscal_year, core_project_num, dollars / len(pi_ids) AS dollars, org_name,
		unnest(pi_ids) AS pi_id, unnest(pi_names) AS pi_name
	FROM term_awards
	WHERE len(pi_ids) > 0
"""

_INVESTIGATORS = f"""
	SELECT
		pi_id AS key,
		arg_max(pi_name, (fiscal_year, core_project_num, pi_name)) AS name,
		sum(dollars) AS dollars,
		count(DISTINCT core_project_num) AS projects,
		NULL AS city,
		NULL AS state,
		NULL AS country,
		arg_max(org_name, (fiscal_year, core_project_num, org_name)) AS organization
	FROM ({_INVESTIGATOR_SHARES})
	WHERE pi_id IS NOT NULL
	GROUP BY pi_id
"""


@dataclass(frozen=True)
class Recipient:
	key: str
	name: str
	dollars: int
	projects: int
	city: str | None = None
	state: str | None = None
	country: str | None = None
	organization: str | None = None


@dataclass(frozen=True)
class TermRecipients:
	ui: str
	name: str
	by: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	total: int
	recipients: list[Recipient]
	other_total: int  # dollars of the recipients past the limit
	other_recipients: int
	unknown_total: int  # dollars with no organization, place, or PI recorded
	abroad_total: int  # by state: dollars outside the United States


@dataclass(frozen=True)
class YearInvestigators:
	fiscal_year: int
	investigators: int
	new_investigators: int | None


@dataclass(frozen=True)
class TermInvestigators:
	ui: str
	name: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	investigators: int  # distinct PIs in the range
	new_from: int | None  # first fiscal year with a count of new investigators
	years: list[YearInvestigators]


SMALL_WORDS = ("OF", "AND", "THE")


def country_name(country):
	"""ExPORTER's upper-case country, such as ``KOREA, REPUBLIC OF``, as ``Korea, Republic of``."""
	words = country.split()

	return " ".join(word.lower() if index and word in SMALL_WORDS else word.capitalize() for index, word in enumerate(words))


def _check(cursor, ui, start_year, end_year):
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	return row[0]


def term_recipients(
	cursor,
	ui,
	by,
	*,
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	limit=DEFAULT_RECIPIENTS,
	cancer=None,
):
	"""Who and where a term's NIH dollars went from ``start_year`` to ``end_year``, ``by`` one of ``SPLITS``.

	- ``organization``: the organizations that received the awards, the
	  ``limit`` with the most dollars first, each with its city, state,
	  and country.
	- ``state``: every US state, DC, and territory with dollars, most
	  first; ``limit`` does not apply. ``abroad_total`` holds the dollars
	  outside the United States.
	- ``country``: the countries, the ``limit`` with the most dollars first.
	- ``investigator``: the principal investigators, each with an equal
	  share of their awards, the ``limit`` with the most dollars first,
	  with the organization of their latest award.

	The recipients, ``other_total``, ``unknown_total``, and
	``abroad_total`` add up to ``total``, the term's dollars, give or take
	rounding.

	Raises:
		InvalidRequestError: ``by`` is not one of ``SPLITS``, or ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if by not in SPLITS:
		raise InvalidRequestError(f"by must be one of {', '.join(SPLITS)}, not {by!r}")

	name = _check(cursor, ui, start_year, end_year)

	if by == "organization":
		grouped = _ORGANIZATIONS
	elif by == "state":
		grouped = _PLACES.format(column="org_state", extra=f"AND org_country = '{UNITED_STATES}'")
	elif by == "country":
		grouped = _PLACES.format(column="org_country", extra="")
	else:
		grouped = _INVESTIGATORS

	with _term_projects(cursor, ui, include_narrower=include_narrower, major_only=major_only, cancer=cancer):
		try:
			cursor.execute(_TERM_AWARDS, {"start": start_year, "end": end_year})

			total, first, last, abroad, us_unknown, no_country = cursor.execute(
				f"""
				SELECT
					coalesce(sum(dollars), 0),
					min(fiscal_year),
					max(fiscal_year),
					coalesce(sum(dollars) FILTER (WHERE org_country IS NOT NULL AND org_country <> '{UNITED_STATES}'), 0),
					coalesce(sum(dollars) FILTER (WHERE org_country = '{UNITED_STATES}' AND org_state IS NULL), 0),
					coalesce(sum(dollars) FILTER (WHERE org_country IS NULL), 0)
				FROM term_awards
				"""
			).fetchone()

			rows = cursor.execute(f"SELECT * FROM ({grouped}) ORDER BY dollars DESC, key").fetchall()
		finally:
			cursor.execute("DROP TABLE IF EXISTS term_awards")

	recipients = [
		Recipient(
			key=key,
			name=US_STATES.get(label, label) if by == "state" else country_name(label) if by == "country" else label,
			dollars=round(dollars),
			projects=projects,
			city=city,
			state=state,
			country=country_name(country) if country else None,
			organization=organization,
		)
		for key, label, dollars, projects, city, state, country, organization in rows
	]

	listed = recipients if by == "state" else recipients[:limit]
	placed = sum(row[2] for row in rows)

	if by == "state":
		unknown = us_unknown + no_country
		abroad_total = round(abroad)
	else:
		unknown = total - placed
		abroad_total = 0

	other = sum(recipient.dollars for recipient in recipients[len(listed):])

	return TermRecipients(
		ui=ui,
		name=name,
		by=by,
		start_year=start_year if start_year is not None else first,
		end_year=end_year if end_year is not None else last,
		include_narrower=include_narrower,
		major_only=major_only,
		total=round(total),
		recipients=listed,
		other_total=other,
		other_recipients=len(recipients) - len(listed),
		unknown_total=max(0, round(unknown)),
		abroad_total=abroad_total,
	)


def term_investigators(cursor, ui, *, include_narrower=True, major_only=False, start_year=None, end_year=None, cancer=None):
	"""How many principal investigators lead the term's awards each fiscal year, and how many are new.

	An investigator counts in a year when an award with dollars for the
	term lists them that year. They are new in the first fiscal year they
	lead any NIH award at all, for any term. New investigators are only
	counted from ``new_from``, ``NEW_INVESTIGATOR_LOOKBACK`` years after
	the store's first year; earlier years have ``None``. Every year from
	``start_year`` to ``end_year`` gets an entry, zeros included.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	name = _check(cursor, ui, start_year, end_year)

	store_first = cursor.execute("SELECT min(fiscal_year) FROM reporter.projects").fetchone()[0]
	new_from = store_first + NEW_INVESTIGATOR_LOOKBACK if store_first is not None else None

	with _term_projects(cursor, ui, include_narrower=include_narrower, major_only=major_only, cancer=cancer):
		try:
			cursor.execute(_TERM_AWARDS, {"start": start_year, "end": end_year})
			cursor.execute(
				f"""
				CREATE OR REPLACE TEMP TABLE term_pis AS
				SELECT DISTINCT fiscal_year, pi_id
				FROM ({_INVESTIGATOR_SHARES})
				WHERE pi_id IS NOT NULL
				"""
			)

			investigators = cursor.execute("SELECT count(DISTINCT pi_id) FROM term_pis").fetchone()[0]

			rows = cursor.execute(
				"""
				WITH firsts AS (
					SELECT pi_id, min(fiscal_year) AS first_year
					FROM (
						SELECT fiscal_year, unnest(pi_ids) AS pi_id
						FROM reporter.projects
						WHERE subproject_id IS NULL AND fiscal_year IS NOT NULL
					)
					WHERE pi_id IN (SELECT pi_id FROM term_pis)
					GROUP BY pi_id
				)
				SELECT t.fiscal_year, count(*), count(*) FILTER (WHERE f.first_year = t.fiscal_year)
				FROM term_pis AS t
				JOIN firsts AS f USING (pi_id)
				GROUP BY t.fiscal_year
				"""
			).fetchall()
		finally:
			cursor.execute("DROP TABLE IF EXISTS term_pis")
			cursor.execute("DROP TABLE IF EXISTS term_awards")

	years = {year: (count, new) for year, count, new in rows}

	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None else []

	return TermInvestigators(
		ui=ui,
		name=name,
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		include_narrower=include_narrower,
		major_only=major_only,
		investigators=investigators,
		new_from=new_from,
		years=[
			YearInvestigators(
				fiscal_year=year,
				investigators=years.get(year, (0, 0))[0],
				new_investigators=years.get(year, (0, 0))[1] if new_from is not None and year >= new_from else None,
			)
			for year in span
		],
	)
