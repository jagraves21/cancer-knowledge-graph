"""Load Parquet files into a DuckDB file.

Three layers, each turning its input into the one below:

- ``load_tables``: ``{table name: Parquet file}``. Does all the work.
- ``load_files``: a list of Parquet files, each named after its stem.
- ``load``: a source's build directory, with ``build.json`` as
  ``database_info``.

Nothing here knows about a specific data source.
"""

from .load import INFO_TABLE, load, load_files, load_tables


__all__ = ["INFO_TABLE", "load", "load_files", "load_tables"]
