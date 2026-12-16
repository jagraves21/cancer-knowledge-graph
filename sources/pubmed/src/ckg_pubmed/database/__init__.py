"""Turn a build's ``articles.parquet`` into a DuckDB database for querying.

- ``make_database`` writes the database file, atomically.
- ``SCHEMA_VERSION`` changes whenever the tables change, so readers can
  check they understand a file before using it.
"""

from .make import SCHEMA_VERSION, DatabaseResult, make_database


__all__ = [
	"SCHEMA_VERSION",
	"DatabaseResult",
	"make_database",
]
