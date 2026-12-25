from datetime import date

import pytest

from ckg_drugsfda.parse import parse_date, split_form, split_ingredients


def test_parse_date():
	assert parse_date("2001-05-10 00:00:00") == date(2001, 5, 10)
	assert parse_date("1900-01-01 00:00:00") is None
	assert parse_date(None) is None

	with pytest.raises(ValueError):
		parse_date("May 2001")


@pytest.mark.parametrize("text, expected", [
	("IMATINIB MESYLATE", ["IMATINIB MESYLATE"]),
	("ALCOHOL; DEXTROSE", ["ALCOHOL", "DEXTROSE"]),
	(
		"TRIPLE SULFA (SULFABENZAMIDE;SULFACETAMIDE;SULFATHIAZOLE); UREA",
		["TRIPLE SULFA (SULFABENZAMIDE;SULFACETAMIDE;SULFATHIAZOLE)", "UREA"],
	),
	(None, []),
])
def test_split_ingredients(text, expected):
	assert split_ingredients(text) == expected


@pytest.mark.parametrize("text, expected", [
	("CAPSULE;ORAL", ("CAPSULE", "ORAL")),
	("TABLET, EXTENDED RELEASE; ORAL", ("TABLET, EXTENDED RELEASE", "ORAL")),
	("VIAL", ("VIAL", None)),
	(None, (None, None)),
])
def test_split_form(text, expected):
	assert split_form(text) == expected
