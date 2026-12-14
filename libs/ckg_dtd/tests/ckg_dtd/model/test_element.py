import pytest

from ckg_dtd import (
	AnyContent,
	Attribute,
	AttributeDefault,
	AttributeType,
	Choice,
	Element,
	ElementReference,
	EmptyContent,
	Sequence,
	AttributeNotFoundError,
	ElementNotFoundError,
)


def make_attribute(
	name="id",
):
	return Attribute(
		name=name,
		type=AttributeType.cdata(),
		default=AttributeDefault.required(),
	)


class TestElement:
	def test_creates_element(self):
		element = Element("article")

		assert element.name == "article"
		assert element.dtd is None
		assert not element.is_declared
		assert element.content_model is None
		assert element.attributes == ()
		assert element.parents == ()
		assert element.children == ()

	def test_empty_name_raises(self):
		with pytest.raises(ValueError):
			Element("")

	def test_element_is_not_equal_by_value(self):
		first = Element("article")
		second = Element("article")

		assert first is not second
		assert first != second

	def test_element_is_hashable(self):
		element = Element("article")

		assert hash(element) == hash(element)

	def test_element_can_be_used_in_a_set(self):
		element = Element("article")

		assert {element} == {element}

	def test_dtd_defaults_to_none(self):
		element = Element("article")

		assert element.dtd is None

	def test_is_declared_defaults_to_false(self):
		element = Element("article")

		assert not element.is_declared

	def test_content_model_defaults_to_none(self):
		element = Element("article")

		assert element.content_model is None


class TestElementAttributes:
	def test_attributes_are_empty_initially(self):
		element = Element("article")

		assert element.attributes == ()

	def test_add_attribute(self):
		element = Element("article")
		attribute = make_attribute()

		element._add_attribute(attribute)

		assert element.attributes == (attribute,)

	def test_attributes_preserve_declaration_order(self):
		element = Element("article")

		first = make_attribute("id")
		second = make_attribute("class")
		third = make_attribute("lang")

		element._add_attribute(first)
		element._add_attribute(second)
		element._add_attribute(third)

		assert element.attributes == (
			first,
			second,
			third,
		)

	def test_attribute(self):
		element = Element("article")
		attribute = make_attribute("id")

		element._add_attribute(attribute)

		assert element.attribute("id") is attribute

	def test_missing_attribute_raises_attribute_not_found_error(self):
		element = Element("article")

		with pytest.raises(AttributeNotFoundError):
			element.attribute("missing")

	def test_getitem_returns_attribute(self):
		element = Element("article")
		attribute = make_attribute("id")

		element._add_attribute(attribute)

		assert element["id"] is attribute

	def test_getitem_missing_attribute_raises_attribute_not_found_error(self):
		element = Element("article")

		with pytest.raises(AttributeNotFoundError):
			element["missing"]

	def test_has_attribute(self):
		element = Element("article")
		attribute = make_attribute("id")

		element._add_attribute(attribute)

		assert element._has_attribute("id")
		assert not element._has_attribute("missing")

	def test_attributes_are_read_only_view(self):
		element = Element("article")
		attribute = make_attribute("id")

		element._add_attribute(attribute)

		attributes = element.attributes

		assert isinstance(attributes, tuple)

	def test_attributes_cannot_be_modified_through_public_property(self):
		element = Element("article")
		attribute = make_attribute("id")

		element._add_attribute(attribute)

		attributes = element.attributes

		with pytest.raises(AttributeError):
			attributes.append(attribute)

	def test_add_attribute_replaces_existing_private_mapping_entry(self):
		element = Element("article")

		first = make_attribute("id")
		second = make_attribute("id")

		element._add_attribute(first)
		element._add_attribute(second)

		assert element.attribute("id") is second
		assert element["id"] is second
		assert element.attributes == (second,)


class TestElementDeclaration:
	def test_declare_marks_element_as_declared(self):
		element = Element("article")

		element._declare(EmptyContent())

		assert element.is_declared

	def test_declare_sets_content_model(self):
		element = Element("article")
		content_model = EmptyContent()

		element._declare(content_model)

		assert element.content_model is content_model

	def test_declare_allows_none_content_model(self):
		element = Element("article")

		element._declare(None)

		assert element.is_declared
		assert element.content_model is None

	def test_set_content_model(self):
		element = Element("article")
		content_model = AnyContent()

		element._set_content_model(content_model)

		assert element.content_model is content_model

	def test_set_content_model_replaces_existing_model(self):
		element = Element("article")

		first = EmptyContent()
		second = AnyContent()

		element._set_content_model(first)
		element._set_content_model(second)

		assert element.content_model is second


class TestElementRelationships:
	def test_parents_are_empty_initially(self):
		element = Element("article")

		assert element.parents == ()

	def test_children_are_empty_initially(self):
		element = Element("article")

		assert element.children == ()

	def test_add_parent(self):
		parent = Element("document")
		child = Element("article")

		child._add_parent(parent)

		assert child.parents == (parent,)

	def test_add_child(self):
		parent = Element("document")
		child = Element("article")

		parent._add_child(child)

		assert parent.children == (child,)

	def test_parent_returns_parent_by_name(self):
		parent = Element("document")
		child = Element("article")

		child._add_parent(parent)

		assert child.parent("document") is parent

	def test_missing_parent_raises_element_not_found_error(self):
		child = Element("article")

		with pytest.raises(ElementNotFoundError):
			child.parent("document")

	def test_child_returns_child_by_name(self):
		parent = Element("document")
		child = Element("article")

		parent._add_child(child)

		assert parent.child("article") is child

	def test_missing_child_raises_element_not_found_error(self):
		parent = Element("document")

		with pytest.raises(ElementNotFoundError):
			parent.child("article")

	def test_parent_lookup_only_matches_name(self):
		first = Element("document")
		second = Element("section")
		child = Element("article")

		child._add_parent(first)
		child._add_parent(second)

		assert child.parent("document") is first
		assert child.parent("section") is second

	def test_child_lookup_only_matches_name(self):
		parent = Element("document")
		first = Element("article")
		second = Element("section")

		parent._add_child(first)
		parent._add_child(second)

		assert parent.child("article") is first
		assert parent.child("section") is second

	def test_add_parent_with_same_name_keeps_existing_parent(self):
		child = Element("article")
		first = Element("document")
		second = Element("document")

		child._add_parent(first)
		child._add_parent(second)

		assert child.parent("document") is first
		assert child.parents == (first,)

	def test_add_child_with_same_name_keeps_existing_child(self):
		parent = Element("document")
		first = Element("article")
		second = Element("article")

		parent._add_child(first)
		parent._add_child(second)

		assert parent.child("article") is first
		assert parent.children == (first,)

	def test_parents_preserve_insertion_order(self):
		child = Element("article")
		first = Element("document")
		second = Element("section")
		third = Element("body")

		child._add_parent(first)
		child._add_parent(second)
		child._add_parent(third)

		assert child.parents == (
			first,
			second,
			third,
		)

	def test_children_preserve_insertion_order(self):
		parent = Element("document")
		first = Element("article")
		second = Element("section")
		third = Element("body")

		parent._add_child(first)
		parent._add_child(second)
		parent._add_child(third)

		assert parent.children == (
			first,
			second,
			third,
		)

	def test_add_parent_with_same_name_preserves_existing_position(self):
		child = Element("article")
		first = Element("document")
		second = Element("section")
		duplicate = Element("document")

		child._add_parent(first)
		child._add_parent(second)
		child._add_parent(duplicate)

		assert child.parents == (
			first,
			second,
		)

	def test_add_child_with_same_name_preserves_existing_position(self):
		parent = Element("document")
		first = Element("article")
		second = Element("section")
		duplicate = Element("article")

		parent._add_child(first)
		parent._add_child(second)
		parent._add_child(duplicate)

		assert parent.children == (
			first,
			second,
		)

	def test_add_same_parent_twice_does_not_duplicate_relationship(self):
		child = Element("article")
		parent = Element("document")

		child._add_parent(parent)
		child._add_parent(parent)

		assert child.parents == (parent,)

	def test_add_same_child_twice_does_not_duplicate_relationship(self):
		parent = Element("document")
		child = Element("article")

		parent._add_child(child)
		parent._add_child(child)

		assert parent.children == (child,)

	def test_multiple_parents(self):
		child = Element("article")
		first = Element("document")
		second = Element("section")

		child._add_parent(first)
		child._add_parent(second)

		assert child.parents == (
			first,
			second,
		)

	def test_multiple_children(self):
		parent = Element("document")
		first = Element("article")
		second = Element("section")

		parent._add_child(first)
		parent._add_child(second)

		assert parent.children == (
			first,
			second,
		)

	def test_remove_parent(self):
		child = Element("article")
		parent = Element("document")

		child._add_parent(parent)
		child._remove_parent(parent)

		assert child.parents == ()

	def test_remove_child(self):
		parent = Element("document")
		child = Element("article")

		parent._add_child(child)
		parent._remove_child(child)

		assert parent.children == ()

	def test_remove_missing_parent_does_nothing(self):
		child = Element("article")
		parent = Element("document")

		child._remove_parent(parent)

		assert child.parents == ()

	def test_remove_missing_child_does_nothing(self):
		parent = Element("document")
		child = Element("article")

		parent._remove_child(child)

		assert parent.children == ()

	def test_remove_parent_removes_relationship_by_name(self):
		child = Element("article")
		parent = Element("document")

		child._add_parent(parent)
		child._remove_parent(parent)

		assert child.parents == ()
		assert "document" not in child._parents

	def test_remove_child_removes_relationship_by_name(self):
		parent = Element("document")
		child = Element("article")

		parent._add_child(child)
		parent._remove_child(child)

		assert parent.children == ()
		assert "article" not in parent._children

	def test_remove_parent_with_same_name_removes_current_relationship(self):
		child = Element("article")
		first = Element("document")
		second = Element("document")

		child._add_parent(first)
		child._add_parent(second)
		child._remove_parent(first)

		assert child.parents == ()
		assert "document" not in child._parents

	def test_remove_child_with_same_name_removes_current_relationship(self):
		parent = Element("document")
		first = Element("article")
		second = Element("article")

		parent._add_child(first)
		parent._add_child(second)
		parent._remove_child(first)

		assert parent.children == ()
		assert "article" not in parent._children

	def test_clear_parents(self):
		child = Element("article")
		first = Element("document")
		second = Element("section")

		child._add_parent(first)
		child._add_parent(second)

		child._clear_parents()

		assert child.parents == ()

	def test_clear_children(self):
		parent = Element("document")
		first = Element("article")
		second = Element("section")

		parent._add_child(first)
		parent._add_child(second)

		parent._clear_children()

		assert parent.children == ()

	def test_parent_and_child_relationships_are_independent(self):
		parent = Element("document")
		child = Element("article")

		parent._add_child(child)

		assert parent.children == (child,)
		assert child.parents == ()

	def test_remove_parent_does_not_remove_child_relationship(self):
		parent = Element("document")
		child = Element("article")

		child._add_parent(parent)
		parent._add_child(child)

		child._remove_parent(parent)

		assert child.parents == ()
		assert parent.children == (child,)

	def test_remove_child_does_not_remove_parent_relationship(self):
		parent = Element("document")
		child = Element("article")

		child._add_parent(parent)
		parent._add_child(child)

		parent._remove_child(child)

		assert parent.children == ()
		assert child.parents == (parent,)


class TestElementContentModels:
	def test_sequence_content_model(self):
		element = Element("document")

		content_model = Sequence((
			ElementReference("title"),
			ElementReference("body"),
		))

		element._set_content_model(content_model)

		assert element.content_model is content_model

	def test_choice_content_model(self):
		element = Element("document")

		content_model = Choice((
			ElementReference("article"),
			ElementReference("section"),
		))

		element._set_content_model(content_model)

		assert element.content_model is content_model

	def test_any_content_model(self):
		element = Element("document")
		content_model = AnyContent()

		element._set_content_model(content_model)

		assert element.content_model is content_model

	def test_empty_content_model(self):
		element = Element("document")
		content_model = EmptyContent()

		element._set_content_model(content_model)

		assert element.content_model is content_model


class TestElementRepresentation:
	def test_repr_contains_name(self):
		element = Element("article")

		assert "article" in repr(element)

	def test_repr_does_not_include_internal_relationships(self):
		element = Element("article")
		parent = Element("document")
		child = Element("paragraph")

		element._add_parent(parent)
		element._add_child(child)

		result = repr(element)

		assert "article" in result
		assert "document" not in result
		assert "paragraph" not in result

