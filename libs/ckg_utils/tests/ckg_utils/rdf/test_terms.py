from datetime import date, datetime, timezone

import pytest

from ckg_utils.rdf import IRI, RDF, Literal, Namespace, escape_string, literal, xsd


def test_iri():
	assert IRI("https://pubmed.ncbi.nlm.nih.gov/1").n3() == "<https://pubmed.ncbi.nlm.nih.gov/1>"
	assert str(IRI("urn:x")) == "urn:x"


@pytest.mark.parametrize("value", ["", "has space", "a<b", 'a"b', "a{b}", "a|b", "a^b", "a`b", "a\\b", "a\nb"])
def test_iri_rejects_forbidden_characters(value):
	with pytest.raises(ValueError):
		IRI(value)


def test_escape_string():
	assert escape_string('a "b" \\ c\nd\re\tf\x01\x7f é') == 'a \\"b\\" \\\\ c\\nd\\re\\tf\\u0001\\u007F é'


def test_plain_language_and_typed_literals():
	assert Literal("x").n3() == '"x"'
	assert Literal("chat", language="fr").n3() == '"chat"@fr'
	assert Literal("2024", xsd("gYear")).n3() == '"2024"^^<http://www.w3.org/2001/XMLSchema#gYear>'
	assert Literal("x", xsd("string")).n3() == '"x"'


def test_literal_checks():
	with pytest.raises(ValueError):
		Literal("x", xsd("string"), "en")

	with pytest.raises(ValueError):
		Literal("x", language="not a tag")

	with pytest.raises(TypeError):
		Literal(3)


def test_literal_conversions():
	assert literal(True) == Literal("true", xsd("boolean"))
	assert literal(False) == Literal("false", xsd("boolean"))
	assert literal(42) == Literal("42", xsd("integer"))
	assert literal(1.5) == Literal("1.5", xsd("double"))
	assert literal(float("inf")) == Literal("INF", xsd("double"))
	assert literal(date(2024, 3, 1)) == Literal("2024-03-01", xsd("date"))
	assert literal(datetime(2024, 1, 16, 6, 42, 7)) == Literal("2024-01-16T06:42:07", xsd("dateTime"))
	assert literal(datetime(2024, 1, 16, tzinfo=timezone.utc)).value == "2024-01-16T00:00:00+00:00"
	assert literal("x") == Literal("x")
	assert literal(2024, "gYear") == Literal("2024", xsd("gYear"))

	with pytest.raises(TypeError):
		literal(object())


def test_namespace():
	ns = Namespace("http://example.org/")

	assert ns.title == IRI("http://example.org/title")
	assert ns["has-dash"] == IRI("http://example.org/has-dash")
	assert RDF.type == IRI("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
