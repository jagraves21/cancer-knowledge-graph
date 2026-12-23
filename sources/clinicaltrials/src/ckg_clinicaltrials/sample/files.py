"""Write a sampled copy of ClinicalTrials.gov's ZIP of studies.

The ZIP holds one JSON file per trial, named by its NCT ID in a folder
named by the ID's last two digits, such as ``35/NCT03832335.json``. A
sampled copy keeps the names, the order, and each kept file's exact
bytes.
"""

import re
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from .trials import keep_trial


MEMBER = re.compile(r"^\d{2}/(NCT\d{8})\.json$")


class UnexpectedFileError(ValueError):
	"""Raised when a file is not the ZIP of JSON studies expected."""


@dataclass(frozen=True)
class SampleResult:
	"""Trial counts of a sampled file."""

	trials: int
	kept_trials: int


def member_nct_id(name):
	"""Return the NCT ID in a member's name: ``"35/NCT03832335.json"`` gives ``"NCT03832335"``.

	Raises:
		UnexpectedFileError: If the name is not of that form.
	"""
	match = MEMBER.match(name)

	if match is None:
		raise UnexpectedFileError(f"{name!r} is not named like a study, such as 35/NCT03832335.json")

	return match.group(1)


def sample_zip(source, target, rate, salt="", progress=None):
	"""Copy the ZIP at ``source`` to ``target``, keeping only the sampled trials.

	Each kept file's CRC is checked as it is read. ``target`` is written
	reproducibly: the same input, rate, and salt give the same bytes.

	Args:
		progress: Optional callable, given the uncompressed size of each
			file kept.

	Raises:
		UnexpectedFileError: If ``source`` is not a whole ZIP, or a member
			is not named like a study.
	"""
	source = Path(source)
	trials = kept = 0

	try:
		with (
			zipfile.ZipFile(source) as archive,
			zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as output,
		):
			for info in archive.infolist():
				trials += 1

				if not keep_trial(member_nct_id(info.filename), rate, salt):
					continue

				member = zipfile.ZipInfo(info.filename, date_time=info.date_time)
				member.compress_type = zipfile.ZIP_DEFLATED
				member.external_attr = info.external_attr
				output.writestr(member, archive.read(info))
				kept += 1

				if progress is not None:
					progress(info.file_size)
	except (zipfile.BadZipFile, zlib.error) as error:
		raise UnexpectedFileError(f"{source} is not a whole ZIP file: {error}") from error

	return SampleResult(trials, kept)
