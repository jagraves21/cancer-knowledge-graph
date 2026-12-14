import pytest

from ckg_dtd import (
	AnyContent,
	AttributeDefault,
	AttributeType,
	Choice,
	DTDParseError,
	ElementReference,
	EmptyContent,
	LxmlParser,
	MixedContent,
	Occurrence,
	Sequence,
)


A, B, C = ElementReference("A"), ElementReference("B"), ElementReference("C")


def test_identifier():
	assert LxmlParser().identifier == "lxml"


@pytest.mark.parametrize(
	"declaration, expected",
	[
		("EMPTY", EmptyContent()),
		("ANY", AnyContent()),
		("(#PCDATA)", MixedContent(())),
		("(#PCDATA | A | B)*", MixedContent.from_names(("A", "B"))),
		("(A)", A),
		("(A, B, C)", Sequence((A, B, C))),
		("(A | B | C)", Choice((A, B, C))),
		("(A?, B*, C+)", Sequence((Occurrence.optional(A), Occurrence.zero_or_more(B), Occurrence.one_or_more(C)))),
		("((A | B)+, C)", Sequence((Occurrence.one_or_more(Choice((A, B))), C))),
		("((A, B) | C)*", Occurrence.zero_or_more(Choice((Sequence((A, B)), C)))),
	],
)
def test_content_models(parse, declaration, expected):
	dtd = parse(f"<!ELEMENT R {declaration}>")

	assert dtd["R"].content_model == expected


@pytest.mark.parametrize(
	"declaration, attribute_type, default",
	[
		("CDATA #REQUIRED", AttributeType.cdata(), AttributeDefault.required()),
		("ID #IMPLIED", AttributeType.id(), AttributeDefault.implied()),
		("NMTOKENS #IMPLIED", AttributeType.nmtokens(), AttributeDefault.implied()),
		('(Y | N) "N"', AttributeType.enumeration(("Y", "N")), AttributeDefault.with_value("N")),
		('CDATA #FIXED "1"', AttributeType.cdata(), AttributeDefault.fixed("1")),
	],
)
def test_attributes(parse, declaration, attribute_type, default):
	dtd = parse(f"<!ELEMENT R EMPTY><!ATTLIST R a {declaration}>")
	attribute = dtd["R"]["a"]

	assert attribute.type == attribute_type
	assert attribute.default == default


def test_parameter_entities_are_expanded(parse):
	dtd = parse(
		'<!ENTITY % yn "(Y | N)">'
		"<!ELEMENT R (A)>"
		"<!ELEMENT A (#PCDATA)>"
		'<!ATTLIST A Major %yn; "N">'
	)

	assert dtd["A"]["Major"].type == AttributeType.enumeration(("Y", "N"))


def test_forward_references_resolve(parse):
	dtd = parse("<!ELEMENT R (A)><!ELEMENT A EMPTY>")

	assert dtd["A"].is_declared
	assert dtd["A"].parents == (dtd["R"],)


def test_malformed_source_raises_parse_error(parse):
	with pytest.raises(DTDParseError):
		parse("<!ELEMENT R (A,>")


def test_parse_file(tmp_path):
	path = tmp_path / "x.dtd"
	path.write_text("<!ELEMENT R EMPTY>")

	assert LxmlParser().parse_file(path)["R"].content_model == EmptyContent()


def test_parse_missing_file(tmp_path):
	with pytest.raises(FileNotFoundError):
		LxmlParser().parse_file(tmp_path / "missing.dtd")


def test_pubmed_dtd(pubmed_dtd):
	article = pubmed_dtd["PubmedArticle"]

	assert [child.name for child in article.children] == ["MedlineCitation", "PubmedData"]
	# MathML lives in an external module that is not bundled with the
	# DTD, so <mml:math> is referenced but never declared.
	assert [element.name for element in pubmed_dtd.unresolved_elements] == ["math"]
	assert len(pubmed_dtd.declared_elements) > 100
