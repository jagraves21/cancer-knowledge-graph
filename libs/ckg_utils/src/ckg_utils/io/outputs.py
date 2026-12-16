import os
from pathlib import Path


def write_text_atomic(path, text, *, encoding="utf-8", newline=None):
	"""Write ``text`` to ``path`` so that ``path`` never holds a partial file.

	The text goes to ``<path>.part`` first and is moved into place with
	``os.replace``. If the write fails, the ``.part`` file is removed and
	any earlier ``path`` is left as it was. Missing parent directories
	are created.

	Args:
		path: Destination file.
		text: Text to write.
		encoding: Text encoding (default UTF-8).
		newline: Passed to ``open``; ``""`` writes newlines unchanged.

	Returns:
		The destination path as a ``Path``.
	"""
	path = Path(path)
	path.parent.mkdir(parents=True, exist_ok=True)
	part = path.with_name(f"{path.name}.part")

	try:
		part.write_text(text, encoding=encoding, newline=newline)
		os.replace(part, path)
	finally:
		part.unlink(missing_ok=True)

	return path
