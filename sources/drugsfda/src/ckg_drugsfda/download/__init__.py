"""Download the Drugs@FDA data files into a local directory."""

from .client import BASE_URL, DOWNLOAD_PATH, DrugsClient
from .copy import FetchResult, UnexpectedFileError, fetch
from .manifest import MANIFEST_NAME, ZIP_NAME, Manifest


__all__ = [
	"BASE_URL",
	"DOWNLOAD_PATH",
	"DrugsClient",

	"FetchResult",
	"UnexpectedFileError",
	"fetch",

	"MANIFEST_NAME",
	"ZIP_NAME",
	"Manifest",
]
