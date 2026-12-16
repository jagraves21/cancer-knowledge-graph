"""Turn NLM's MeSH descriptor file into Parquet files.

- ``build`` writes ``descriptors.parquet``, ``tree_numbers.parquet`` and
  ``build.json`` to an output directory.
"""

from .build import DESCRIPTORS_NAME, STATE_NAME, TREE_NUMBERS_NAME, BuildResult, build


__all__ = [
	"DESCRIPTORS_NAME",
	"STATE_NAME",
	"TREE_NUMBERS_NAME",
	"BuildResult",
	"build",
]
