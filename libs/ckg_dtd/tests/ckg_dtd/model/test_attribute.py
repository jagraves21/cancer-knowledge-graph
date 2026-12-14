import pytest

from ckg_dtd import (
	Attribute,
	AttributeDefault,
	AttributeDefaultKind,
	AttributeType,
	AttributeTypeKind,
)


@pytest.mark.parametrize(
	"attribute_type, text",
	[
		(AttributeType.cdata(), "CDATA"),
		(AttributeType.id(), "ID"),
		(AttributeType.nmtokens(), "NMTOKENS"),
		(AttributeType.enumeration(("Y", "N")), "(Y | N)"),
		(AttributeType.notation(("gif", "png")), "NOTATION (gif | png)"),
	],
)
def test_type_syntax(attribute_type, text):
	assert str(attribute_type) == text


@pytest.mark.parametrize(
	"build",
	[
		lambda: AttributeType(AttributeTypeKind.ENUMERATION),
		lambda: AttributeType.enumeration(("Y", "Y")),
		lambda: AttributeType.enumeration(("Y", "")),
		lambda: AttributeType(AttributeTypeKind.CDATA, ("x",)),
	],
)
def test_invalid_types_are_rejected(build):
	with pytest.raises(ValueError):
		build()


@pytest.mark.parametrize(
	"default, text, required, value",
	[
		(AttributeDefault.required(), "#REQUIRED", True, None),
		(AttributeDefault.implied(), "#IMPLIED", False, None),
		(AttributeDefault.with_value("Y"), '"Y"', False, "Y"),
		(AttributeDefault.fixed("1"), '#FIXED "1"', False, "1"),
	],
)
def test_defaults(default, text, required, value):
	assert str(default) == text
	assert default.is_required is required
	assert default.value == value


@pytest.mark.parametrize(
	"build",
	[
		lambda: AttributeDefault(AttributeDefaultKind.REQUIRED, "x"),
		lambda: AttributeDefault(AttributeDefaultKind.FIXED),
	],
)
def test_invalid_defaults_are_rejected(build):
	with pytest.raises(ValueError):
		build()


def test_attribute_syntax():
	attribute = Attribute(
		"MajorTopicYN",
		AttributeType.enumeration(("Y", "N")),
		AttributeDefault.with_value("N"),
	)

	assert str(attribute) == 'MajorTopicYN (Y | N) "N"'


def test_attribute_needs_a_name():
	with pytest.raises(ValueError):
		Attribute("", AttributeType.cdata(), AttributeDefault.implied())
