"""Build Parquet tables from a local ChEMBL directory."""

from .build import BuildResult, build
from .rows import TABLES


__all__ = [
	"BuildResult",
	"build",

	"TABLES",
]
