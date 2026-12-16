"""A batching Parquet writer.

``pyarrow`` is imported only when a writer is made, so it is not a
dependency of this package; install it where Parquet is written.
"""

from .writer import ParquetWriter


__all__ = ["ParquetWriter"]
