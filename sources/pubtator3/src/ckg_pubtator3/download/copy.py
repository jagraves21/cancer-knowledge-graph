"""Copy PubTator3's files into a local directory.

The directory holds NCBI's files as served and a ``manifest.json``. NCBI
publishes no checksum for them, so a copy is kept only when the file
unzips to its end, which checks its CRC.
"""

import gzip
import http.client
import logging
import os
import zlib
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime

from ckg_utils.download import md5_file
from ckg_utils.http import HTTPError
from ckg_utils.progress import Progress

from .client import FILES
from .manifest import Manifest


logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024


class UnexpectedFileError(ValueError):
	"""Raised when a download is not a whole gzip file."""


@dataclass(frozen=True)
class FetchResult:
	"""What ``fetch`` did: the names of the files it wrote, and of those that were current."""

	written: tuple
	unchanged: tuple
	size: int


def fetch(client, root, *, overwrite=False, progress=None):
	"""Download the files of ``FILES`` into ``root``, except those it already has the newest of.

	An older copy stays in place until the new one is complete. The
	manifest is saved after each file, so a run that stops keeps the
	files it finished.

	Args:
		client: A ``PubTatorClient``.
		root: Local directory for the files.
		overwrite: Download even files that have not changed.
		progress: A ``ckg_utils.progress.Progress`` told of the bytes.

	Returns:
		A ``FetchResult``; ``size`` is that of all the files.

	Raises:
		ckg_utils.http.HTTPError: If a download fails.
		UnexpectedFileError: If a download is not a whole gzip file.
	"""
	progress = progress or Progress()
	manifest = Manifest.load(root)
	manifest.root.mkdir(parents=True, exist_ok=True)
	written, unchanged = [], []
	progress.begin(len(FILES), "file", name="Fetching")

	try:
		for name in FILES:
			copied = _fetch_file(client, manifest, name, overwrite, progress)
			(written if copied else unchanged).append(name)
			progress.step()
	finally:
		progress.end()

	return FetchResult(tuple(written), tuple(unchanged), sum(manifest.files[name]["size"] for name in FILES))


def _fetch_file(client, manifest, name, overwrite, progress):
	"""Download one file unless the copy is current; return whether it was written."""
	target = manifest.path(name)
	part = target.with_name(f"{name}.part")

	with client.open(name) as response:
		last_modified = _last_modified(response.headers)

		if not overwrite and manifest.is_current(name, last_modified):
			return False

		logger.debug("Downloading %s", client.url(name))

		try:
			_save(client.url(name), response, part, progress)
			_check(client.url(name), part)
			os.replace(part, target)
		finally:
			part.unlink(missing_ok=True)

	manifest.record(
		name, source=client.url(name), last_modified=last_modified, md5=md5_file(target), size=target.stat().st_size
	)
	manifest.save()

	return True


def _last_modified(headers):
	"""The ``Last-Modified`` header as ISO 8601 in UTC, or ``None``."""
	try:
		value = parsedate_to_datetime(headers["Last-Modified"])
	except (TypeError, ValueError):
		return None

	return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _save(url, response, part, progress):
	"""Write the body of ``response`` to ``part``."""
	length = response.headers["Content-Length"]
	progress.start_item(part.stem, int(length) if length else None)

	try:
		with part.open("wb") as output:
			while chunk := response.read(CHUNK_SIZE):
				output.write(chunk)
				progress.item_update(len(chunk))
	except (OSError, http.client.HTTPException) as error:
		raise HTTPError(f"The download of {url} failed: {error}", url=url) from error
	finally:
		progress.end_item()


def _check(url, part):
	"""Unzip the file to its end, keeping nothing."""
	try:
		with gzip.open(part, "rb") as handle:
			while handle.read(CHUNK_SIZE):
				pass
	except (gzip.BadGzipFile, zlib.error, EOFError) as error:
		with part.open("rb") as handle:
			head = handle.read(120)

		raise UnexpectedFileError(f"{url} did not send a whole gzip file ({error}); it starts with {head!r}") from error
