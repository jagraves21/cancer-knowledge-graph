"""List and download PubMed's bulk files (baseline and daily updates).

The files live under ``https://ftp.ncbi.nlm.nih.gov/pubmed/`` in
``baseline/`` and ``updatefiles/``, each with an ``.md5`` sidecar. A
local mirror served by ``ckg_utils.mirror.MirrorServer`` (see
``scripts/serve.py``) looks the same, so pointing ``base_url`` at it is
all it takes to work offline.
"""

import re
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ckg_utils.download import parse_md5
from ckg_utils.http import HTTPTransport
from ckg_utils.mirror import parse_listing


BASE_URL = "https://ftp.ncbi.nlm.nih.gov/pubmed/"

BASELINE = "baseline"
UPDATES = "updatefiles"
DIRECTORIES = (BASELINE, UPDATES)

# Times on NCBI's index pages are the server's local time.
NCBI_TIMEZONE = ZoneInfo("America/New_York")

DATA_FILE = re.compile(r"^pubmed\d+n(\d+)\.xml\.gz$")
STATS_FILE = re.compile(r"^pubmed\d+n\d+_stats\.html$")
README = "README.txt"


@dataclass(frozen=True)
class BulkFile:
	"""A file in a bulk directory, as listed on its index page.

	``listed`` is the "Last modified" time exactly as the page shows it
	(NCBI's local time); ``size`` is the rounded size from the page.
	"""

	directory: str
	name: str
	listed: datetime | None
	size: int | None

	@property
	def path(self):
		"""Path relative to the PubMed root, such as ``"baseline/pubmed26n0001.xml.gz"``."""
		return f"{self.directory}/{self.name}"

	@property
	def number(self):
		"""The file's sequence number (``1`` for ``pubmed26n0001.xml.gz``), or ``None``."""
		match = DATA_FILE.match(self.name)

		return int(match.group(1)) if match else None

	@property
	def modified_utc(self):
		"""``listed`` converted to an aware UTC datetime, or ``None``."""
		return to_utc(self.listed)


def to_utc(listed):
	"""Convert a time from an NCBI index page to an aware UTC datetime."""
	if listed is None:
		return None

	return listed.replace(tzinfo=NCBI_TIMEZONE).astimezone(timezone.utc)


class BulkClient:
	"""Client for the PubMed bulk-download site or a local mirror of it.

	Args:
		base_url: URL of the PubMed root, ending in ``/``.
		transport: A ``ckg_utils.http.HTTPTransport``; a default one is
			created if omitted.
	"""

	def __init__(self, base_url=BASE_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport()

	def url(self, path=""):
		"""Return the URL of ``path`` relative to the PubMed root."""
		return self.base_url + path.lstrip("/")

	def list_directory(self, directory=""):
		"""Return every entry on a directory's index page, as ``BulkFile`` objects (directories included)."""
		page = self.transport.get_text(self.url(f"{directory}/" if directory else ""))

		return [
			BulkFile(
				directory=directory,
				name=entry.name + ("/" if entry.is_dir else ""),
				listed=entry.modified,
				size=entry.size,
			)
			for entry in parse_listing(page)
		]

	def list_files(self, directory):
		"""Return the data files (``pubmedNNnNNNN.xml.gz``) in ``directory``, in file-number order."""
		files = [file for file in self.list_directory(directory) if DATA_FILE.match(file.name)]

		return sorted(files, key=lambda file: file.number)

	def get_md5(self, file):
		"""Return the text of the file's ``.md5`` sidecar and the digest it holds."""
		text = self.transport.get_text(self.url(f"{file.path}.md5"))

		return text, parse_md5(text)

	@contextmanager
	def open(self, file):
		"""Open the file's bytes, as served (still gzipped), as a stream."""
		response = self.transport.stream(self.url(file.path))

		try:
			yield response
		finally:
			response.close()
