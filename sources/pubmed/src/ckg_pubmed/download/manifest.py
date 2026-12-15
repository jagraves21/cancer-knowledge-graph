"""Record what a local PubMed directory holds and when NCBI published it.

``manifest.json`` sits at the root of a local copy. For every file it
keeps the time NCBI's index page listed (used to rebuild identical
index pages) and that time in UTC (used by the build to decide which
version of an article is newest). It also records the sample settings,
so a sampled copy is never topped up with a different rate or salt.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from ckg_utils.mirror.listing import DATE_FORMAT


MANIFEST_NAME = "manifest.json"
VERSION = 1


class SampleMismatchError(ValueError):
	"""Raised when a directory was sampled with different settings."""


class Manifest:
	"""The ``manifest.json`` of a local PubMed directory.

	Paths are relative to the root and use ``/``, such as
	``"baseline/pubmed26n0001.xml.gz"``.
	"""

	def __init__(self, root, data=None):
		self.root = Path(root)
		self.data = data or {
			"version": VERSION,
			"source": None,
			"sample": None,
			"directories": {},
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
		self.root.mkdir(parents=True, exist_ok=True)

		path = self.root / MANIFEST_NAME
		part = path.with_name(f"{path.name}.part")

		part.write_text(json.dumps(self.data, indent="\t", sort_keys=True) + "\n", encoding="utf-8", newline="")
		os.replace(part, path)

	@property
	def files(self):
		"""``{path: record}`` for every file recorded."""
		return self.data["files"]

	@property
	def directories(self):
		"""``{name: record}`` for every directory recorded."""
		return self.data["directories"]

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

	def add_directory(self, name, listed):
		self.directories[name] = {"listed": _format_listed(listed)}

	def add_file(self, path, *, listed=None, modified_utc=None, **extra):
		"""Record a file.

		Args:
			path: Path relative to the root.
			listed: Naive time as shown on NCBI's index page, if any.
			modified_utc: Aware UTC time the file's contents date from.
			extra: Other fields to keep, such as ``md5`` or ``articles``.
		"""
		self.files[path] = {
			"listed": _format_listed(listed),
			"modified_utc": modified_utc.astimezone(timezone.utc).isoformat() if modified_utc else None,
			**extra,
		}

	def has(self, path):
		"""Whether ``path`` is recorded and exists on disk."""
		return path in self.files and (self.root / path).is_file()

	def listed(self, path):
		"""The recorded index-page time of a file, as a naive datetime, or ``None``."""
		return _parse_listed(self.files.get(path, {}).get("listed"))

	def directory_listed(self, name):
		return _parse_listed(self.directories.get(name, {}).get("listed"))


def _format_listed(listed):
	return listed.strftime(DATE_FORMAT) if listed is not None else None


def _parse_listed(text):
	return datetime.strptime(text, DATE_FORMAT) if text else None
