"""Load Parquet files into a DuckDB file.

Three layers, each turning its input into the one below:

- ``load_tables``: ``{table name: Parquet file}``. Does all the work.
- ``load_files``: a list of Parquet files, each named after its stem.
- ``load``: a source's build directory, with ``build.json`` as
  ``database_info``.

``parquet_files`` and ``read_summary`` are the two halves of ``load``,
for callers that gather files from several places.

Nothing here knows about a specific data source.
"""

from .load import INFO_TABLE, load, load_files, load_tables, parquet_files, read_summary


__all__ = ["INFO_TABLE", "load", "load_files", "load_tables", "parquet_files", "read_summary"]
