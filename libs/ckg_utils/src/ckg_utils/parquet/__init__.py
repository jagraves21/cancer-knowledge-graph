"""A Parquet writer that streams rows through DuckDB.

``duckdb`` is imported only when a writer closes, so it is not a
dependency of this package; install it where Parquet is written.
"""

from .writer import ParquetWriter


__all__ = ["ParquetWriter"]
