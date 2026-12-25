"""Copy all or part of ClinicalTrials.gov into a local directory.

The local directory holds one ZIP of studies, in the site's layout, and
a ``manifest.json``. Serve it with ``scripts/serve.py`` and it can stand
in for the site.

A whole or sampled copy comes from the site's own ZIP; certain years
come from its search, and are written into a ZIP of the same layout.
The site publishes no checksum, so a copy is kept only when every file
in it reads back whole and there are as many as the site says it has.
"""

import json
import logging
import os
import zipfile
import zlib
from dataclasses import dataclass
from datetime import datetime

from ckg_utils.download import md5_file
from ckg_utils.progress import Progress

from ..sample import SampleResult, UnexpectedFileError, keep_trial, member_nct_id, sample_zip
from .client import MAX_PAGE_SIZE
from .manifest import STUDIES_NAME, Manifest


logger = logging.getLogger(__name__)


class DataChangedError(RuntimeError):
	"""Raised when the site rebuilt its data during a download."""


@dataclass(frozen=True)
class FetchResult:
	"""What ``fetch_mirror`` did.

	``written`` is false when the directory already had the site's
	newest data. ``trials`` is how many trials the directory holds.
	"""

	written: bool
	trials: int
	data_timestamp: str


def fetch_mirror(
	client,
	root,
	*,
	first_year=None,
	last_year=None,
	rate=None,
	salt="",
	overwrite=False,
	progress=None,
):
	"""Download the trials into ``root``, unless it already has the site's newest data.

	Newer data replaces the older copy whole, so trials the site has
	changed or removed since are changed or removed here too. The older
	copy stays in place until the new one is complete.

	Args:
		client: A ``TrialsClient`` for ClinicalTrials.gov or for a mirror.
		root: Local directory standing for the site.
		first_year: Only trials first posted in this year or later.
		last_year: Only trials first posted in this year or earlier.
			With either year the trials come from the site's search,
			which a mirror does not have.
		rate: Keep this fraction of trials (0 to 1); ``None`` keeps all.
		salt: Salt for the NCT ID hash; another salt gives another sample.
		overwrite: Download even if the data has not changed.
		progress: A ``ckg_utils.progress.Progress``. Each phase is told
			of its bytes, and for a range of years of its pages too.

	Returns:
		A ``FetchResult``.

	Raises:
		ckg_clinicaltrials.sample.UnexpectedFileError: If the download is
			not a whole ZIP of studies.
		DataChangedError: If the site rebuilt its data meanwhile.
		SelectionMismatchError: If ``root`` was filled with another
			sample or other years.
	"""
	progress = progress or Progress()

	if rate is not None:
		keep_trial("", rate, salt)  # raises ValueError for a rate outside 0 to 1

	manifest = Manifest.load(root)
	manifest.check_selection(rate=rate, salt=salt, first_year=first_year, last_year=last_year)

	timestamp = client.data_timestamp()

	if not overwrite and manifest.is_current(timestamp):
		return FetchResult(False, manifest.studies["trials"], timestamp)

	manifest.root.mkdir(parents=True, exist_ok=True)

	target = manifest.path
	part = target.with_name(f"{target.name}.part")
	sampled = target.with_name(f"{target.name}.sampled")

	try:
		if first_year is None and last_year is None:
			expected = client.count_studies()
			result = _download(client, part, sampled, rate, salt, progress)
		else:
			expected = client.count_posted(first_year, last_year)
			result = _search(client, part, first_year, last_year, expected, timestamp, rate, salt, progress)

		if client.data_timestamp() != timestamp or result.trials != expected:
			raise DataChangedError(
				f"{client.base_url} said it had {expected} trials but sent {result.trials}, or rebuilt its data "
				"during the download; run it again"
			)

		os.replace(sampled if sampled.exists() else part, target)
	finally:
		part.unlink(missing_ok=True)
		sampled.unlink(missing_ok=True)

	manifest.record(
		source=client.base_url,
		data_timestamp=timestamp,
		trials=result.kept_trials,
		source_trials=result.trials,
		md5=md5_file(target),
		size=target.stat().st_size,
	)
	manifest.save()

	return FetchResult(True, result.kept_trials, timestamp)


def _download(client, part, sampled, rate, salt, progress):
	"""Download the site's ZIP to ``part``, and with a ``rate``, write its sample to ``sampled``."""
	logger.debug("Downloading %s", client.download_url)

	progress.begin(2, "step", name="Fetching")

	try:
		progress.start_item(STUDIES_NAME)
		client.transport.download(client.download_url, part, progress=progress.item_update)
		progress.end_item()
		progress.step()

		progress.start_item("Checking" if rate is None else "Sampling")

		try:
			if rate is None:
				result = _check_zip(part, progress.item_update)
			else:
				result = sample_zip(part, sampled, rate, salt, progress.item_update)
		except UnexpectedFileError as error:
			with part.open("rb") as handle:
				head = handle.read(120)

			raise UnexpectedFileError(
				f"{client.download_url} did not send a whole ZIP of studies ({error}); it starts with {head!r}"
			) from error

		progress.end_item()
		progress.step()
	finally:
		progress.end()

	return result


def _check_zip(path, progress):
	"""Read every file of the ZIP at ``path``, which checks its CRC, and count them."""
	trials = 0

	try:
		with zipfile.ZipFile(path) as archive:
			for info in archive.infolist():
				member_nct_id(info.filename)
				archive.read(info)
				trials += 1
				progress(info.file_size)
	except (zipfile.BadZipFile, zlib.error) as error:
		raise UnexpectedFileError(str(error)) from error

	return SampleResult(trials, trials)


def _search(client, part, first_year, last_year, expected, timestamp, rate, salt, progress):
	"""Write the trials first posted in a range of years to ``part``, in the layout of the site's ZIP."""
	date_time = datetime.fromisoformat(timestamp).timetuple()[:6]
	seen = set()
	kept = 0

	progress.begin(-(-expected // MAX_PAGE_SIZE), "page", name="Fetching")

	try:
		with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED) as output:
			for page in client.iter_posted(first_year, last_year, received=progress.received):
				for study in page:
					nct_id = study["protocolSection"]["identificationModule"]["nctId"]

					if nct_id in seen:
						continue

					seen.add(nct_id)

					if rate is not None and not keep_trial(nct_id, rate, salt):
						continue

					member = zipfile.ZipInfo(f"{nct_id[-2:]}/{nct_id}.json", date_time=date_time)
					member.compress_type = zipfile.ZIP_DEFLATED
					# As the site writes it: no spaces, and other alphabets as they are.
					text = json.dumps(study, ensure_ascii=False, separators=(",", ":"))
					output.writestr(member, text.encode("utf-8"))
					kept += 1

				progress.step()
	finally:
		progress.end()

	return SampleResult(len(seen), kept)
