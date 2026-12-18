"""List and download NIH ExPORTER's bulk files.

ExPORTER (https://reporter.nih.gov/exporter) publishes RePORTER's data
as zipped CSV files, one per fiscal year (FY) and file group. It is not
a directory listing: the web page asks a JSON service for each group's
files, and each file is downloaded through a link that redirects to
NIH's document service.

- ``POST services/exporter/allFilesInfo`` with ``{"file_group": "PROJECT"}``
  returns the group's files, newest first, each with its ``doc_type_code``
  and ``doc_key_id``, a ``created_date`` and a rough ``file_size``.
- ``GET services/exporter/DownloadFromDocService?DocType=EXPPRJ&KeyId=2024``
  serves a file (by a redirect to ``public.era.nih.gov``).

NIH publishes no checksums. It rebuilds older years' files now and then
(FY2023's projects were rebuilt in June 2025), which shows as a newer
``created_date``.

Groups used by this package:

- ``PROJECT``: one file of projects per FY from 1985 (``EXPPRJ``), plus
  one file of corrected funding for FY1985 to FY1999 (``EXPFND``).
- ``LINK``: one link table of PMIDs to core project numbers per year
  from 1980 (``EXPPL``).

ExPORTER also has abstracts, publications, patents, clinical studies,
and pre-1985 CRISP files, which are not used.
"""

from dataclasses import dataclass, field
from urllib.parse import urlencode

from ckg_utils.http import HTTPTransport


BASE_URL = "https://reporter.nih.gov/"
LIST_PATH = "services/exporter/allFilesInfo"
DOWNLOAD_PATH = "services/exporter/DownloadFromDocService"

PROJECT = "PROJECT"
LINK = "LINK"
GROUPS = (PROJECT, LINK)


@dataclass(frozen=True)
class ExporterFile:
	"""One file as ExPORTER lists it.

	``entry`` is the listing's record as served, kept so a mirror can
	list the file the same way.
	"""

	group: str
	doc_type: str
	key: str
	file_name: str
	first_year: int
	last_year: int
	created: str
	entry: dict = field(compare=False, repr=False)

	@property
	def path(self):
		"""Path of the file in a local copy, such as ``"files/EXPPRJ/RePORTER_PRJ_C_FY2024.zip"``."""
		return f"files/{self.doc_type}/{self.file_name}"

	def covers(self, first_year=None, last_year=None):
		"""Whether any of the file's years fall within ``first_year`` to ``last_year`` (either may be ``None``)."""
		return (first_year is None or self.last_year >= first_year) and (last_year is None or self.first_year <= last_year)

	@classmethod
	def from_entry(cls, entry):
		first_year = int(entry["fy"])
		to_year = int(entry.get("to_fy") or 0)

		return cls(
			group=entry["file_group"],
			doc_type=entry["doc_type_code"],
			key=str(entry["doc_key_id"]),
			file_name=entry["file_name"],
			first_year=first_year,
			last_year=to_year or first_year,
			created=entry["created_date"],
			entry=dict(entry),
		)


class ExporterClient:
	"""Client for ExPORTER on RePORTER's site, or for a local mirror of it.

	Args:
		base_url: The site root, ending in ``/``, such as ``BASE_URL`` or
			the URL ``serve.py`` prints.
		transport: A ``ckg_utils.http.HTTPTransport``; a default one is
			created if omitted.
	"""

	def __init__(self, base_url=BASE_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport()

	def list_files(self, group):
		"""Return a group's files, oldest first.

		Raises:
			ValueError: If the reply is not a list of files.
		"""
		reply = self.transport.post_json(self.base_url + LIST_PATH, {"file_group": group})

		if not isinstance(reply, list):
			raise ValueError(f"ExPORTER did not list the {group} files: {reply!r}")

		files = [ExporterFile.from_entry(entry) for entry in reply]

		return sorted(files, key=lambda file: (file.first_year, file.last_year, file.doc_type))

	def download_url(self, file):
		"""URL that serves ``file``."""
		query = urlencode({"DocType": file.doc_type, "KeyId": file.key})

		return f"{self.base_url}{DOWNLOAD_PATH}?{query}"
