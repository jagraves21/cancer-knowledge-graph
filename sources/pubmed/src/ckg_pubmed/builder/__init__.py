"""Build the all-papers Parquet table and the RDF graph from PubMed's files.

- ``local_inputs`` / ``remote_inputs`` list the files to read, oldest first.
- ``build`` reads them in parallel, keeps the newest record of every
  PMID (deletions applied), writes ``articles.parquet`` and
  ``article_mesh.parquet``, and writes
  ``rdf/*.nt.gz`` for the articles that pass the MeSH filter.
- ``article_triples`` and ``article_row`` map one article.
- ``write_build_log`` writes the log of one run, with the articles
  left out because they do not match the PubMed DTD.
"""

from ckg_utils.filters import load_mesh_filter

from .build_log import log_path, write_build_log
from .files import RecordError
from .inputs import BuildInputError, InputFile, local_inputs, remote_inputs
from .pipeline import ARTICLE_MESH_NAME, ARTICLES_NAME, LATEST_NAME, MAPPING_VERSION, BuildResult, build
from .rows import ARTICLE_COLUMNS, article_row
from .triples import article_triples


__all__ = [
	"ARTICLE_MESH_NAME",
	"ARTICLES_NAME",
	"ARTICLE_COLUMNS",
	"LATEST_NAME",
	"MAPPING_VERSION",
	"BuildInputError",
	"BuildResult",
	"InputFile",
	"RecordError",
	"article_row",
	"article_triples",
	"build",
	"load_mesh_filter",
	"local_inputs",
	"log_path",
	"remote_inputs",
	"write_build_log",
]
