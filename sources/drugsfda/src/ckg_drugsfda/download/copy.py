"""Copy the Drugs@FDA data files into a local directory.

The directory holds the FDA's ZIP as served and a ``manifest.json``. The
FDA publishes no checksum, so a copy is kept only when the ZIP reads
back whole and has the tables this package uses.
"""

import http.client
import logging
import os
import zipfile
import zlib
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime

from ckg_utils.download import md5_file
from ckg_utils.http import HTTPError
from ckg_utils.progress import Progress

from ..parse import TABLE_COLUMNS, member_name
from .manifest import ZIP_NAME, Manifest


logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024


class UnexpectedFileError(ValueError):
	"""Raised when the download is not a whole ZIP of the Drugs@FDA tables."""


@dataclass(frozen=True)
class FetchResult:
	"""What ``fetch`` did.

	``written`` is false when the directory already had the FDA's newest
	ZIP. ``last_modified`` is when the FDA wrote it (ISO 8601, UTC), or
	``None`` if the site did not say.
	"""

	written: bool
	last_modified: str | None
	size: int


def fetch(client, root, *, overwrite=False, progress=None):
	"""Download the ZIP into ``root``, unless it already has the FDA's newest.

	The older copy stays in place until the new one is complete.

	Args:
		client: A ``DrugsClient``.
		root: Local directory for the ZIP.
		overwrite: Download even if the ZIP has not changed.
		progress: A ``ckg_utils.progress.Progress`` told of the bytes.

	Returns:
		A ``FetchResult``.

	Raises:
		ckg_utils.http.HTTPError: If the download fails.
		UnexpectedFileError: If the download is not a whole ZIP of the tables.
	"""
	progress = progress or Progress()
	manifest = Manifest.load(root)
	target = manifest.path
	part = target.with_name(f"{target.name}.part")

	with client.open() as response:
		last_modified = _last_modified(response.headers)

		if not overwrite and manifest.is_current(last_modified):
			return FetchResult(False, last_modified, manifest.zip["size"])

		logger.debug("Downloading %s", client.download_url)
		manifest.root.mkdir(parents=True, exist_ok=True)

		try:
			_save(client, response, part, progress)
			_check(client, part)
			os.replace(part, target)
		finally:
			part.unlink(missing_ok=True)

	size = target.stat().st_size
	manifest.record(source=client.download_url, last_modified=last_modified, md5=md5_file(target), size=size)
	manifest.save()

	return FetchResult(True, last_modified, size)


def _last_modified(headers):
	"""The ``Last-Modified`` header as ISO 8601 in UTC, or ``None``."""
	try:
		value = parsedate_to_datetime(headers["Last-Modified"])
	except (TypeError, ValueError):
		return None

	return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _save(client, response, part, progress):
	"""Write the body of ``response`` to ``part``."""
	length = response.headers["Content-Length"]
	progress.begin(1, "file", name="Fetching")

	try:
		progress.start_item(ZIP_NAME, int(length) if length else None)

		with part.open("wb") as output:
			while chunk := response.read(CHUNK_SIZE):
				output.write(chunk)
				progress.item_update(len(chunk))

		progress.end_item()
		progress.step()
	except (OSError, http.client.HTTPException) as error:
		raise HTTPError(f"The download of {client.download_url} failed: {error}", url=client.download_url) from error
	finally:
		progress.end()


def _check(client, part):
	"""Read every file of the ZIP, which checks its CRC, and look for the tables."""
	try:
		with zipfile.ZipFile(part) as archive:
			broken = archive.testzip()
			missing = sorted({member_name(table) for table in TABLE_COLUMNS} - set(archive.namelist()))
	except (zipfile.BadZipFile, zlib.error, EOFError) as error:
		with part.open("rb") as handle:
			head = handle.read(120)

		raise UnexpectedFileError(
			f"{client.download_url} did not send a whole ZIP ({error}); it starts with {head!r}"
		) from error

	if broken:
		raise UnexpectedFileError(f"{client.download_url} sent a ZIP with a damaged {broken}")

	if missing:
		raise UnexpectedFileError(f"{client.download_url} sent a ZIP without {', '.join(missing)}")
