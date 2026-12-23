"""Build Parquet tables from a local ClinicalTrials.gov directory."""

from .build import BuildResult, build
from .rows import TABLES, trial_rows


__all__ = [
	"BuildResult",
	"build",

	"TABLES",
	"trial_rows",
]
