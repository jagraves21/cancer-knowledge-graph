"""Turn a local ExPORTER directory into Parquet files.

- ``build`` writes ``projects.parquet``, ``project_publications.parquet``
  and ``build.json`` to an output directory.
- ``INSTITUTE_NAMES`` maps ExPORTER's other names for institutes to
  today's acronyms, for ``funding_ics``.
"""

from .build import (
	PROJECT_COLUMNS,
	PROJECT_PUBLICATIONS_NAME,
	PROJECTS_NAME,
	PUBLICATION_COLUMNS,
	STATE_NAME,
	BuildResult,
	build,
)
from .institutes import INSTITUTE_NAMES


__all__ = [
	"INSTITUTE_NAMES",
	"PROJECT_COLUMNS",
	"PROJECT_PUBLICATIONS_NAME",
	"PROJECTS_NAME",
	"PUBLICATION_COLUMNS",
	"STATE_NAME",
	"BuildResult",
	"build",
]
