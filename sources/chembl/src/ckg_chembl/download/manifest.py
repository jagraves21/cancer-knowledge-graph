"""Record what a local ChEMBL directory holds.

``manifest.json`` names the release the directory holds, and how many
records of each kind. The records are in a subdirectory named after the
release, in pages: ``ChEMBL_37/molecule/000000.json`` holds a JSON list
of records.
"""

import json
import re
from pathlib import Path

from ckg_utils.io import write_text_atomic


MANIFEST_NAME = "manifest.json"
VERSION = 1

_RELEASE = re.compile(r"[A-Za-z0-9_.-]*[A-Za-z0-9]")


class Manifest:
	"""The ``manifest.json`` of a local ChEMBL directory."""

	def __init__(self, root, data=None):
		self.root = Path(root)
		self.data = data or {
			"version": VERSION,
			"source": None,
			"release": None,
			"release_date": None,
			"records": None,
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
	def release(self):
		"""The release the directory holds whole, or ``None``."""
		return self.data["release"]

	@property
	def records(self):
		"""``{resource name: records}``, or ``None``."""
		return self.data["records"]

	def pages_dir(self, release, name):
		"""Where the pages of the resource ``name`` are for ``release``.

		Raises:
			ValueError: If ``release`` could not be a directory's name.
		"""
		if not _RELEASE.fullmatch(release):
			raise ValueError(f"{release!r} is not a release name")

		return self.root / release / name

	def record(self, *, source, release, release_date, records):
		"""Record a release just downloaded whole."""
		self.data.update(source=source, release=release, release_date=release_date, records=records)

	def read(self, resource):
		"""Every record of ``resource`` in the directory's release, in order of its key.

		Raises:
			ValueError: If there are not as many as the manifest records,
				or it was downloaded before this package copied ``resource``.
		"""
		if resource.name not in self.records:
			raise ValueError(f"{self.root} has no {resource.name} records; fetch them with fetch.py")

		records = {}

		for path in sorted(self.pages_dir(self.release, resource.name).glob("*.json")):
			for record in json.loads(path.read_text(encoding="utf-8")):
				records[record[resource.key]] = record

		expected = self.records[resource.name]

		if len(records) != expected:
			raise ValueError(
				f"{self.root} holds {len(records)} records of {resource.name}, but the manifest records {expected}"
			)

		return [records[key] for key in sorted(records)]
