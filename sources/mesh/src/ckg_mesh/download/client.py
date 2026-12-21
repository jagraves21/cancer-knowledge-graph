"""List and locate NLM's MeSH descriptor files.

NLM publishes the current files under
``https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/``, named
by MeSH year: ``desc2027.gz``, ``.xml`` and ``.zip``. From about
November the next year's files sit beside the current year's, and the
folder is refreshed on weekdays. There are no checksum files.

A listed file is not always served: in December 2026 the page listed
``desc2027.gz`` and ``.zip`` while both redirected (302, then 200) to
NLM's "URL Not Found" page; only ``desc2027.xml`` was served.

Once a year's files leave ``MESH_FILES``, NLM keeps them in a folder
named for the year beside it: ``/projects/mesh/2026/xmlmesh/desc2026.gz``.
In December 2026, ``MESH_FILES`` had only 2027, and 2026's files were
there.
"""

import re
from urllib.parse import urljoin

from ckg_utils.http import HTTPTransport


BASE_URL = "https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/"
URL_PATH = "/projects/mesh/MESH_FILES/"
XMLMESH = "xmlmesh"

# A link to desc{year}.gz on the directory page, relative or absolute.
DESCRIPTOR_LINK = re.compile(r"""href=["'](?:[^"']*/)?desc(\d{4})\.gz["']""", re.IGNORECASE)


def descriptor_file_name(year):
	"""Return the gzipped descriptor file's name for a MeSH year, such as ``"desc2027.gz"``."""
	return f"desc{int(year)}.gz"


class MeshClient:
	"""Client for NLM's ``MESH_FILES`` directory or a local mirror of it.

	Args:
		base_url: URL of the ``MESH_FILES`` root, ending in ``/``.
		transport: A ``ckg_utils.http.HTTPTransport``; a default one is
			created if omitted.
	"""

	def __init__(self, base_url=BASE_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport()

	def url(self, path=""):
		"""Return the URL of ``path`` relative to the ``MESH_FILES`` root."""
		return self.base_url + path.lstrip("/")

	def descriptor_path(self, year):
		"""Path of a year's descriptor file relative to the root, such as ``"xmlmesh/desc2027.gz"``."""
		return f"{XMLMESH}/{descriptor_file_name(year)}"

	def descriptor_url(self, year):
		"""URL of a year's gzipped descriptor file."""
		return self.url(self.descriptor_path(year))

	def archive_url(self, year):
		"""URL of a past year's gzipped descriptor file in NLM's folder for that year.

		The folder sits beside ``MESH_FILES``, such as
		``/projects/mesh/2026/xmlmesh/desc2026.gz``.
		"""
		return urljoin(self.base_url, f"../{int(year)}/{XMLMESH}/{descriptor_file_name(year)}")

	def descriptor_xml_url(self, year):
		"""URL of a year's uncompressed descriptor file (``desc{year}.xml``).

		NLM lists the next year's ``.gz`` before it serves it; the
		``.xml`` is served first, so ``fetch_descriptors`` falls back to it.
		"""
		return self.url(f"{XMLMESH}/desc{int(year)}.xml")

	def list_years(self):
		"""Return the MeSH years with a ``desc{year}.gz`` on the ``xmlmesh/`` page, oldest first."""
		page = self.transport.get_text(self.url(f"{XMLMESH}/"))

		return sorted({int(year) for year in DESCRIPTOR_LINK.findall(page)})

	def latest_year(self):
		"""Return the newest MeSH year listed.

		Raises:
			ValueError: If the page lists no descriptor files.
		"""
		years = self.list_years()

		if not years:
			raise ValueError(f"No desc{{year}}.gz files listed at {self.url(XMLMESH + '/')}")

		return years[-1]
