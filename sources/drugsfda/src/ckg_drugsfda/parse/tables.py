"""Read the tab-delimited tables in the Drugs@FDA ZIP.

Each table is a text file with a header line, CRLF line ends, and no
quoting: a quote mark is part of the value.
"""

import io
from dataclasses import dataclass


# The tables this package reads, and the columns it needs from each.
TABLE_COLUMNS = {
	"Applications": ("ApplNo", "ApplType", "ApplPublicNotes", "SponsorName"),
	"Products": ("ApplNo", "ProductNo", "Form", "Strength", "DrugName", "ActiveIngredient"),
	"MarketingStatus": ("MarketingStatusID", "ApplNo", "ProductNo"),
	"MarketingStatus_Lookup": ("MarketingStatusID", "MarketingStatusDescription"),
	"Submissions": (
		"ApplNo",
		"SubmissionClassCodeID",
		"SubmissionType",
		"SubmissionNo",
		"SubmissionStatus",
		"SubmissionStatusDate",
		"SubmissionsPublicNotes",
		"ReviewPriority",
	),
	"SubmissionClass_Lookup": (
		"SubmissionClassCodeID",
		"SubmissionClassCode",
		"SubmissionClassCodeDescription",
	),
	"SubmissionPropertyType": ("ApplNo", "SubmissionType", "SubmissionNo", "SubmissionPropertyTypeCode"),
}


@dataclass(frozen=True)
class BadRow:
	"""A line that does not have a value for every column."""

	line: int
	error: str


def member_name(table):
	"""The name of a table's file in the ZIP, such as ``Products.txt``."""
	return f"{table}.txt"


def iter_rows(archive, table):
	"""Yield each row of a table as ``{column: text}``, or a ``BadRow``.

	Spaces around a value are dropped, and an empty value is ``None``.

	Args:
		archive: The open ``zipfile.ZipFile``.
		table: A table name, such as ``"Products"``.

	Raises:
		ValueError: If the header lacks a column this package needs.
	"""
	name = member_name(table)

	with archive.open(name) as handle:
		# The files are ASCII today; cp1252 is what the FDA's Windows tools would write beyond that.
		lines = io.TextIOWrapper(handle, encoding="cp1252", errors="replace", newline="\r\n")
		columns = next(lines, "").rstrip("\r\n").split("\t")
		missing = [column for column in TABLE_COLUMNS.get(table, ()) if column not in columns]

		if missing:
			raise ValueError(f"{name} has no column {', '.join(missing)}; it has {', '.join(columns)}")

		for number, line in enumerate(lines, start=2):
			line = line.rstrip("\r\n")

			if not line:
				continue

			values = line.split("\t")

			if len(values) != len(columns):
				yield BadRow(number, f"{len(values)} values for {len(columns)} columns")
				continue

			yield {column: value.strip() or None for column, value in zip(columns, values, strict=True)}
