import pytest

from ckg_dtd import (
	Attribute,
	AttributeDefault,
	AttributeDefaultKind,
	AttributeType,
	AttributeTypeKind,
)


class TestAttributeTypeKind:
	def test_values(self):
		assert AttributeTypeKind.CDATA.value == "CDATA"
		assert AttributeTypeKind.ID.value == "ID"
		assert AttributeTypeKind.IDREF.value == "IDREF"
		assert AttributeTypeKind.IDREFS.value == "IDREFS"
		assert AttributeTypeKind.ENTITY.value == "ENTITY"
		assert AttributeTypeKind.ENTITIES.value == "ENTITIES"
		assert AttributeTypeKind.NMTOKEN.value == "NMTOKEN"
		assert AttributeTypeKind.NMTOKENS.value == "NMTOKENS"
		assert AttributeTypeKind.NOTATION.value == "NOTATION"
		assert AttributeTypeKind.ENUMERATION.value == "ENUMERATION"


class TestAttributeType:
	@pytest.mark.parametrize(
		("factory", "kind"),
		[
			(AttributeType.cdata, AttributeTypeKind.CDATA),
			(AttributeType.id, AttributeTypeKind.ID),
			(AttributeType.idref, AttributeTypeKind.IDREF),
			(AttributeType.idrefs, AttributeTypeKind.IDREFS),
			(AttributeType.entity, AttributeTypeKind.ENTITY),
			(AttributeType.entities, AttributeTypeKind.ENTITIES),
			(AttributeType.nmtoken, AttributeTypeKind.NMTOKEN),
			(AttributeType.nmtokens, AttributeTypeKind.NMTOKENS),
		],
	)
	def test_simple_type_factories(self, factory, kind):
		attribute_type = factory()

		assert attribute_type.kind is kind
		assert attribute_type.values == ()
		assert not attribute_type.is_enumeration
		assert not attribute_type.is_notation
		assert not attribute_type.has_values

	@pytest.mark.parametrize(
		"kind",
		[
			AttributeTypeKind.CDATA,
			AttributeTypeKind.ID,
			AttributeTypeKind.IDREF,
			AttributeTypeKind.IDREFS,
			AttributeTypeKind.ENTITY,
			AttributeTypeKind.ENTITIES,
			AttributeTypeKind.NMTOKEN,
			AttributeTypeKind.NMTOKENS,
		],
	)
	def test_simple_type_direct_construction(self, kind):
		attribute_type = AttributeType(kind)

		assert attribute_type.kind is kind
		assert attribute_type.values == ()
		assert not attribute_type.is_enumeration
		assert not attribute_type.is_notation
		assert not attribute_type.has_values

	def test_notation(self):
		attribute_type = AttributeType.notation(
			("foo", "bar"),
		)

		assert attribute_type.kind is AttributeTypeKind.NOTATION
		assert attribute_type.values == ("foo", "bar")
		assert not attribute_type.is_enumeration
		assert attribute_type.is_notation
		assert attribute_type.has_values

	def test_enumeration(self):
		attribute_type = AttributeType.enumeration(
			("foo", "bar"),
		)

		assert attribute_type.kind is AttributeTypeKind.ENUMERATION
		assert attribute_type.values == ("foo", "bar")
		assert attribute_type.is_enumeration
		assert not attribute_type.is_notation
		assert attribute_type.has_values

	def test_allowed_values_preserve_order(self):
		attribute_type = AttributeType.enumeration(
			("first", "second", "third"),
		)

		assert attribute_type.values == (
			"first",
			"second",
			"third",
		)

	def test_notation_requires_values(self):
		with pytest.raises(
			ValueError,
			match="NOTATION attribute types require at least one value",
		):
			AttributeType.notation(())

	def test_enumeration_requires_values(self):
		with pytest.raises(
			ValueError,
			match="ENUMERATION attribute types require at least one value",
		):
			AttributeType.enumeration(())

	def test_notation_rejects_duplicate_values(self):
		with pytest.raises(
			ValueError,
			match="NOTATION attribute types cannot contain duplicate values",
		):
			AttributeType.notation(
				("foo", "foo"),
			)

	def test_enumeration_rejects_duplicate_values(self):
		with pytest.raises(
			ValueError,
			match="ENUMERATION attribute types cannot contain duplicate values",
		):
			AttributeType.enumeration(
				("foo", "foo"),
			)

	def test_notation_rejects_empty_values(self):
		with pytest.raises(
			ValueError,
			match="NOTATION attribute types cannot contain empty values",
		):
			AttributeType.notation(
				("foo", ""),
			)

	def test_enumeration_rejects_empty_values(self):
		with pytest.raises(
			ValueError,
			match="ENUMERATION attribute types cannot contain empty values",
		):
			AttributeType.enumeration(
				("foo", ""),
			)

	@pytest.mark.parametrize(
		"kind",
		[
			AttributeTypeKind.CDATA,
			AttributeTypeKind.ID,
			AttributeTypeKind.IDREF,
			AttributeTypeKind.IDREFS,
			AttributeTypeKind.ENTITY,
			AttributeTypeKind.ENTITIES,
			AttributeTypeKind.NMTOKEN,
			AttributeTypeKind.NMTOKENS,
		],
	)
	def test_simple_type_rejects_values(self, kind):
		with pytest.raises(
			ValueError,
			match=f"{kind.value} attribute types cannot have allowed values",
		):
			AttributeType(
				kind,
				("foo",),
			)

	def test_attribute_type_is_immutable(self):
		attribute_type = AttributeType.cdata()

		with pytest.raises(AttributeError):
			attribute_type.kind = AttributeTypeKind.ID

		with pytest.raises(AttributeError):
			attribute_type.values = ("foo",)

	def test_equal_types_are_equal(self):
		assert AttributeType.cdata() == AttributeType.cdata()

	def test_different_types_are_not_equal(self):
		assert AttributeType.cdata() != AttributeType.id()

	def test_different_values_are_not_equal(self):
		assert AttributeType.enumeration(("foo",)) != (
			AttributeType.enumeration(("bar",))
		)


class TestAttributeDefaultKind:
	def test_values(self):
		assert AttributeDefaultKind.REQUIRED.value == "#REQUIRED"
		assert AttributeDefaultKind.IMPLIED.value == "#IMPLIED"
		assert AttributeDefaultKind.VALUE.value == "value"
		assert AttributeDefaultKind.FIXED.value == "#FIXED"


class TestAttributeDefault:
	def test_required(self):
		default = AttributeDefault.required()

		assert default.kind is AttributeDefaultKind.REQUIRED
		assert default.value is None
		assert default.is_required
		assert not default.is_implied
		assert not default.is_fixed
		assert not default.has_value

	def test_implied(self):
		default = AttributeDefault.implied()

		assert default.kind is AttributeDefaultKind.IMPLIED
		assert default.value is None
		assert not default.is_required
		assert default.is_implied
		assert not default.is_fixed
		assert not default.has_value

	def test_value(self):
		default = AttributeDefault.with_value("default")

		assert default.kind is AttributeDefaultKind.VALUE
		assert default.value == "default"
		assert not default.is_required
		assert not default.is_implied
		assert not default.is_fixed
		assert default.has_value

	def test_fixed(self):
		default = AttributeDefault.fixed("fixed")

		assert default.kind is AttributeDefaultKind.FIXED
		assert default.value == "fixed"
		assert not default.is_required
		assert not default.is_implied
		assert default.is_fixed
		assert default.has_value

	def test_required_rejects_value(self):
		with pytest.raises(
			ValueError,
			match="#REQUIRED attributes cannot have a default value",
		):
			AttributeDefault(
				AttributeDefaultKind.REQUIRED,
				"value",
			)

	def test_implied_rejects_value(self):
		with pytest.raises(
			ValueError,
			match="#IMPLIED attributes cannot have a default value",
		):
			AttributeDefault(
				AttributeDefaultKind.IMPLIED,
				"value",
			)

	def test_value_requires_value(self):
		with pytest.raises(
			ValueError,
			match="value attributes require a default value",
		):
			AttributeDefault(AttributeDefaultKind.VALUE)

	def test_fixed_requires_value(self):
		with pytest.raises(
			ValueError,
			match="#FIXED attributes require a default value",
		):
			AttributeDefault(AttributeDefaultKind.FIXED)

	def test_value_accepts_empty_string(self):
		default = AttributeDefault.with_value("")

		assert default.kind is AttributeDefaultKind.VALUE
		assert default.value == ""
		assert not default.is_required
		assert not default.is_implied
		assert not default.is_fixed
		assert default.has_value

	def test_fixed_accepts_empty_string(self):
		default = AttributeDefault.fixed("")

		assert default.kind is AttributeDefaultKind.FIXED
		assert default.value == ""
		assert not default.is_required
		assert not default.is_implied
		assert default.is_fixed
		assert default.has_value

	def test_required_is_immutable(self):
		default = AttributeDefault.required()

		with pytest.raises(AttributeError):
			default.kind = AttributeDefaultKind.IMPLIED

		with pytest.raises(AttributeError):
			default.value = "changed"

	def test_implied_is_immutable(self):
		default = AttributeDefault.implied()

		with pytest.raises(AttributeError):
			default.kind = AttributeDefaultKind.REQUIRED

		with pytest.raises(AttributeError):
			default.value = "changed"

	def test_value_is_immutable(self):
		default = AttributeDefault.with_value("default")

		with pytest.raises(AttributeError):
			default.kind = AttributeDefaultKind.FIXED

		with pytest.raises(AttributeError):
			default.value = "changed"

	def test_fixed_is_immutable(self):
		default = AttributeDefault.fixed("fixed")

		with pytest.raises(AttributeError):
			default.kind = AttributeDefaultKind.VALUE

		with pytest.raises(AttributeError):
			default.value = "changed"

	@pytest.mark.parametrize(
		("first", "second"),
		[
			(
				AttributeDefault.required(),
				AttributeDefault.required(),
			),
			(
				AttributeDefault.implied(),
				AttributeDefault.implied(),
			),
			(
				AttributeDefault.with_value("foo"),
				AttributeDefault.with_value("foo"),
			),
			(
				AttributeDefault.fixed("foo"),
				AttributeDefault.fixed("foo"),
			),
		],
	)
	def test_equal_defaults_are_equal(self, first, second):
		assert first == second

	def test_different_kinds_are_not_equal(self):
		assert (
			AttributeDefault.required()
			!= AttributeDefault.implied()
		)

	def test_different_values_are_not_equal(self):
		assert (
			AttributeDefault.with_value("foo")
			!= AttributeDefault.with_value("bar")
		)


class TestAttribute:
	def test_creates_attribute(self):
		attribute_type = AttributeType.cdata()
		default = AttributeDefault.required()

		attribute = Attribute(
			name="id",
			type=attribute_type,
			default=default,
		)

		assert attribute.name == "id"
		assert attribute.type == attribute_type
		assert attribute.default == default

	def test_empty_name_raises(self):
		with pytest.raises(
			ValueError,
			match="Attribute name cannot be empty",
		):
			Attribute(
				name="",
				type=AttributeType.cdata(),
				default=AttributeDefault.required(),
			)

	@pytest.mark.parametrize(
		"name",
		[
			"id",
			"xml:id",
			"foo-bar",
			"_private",
			"attribute123",
		],
	)
	def test_non_empty_names_are_accepted(self, name):
		attribute = Attribute(
			name=name,
			type=AttributeType.cdata(),
			default=AttributeDefault.implied(),
		)

		assert attribute.name == name

	def test_attribute_is_immutable(self):
		attribute = Attribute(
			name="id",
			type=AttributeType.cdata(),
			default=AttributeDefault.required(),
		)

		with pytest.raises(AttributeError):
			attribute.name = "changed"

		with pytest.raises(AttributeError):
			attribute.type = AttributeType.id()

		with pytest.raises(AttributeError):
			attribute.default = AttributeDefault.implied()

	def test_equal_attributes_are_equal(self):
		attribute_type = AttributeType.cdata()
		default = AttributeDefault.required()

		first = Attribute(
			name="id",
			type=attribute_type,
			default=default,
		)

		second = Attribute(
			name="id",
			type=attribute_type,
			default=default,
		)

		assert first == second

	def test_different_names_are_not_equal(self):
		attribute_type = AttributeType.cdata()
		default = AttributeDefault.required()

		first = Attribute(
			name="id",
			type=attribute_type,
			default=default,
		)

		second = Attribute(
			name="name",
			type=attribute_type,
			default=default,
		)

		assert first != second

	def test_different_types_are_not_equal(self):
		default = AttributeDefault.required()

		first = Attribute(
			name="id",
			type=AttributeType.cdata(),
			default=default,
		)

		second = Attribute(
			name="id",
			type=AttributeType.id(),
			default=default,
		)

		assert first != second

	def test_different_defaults_are_not_equal(self):
		attribute_type = AttributeType.cdata()

		first = Attribute(
			name="id",
			type=attribute_type,
			default=AttributeDefault.required(),
		)

		second = Attribute(
			name="id",
			type=attribute_type,
			default=AttributeDefault.implied(),
		)

		assert first != second

