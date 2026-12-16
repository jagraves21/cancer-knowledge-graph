"""Copy all or part of PubMed's bulk files into a local directory.

The local directory has the same layout as ``/pubmed/`` on NCBI's site
(``baseline/``, ``updatefiles/``, ``.md5`` sidecars and ``index.html``
pages), plus a ``manifest.json``. Serve it with ``scripts/serve.py`` and
it can stand in for NCBI.

With a sample rate, each file is streamed from the source, checked
against its MD5, and only the sampled records are written, so the full
file never touches the disk. The sidecar then holds the sampled file's
MD5, so downloads from the local mirror verify.
"""

import gzip
import hashlib
import logging
from dataclasses import dataclass

from ckg_utils.download import ChecksumError, download_file, format_md5_sidecar, md5_file
from ckg_utils.io import write_text_atomic
from ckg_utils.progress import Progress

from ..sample import sample_stream
from .bulk import DIRECTORIES, README, STATS_FILE, to_utc
from .index_pages import write_index_pages
from .manifest import Manifest


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FetchResult:
	"""Paths written and skipped by ``fetch_mirror``."""

	written: tuple[str, ...]
	skipped: tuple[str, ...]


def fetch_mirror(
	client,
	root,
	*,
	directories=DIRECTORIES,
	limit=None,
	rate=None,
	salt="",
	extras=True,
	overwrite=False,
	progress=None,
):
	"""Download (or sample) PubMed's bulk files into ``root`` and write its index pages.

	Re-running continues where an earlier run stopped: files already
	recorded in the manifest are skipped unless ``overwrite`` is set.

	Args:
		client: A ``BulkClient`` for NCBI or for another mirror.
		root: Local directory standing for the PubMed root.
		directories: Which of ``"baseline"`` and ``"updatefiles"`` to fetch.
		limit: Fetch at most this many data files per directory (the
			lowest-numbered ones), for a quick partial copy.
		rate: Keep this fraction of PMIDs (0 to 1); ``None`` copies
			files whole.
		salt: Salt for the PMID hash; another salt gives another sample.
		extras: Also copy ``README.txt``, and for whole copies each
			update file's ``_stats.html``.
		overwrite: Fetch files again even if already present.
		progress: A ``ckg_utils.progress.Progress`` told of each data
			file fetched (outer count) and of its bytes as served
			(inner count). Files already present are not counted.

	Returns:
		A ``FetchResult``.

	Raises:
		ckg_utils.download.ChecksumError: If a file does not match its MD5.
		ckg_pubmed.download.SampleMismatchError: If ``root`` was filled
			with other sample settings.
	"""
	progress = progress or Progress()

	manifest = Manifest.load(root)
	manifest.check_sample(rate, salt)
	manifest.set_source(client.base_url)

	written = []
	skipped = []

	listed_directories = {file.name.rstrip("/"): file for file in client.list_directory()}
	listings = []

	for directory in directories:
		if directory in listed_directories:
			manifest.add_directory(directory, listed_directories[directory].listed)

		files = client.list_files(directory)

		if limit is not None:
			files = files[:limit]

		listings.append((directory, files))

	pending = sum(
		1
		for _, files in listings
		for file in files
		if overwrite or not manifest.has(file.path)
	)

	progress.begin(pending, "file")

	try:
		for _, files in listings:
			for file in files:
				if manifest.has(file.path) and not overwrite:
					skipped.append(file.path)
					continue

				progress.start_item(file.path, file.size)

				if rate is None:
					_copy(client, manifest, file, progress)
				else:
					_sample(client, manifest, file, rate, salt, progress)

				manifest.save()
				written.append(file.path)

				progress.end_item()
				progress.step()

	finally:
		progress.end()

	if extras:
		for directory, files in listings:
			wanted = {file.name for file in files}

			for entry in client.list_directory(directory):
				stats_for = entry.name.replace("_stats.html", ".xml.gz")
				is_extra = entry.name == README or (
					rate is None and STATS_FILE.match(entry.name) and stats_for in wanted
				)

				if not is_extra:
					continue

				if manifest.has(entry.path) and not overwrite:
					skipped.append(entry.path)
					continue

				download_file(client.transport, client.url(entry.path), manifest.root / entry.path, overwrite=True)
				manifest.add_file(entry.path, listed=entry.listed, modified_utc=to_utc(entry.listed))
				manifest.save()
				written.append(entry.path)

	manifest.save()
	write_index_pages(manifest)

	return FetchResult(tuple(written), tuple(skipped))


def _copy(client, manifest, file, progress):
	"""Download a file whole, verified against its MD5, with its sidecar as served."""
	sidecar_text, digest = client.get_md5(file)
	target = manifest.root / file.path

	logger.debug("Downloading %s", file.path)

	download_file(
		client.transport,
		client.url(file.path),
		target,
		expected_md5=digest,
		overwrite=True,
		progress=progress.item_update,
	)
	_write_sidecar(manifest, file, sidecar_text)

	manifest.add_file(
		file.path,
		listed=file.listed,
		modified_utc=file.modified_utc,
		md5=digest,
	)


def _sample(client, manifest, file, rate, salt, progress):
	"""Stream a file, verify its MD5, and write only the sampled records."""
	_, expected = client.get_md5(file)
	target = manifest.root / file.path

	logger.debug("Sampling %s", file.path)

	with client.open(file) as response:
		hashing = _HashingStream(response, progress.item_update)

		with gzip.GzipFile(fileobj=hashing) as stream:
			result = sample_stream(stream, target, rate, salt, source=file.path)

		hashing.drain()

	if hashing.hexdigest() != expected:
		target.unlink(missing_ok=True)
		raise ChecksumError(client.url(file.path), expected, hashing.hexdigest())

	digest = md5_file(target)
	_write_sidecar(manifest, file, format_md5_sidecar(file.name, digest))

	manifest.add_file(
		file.path,
		listed=file.listed,
		modified_utc=file.modified_utc,
		md5=digest,
		source_md5=expected,
		articles=result.kept_articles,
		source_articles=result.articles,
		deleted=result.kept_deleted,
		source_deleted=result.deleted,
	)


def _write_sidecar(manifest, file, text):
	path = f"{file.path}.md5"

	write_text_atomic(manifest.root / path, text, newline="")
	manifest.add_file(path, listed=file.listed, modified_utc=file.modified_utc)


class _HashingStream:
	"""Pass a binary stream through, computing the MD5 of every byte read and reporting its size."""

	def __init__(self, stream, progress=None):
		self._stream = stream
		self._md5 = hashlib.md5()
		self._progress = progress

	def read(self, size=-1):
		data = self._stream.read(size)
		self._md5.update(data)

		if self._progress is not None and data:
			self._progress(len(data))

		return data

	def drain(self):
		"""Read whatever is left, so the digest covers the whole stream."""
		while self.read(1024 * 1024):
			pass

	def hexdigest(self):
		return self._md5.hexdigest()
