"""Record what a local ClinicalTrials.gov directory holds.

``manifest.json`` sits at the root of a local copy, beside the ZIP of
studies. It keeps the site's time for the data (so newer data is
fetched), the number of trials, and the ZIP's MD5. It also records
which trials were asked for, a sample or certain years, so a directory
never changes from one selection to another unnoticed.
"""

import json
from pathlib import Path

from ckg_utils.io import write_text_atomic


MANIFEST_NAME = "manifest.json"
# The name the site gives the download.
STUDIES_NAME = "ctg-studies.json.zip"
VERSION = 1


class SelectionMismatchError(ValueError):
	"""Raised when a directory holds another sample or other years."""


class Manifest:
	"""The ``manifest.json`` of a local ClinicalTrials.gov directory."""

	def __init__(self, root, data=None):
		self.root = Path(root)
		self.data = data or {
			"version": VERSION,
			"source": None,
			"sample": None,
			"years": None,
			"studies": None,
		}

	@classmethod
	def load(cls, root):
		"""Load the manifest under ``root``, or start an empty one."""
		path = Path(root) / MANIFEST_NAME

		if not path.exists():
			return cls(root)

		return cls(root, json.loads(path.read_text(encoding="utf-8")))

	def save(self):
		"""Write the manifest atomically."""
		text = json.dumps(self.data, indent="\t", sort_keys=True) + "\n"
		write_text_atomic(self.root / MANIFEST_NAME, text, newline="")

	@property
	def path(self):
		"""Where the ZIP of studies is."""
		return self.root / STUDIES_NAME

	@property
	def studies(self):
		"""The record of the ZIP (``data_timestamp``, ``trials``, ``md5``, ``size``), or ``None``."""
		return self.data["studies"]

	@property
	def sample(self):
		"""``{"rate": ..., "salt": ...}``, or ``None`` when no sample was drawn."""
		return self.data["sample"]

	@property
	def years(self):
		"""``{"first": ..., "last": ...}``, the years trials were first posted in, or ``None`` for all."""
		return self.data["years"]

	def check_selection(self, *, rate=None, salt="", first_year=None, last_year=None):
		"""Record which trials are asked for, or check them against those already recorded.

		Raises:
			SelectionMismatchError: If the directory was filled with
				another selection.
		"""
		sample = None if rate is None else {"rate": rate, "salt": salt}
		years = None if first_year is None and last_year is None else {"first": first_year, "last": last_year}

		if self.studies is not None and (self.sample, self.years) != (sample, years):
			raise SelectionMismatchError(
				f"{self.root} holds trials with sample={self.sample} and years={self.years}, "
				f"not sample={sample} and years={years}; use another directory"
			)

		self.data["sample"] = sample
		self.data["years"] = years

	def record(self, *, source, data_timestamp, trials, md5, size, **extra):
		"""Record the ZIP just written to ``path``."""
		self.data["source"] = source
		self.data["studies"] = {
			"data_timestamp": data_timestamp,
			"trials": trials,
			"md5": md5,
			"size": size,
			**extra,
		}

	def is_current(self, data_timestamp):
		"""Whether the ZIP is on disk and holds the data of ``data_timestamp``."""
		return self.studies is not None and self.studies["data_timestamp"] == data_timestamp and self.path.is_file()
