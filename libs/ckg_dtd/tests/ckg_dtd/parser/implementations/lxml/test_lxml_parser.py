from pathlib import Path

import pytest

from ckg_dtd import (
	AnyContent,
	AttributeDefaultKind,
	AttributeType,
	AttributeTypeKind,
	Choice,
	DTDParseError,
	ElementReference,
	EmptyContent,
	MixedContent,
	Occurrence,
	OccurrenceKind,
	Sequence,
	LxmlParser,
)


FIXTURES = Path(__file__).parents[3] / "fixtures"


@pytest.fixture
def parser() -> LxmlParser:
	return LxmlParser()


def fixture_path(name: str) -> Path:
	return FIXTURES / name


class TestLxmlParser:

	def test_identifier(self, parser):
		assert parser.identifier == "lxml"


class TestLxmlParserString:

	def test_parse_string_returns_dtd(self, parser):
		dtd = parser.parse_string(
			"""
			<!ELEMENT root (child)>
			<!ELEMENT child EMPTY>
			"""
		)

		assert len(dtd) == 2
		assert dtd.element_names == ("root", "child")

	def test_parse_string_parses_elements(self, parser):
		dtd = parser.parse_string(
			"""
			<!ELEMENT root (child)>
			<!ELEMENT child EMPTY>
			"""
		)

		assert "root" in dtd
		assert "child" in dtd

		assert dtd["root"].name == "root"
		assert dtd["child"].name == "child"

	def test_parse_string_preserves_declaration_order(self, parser):
		dtd = parser.parse_string(
			"""
			<!ELEMENT first EMPTY>
			<!ELEMENT second EMPTY>
			<!ELEMENT third EMPTY>
			"""
		)

		assert dtd.element_names == (
			"first",
			"second",
			"third",
		)

	def test_parse_string_rejects_malformed_dtd(self, parser):
		with pytest.raises(DTDParseError):
			parser.parse_string(
				"""
				<!ELEMENT root (child>
				<!ELEMENT child EMPTY>
				"""
			)


class TestLxmlParserFile:

	def test_parse_file_accepts_path(self, parser):
		dtd = parser.parse_file(
			fixture_path("basic.dtd")
		)

		assert dtd.element_names == ("root", "child")

	def test_parse_file_accepts_string_path(self, parser):
		dtd = parser.parse_file(
			str(fixture_path("basic.dtd"))
		)

		assert dtd.element_names == ("root", "child")

	def test_parse_file_parses_elements(self, parser):
		dtd = parser.parse_file(
			fixture_path("elements.dtd")
		)

		assert dtd.element_names == (
			"root",
			"header",
			"body",
			"footer",
		)

	def test_parse_file_empty_fixture(self):
		dtd = LxmlParser().parse_file(FIXTURES / "empty.dtd")

		assert dtd.element_names == ()
		assert len(dtd) == 0

	def test_parse_file_rejects_invalid_attribute_dtd(self):
		with pytest.raises(DTDParseError):
			LxmlParser().parse_file(
				FIXTURES / "invalid_attribute.dtd"
			)

	def test_parse_file_rejects_malformed_dtd(self, parser):
		with pytest.raises(DTDParseError):
			parser.parse_file(
				fixture_path("malformed.dtd")
			)

	def test_parse_file_rejects_missing_file(self, parser, tmp_path):
		path = tmp_path / "missing.dtd"

		with pytest.raises(FileNotFoundError):
			parser.parse_file(path)


class TestLxmlParserElements:

	def test_parses_element_declarations(self, parser):
		dtd = parser.parse_file(
			fixture_path("elements.dtd")
		)

		assert {
			element.name
			for element in dtd.elements
		} == {
			"root",
			"header",
			"body",
			"footer",
		}

	def test_marks_elements_as_declared(self, parser):
		dtd = parser.parse_file(
			fixture_path("elements.dtd")
		)

		assert all(
			element.is_declared
			for element in dtd.elements
		)

	def test_preserves_element_names(self, parser):
		dtd = parser.parse_file(
			fixture_path("basic.dtd")
		)

		assert dtd["root"].name == "root"
		assert dtd["child"].name == "child"

	def test_element_belongs_to_parsed_dtd(self, parser):
		dtd = parser.parse_file(
			fixture_path("basic.dtd")
		)

		assert dtd["root"].dtd is dtd
		assert dtd["child"].dtd is dtd


class TestLxmlParserElementReferences:

	def test_resolves_forward_references(self, parser):
		dtd = parser.parse_file(
			fixture_path("forward_references.dtd")
		)

		assert dtd.element_names == (
			"root",
			"parent",
			"child",
			"leaf",
		)

		assert dtd["root"].child("parent") is dtd["parent"]
		assert dtd["parent"].child("child") is dtd["child"]
		assert dtd["child"].child("leaf") is dtd["leaf"]

	def test_preserves_canonical_element_identity(self, parser):
		dtd = parser.parse_file(
			fixture_path("parent_child_relationships.dtd")
		)

		root = dtd["root"]
		one = dtd["one"]
		two = dtd["two"]
		three = dtd["three"]
		four = dtd["four"]

		assert root.child("one") is one
		assert root.child("two") is two
		assert one.child("three") is three
		assert two.child("three") is three
		assert two.child("four") is four

	def test_references_use_model_elements(self, parser):
		dtd = parser.parse_file(
			fixture_path("forward_references.dtd")
		)

		assert dtd["root"].child("parent") is dtd["parent"]
		assert dtd["parent"].child("child") is dtd["child"]
		assert dtd["child"].child("leaf") is dtd["leaf"]

	def test_populates_parent_relationships(self, parser):
		dtd = parser.parse_file(
			fixture_path("parent_child_relationships.dtd")
		)

		assert dtd["one"].parent("root") is dtd["root"]
		assert dtd["two"].parent("root") is dtd["root"]

		assert dtd["three"].parents == (
			dtd["one"],
			dtd["two"],
		)

		assert dtd["four"].parent("two") is dtd["two"]


class TestLxmlParserContent:

	def test_parses_empty_content(self, parser):
		dtd = parser.parse_file(
			fixture_path("content_models.dtd")
		)

		assert isinstance(
			dtd["empty"].content_model,
			EmptyContent,
		)

	def test_parses_any_content(self, parser):
		dtd = parser.parse_file(
			fixture_path("content_models.dtd")
		)

		assert isinstance(
			dtd["anything"].content_model,
			AnyContent,
		)

	def test_parses_pcdata_content(self, parser):
		dtd = parser.parse_file(
			fixture_path("content_models.dtd")
		)

		content = dtd["text"].content_model

		assert isinstance(content, MixedContent)
		assert content.elements == ()

	def test_parses_sequence(self, parser):
		dtd = parser.parse_file(
			fixture_path("content_models.dtd")
		)

		content = dtd["sequence"].content_model

		assert isinstance(content, Sequence)
		assert content.terms == (
			ElementReference("first"),
			Sequence(
				(
					ElementReference("second"),
					ElementReference("third"),
				)
			),
		)

	def test_parses_choice(self, parser):
		dtd = parser.parse_file(
			fixture_path("content_models.dtd")
		)

		content = dtd["choice"].content_model

		assert isinstance(content, Choice)
		assert content.terms == (
			ElementReference("first"),
			Choice(
				(
					ElementReference("second"),
					ElementReference("third"),
				)
			),
		)

	def test_parses_mixed_content(self, parser):
		dtd = parser.parse_file(
			fixture_path("mixed_content.dtd")
		)

		content = dtd["paragraph"].content_model

		assert isinstance(content, MixedContent)
		assert content.elements == (
			ElementReference("emphasis"),
			ElementReference("strong"),
		)

	def test_parses_optional_occurrence(self, parser):
		dtd = parser.parse_file(
			fixture_path("occurrences.dtd")
		)

		content = dtd["zero_or_one"].content_model

		assert isinstance(content, Occurrence)
		assert content.kind is OccurrenceKind.OPTIONAL
		assert content.term == ElementReference("item")

	def test_parses_zero_or_more_occurrence(self, parser):
		dtd = parser.parse_file(
			fixture_path("occurrences.dtd")
		)

		content = dtd["zero_or_more"].content_model

		assert isinstance(content, Occurrence)
		assert content.kind is OccurrenceKind.ZERO_OR_MORE
		assert content.term == ElementReference("item")

	def test_parses_one_or_more_occurrence(self, parser):
		dtd = parser.parse_file(
			fixture_path("occurrences.dtd")
		)

		content = dtd["one_or_more"].content_model

		assert isinstance(content, Occurrence)
		assert content.kind is OccurrenceKind.ONE_OR_MORE
		assert content.term == ElementReference("item")

	def test_parses_nested_content_models(self, parser):
		dtd = parser.parse_file(
			fixture_path("nested_content_models.dtd")
		)

		content = dtd["root"].content_model

		assert isinstance(content, Choice)
		assert len(content.terms) == 2

		left, right = content.terms

		assert isinstance(left, Sequence)
		assert left.terms == (
			ElementReference("header"),
			ElementReference("body"),
		)

		assert isinstance(right, Sequence)
		assert right.terms == (
			ElementReference("summary"),
			ElementReference("body"),
		)

	def test_parses_nested_occurrence_content(self, parser):
		dtd = parser.parse_file(
			fixture_path("nested_content_models.dtd")
		)

		content = dtd["body"].content_model

		assert isinstance(content, Occurrence)
		assert content.kind is OccurrenceKind.ONE_OR_MORE
		assert isinstance(content.term, Choice)
		assert content.term.terms == (
			ElementReference("paragraph"),
			ElementReference("section"),
		)


class TestLxmlParserAttributes:

	def test_parses_attributes(self, parser):
		dtd = parser.parse_file(
			fixture_path("attributes.dtd")
		)

		item = dtd["item"]

		assert {
			attribute.name
			for attribute in item.attributes
		} == {
			"id",
			"name",
			"status",
			"kind",
			"version",
		}

	def test_parses_cdata_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["text"]

		assert attribute.type == AttributeType.cdata()

	def test_parses_id_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["identifier"]

		assert attribute.type == AttributeType.id()

	def test_parses_idref_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["reference"]

		assert attribute.type == AttributeType.idref()

	def test_parses_idrefs_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["references"]

		assert attribute.type == AttributeType.idrefs()

	def test_parses_entity_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["entity"]

		assert attribute.type == AttributeType.entity()

	def test_parses_entities_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["entities"]

		assert attribute.type == AttributeType.entities()

	def test_parses_nmtoken_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["token"]

		assert attribute.type == AttributeType.nmtoken()

	def test_parses_nmtokens_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_types.dtd")
		)

		attribute = dtd["item"]["tokens"]

		assert attribute.type == AttributeType.nmtokens()

	def test_parses_enumeration_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_enumerations.dtd")
		)

		attribute = dtd["item"]["status"]

		assert attribute.type.kind is AttributeTypeKind.ENUMERATION
		assert attribute.type.values == (
			"new",
			"active",
			"archived",
		)

	def test_parses_notation_attribute(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_notations.dtd")
		)

		attribute = dtd["image"]["format"]

		assert attribute.type.kind is AttributeTypeKind.NOTATION
		assert attribute.type.values == (
			"gif",
			"jpeg",
		)


class TestLxmlParserAttributeDefaults:

	def test_parses_required_default(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_defaults.dtd")
		)

		attribute = dtd["item"]["required"]

		assert attribute.default.kind is AttributeDefaultKind.REQUIRED
		assert attribute.default.value is None

	def test_parses_implied_default(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_defaults.dtd")
		)

		attribute = dtd["item"]["implied"]

		assert attribute.default.kind is AttributeDefaultKind.IMPLIED
		assert attribute.default.value is None

	def test_parses_value_default(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_defaults.dtd")
		)

		attribute = dtd["item"]["defaulted"]

		assert attribute.default.kind is AttributeDefaultKind.VALUE
		assert attribute.default.value == "default value"

	def test_parses_fixed_default(self, parser):
		dtd = parser.parse_file(
			fixture_path("attribute_defaults.dtd")
		)

		attribute = dtd["item"]["fixed"]

		assert attribute.default.kind is AttributeDefaultKind.FIXED
		assert attribute.default.value == "fixed value"


class TestLxmlParserPubmed:

	def test_pubmed_dtd_parses(self, parser):
		dtd = parser.parse_file(
			fixture_path("pubmed_250101.dtd")
		)

		assert len(dtd.declared_elements) > 0

	def test_pubmed_elements_have_canonical_identity(self, parser):
		dtd = parser.parse_file(
			fixture_path("pubmed_250101.dtd")
		)

		for element in dtd.elements:
			assert element.dtd is dtd
			assert dtd[element.name] is element

	def test_pubmed_element_relationships_are_consistent(self, parser):
		dtd = parser.parse_file(
			fixture_path("pubmed_250101.dtd")
		)

		for element in dtd.elements:
			for child in element.children:
				assert child in dtd.elements
				assert element in child.parents

			for parent in element.parents:
				assert parent in dtd.elements
				assert element in parent.children

	def test_pubmed_declared_elements_are_not_unresolved(self, parser):
		dtd = parser.parse_file(
			fixture_path("pubmed_250101.dtd")
		)

		assert all(
			element.is_declared
			for element in dtd.declared_elements
		)

