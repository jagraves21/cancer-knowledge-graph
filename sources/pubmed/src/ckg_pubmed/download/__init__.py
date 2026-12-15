"""Get PubMed onto disk: bulk files (whole or sampled), local mirrors, and recent changes.

- ``BulkClient`` lists and opens files on NCBI's bulk site or a mirror.
- ``fetch_mirror`` copies or samples them into a local directory with
  NCBI-style index pages and a ``manifest.json``.
- ``EutilsClient`` and ``fetch_recent`` pull records changed since the
  last bulk update file.
"""

from .bulk import (
	BASE_URL,
	BASELINE,
	DIRECTORIES,
	UPDATES,
	BulkClient,
	BulkFile,
	to_utc,
)

from .eutils import (
	ESEARCH_LIMIT,
	EUTILS_URL,
	EutilsClient,
	EutilsError,
)

from .index_pages import NCBI_FOOTER, URL_PATH, write_index_pages

from .manifest import MANIFEST_NAME, Manifest, SampleMismatchError

from .mirror import FetchResult, fetch_mirror

from .recent import RECENT, fetch_recent


__all__ = [
	"BASE_URL",
	"BASELINE",
	"DIRECTORIES",
	"UPDATES",
	"BulkClient",
	"BulkFile",
	"to_utc",

	"ESEARCH_LIMIT",
	"EUTILS_URL",
	"EutilsClient",
	"EutilsError",

	"NCBI_FOOTER",
	"URL_PATH",
	"write_index_pages",

	"MANIFEST_NAME",
	"Manifest",
	"SampleMismatchError",

	"FetchResult",
	"fetch_mirror",

	"RECENT",
	"fetch_recent",
]
