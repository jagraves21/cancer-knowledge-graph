"""Ask ClinicalTrials.gov's API (version 2) for studies.

The API (https://clinicaltrials.gov/data-api/api) needs no key. This
package uses four of its requests:

- ``GET api/v2/version`` gives ``dataTimestamp``, when the data was last
  rebuilt. That happens once a day.
- ``GET api/v2/stats/size`` gives ``totalStudies``.
- ``GET api/v2/studies/download?format=json.zip`` serves every study as
  one ZIP, a JSON file per study (2.8 GB in December 2026). It comes
  with no size and no checksum.
- ``GET api/v2/studies`` searches, in pages of up to 1,000 studies. A
  study has the same JSON here as in the ZIP.
"""

import json
from datetime import date

from ckg_utils.http import HTTPTransport


BASE_URL = "https://clinicaltrials.gov/"
VERSION_PATH = "api/v2/version"
SIZE_PATH = "api/v2/stats/size"
DOWNLOAD_PATH = "api/v2/studies/download"
SEARCH_PATH = "api/v2/studies"

MAX_PAGE_SIZE = 1000

# Seconds between requests, to stay under one a second.
REQUEST_INTERVAL = 1.2


class TrialsClient:
	"""Client for ClinicalTrials.gov, or for a local mirror of it.

	Args:
		base_url: The site root, ending in ``/``, such as ``BASE_URL`` or
			the URL ``serve.py`` prints. A mirror cannot search.
		transport: A ``ckg_utils.http.HTTPTransport``; a default one is
			created if omitted.
	"""

	def __init__(self, base_url=BASE_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport(
			timeout=300,
			min_request_interval=REQUEST_INTERVAL,
			accept_gzip=True,
		)

	@property
	def download_url(self):
		"""URL of the ZIP of every study."""
		return f"{self.base_url}{DOWNLOAD_PATH}?format=json.zip"

	def data_timestamp(self):
		"""When the data was last rebuilt, as the site writes it, such as ``"2026-12-22T10:00:05"``."""
		return self._get(VERSION_PATH, "dataTimestamp")

	def count_studies(self):
		"""How many studies the site has."""
		return self._get(SIZE_PATH, "totalStudies")

	def count_posted(self, first_year=None, last_year=None):
		"""How many studies were first posted in these years (inclusive; either may be ``None``)."""
		params = {**_posted(first_year, last_year), "countTotal": "true", "pageSize": 1, "fields": "NCTId"}

		return self._get(SEARCH_PATH, "totalCount", params)

	def iter_posted(self, first_year=None, last_year=None, *, page_size=MAX_PAGE_SIZE, received=None):
		"""Yield pages (lists of studies, as parsed JSON) of the studies first posted in these years.

		``received``, if given, is called with the size of each reply in bytes.
		"""
		params = {**_posted(first_year, last_year), "pageSize": page_size}

		while True:
			reply = self._get_object(SEARCH_PATH, params, received)

			if "studies" not in reply:
				raise ValueError(f"{self.base_url}{SEARCH_PATH} sent no studies")

			yield reply["studies"]

			token = reply.get("nextPageToken")

			if not token:
				return

			params["pageToken"] = token

	def _get(self, path, key, params=None):
		reply = self._get_object(path, params)

		if key not in reply:
			raise ValueError(f"{self.base_url}{path} sent no {key}")

		return reply[key]

	def _get_object(self, path, params=None, received=None):
		url = self.base_url + path
		body = self.transport.get(url, params=params, received=received)

		try:
			reply = json.loads(body)
		except ValueError as error:
			raise ValueError(f"{url} did not send JSON; it starts with {body[:120]!r}") from error

		if not isinstance(reply, dict):
			raise ValueError(f"{url} did not send a JSON object")

		return reply


def _posted(first_year, last_year):
	"""The search parameters for studies first posted in a range of years."""
	if first_year is not None and last_year is not None and first_year > last_year:
		raise ValueError(f"The first year, {first_year}, is after the last, {last_year}")

	start = date(first_year, 1, 1).isoformat() if first_year is not None else "MIN"
	end = date(last_year, 12, 31).isoformat() if last_year is not None else "MAX"

	return {"filter.advanced": f"AREA[StudyFirstPostDate]RANGE[{start},{end}]"}
