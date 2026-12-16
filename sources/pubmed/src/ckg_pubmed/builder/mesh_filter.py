"""Which articles go into the RDF graph: those indexed with any of a list of MeSH descriptors."""

import re
from pathlib import Path


UI = re.compile(r"^[A-Z]\d+$")


def load_mesh_filter(path):
	"""Read MeSH UIs, one per line, from ``path``.

	Blank lines and text after ``#`` are ignored, so the file can carry
	names: ``D009369  # Neoplasms``. The filter only knows UIs; making
	the list (for example every descriptor under C04) is up to its author.

	Returns:
		A sorted tuple of UIs.

	Raises:
		ValueError: If a line is not a MeSH UI, or the file has none.
	"""
	uis = set()

	for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
		value = line.split("#", 1)[0].strip()

		if not value:
			continue

		if not UI.match(value):
			raise ValueError(f"{path}:{number}: not a MeSH UI: {value!r}")

		uis.add(value)

	if not uis:
		raise ValueError(f"{path} lists no MeSH UIs")

	return tuple(sorted(uis))
