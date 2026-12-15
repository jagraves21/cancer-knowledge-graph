"""The fixtures themselves must be valid against the committed DTD."""

from pathlib import Path

import pytest
from lxml import etree


FIXTURES = Path(__file__).parent / "fixtures"
BASELINE = FIXTURES / "baseline_articles.xml"
MODERN = FIXTURES / "modern_article.xml"
UPDATE = FIXTURES / "update_file.xml"

DTD_PATH = Path(__file__).parents[2] / "dtd" / "pubmed_250101.dtd"

# The DTD loads MathML from a module we do not ship, so MathML elements
# are unknown to the validator. Those are the only errors allowed.
MATHML_ELEMENTS = {"math", "mi"}


@pytest.fixture(scope="module")
def dtd():
	with DTD_PATH.open("rb") as handle:
		return etree.DTD(handle)


@pytest.mark.parametrize("path", [BASELINE, UPDATE])
def test_valid(dtd, path):
	assert dtd.validate(etree.parse(path)), dtd.error_log


def test_modern_valid_apart_from_mathml(dtd):
	dtd.validate(etree.parse(MODERN))

	errors = [
		error
		for error in dtd.error_log
		if not any(f"element {name}" in error.message for name in MATHML_ELEMENTS)
	]

	assert errors == []
