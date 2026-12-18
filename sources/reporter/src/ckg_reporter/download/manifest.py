"""Record what a local ExPORTER directory holds.

``manifest.json`` sits at the root of a local copy. For every file it
keeps ExPORTER's listing entry (so a mirror lists it the same way), the
``created_date`` NIH gave it (so a rebuilt file is fetched again), and
its MD5. It also records the sample settings, so a sampled copy is
never topped up with a different rate or salt.
"""

import json
from pathlib import Path

from ckg_utils.io import write_text_atomic


MANIFEST_NAME = "manifest.json"
VERSION = 1


class SampleMismatchError(ValueError):
	"""Raised when a directory was sampled with different settings."""


class Manifest:
	"""The ``manifest.json`` of a local ExPORTER directory.

	Paths are relative to the root and use ``/``, such as
	``"files/EXPPRJ/RePORTER_PRJ_C_FY2024.zip"``.
	"""

	def __init__(self, root, data=None):
		self.root = Path(root)
		self.data = data or {
			"version": VERSION,
			"source": None,
			"sample": None,
			"files": {},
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
	def files(self):
		"""``{path: record}`` for every file recorded."""
		return self.data["files"]

	@property
	def sample(self):
		"""``{"rate": ..., "salt": ...}``, or ``None`` for a full copy."""
		return self.data["sample"]

	def set_source(self, url):
		self.data["source"] = url

	def check_sample(self, rate, salt):
		"""Record the sample settings, or check them against those already recorded.

		Raises:
			SampleMismatchError: If files were already written with
				other settings, or as a full copy.
		"""
		wanted = None if rate is None else {"rate": rate, "salt": salt}

		if self.files and self.sample != wanted:
			raise SampleMismatchError(
				f"{self.root} holds files written with sample={self.sample}, "
				f"not sample={wanted}; use another directory"
			)

		self.data["sample"] = wanted

	def add_file(self, file, *, entry, **extra):
		"""Record an ``ExporterFile`` written to ``file.path``.

		Args:
			file: The file as ExPORTER listed it.
			entry: The listing entry to serve for it from a mirror.
			extra: Other fields to keep, such as ``md5`` or ``rows``.
		"""
		self.files[file.path] = {
			"group": file.group,
			"doc_type": file.doc_type,
			"key": file.key,
			"created": file.created,
			"entry": entry,
			**extra,
		}

	def is_current(self, file):
		"""Whether ``file`` is on disk and NIH has not rebuilt it since it was fetched."""
		record = self.files.get(file.path)

		return record is not None and record["created"] == file.created and (self.root / file.path).is_file()

	def entries(self, group):
		"""Listing entries of a group's files on disk, newest first, as ExPORTER orders them."""
		records = [
			record
			for path, record in self.files.items()
			if record["group"] == group and (self.root / path).is_file()
		]
		records.sort(key=lambda record: record["entry"].get("display_order", 0), reverse=True)

		return [record["entry"] for record in records]

	def find(self, doc_type, key):
		"""Path of the file with this document type and key, or ``None``."""
		for path, record in self.files.items():
			if record["doc_type"] == doc_type and record["key"] == str(key):
				return path

		return None
