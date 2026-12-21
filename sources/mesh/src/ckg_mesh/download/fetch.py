"""Download a year's MeSH descriptor file into a local ``MESH_FILES`` directory."""

import gzip
import http.client
import logging
import os
import zlib
from pathlib import Path

from ckg_utils.download import DownloadError, download_file
from ckg_utils.http import HTTPError
from ckg_utils.io import is_gzip_file
from ckg_utils.progress import Progress


logger = logging.getLogger(__name__)

# The root element, which comes within the first few hundred bytes.
ROOT_TAG = b"<DescriptorRecordSet"
HEAD_SIZE = 4096
CHUNK_SIZE = 1024 * 1024


class NotDescriptorFileError(DownloadError):
	"""Raised when a download is not a gzipped MeSH descriptor file (such as a web page sent in its place)."""


def fetch_descriptors(client, root, *, year=None, overwrite=False, progress=None):
	"""Download ``desc{year}.gz`` to ``root/xmlmesh/``, as served (still gzipped).

	NLM publishes no checksums for these files. Instead the download is
	kept only if it is gzip, decompresses to the end (gzip's own CRC
	catches truncation) and starts with ``<DescriptorRecordSet``; a web
	page served in its place is rejected rather than saved.

	If the ``.gz`` is not served (NLM lists next year's before it serves
	it), ``desc{year}.xml`` is downloaded instead and gzipped on the way
	to disk. If neither is served (a past year, which NLM has moved out of
	``MESH_FILES``), the ``.gz`` comes from NLM's folder for that year
	(``MeshClient.archive_url``). The local file is
	``xmlmesh/desc{year}.gz`` either way.

	Args:
		client: A ``MeshClient`` for NLM or for a mirror.
		root: Local directory standing for ``MESH_FILES``.
		year: MeSH year; the newest one listed when ``None``.
		overwrite: Download again even if the file is present. NLM
			refreshes the current year's file on weekdays. A present
			file that is not gzip is always downloaded again.
		progress: A ``ckg_utils.progress.Progress`` told of the bytes
			downloaded.

	Returns:
		``(year, path)``: the year fetched and the local file.
	"""
	progress = progress or Progress()

	if year is None:
		year = client.latest_year()

	path = Path(root) / client.descriptor_path(year)

	# A non-gzip file left by an older version (a web page saved as the
	# data file) is fetched again rather than kept.
	if path.exists() and not overwrite and is_gzip_file(path):
		return year, path

	progress.begin(1, "file")

	try:
		progress.start_item(path.name)
		unchecked = path.with_name(f"{path.name}.unchecked")

		try:
			try:
				_download_gz(client, year, unchecked, progress)
			except (HTTPError, NotDescriptorFileError) as error:
				# NLM lists next year's .gz before serving it; the .xml comes first.
				logger.info("%s; trying %s", error, client.descriptor_xml_url(year))

				try:
					_download_xml_as_gz(client, year, unchecked, progress)
				except (HTTPError, NotDescriptorFileError) as xml_error:
					# A past year has moved to NLM's folder for that year.
					logger.info("%s; trying %s", xml_error, client.archive_url(year))

					try:
						_download_gz(client, year, unchecked, progress, url=client.archive_url(year))
					except HTTPError as archive_error:
						# Not there either: the year's own folder is only a fallback,
						# so report why MESH_FILES did not serve it.
						logger.info("%s", archive_error)
						raise xml_error from archive_error

			os.replace(unchecked, path)
		finally:
			unchecked.unlink(missing_ok=True)

		progress.end_item()
		progress.step()
	finally:
		progress.end()

	return year, path


def check_descriptor_file(path, url=None):
	"""Check that ``path`` is a whole gzipped MeSH descriptor file.

	Raises:
		NotDescriptorFileError: If it is not gzip, is truncated or
			corrupt, or does not hold a ``DescriptorRecordSet``.
	"""
	source = url or path

	if not is_gzip_file(path):
		with Path(path).open("rb") as handle:
			head = handle.read(200).decode("utf-8", errors="replace").strip()

		raise NotDescriptorFileError(f"{source} did not send a gzip file; it starts with {head[:120]!r}")

	head = b""

	try:
		with gzip.open(path, "rb") as stream:
			while chunk := stream.read(CHUNK_SIZE):
				if len(head) < HEAD_SIZE:
					head += chunk[: HEAD_SIZE - len(head)]
	except (OSError, EOFError, zlib.error) as error:
		raise NotDescriptorFileError(f"{source} is truncated or corrupt: {error}") from error

	if ROOT_TAG not in head:
		raise NotDescriptorFileError(f"{source} does not hold a MeSH DescriptorRecordSet")


def _download_gz(client, year, target, progress, url=None):
	url = url or client.descriptor_url(year)

	download_file(client.transport, url, target, overwrite=True, progress=progress.item_update)
	check_descriptor_file(target, url)


def _download_xml_as_gz(client, year, target, progress):
	url = client.descriptor_xml_url(year)
	response = client.transport.stream(url)

	try:
		with target.open("wb") as raw:
			# Fixed mtime and no name in the header, so equal input gives equal bytes.
			with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as stream:
				while chunk := response.read(CHUNK_SIZE):
					stream.write(chunk)
					progress.item_update(len(chunk))
	except (OSError, http.client.HTTPException) as error:
		# A short body raises IncompleteRead, which is not an OSError.
		raise NotDescriptorFileError(f"{url} failed while downloading: {error}") from error
	finally:
		response.close()

	check_descriptor_file(target, url)
