import datetime

import pytest

from ckg_pubmed.models import DateParts, parse_month, year_from_text
from ckg_pubmed.models.pubmed_250101 import (
	ArticleDate,
	BeginningDate,
	PubDate,
	PubMedPubDate,
)


class TestParseMonth:
	@pytest.mark.parametrize(
		("text", "expected"),
		[("1", 1), ("01", 1), ("12", 12), (" 7 ", 7), ("Jan", 1), ("dec", 12), ("SEP", 9), ("September", 9)],
	)
	def test_valid(self, text, expected):
		assert parse_month(text) == expected

	@pytest.mark.parametrize("text", ["0", "13", "", "Ja", "Janu", "Sept", "Spring", "1.5"])
	def test_invalid(self, text):
		with pytest.raises(ValueError, match="Not a month"):
			parse_month(text)


@pytest.mark.parametrize(
	("text", "expected"),
	[("1998 Dec-1999 Jan", 1998), ("Spring 2000", 2000), ("1975-1976", 1975), ("Winter", None)],
)
def test_year_from_text(text, expected):
	assert year_from_text(text) == expected


class TestDateParts:
	def test_complete(self):
		assert DateParts(2024, 2, 29).to_date() == datetime.date(2024, 2, 29)

	@pytest.mark.parametrize("parts", [DateParts(), DateParts(2024), DateParts(2024, 2), DateParts(2024, season="Spring")])
	def test_incomplete(self, parts):
		assert parts.to_date() is None

	def test_impossible_date(self):
		with pytest.raises(ValueError):
			DateParts(2023, 2, 29).to_date()


class TestCompleteDate:
	def test_to_date(self):
		date = ArticleDate.from_xml(
			'<ArticleDate DateType="Electronic"><Year>2024</Year><Month>01</Month><Day>5</Day></ArticleDate>'
		)

		assert date.to_parts() == DateParts(2024, 1, 5)
		assert date.to_date() == datetime.date(2024, 1, 5)

	def test_bad_day(self):
		date = ArticleDate.from_xml("<ArticleDate><Year>2024</Year><Month>1</Month><Day>x</Day></ArticleDate>")

		with pytest.raises(ValueError, match="Not a valid day"):
			date.to_date()


class TestPartialDate:
	@pytest.mark.parametrize(
		("xml", "parts"),
		[
			("<Year>1977</Year>", DateParts(1977)),
			("<Year>1979</Year><Month>Feb</Month>", DateParts(1979, 2)),
			("<Year>2024</Year><Month>Mar</Month><Day>1</Day>", DateParts(2024, 3, 1)),
			("<Year>1976</Year><Season>Summer</Season>", DateParts(1976, season="Summer")),
			("<MedlineDate>1975 Jan-Feb</MedlineDate>", DateParts(1975)),
			("<MedlineDate>Winter</MedlineDate>", DateParts()),
		],
	)
	def test_to_parts(self, xml, parts):
		assert PubDate.from_xml(f"<PubDate>{xml}</PubDate>").to_parts() == parts

	def test_to_date(self):
		assert PubDate.from_xml("<PubDate><Year>2024</Year><Month>3</Month><Day>1</Day></PubDate>").to_date() == datetime.date(2024, 3, 1)
		assert PubDate.from_xml("<PubDate><Year>2024</Year></PubDate>").to_date() is None

	def test_other_partial_dates(self):
		date = BeginningDate.from_xml("<BeginningDate><Year>2001</Year><Season>Fall</Season></BeginningDate>")

		assert date.to_parts() == DateParts(2001, season="Fall")


class TestDateTime:
	def test_with_time(self):
		date = PubMedPubDate.from_xml(
			'<PubMedPubDate PubStatus="entrez"><Year>2024</Year><Month>1</Month><Day>16</Day>'
			"<Hour>6</Hour><Minute>42</Minute><Second>7</Second></PubMedPubDate>"
		)

		assert date.to_datetime() == datetime.datetime(2024, 1, 16, 6, 42, 7)
		assert date.to_date() == datetime.date(2024, 1, 16)

	def test_without_time(self):
		date = PubMedPubDate.from_xml(
			'<PubMedPubDate PubStatus="pubmed"><Year>1979</Year><Month>2</Month><Day>1</Day><Hour>0</Hour></PubMedPubDate>'
		)

		assert date.to_datetime() == datetime.datetime(1979, 2, 1)
