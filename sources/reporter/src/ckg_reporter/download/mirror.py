"""Copy all or part of ExPORTER's files into a local directory.

The local directory holds each file at ``files/{DocType}/{file name}``
and a ``manifest.json``. Serve it with ``scripts/serve.py`` and it can
stand in for RePORTER's site.

NIH publishes no checksums, so each download is checked by reading the
whole ZIP (every member's CRC) before it is kept; the clinical studies
and patents, plain CSV files, are checked for their header. With a
sample rate, project files keep only the rows of sampled projects; link
tables, clinical studies, and patents are always kept whole, as they
are small and are what joins a sample to papers, trials, and patents.
"""

import csv
import logging
import os
import zipfile
from dataclasses import dataclass

from ckg_utils.download import md5_file
from ckg_utils.progress import Progress

from ..sample import sample_zip
from ..sample.files import UnexpectedFileError
from .client import GROUPS, PROJECT, WHOLE_FILES
from .manifest import Manifest


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FetchResult:
	"""Paths written and skipped by ``fetch_mirror``.

	``updated`` lists the written files that replaced an older copy
	NIH has since rebuilt.
	"""

	written: tuple[str, ...]
	updated: tuple[str, ...]
	skipped: tuple[str, ...]


def fetch_mirror(
	client,
	root,
	*,
	groups=GROUPS,
	first_year=None,
	last_year=None,
	rate=None,
	salt="",
	overwrite=False,
	progress=None,
):
	"""Download (or sample) ExPORTER's files into ``root``.

	Re-running continues where an earlier run stopped, adds new files,
	and fetches again any file NIH has rebuilt since (a newer
	``created_date``). Other files already present are skipped unless
	``overwrite`` is set.

	Args:
		client: An ``ExporterClient`` for RePORTER or for a mirror.
		root: Local directory standing for the site.
		groups: Which of ``"PROJECT"``, ``"LINK"``, ``"CLINICALSTUDY"``, and
			``"PATENT"`` to fetch.
		first_year: Skip files whose years all come before this one.
		last_year: Skip files whose years all come after this one.
		rate: Keep this fraction of projects (0 to 1) in project files;
			``None`` copies files whole. Other files are always whole.
		salt: Salt for the project hash; another salt gives another sample.
		overwrite: Fetch files again even if already present.
		progress: A ``ckg_utils.progress.Progress`` told of each file
			fetched (outer count) and of its bytes (inner count).

	Returns:
		A ``FetchResult``.

	Raises:
		ckg_reporter.sample.UnexpectedFileError: If a download is not a
			whole ZIP of CSV files, or for clinical studies and patents,
			a CSV with the expected header.
		ckg_reporter.download.SampleMismatchError: If ``root`` was filled
			with other sample settings.
	"""
	progress = progress or Progress()

	manifest = Manifest.load(root)
	manifest.check_sample(rate, salt)
	manifest.set_source(client.base_url)
	manifest.root.mkdir(parents=True, exist_ok=True)

	files = [
		file
		for group in groups
		for file in client.list_files(group)
		if file.covers(first_year, last_year)
	]

	written = []
	updated = []
	skipped = []

	pending = [file for file in files if overwrite or not manifest.is_current(file)]

	for file in files:
		if file not in pending:
			skipped.append(file.path)

	progress.begin(len(pending), "file")

	try:
		for file in pending:
			progress.start_item(file.path)

			replaces = _older_copies(manifest, file)
			sample = rate is not None and file.group == PROJECT

			_fetch(client, manifest, file, rate if sample else None, salt, progress)

			for path in replaces:
				if path != file.path:
					(manifest.root / path).unlink(missing_ok=True)
					del manifest.files[path]

			manifest.save()
			written.append(file.path)

			if replaces:
				updated.append(file.path)

			progress.end_item()
			progress.step()
	finally:
		progress.end()

	manifest.save()

	return FetchResult(tuple(written), tuple(updated), tuple(skipped))


def _older_copies(manifest, file):
	"""Paths of copies of ``file`` already recorded, perhaps under an older name."""
	return [
		path
		for path, record in manifest.files.items()
		if record["doc_type"] == file.doc_type and record["key"] == file.key
	]


def _fetch(client, manifest, file, rate, salt, progress):
	target = manifest.root / file.path
	target.parent.mkdir(parents=True, exist_ok=True)

	part = target.with_name(f"{target.name}.part")
	sampled = target.with_name(f"{target.name}.sampled")

	try:
		logger.debug("Downloading %s", file.path)
		client.transport.download(client.download_url(file), part, progress=progress.item_update)
		if file.all_years:
			_check_csv(part, client.download_url(file), WHOLE_FILES[file.group][2])
		else:
			_check_zip(part, client.download_url(file))

		if rate is None:
			os.replace(part, target)
			extra = {}
		else:
			result = sample_zip(part, sampled, rate, salt)
			os.replace(sampled, target)
			extra = {"rows": result.kept_rows, "source_rows": result.rows, "source_md5": md5_file(part)}
	finally:
		part.unlink(missing_ok=True)
		sampled.unlink(missing_ok=True)

	size = target.stat().st_size
	entry = dict(file.entry)

	if rate is not None:
		entry["file_size"] = _approximate_size(size)

	manifest.add_file(file, entry=entry, md5=md5_file(target), size=size, **extra)


def _check_zip(path, url):
	"""Raise ``UnexpectedFileError`` unless ``path`` is a whole ZIP of CSV files."""
	try:
		with zipfile.ZipFile(path) as archive:
			names = archive.namelist()
			broken = archive.testzip()
	except zipfile.BadZipFile as error:
		with path.open("rb") as handle:
			head = handle.read(120)

		raise UnexpectedFileError(f"{url} did not send a ZIP file ({error}); it starts with {head!r}") from error

	if broken is not None:
		raise UnexpectedFileError(f"{url} sent a ZIP whose member {broken} is corrupt")

	if not names or not all(name.lower().endswith(".csv") for name in names):
		raise UnexpectedFileError(f"{url} sent a ZIP without only CSV files: {names}")


def _approximate_size(size):
	"""A size in ExPORTER's style, such as ``"~63MB"``."""
	return f"~{max(1, round(size / 1_000_000))}MB"


def _check_csv(path, url, header):
	"""Raise ``UnexpectedFileError`` unless ``path`` is a CSV that starts with ``header``."""
	with path.open(encoding="utf-8-sig", errors="replace", newline="") as handle:
		first = handle.readline()

	names = next(csv.reader([first]), [])

	if tuple(name.strip() for name in names) != header:
		raise UnexpectedFileError(f"{url} did not send the expected CSV; it starts with {first[:120]!r}")
