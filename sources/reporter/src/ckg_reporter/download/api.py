"""Search NIH's RePORTER API (https://api.reporter.nih.gov/).

ExPORTER publishes a fiscal year's projects only months after the year
is over; until then, the year's awards are only in the API. Its
``POST v2/projects/search``, with ``{"criteria": {...}, "offset", "limit"}``,
returns projects as JSON, at most 500 per request.

A search returns at most 15,000 results (``offset`` stops at 14,999), so
a larger one must be split; ``iter_projects`` splits by the date NIH
added each record.

The API's publication search is not used: it returns at most 10,000
links per search, and one cancer center grant alone lists over 30,000
papers. ExPORTER's link tables cover papers through the end of the
calendar year before their release. NIH asks clients to send at most one request a
second, which ``ApiClient``'s default transport keeps to.
"""

from datetime import date, timedelta

from ckg_utils.http import HTTPTransport


API_URL = "https://api.reporter.nih.gov/"
PROJECTS_PATH = "v2/projects/search"

PAGE_SIZE = 500
MAX_RESULTS = 15_000
FIRST_DAY = date(1980, 1, 1)


class TooManyResultsError(ValueError):
	"""Raised when a single day holds more records than one search can return."""


class ApiClient:
	"""Client for the RePORTER API.

	Args:
		base_url: The API root, ending in ``/``.
		transport: A ``ckg_utils.http.HTTPTransport``; the default one
			sends at most one request a second, as NIH asks.
	"""

	def __init__(self, base_url=API_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport(timeout=120, min_request_interval=1.0)

	def search_projects(self, criteria, *, offset=0, limit=PAGE_SIZE, received=None):
		"""One page of a project search: ``(total, results)``.

		``received``, if given, is called with the size of the reply in bytes.
		"""
		reply = self.transport.post_json(
			self.base_url + PROJECTS_PATH,
			# Without a sort, pages can overlap: one record comes twice and another never.
			{"criteria": criteria, "offset": offset, "limit": limit, "sort_field": "appl_id", "sort_order": "asc"},
			received=received,
		)

		return reply["meta"]["total"], reply["results"]

	def count_projects(self, criteria, *, received=None):
		"""How many projects a search finds; ``received`` is as for ``search_projects``."""
		return self.search_projects(criteria, limit=1, received=received)[0]

	def iter_projects(self, criteria, *, until=None, progress=None, received=None):
		"""Yield every project a search finds, splitting it by ``date_added`` as needed.

		Args:
			criteria: Search criteria, such as ``{"fiscal_years": [2026]}``.
				Must not hold ``date_added``.
			until: Last day to split up to; today when ``None``.
			progress: Optional callable, given the number of projects in
				each page as it arrives.
			received: Optional callable, given the size of each reply in
				bytes, including those that only count projects.

		Raises:
			TooManyResultsError: If one day holds more than 15,000 projects.
		"""
		last = until or date.today()
		yield from self._iter_range(criteria, FIRST_DAY, last, progress, received)

	def _iter_range(self, criteria, first, last, progress, received):
		# A bare date means midnight at its start, so give the whole last day.
		ranged = {**criteria, "date_added": {"from_date": f"{first.isoformat()}T00:00:00", "to_date": f"{last.isoformat()}T23:59:59"}}
		total = self.count_projects(ranged, received=received)

		if total == 0:
			return

		if total > MAX_RESULTS:
			if first == last:
				raise TooManyResultsError(f"{total} projects were added on {first}; one search returns at most {MAX_RESULTS}")

			middle = first + (last - first) // 2
			yield from self._iter_range(criteria, first, middle, progress, received)
			yield from self._iter_range(criteria, middle + timedelta(days=1), last, progress, received)
			return

		for offset in range(0, total, PAGE_SIZE):
			_, results = self.search_projects(ranged, offset=offset, limit=min(PAGE_SIZE, MAX_RESULTS - offset), received=received)

			if progress is not None:
				progress(len(results))

			yield from results
