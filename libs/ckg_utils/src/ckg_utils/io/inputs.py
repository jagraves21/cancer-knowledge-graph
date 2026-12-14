import gzip
import io
from contextlib import contextmanager
from pathlib import Path


GZIP_MAGIC = b"\x1f\x8b"


def is_gzip(data):
	"""Return True if ``data`` starts with the gzip magic number."""
	return (
		isinstance(data, (bytes, bytearray))
		and data[:2] == GZIP_MAGIC
	)


def is_gzip_file(path):
	"""Return True if the file at ``path`` is gzip-compressed.

	The check reads the first two bytes; the file extension is ignored.
	"""
	with Path(path).open("rb") as handle:
		return is_gzip(handle.read(2))


@contextmanager
def open_input(source):
	"""Open ``source`` as a binary stream, decompressing gzip if needed.

	Supported sources:

	- a file path (``str`` or ``pathlib.Path``); gzip is detected from
	  the file contents, not the extension
	- ``bytes`` or ``bytearray``, optionally gzip-compressed
	- a binary file-like object, which is yielded unchanged and is not
	  closed on exit

	Raises:
		FileNotFoundError: If a path does not exist.
		IsADirectoryError: If a path is a directory.
		TypeError: If ``source`` has an unsupported type.
	"""
	if hasattr(source, "read"):
		yield source
		return

	if isinstance(source, (bytes, bytearray)):
		buffer = io.BytesIO(source)

		if is_gzip(source):
			with gzip.GzipFile(fileobj=buffer) as stream:
				yield stream
		else:
			yield buffer

		return

	if isinstance(source, (str, Path)):
		path = Path(source)

		if not path.exists():
			raise FileNotFoundError(path)

		if path.is_dir():
			raise IsADirectoryError(path)

		opener = gzip.open if is_gzip_file(path) else open

		with opener(path, "rb") as stream:
			yield stream

		return

	raise TypeError(
		"source must be a path, bytes, or binary file-like object, "
		f"got {type(source).__name__}"
	)


def read_input(source):
	"""Read the whole of ``source`` into memory and return bytes."""
	with open_input(source) as stream:
		data = stream.read()

	if isinstance(data, str):
		return data.encode("utf-8")

	return data
