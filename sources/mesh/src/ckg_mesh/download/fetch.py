"""Download a year's MeSH descriptor file into a local ``MESH_FILES`` directory."""

from pathlib import Path

from ckg_utils.download import download_file
from ckg_utils.progress import Progress


def fetch_descriptors(client, root, *, year=None, overwrite=False, progress=None):
	"""Download ``desc{year}.gz`` to ``root/xmlmesh/``, as served (still gzipped).

	The file is written to a ``.part`` file and renamed when complete.
	NLM publishes no checksums for these files, so none is checked; a
	truncated download fails when the gzip stream is read.

	Args:
		client: A ``MeshClient`` for NLM or for a mirror.
		root: Local directory standing for ``MESH_FILES``.
		year: MeSH year; the newest one listed when ``None``.
		overwrite: Download again even if the file is present. NLM
			refreshes the current year's file on weekdays.
		progress: A ``ckg_utils.progress.Progress`` told of the bytes
			downloaded.

	Returns:
		``(year, path)``: the year fetched and the local file.
	"""
	progress = progress or Progress()

	if year is None:
		year = client.latest_year()

	path = Path(root) / client.descriptor_path(year)

	if path.exists() and not overwrite:
		return year, path

	progress.begin(1, "file")

	try:
		progress.start_item(path.name)
		download_file(
			client.transport,
			client.descriptor_url(year),
			path,
			overwrite=True,
			progress=progress.item_update,
		)
		progress.end_item()
		progress.step()
	finally:
		progress.end()

	return year, path
