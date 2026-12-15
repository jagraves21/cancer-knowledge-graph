"""Base classes for PubMed's date elements.

The PubMed DTD has three shapes of date. The generated view classes for
those elements inherit from the matching base class here (see
``ckg_pubmed.models.config``), which adds conversion to Python values:

- ``CompleteDateView``: ``(Year, Month, Day)``, all required.
  ``ArticleDate``, ``DateCompleted``, ``DateRevised``.
- ``PartialDateView``: a year, then optionally a month (and day) or a
  season; ``PubDate`` may instead hold free text in ``MedlineDate``.
  ``PubDate``, ``BeginningDate``, ``EndingDate``, ``ContributionDate``.
- ``DateTimeView``: ``(Year, Month, Day, (Hour, (Minute, Second?)?)?)``.
  ``PubMedPubDate``.

Months appear as numbers (``"1"``, ``"01"``) or English abbreviations
(``"Jan"``); both become integers.

The base classes read the ``year``, ``month``, ... child descriptors
that the generated subclasses declare, so they never import the
generated module.
"""

import datetime
import re
from dataclasses import dataclass

from ckg_utils.xml.view import XmlView


MONTH_NAMES = (
	"january", "february", "march", "april", "may", "june",
	"july", "august", "september", "october", "november", "december",
)

_YEAR_PATTERN = re.compile(r"\b(\d{4})\b")


@dataclass(frozen=True)
class DateParts:
	"""The parts of a possibly incomplete date. Absent parts are ``None``."""

	year: int | None = None
	month: int | None = None
	day: int | None = None
	season: str | None = None

	def to_date(self):
		"""Return a ``datetime.date``, or ``None`` unless year, month and day are all known.

		Raises:
			ValueError: If the parts do not form a real date (such as
				February 30).
		"""
		if self.year is None or self.month is None or self.day is None:
			return None

		return datetime.date(self.year, self.month, self.day)


def parse_month(text):
	"""Return the month number for ``text``.

	Accepts ``"1"`` to ``"12"`` (with or without a leading zero), and
	English month names or their three-letter abbreviations in any case
	(``"Jan"``, ``"january"``).

	Raises:
		ValueError: For anything else.
	"""
	value = text.strip()

	if value.isdigit():
		if 1 <= int(value) <= 12:
			return int(value)

	else:
		lowered = value.lower()

		for number, name in enumerate(MONTH_NAMES, start=1):
			if lowered in (name, name[:3]):
				return number

	raise ValueError(f"Not a month: {text!r}")


def parse_number(text, name):
	"""Return ``text`` as an ``int``, naming the field in the error.

	Raises:
		ValueError: If ``text`` is not a whole number.
	"""
	value = text.strip()

	if not value.isdigit():
		raise ValueError(f"Not a valid {name}: {text!r}")

	return int(value)


def year_from_text(text):
	"""Return the first four-digit year in free text such as ``"1998 Dec-1999 Jan"``, or ``None``."""
	match = _YEAR_PATTERN.search(text)

	return int(match.group(1)) if match else None


def _optional(view, name):
	"""Return the child view ``name`` of ``view``, or ``None`` if the class has no such child."""
	return getattr(view, name, None)


class CompleteDateView(XmlView):
	"""A date whose year, month and day are all required."""

	def to_parts(self):
		"""Return the date as ``DateParts``."""
		return DateParts(
			year=parse_number(self.year.value, "year"),
			month=parse_month(self.month.value),
			day=parse_number(self.day.value, "day"),
		)

	def to_date(self):
		"""Return the date as a ``datetime.date``."""
		return self.to_parts().to_date()


class PartialDateView(XmlView):
	"""A date that may be only a year, a year and month, or a year and season.

	For a ``PubDate`` that holds ``MedlineDate`` free text instead of
	separate parts, ``to_parts`` takes the first four-digit year from
	that text and leaves the rest ``None``; the text itself stays
	available through ``medline_date``.
	"""

	def to_parts(self):
		"""Return the known parts of the date as ``DateParts``."""
		year = _optional(self, "year")

		if year is None:
			medline_date = _optional(self, "medline_date")

			if medline_date is None:
				return DateParts()

			return DateParts(year=year_from_text(medline_date.value))

		month = _optional(self, "month")
		day = _optional(self, "day")
		season = _optional(self, "season")

		return DateParts(
			year=parse_number(year.value, "year"),
			month=parse_month(month.value) if month is not None else None,
			day=parse_number(day.value, "day") if day is not None else None,
			season=season.value if season is not None else None,
		)

	def to_date(self):
		"""Return a ``datetime.date``, or ``None`` if the day or month is unknown."""
		return self.to_parts().to_date()


class DateTimeView(CompleteDateView):
	"""A date with an optional time of day (hour, minute, second)."""

	def to_datetime(self):
		"""Return a ``datetime.datetime``; missing time parts count as zero."""
		date = self.to_date()

		hour = _optional(self, "hour")
		minute = _optional(self, "minute")
		second = _optional(self, "second")

		return datetime.datetime(
			date.year,
			date.month,
			date.day,
			parse_number(hour.value, "hour") if hour is not None else 0,
			parse_number(minute.value, "minute") if minute is not None else 0,
			parse_number(second.value, "second") if second is not None else 0,
		)
