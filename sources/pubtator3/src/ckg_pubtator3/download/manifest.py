"""Record what a local PubTator3 directory holds.

``manifest.json`` sits beside the files. It keeps NCBI's time for each
one, so a file is downloaded again only when there is a newer one, and
the file's size and MD5.
"""

import json
from datetime import datetime
from pathlib import Path

from ckg_utils.io import write_text_atomic


MANIFEST_NAME = "manifest.json"
VERSION = 1


class Manifest:
	"""The ``manifest.json`` of a local PubTator3 directory."""

	def __init__(self, root, data=None):
		self.root = Path(root)
		self.data = data or {"version": VERSION, "files": {}}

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
		"""``{name: record}``, each with ``source``, ``last_modified``, ``md5``, and ``size``."""
		return self.data["files"]

	def path(self, name):
		"""Where a file is."""
		return self.root / name

	def record(self, name, *, source, last_modified, md5, size):
		"""Record a file just written to ``path(name)``."""
		self.files[name] = {"source": source, "last_modified": last_modified, "md5": md5, "size": size}

	def is_current(self, name, last_modified):
		"""Whether the file is on disk and NCBI's, written at ``last_modified``, is no newer."""
		held = self.files.get(name, {}).get("last_modified")

		if last_modified is None or held is None or not self.path(name).is_file():
			return False

		return datetime.fromisoformat(last_modified) <= datetime.fromisoformat(held)
