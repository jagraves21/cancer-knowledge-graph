"""Copy ChEMBL's approved drugs and their indications into a local directory.

The records come in small pages, each saved as soon as it arrives, so a
download that stops, or a site that is slow, costs only the pages in
progress: the next run fetches the ones that are missing. The directory
counts as holding a release only once every page is there.
"""

import http.client
import json
import logging
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from functools import partial

from ckg_utils.http import HTTPError
from ckg_utils.io import write_text_atomic
from ckg_utils.progress import Progress

from .client import RESOURCES
from .manifest import Manifest


logger = logging.getLogger(__name__)

PAGE_SIZE = 100
# Tries for one page, and the seconds before the second; each wait is twice the last.
TRIES = 4
RETRY_DELAY = 2


class IncompleteError(RuntimeError):
	"""Raised when the pages do not add up to what the site said it has."""


@dataclass(frozen=True)
class FetchResult:
	"""What ``fetch`` did.

	``written`` is false when the directory already had the site's
	release. ``records`` is ``{resource name: records}``.
	"""

	written: bool
	release: str
	records: dict


def fetch(make_client, root, *, workers=4, overwrite=False, progress=None):
	"""Download the site's release into ``root``, unless it is already there.

	The older release stays until the new one is complete, and is then
	deleted.

	Args:
		make_client: Called with no arguments for a ``ChemblClient``,
			once per thread, such as ``ChemblClient`` itself.
		root: Local directory for the records.
		workers: Pages to ask for at once.
		overwrite: Download every page again.
		progress: A ``ckg_utils.progress.Progress`` told of each page
			and of the bytes received.

	Returns:
		A ``FetchResult``.

	Raises:
		ckg_utils.http.HTTPError: If the site cannot be reached.
		IncompleteError: If the site changed its release meanwhile, or
			sent fewer records than it said it has.
	"""
	progress = progress or Progress()
	client = make_client()
	manifest = Manifest.load(root)
	release, release_date = _retry(client.release)

	if manifest.release == release and not overwrite:
		return FetchResult(False, release, manifest.records)

	totals = {resource.name: _retry(client.count, resource) for resource in RESOURCES}
	jobs = []

	for resource in RESOURCES:
		directory = manifest.pages_dir(release, resource.name)

		if overwrite:
			shutil.rmtree(directory, ignore_errors=True)

		directory.mkdir(parents=True, exist_ok=True)
		jobs += [
			(resource, offset, directory / f"{offset:06d}.json")
			for offset in range(0, totals[resource.name], PAGE_SIZE)
		]

	_fetch_pages(make_client, jobs, workers, progress)

	if _retry(client.release)[0] != release:
		raise IncompleteError(f"{client.base_url} changed its release during the download; run it again")

	previous = manifest.release
	manifest.record(source=client.base_url, release=release, release_date=release_date, records=totals)

	for resource in RESOURCES:
		try:
			manifest.read(resource)
		except ValueError as error:
			# Pages of a list that moved cannot be told apart from good ones, so all are fetched again.
			shutil.rmtree(manifest.pages_dir(release, resource.name))

			raise IncompleteError(f"{client.base_url} did not send every record ({error}); run it again") from error

	manifest.save()

	if previous and previous != release:
		shutil.rmtree(manifest.root / previous, ignore_errors=True)

	return FetchResult(True, release, totals)


def _fetch_pages(make_client, jobs, workers, progress):
	"""Save the page of each job that is not on disk yet."""
	local = threading.local()

	def save(resource, offset, path):
		"""Save one page, and return the bytes received for it, with those of failed tries."""
		# A transport waits between its own requests, so each thread has one.
		if not hasattr(local, "client"):
			local.client = make_client()

		sizes = []
		records, _ = _retry(partial(local.client.page, received=sizes.append), resource, offset, PAGE_SIZE)
		write_text_atomic(path, json.dumps(records, ensure_ascii=False, separators=(",", ":")) + "\n", newline="")

		return sum(sizes)

	missing = [job for job in jobs if not job[2].is_file()]
	progress.begin(len(jobs), "page", name="Fetching")

	try:
		progress.step(len(jobs) - len(missing))

		with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
			futures = [pool.submit(save, *job) for job in missing]

			try:
				for future in as_completed(futures):
					progress.received(future.result())
					progress.step()
			except BaseException:
				pool.shutdown(wait=False, cancel_futures=True)

				raise
	finally:
		progress.end()


def _retry(function, *args):
	"""Call ``function``, again if the connection drops or the reply is cut short."""
	for attempt in range(1, TRIES + 1):
		try:
			return function(*args)
		except HTTPError as error:
			# The transport has already retried what is worth retrying.
			if error.status is not None or attempt == TRIES:
				raise

			reason = error
		except (OSError, http.client.HTTPException, ValueError) as error:
			if attempt == TRIES:
				raise HTTPError(f"The site did not send a whole reply: {error}") from error

			reason = error

		logger.debug("Trying again after: %s", reason)
		time.sleep(RETRY_DELAY * 2 ** (attempt - 1))
