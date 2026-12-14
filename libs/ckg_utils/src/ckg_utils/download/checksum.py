import hashlib
import re
from pathlib import Path

from .exceptions import ChecksumError


DEFAULT_CHUNK_SIZE = 1024 * 1024

_MD5_PATTERN = re.compile(r"\b[0-9a-fA-F]{32}\b")


def md5_file(path, chunk_size=DEFAULT_CHUNK_SIZE):
	"""Return the hex MD5 digest of the file at ``path``."""
	md5 = hashlib.md5()

	with Path(path).open("rb") as handle:
		while chunk := handle.read(chunk_size):
			md5.update(chunk)

	return md5.hexdigest()


def parse_md5(text):
	"""Extract an MD5 digest from the contents of a checksum file.

	Accepts the common formats, for example:

	- ``MD5(file.xml.gz)= 0123...``  (OpenSSL / NCBI style)
	- ``0123...  file.xml.gz``       (``md5sum`` style)
	- ``file.xml.gz 0123...``
	- a bare digest

	Returns:
		The digest in lower case.

	Raises:
		ValueError: If the text does not contain exactly one digest.
	"""
	matches = _MD5_PATTERN.findall(text)

	if len(matches) != 1:
		raise ValueError(
			f"Expected one MD5 digest, found {len(matches)}: {text!r}"
		)

	return matches[0].lower()


def format_md5_sidecar(name, digest):
	"""Return checksum file contents in ``MD5(name)= digest`` form."""
	return f"MD5({name})= {digest.lower()}\n"


def verify_md5(path, expected, chunk_size=DEFAULT_CHUNK_SIZE):
	"""Check that the file at ``path`` has the ``expected`` MD5 digest.

	Raises:
		ChecksumError: If the digests differ.
	"""
	actual = md5_file(path, chunk_size=chunk_size)

	if actual != expected.lower():
		raise ChecksumError(path, expected.lower(), actual)

	return actual
