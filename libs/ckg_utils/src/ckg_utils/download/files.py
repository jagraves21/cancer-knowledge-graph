import gzip
import shutil
from pathlib import Path

from .checksum import parse_md5, verify_md5


def download_file(
	transport,
	url,
	output,
	*,
	expected_md5=None,
	md5_url=None,
	uncompress=False,
	overwrite=False,
	progress=None,
):
	"""Download ``url`` to ``output``, verifying and decompressing it.

	The file is first written to ``<output>.part``. The checksum is
	verified against the bytes as served (before any decompression).
	Only after verification succeeds is the result moved to ``output``,
	so ``output`` never holds a partial or unverified file.

	Args:
		transport: An ``ckg_utils.http.HTTPTransport`` (or compatible
			object with ``download`` and ``get_text`` methods).
		url: URL of the file to download.
		output: Destination path.
		expected_md5: Known MD5 digest of the served bytes.
		md5_url: URL of a checksum file to fetch the digest from.
			Ignored if ``expected_md5`` is given.
		uncompress: Gunzip the download into ``output``.
		overwrite: Download even if ``output`` already exists. When
			False, an existing ``output`` is returned unchanged.
		progress: Optional callable, given the size of each chunk
			downloaded (bytes as served).

	Returns:
		The destination path as a ``Path``.

	Raises:
		ckg_utils.http.HTTPError: If a request fails.
		ckg_utils.download.ChecksumError: If verification fails.
	"""
	output = Path(output)

	if output.exists() and not overwrite:
		return output

	output.parent.mkdir(parents=True, exist_ok=True)

	part = output.with_name(f"{output.name}.part")
	unpacked = output.with_name(f"{output.name}.unpacked.part")

	try:
		if expected_md5 is None and md5_url is not None:
			expected_md5 = parse_md5(transport.get_text(md5_url))

		if progress is None:
			transport.download(url, part)
		else:
			transport.download(url, part, progress=progress)

		if expected_md5 is not None:
			verify_md5(part, expected_md5)

		if uncompress:
			with gzip.open(part, "rb") as source:
				with unpacked.open("wb") as target:
					shutil.copyfileobj(source, target)

			unpacked.replace(output)
			part.unlink()
		else:
			part.replace(output)

	finally:
		part.unlink(missing_ok=True)
		unpacked.unlink(missing_ok=True)

	return output
