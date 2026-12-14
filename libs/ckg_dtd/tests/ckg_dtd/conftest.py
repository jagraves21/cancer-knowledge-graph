from pathlib import Path

import pytest

from ckg_dtd import LxmlParser


FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def parse():
	"""Parse DTD source text with the lxml parser."""

	parser = LxmlParser()

	return parser.parse_string


@pytest.fixture(scope="session")
def pubmed_dtd():
	"""The PubMed 2025 DTD, parsed once per test session."""

	return LxmlParser().parse_file(FIXTURES / "pubmed_250101.dtd")
