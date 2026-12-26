"""Ask NCBI's download site for PubTator3's files.

NCBI describes the files at
https://ftp.ncbi.nlm.nih.gov/pub/lu/PubTator3/README.txt and rewrites
them about once a month. There is no checksum; the ``Last-Modified``
header says when a file was written.
"""

from ckg_utils.http import HTTPTransport


BASE_URL = "https://ftp.ncbi.nlm.nih.gov/"

RELATIONS = "relation2pubtator3.gz"
GENES = "gene2pubtator3.gz"
GENE_INFO = "Homo_sapiens.gene_info.gz"

# The files this package uses, by name, with their paths on the site.
FILES = {
	RELATIONS: f"pub/lu/PubTator3/{RELATIONS}",
	GENES: f"pub/lu/PubTator3/{GENES}",
	GENE_INFO: f"gene/DATA/GENE_INFO/Mammalia/{GENE_INFO}",
}


class PubTatorClient:
	"""Client for the files in ``FILES``.

	Args:
		base_url: The site root, ending in ``/``.
		transport: A ``ckg_utils.http.HTTPTransport``; a default one is
			created if omitted.
	"""

	def __init__(self, base_url=BASE_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport(timeout=120)

	def url(self, name):
		"""URL of a file of ``FILES``."""
		return f"{self.base_url}{FILES[name]}"

	def open(self, name):
		"""Open a file as a stream; its ``headers`` arrive before any of its bytes are read.

		The caller closes the response.
		"""
		return self.transport.stream(self.url(name))
