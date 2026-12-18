"""Write a sampled copy of a zipped ExPORTER CSV file.

ExPORTER's files are ZIP archives of one or more CSV files. A sampled
copy keeps the same member names and header, and only the records
whose project is in the sample, each copied as its exact text. With a
rate of 1 the CSV members come out byte for byte as they went in.
"""

import csv
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .projects import core_project_num, keep_project


ENCODING = "utf-8"
# Bytes that are not UTF-8 pass through unchanged instead of failing.
ERRORS = "surrogateescape"


class UnexpectedFileError(ValueError):
	"""Raised when a file is not the ZIP of CSV files expected."""


@dataclass(frozen=True)
class SampleResult:
	"""Row counts of a sampled file, over all of its members."""

	rows: int
	kept_rows: int


def sample_zip(source, target, rate, salt=""):
	"""Copy the ZIP at ``source`` to ``target``, keeping only sampled projects' rows.

	Each member's project comes from its ``CORE_PROJECT_NUM`` column, or
	from ``FULL_PROJECT_NUM`` when it has none. ``target`` is written
	reproducibly: the same input, rate and salt give the same bytes.

	Raises:
		UnexpectedFileError: If ``source`` is not a ZIP, or a member is
			not a CSV with one of those columns.
	"""
	source = Path(source)
	target = Path(target)
	rows = kept_rows = 0

	try:
		archive = zipfile.ZipFile(source)
	except zipfile.BadZipFile as error:
		raise UnexpectedFileError(f"{source} is not a ZIP file: {error}") from error

	with archive, zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as output:
		for info in archive.infolist():
			if info.is_dir():
				continue

			member = zipfile.ZipInfo(info.filename, date_time=info.date_time)
			member.compress_type = zipfile.ZIP_DEFLATED
			member.external_attr = info.external_attr

			with archive.open(info) as raw, output.open(member, "w") as written:
				counts = _sample_csv(raw, written, rate, salt, f"{source.name}:{info.filename}")

			rows += counts[0]
			kept_rows += counts[1]

	return SampleResult(rows, kept_rows)


def _sample_csv(raw, written, rate, salt, name):
	"""Copy the header and the sampled records, each record's text exactly as read."""
	source = io.TextIOWrapper(raw, encoding=ENCODING, errors=ERRORS, newline="")
	text = io.TextIOWrapper(written, encoding=ENCODING, errors=ERRORS, newline="")

	records = _records(source)
	header = next(records, None)

	if header is None:
		raise UnexpectedFileError(f"{name} is empty")

	project_of = _project_column(_fields(header), name)
	text.write(header)

	rows = kept = 0

	for record in records:
		rows += 1
		project = project_of(_fields(record))

		if project and keep_project(project, rate, salt):
			text.write(record)
			kept += 1

	text.flush()
	text.detach()

	return rows, kept


def _records(lines):
	"""Yield each CSV record's text, line ending included.

	A quoted field can hold line breaks, so a record runs on until its
	quotes balance. Quotes inside a field are doubled, which keeps the
	count even.
	"""
	pending = ""

	for line in lines:
		pending += line

		if pending.count('"') % 2 == 0:
			yield pending
			pending = ""

	if pending:
		yield pending


def _fields(record):
	return next(csv.reader([record]), [])


def _project_column(header, name):
	columns = [column.strip().upper() for column in header]

	if "CORE_PROJECT_NUM" in columns:
		index = columns.index("CORE_PROJECT_NUM")
		return lambda row: row[index].strip() if index < len(row) else ""

	if "FULL_PROJECT_NUM" in columns:
		index = columns.index("FULL_PROJECT_NUM")
		return lambda row: core_project_num(row[index]) if index < len(row) else ""

	raise UnexpectedFileError(f"{name} has neither a CORE_PROJECT_NUM nor a FULL_PROJECT_NUM column")
