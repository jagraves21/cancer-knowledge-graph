"""Turn values of the Drugs@FDA tables into plain Python values."""

import re
from datetime import date, datetime


# What the FDA writes for a date it does not have.
NO_DATE = date(1900, 1, 1)

# A semicolon that is not inside parentheses: one can list the parts of a single ingredient,
# as in TRIPLE SULFA (SULFABENZAMIDE;SULFACETAMIDE;SULFATHIAZOLE).
_SEPARATOR = re.compile(r";(?![^(]*\))")


def parse_date(text):
	"""The date in ``"2001-05-10 00:00:00"``; ``None`` if empty or the FDA's 1900-01-01 placeholder.

	Raises:
		ValueError: If ``text`` is something else.
	"""
	if not text:
		return None

	value = datetime.fromisoformat(text).date()

	return None if value == NO_DATE else value


def split_ingredients(text):
	"""The active ingredients in ``"ALCOHOL; DEXTROSE"``, in the FDA's order."""
	parts = (part.strip() for part in _SEPARATOR.split(text or ""))

	return [part for part in parts if part]


def split_form(text):
	"""The dosage form and route in ``"CAPSULE;ORAL"``; the route is ``None`` when there is none.

	The route comes after the last semicolon.
	"""
	if not text:
		return None, None

	form, separator, route = text.rpartition(";")

	if not separator:
		return text, None

	return form.strip() or None, route.strip() or None
