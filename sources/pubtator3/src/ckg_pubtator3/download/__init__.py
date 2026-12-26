"""Download PubTator3's files, and NCBI's list of human genes, into a local directory."""

from .client import BASE_URL, FILES, GENE_INFO, GENES, RELATIONS, PubTatorClient
from .copy import FetchResult, UnexpectedFileError, fetch
from .manifest import MANIFEST_NAME, Manifest


__all__ = [
	"BASE_URL",
	"FILES",
	"GENE_INFO",
	"GENES",
	"RELATIONS",
	"PubTatorClient",

	"FetchResult",
	"UnexpectedFileError",
	"fetch",

	"MANIFEST_NAME",
	"Manifest",
]
