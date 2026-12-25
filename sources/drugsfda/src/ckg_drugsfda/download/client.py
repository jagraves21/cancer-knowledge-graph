"""Ask the FDA's website for the Drugs@FDA data files.

The FDA describes the files at
https://www.fda.gov/drugs/drug-approvals-and-databases/drugsfda-data-files
and serves them as one ZIP (6 MB in December 2026), which it rewrites on
weekday mornings. The address of the ZIP stays the same. There is no
checksum; the ``Last-Modified`` header says when the ZIP was written.
"""

from ckg_utils.http import HTTPTransport


BASE_URL = "https://www.fda.gov/"
DOWNLOAD_PATH = "media/89850/download"


class DrugsClient:
	"""Client for the Drugs@FDA data files.

	Args:
		base_url: The site root, ending in ``/``.
		transport: A ``ckg_utils.http.HTTPTransport``; a default one is
			created if omitted.
	"""

	def __init__(self, base_url=BASE_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport(timeout=120)

	@property
	def download_url(self):
		"""URL of the ZIP."""
		return f"{self.base_url}{DOWNLOAD_PATH}"

	def open(self):
		"""Open the ZIP as a stream; its ``headers`` arrive before any of its bytes are read.

		The caller closes the response.
		"""
		return self.transport.stream(self.download_url)
