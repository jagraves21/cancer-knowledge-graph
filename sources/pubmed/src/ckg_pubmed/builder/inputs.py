"""The PubMed files a build reads, in the order their contents date from.

A build reads one baseline year and its update files, plus any
E-utilities pulls in ``recent/``. Each input carries the UTC time its
contents date from; for every PMID the record from the newest input
wins. Inputs come from a local directory's ``manifest.json`` (see
``ckg_pubmed.download``) or straight from NCBI or a mirror.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..download import BASELINE, DIRECTORIES, RECENT, BulkClient, Manifest


DATA_FILE = re.compile(r"^pubmed(\d+)n\d+\.xml\.gz$")
SUFFIX = ".xml.gz"


class BuildInputError(ValueError):
	"""Raised when the inputs cannot make one consistent build."""


@dataclass(frozen=True)
class InputFile:
	"""One input file.

	``name`` is its path under the PubMed root (``"baseline/pubmed26n0001.xml.gz"``);
	``location`` is a local path or a URL; ``key`` changes whenever the
	file's contents do (its MD5, or the listing time and size).
	"""

	name: str
	location: str
	modified_utc: datetime
	key: str

	@property
	def stem(self):
		"""The base for output names, such as ``"pubmed26n0001"``."""
		return self.name.rsplit("/", 1)[-1].removesuffix(SUFFIX)

	@property
	def is_url(self):
		return self.location.startswith(("http://", "https://"))


def local_inputs(root, *, limit=None):
	"""Return the inputs recorded in ``root/manifest.json``, oldest first.

	``limit`` keeps only the lowest-numbered ``limit`` data files of each
	of ``baseline/`` and ``updatefiles/``, as ``fetch.py --limit`` does;
	E-utilities pulls in ``recent/`` are always kept.

	Raises:
		BuildInputError: If there is no manifest, a recorded file is
			missing, a file has no timestamp, or files from different
			baseline years are mixed.
	"""
	root = Path(root)
	manifest = Manifest.load(root)

	if not manifest.files:
		raise BuildInputError(f"No manifest.json with files in {root}; fetch the files with scripts/fetch.py")

	inputs = []

	for name, record in manifest.files.items():
		if not _is_input(name):
			continue

		path = root / name

		if not path.is_file():
			raise BuildInputError(f"{name} is in the manifest but not on disk")

		if not record.get("modified_utc"):
			raise BuildInputError(f"{name} has no modified_utc in the manifest")

		inputs.append(InputFile(
			name=name,
			location=str(path),
			modified_utc=datetime.fromisoformat(record["modified_utc"]),
			key=record.get("md5") or f"{path.stat().st_size}:{record['modified_utc']}",
		))

	return _checked(_limited(inputs, limit))


def remote_inputs(client, *, limit=None):
	"""Return the bulk files listed by ``client`` (a ``BulkClient``), oldest first.

	E-utilities pulls only exist locally, so ``recent/`` is not read.
	``limit`` keeps only the lowest-numbered ``limit`` files of each
	directory, as ``fetch.py --limit`` does.

	Only the bulk directories listed on the root page are read. A local
	mirror that ``fetch.py`` is still filling may have no
	``updatefiles/`` yet; its baseline is then read on its own.
	"""
	_check_limit(limit)

	if not isinstance(client, BulkClient):
		raise TypeError("client must be a BulkClient")

	listed = {entry.name.rstrip("/") for entry in client.list_directory() if entry.name.endswith("/")}
	inputs = []

	for directory in DIRECTORIES:
		if directory not in listed:
			continue

		files = client.list_files(directory)

		for file in files if limit is None else files[:limit]:
			if file.modified_utc is None:
				raise BuildInputError(f"{file.path} has no time on its index page")

			inputs.append(InputFile(
				name=file.path,
				location=client.url(file.path),
				modified_utc=file.modified_utc,
				key=f"{file.size}:{file.modified_utc.isoformat()}",
			))

	return _checked(inputs)


def _check_limit(limit):
	if limit is not None and limit < 1:
		raise ValueError(f"limit must be at least 1, got {limit}")


def _limited(inputs, limit):
	"""Keep the lowest-numbered ``limit`` data files of each bulk directory."""
	_check_limit(limit)

	if limit is None:
		return inputs

	kept = []

	for directory in DIRECTORIES:
		files = [item for item in inputs if item.name.startswith(f"{directory}/")]
		kept.extend(sorted(files, key=lambda item: item.name)[:limit])

	kept.extend(item for item in inputs if item.name.startswith(f"{RECENT}/"))

	return kept


def _is_input(name):
	directory, _, file_name = name.rpartition("/")

	if directory in DIRECTORIES:
		return bool(DATA_FILE.match(file_name))

	return directory == RECENT and file_name.endswith(SUFFIX)


def _checked(inputs):
	years = {
		match.group(1)
		for item in inputs
		if (match := DATA_FILE.match(item.name.rsplit("/", 1)[-1]))
	}

	if len(years) > 1:
		raise BuildInputError(
			f"Inputs mix baseline years {sorted(years)}; build one baseline year and its updates"
		)

	if inputs and not any(item.name.startswith(f"{BASELINE}/") for item in inputs):
		raise BuildInputError("No baseline files among the inputs")

	stems = {}

	for item in inputs:
		if item.stem in stems:
			raise BuildInputError(f"{item.name} and {stems[item.stem]} would write the same output files")

		stems[item.stem] = item.name

	return sorted(inputs, key=lambda item: (item.modified_utc, item.name))
