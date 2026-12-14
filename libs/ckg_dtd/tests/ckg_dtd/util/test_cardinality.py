import pytest

from ckg_dtd import element_cardinalities
from ckg_dtd.util.cardinality import combine_cardinalities


SYMBOLS = ("1", "?", "+", "*")

# Every combination, written out so the table itself is the spec.
COMBINATIONS = {
	("1", "1"): "1", ("1", "?"): "?", ("1", "+"): "+", ("1", "*"): "*",
	("?", "1"): "?", ("?", "?"): "?", ("?", "+"): "*", ("?", "*"): "*",
	("+", "1"): "+", ("+", "?"): "*", ("+", "+"): "+", ("+", "*"): "*",
	("*", "1"): "*", ("*", "?"): "*", ("*", "+"): "*", ("*", "*"): "*",
}


@pytest.mark.parametrize("outer, inner", list(COMBINATIONS))
def test_combine_cardinalities(outer, inner):
	assert combine_cardinalities(outer, inner) == COMBINATIONS[(outer, inner)]


@pytest.mark.parametrize("value", SYMBOLS)
def test_one_is_the_identity(value):
	assert combine_cardinalities("1", value) == value
	assert combine_cardinalities(value, "1") == value


def cardinalities(parse, content):
	source = f"<!ELEMENT R {content}>" + "".join(
		f"<!ELEMENT {name} (#PCDATA)>" for name in ("A", "B", "C", "D")
	)
	dtd = parse(source)

	return [
		(element.name, cardinality)
		for element, cardinality in element_cardinalities(dtd, dtd["R"].content_model)
	]


@pytest.mark.parametrize(
	"content, expected",
	[
		("(A, B, C)", [("A", "1"), ("B", "1"), ("C", "1")]),
		("(A?, B*, C+)", [("A", "?"), ("B", "*"), ("C", "+")]),
		("(A | B)", [("A", "?"), ("B", "?")]),
		("((A | B)+, C)", [("A", "*"), ("B", "*"), ("C", "1")]),
		("((A+)?, B)", [("A", "*"), ("B", "1")]),
		("((A?)+, B)", [("A", "*"), ("B", "1")]),
		("((A, B?)+)", [("A", "+"), ("B", "*")]),
		("((A+ | B?)*)", [("A", "*"), ("B", "*")]),
		("(((A | B)+ | C)*)", [("A", "*"), ("B", "*"), ("C", "*")]),
		("((A), B)", [("A", "1"), ("B", "1")]),
		("((A, B*) | B+)", [("A", "?"), ("B", "*"), ("B", "*")]),
		("(#PCDATA | A | B)*", [("A", "*"), ("B", "*")]),
		("(#PCDATA)", []),
		("EMPTY", []),
		("ANY", []),
	],
)
def test_element_cardinalities(parse, content, expected):
	assert cardinalities(parse, content) == expected


def test_pubmed_article_set(pubmed_dtd):
	# ((PubmedArticle | PubmedBookArticle)+, DeleteCitation?): a file may
	# hold only book articles, so neither article kind is required.
	result = element_cardinalities(pubmed_dtd, pubmed_dtd["PubmedArticleSet"].content_model)

	assert [(element.name, cardinality) for element, cardinality in result] == [
		("PubmedArticle", "*"),
		("PubmedBookArticle", "*"),
		("DeleteCitation", "?"),
	]
