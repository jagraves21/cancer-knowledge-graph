"""Write descriptor lists in the format ckg_pubmed's ``--mesh-filter`` reads.

One UI per line, with the descriptor's name after ``#`` so the file can
be read by people; ``#`` lines at the top say how it was made.
``ckg_pubmed.builder.load_mesh_filter`` ignores everything after ``#``.
"""

import os
from pathlib import Path


def format_mesh_filter(descriptors, header=()):
	"""Return the text of a filter file listing ``descriptors`` in the order given.

	Args:
		descriptors: ``Descriptor`` objects.
		header: Lines to write first, each as a ``#`` comment.
	"""
	lines = [f"# {line}".rstrip() for line in header]
	lines += [f"{descriptor.ui}  # {_one_line(descriptor.name)}" for descriptor in descriptors]

	return "\n".join(lines) + "\n"


def write_mesh_filter(path, descriptors, header=()):
	"""Write a filter file atomically (to ``<path>.part``, then renamed).

	Raises:
		ValueError: If ``descriptors`` is empty; ``load_mesh_filter``
			rejects a file with no UIs.
	"""
	descriptors = list(descriptors)

	if not descriptors:
		raise ValueError("No descriptors to write")

	path = Path(path)
	path.parent.mkdir(parents=True, exist_ok=True)
	part = path.with_name(f"{path.name}.part")

	try:
		part.write_text(format_mesh_filter(descriptors, header), encoding="utf-8", newline="\n")
		os.replace(part, path)
	finally:
		part.unlink(missing_ok=True)

	return path


def _one_line(text):
	return " ".join(text.split())
