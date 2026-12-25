"""Build Parquet tables from a local Drugs@FDA directory."""

from .build import BuildResult, build
from .rows import TABLES


__all__ = [
	"BuildResult",
	"build",

	"TABLES",
]
