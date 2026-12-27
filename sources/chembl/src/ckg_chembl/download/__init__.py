"""Download ChEMBL's approved drugs, their indications, and their targets into a local directory."""

from .client import BASE_URL, RESOURCES, ChemblClient, Resource
from .copy import PAGE_SIZE, FetchResult, IncompleteError, fetch
from .manifest import MANIFEST_NAME, Manifest


__all__ = [
	"BASE_URL",
	"RESOURCES",
	"ChemblClient",
	"Resource",

	"PAGE_SIZE",
	"FetchResult",
	"IncompleteError",
	"fetch",

	"MANIFEST_NAME",
	"Manifest",
]
