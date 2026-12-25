"""Record what a local Drugs@FDA directory holds.

``manifest.json`` sits beside the ZIP. It keeps the FDA's time for the
ZIP, so it is downloaded again only when there is a newer one, and the
ZIP's size and MD5.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from ckg_utils.io import write_text_atomic


MANIFEST_NAME = "manifest.json"
# The FDA names each day's ZIP differently (datdaf20261222.zip), so the copy has a name of its own.
ZIP_NAME = "drugsatfda.zip"
VERSION = 1

# The FDA's servers disagree by a few seconds on when the same ZIP was written.
TOLERANCE = timedelta(minutes=10)


class Manifest:
	"""The ``manifest.json`` of a local Drugs@FDA directory."""

	def __init__(self, root, data=None):
		self.root = Path(root)
		self.data = data or {"version": VERSION, "source": None, "zip": None}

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
		"""Where the ZIP is."""
		return self.root / ZIP_NAME

	@property
	def zip(self):
		"""The record of the ZIP (``last_modified``, ``md5``, ``size``), or ``None``."""
		return self.data["zip"]

	def record(self, *, source, last_modified, md5, size):
		"""Record the ZIP just written to ``path``."""
		self.data["source"] = source
		self.data["zip"] = {"last_modified": last_modified, "md5": md5, "size": size}

	def is_current(self, last_modified):
		"""Whether the ZIP is on disk and the FDA's, written at ``last_modified``, is no newer.

		Times within ``TOLERANCE`` of each other count as the same ZIP.
		"""
		if last_modified is None or self.zip is None or self.zip["last_modified"] is None or not self.path.is_file():
			return False

		return _time(last_modified) - _time(self.zip["last_modified"]) <= TOLERANCE


def _time(text):
	return datetime.fromisoformat(text)
