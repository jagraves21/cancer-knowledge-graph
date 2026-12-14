import pytest

from ckg_dtd import (
	AnyContent,
	Attribute,
	AttributeDefault,
	AttributeType,
	Choice,
	ContentModel,
	DTD,
	ElementReference,
	EmptyContent,
	MixedContent,
	Occurrence,
	Pcdata,
	Sequence,
	AttributeNotFoundError,
	DuplicateAttributeError,
	DuplicateElementError,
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


class TestDTDCreation:
	def test_creates_empty_dtd(self):
		dtd = DTD()

		assert len(dtd) == 0
		assert dtd.elements == ()
		assert dtd.declared_elements == ()
		assert dtd.unresolved_elements == ()
		assert dtd.element_names == ()
		assert tuple(dtd) == ()

	def test_empty_dtd_contains_no_elements(self):
		dtd = DTD()

		assert "document" not in dtd

	def test_empty_dtd_has_no_elements(self):
		dtd = DTD()

		assert not dtd.has_element("document")


class TestDTDElementAccess:
	def test_contains_declared_element(self):
		dtd = DTD()

		dtd.add_element("document")

		assert "document" in dtd

	def test_contains_forward_referenced_element(self):
		dtd = DTD()

		dtd.add_element(
			"document",
			ElementReference("article"),
		)

		assert "article" in dtd

	def test_has_element_returns_true_for_declared_element(self):
		dtd = DTD()

		dtd.add_element("document")

		assert dtd.has_element("document")

	def test_has_element_returns_true_for_forward_referenced_element(self):
		dtd = DTD()

		dtd.add_element(
			"document",
			ElementReference("article"),
		)

		assert dtd.has_element("article")

	def test_has_element_returns_false_for_missing_element(self):
		dtd = DTD()

		assert not dtd.has_element("document")

	def test_getitem_returns_element(self):
		dtd = DTD()

		element = dtd.add_element("document")

		assert dtd["document"] is element

	def test_getitem_missing_element_raises(self):
		dtd = DTD()

		with pytest.raises(ElementNotFoundError):
			dtd["document"]

	def test_element_returns_element(self):
		dtd = DTD()

		element = dtd.add_element("document")

		assert dtd.element("document") is element

	def test_element_returns_canonical_element(self):
		dtd = DTD()

		element = dtd.add_element("document")

		assert dtd.element("document") is element
		assert dtd.element("document") is dtd["document"]

	def test_element_missing_element_raises(self):
		dtd = DTD()

		with pytest.raises(ElementNotFoundError):
			dtd.element("document")

	def test_iterates_in_declaration_order(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")
		third = dtd.add_element("third")

		assert tuple(dtd) == (
			first,
			second,
			third,
		)

	def test_elements_returns_tuple_in_declaration_order(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")
		third = dtd.add_element("third")

		assert dtd.elements == (
			first,
			second,
			third,
		)

	def test_element_names_returns_names_in_declaration_order(self):
		dtd = DTD()

		dtd.add_element("first")
		dtd.add_element("second")
		dtd.add_element("third")

		assert dtd.element_names == (
			"first",
			"second",
			"third",
		)

	def test_element_names_includes_forward_references(self):
		dtd = DTD()

		dtd.add_element(
			"document",
			ElementReference("article"),
		)

		assert dtd.element_names == (
			"document",
			"article",
		)

	def test_len_counts_elements(self):
		dtd = DTD()

		assert len(dtd) == 0

		dtd.add_element("first")
		assert len(dtd) == 1

		dtd.add_element("second")
		assert len(dtd) == 2


class TestDTDDeclaredElements:
	def test_declared_elements_returns_declared_elements(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")

		assert dtd.declared_elements == (
			first,
			second,
		)

	def test_declared_elements_excludes_forward_references(self):
		dtd = DTD()

		document = dtd.add_element(
			"document",
			ElementReference("article"),
		)

		article = dtd["article"]

		assert dtd.declared_elements == (document,)
		assert article not in dtd.declared_elements

	def test_unresolved_elements_returns_forward_references(self):
		dtd = DTD()

		dtd.add_element(
			"document",
			ElementReference("article"),
		)

		article = dtd["article"]

		assert dtd.unresolved_elements == (article,)

	def test_declared_and_unresolved_elements_are_disjoint(self):
		dtd = DTD()

		document = dtd.add_element(
			"document",
			ElementReference("article"),
		)

		article = dtd["article"]

		assert set(dtd.declared_elements).isdisjoint(
			dtd.unresolved_elements
		)
		assert document in dtd.declared_elements
		assert article in dtd.unresolved_elements

	def test_forward_reference_becomes_declared(self):
		dtd = DTD()

		document = dtd.add_element(
			"document",
			ElementReference("article"),
		)

		article = dtd["article"]

		assert dtd.declared_elements == (document,)
		assert dtd.unresolved_elements == (article,)

		declared = dtd.add_element(
			"article",
			EmptyContent(),
		)

		assert declared is article
		assert dtd.declared_elements == (
			document,
			article,
		)
		assert dtd.unresolved_elements == ()


class TestDTDAddElement:
	def test_add_element_without_content_model(self):
		dtd = DTD()

		element = dtd.add_element("document")

		assert element.name == "document"
		assert element.dtd is dtd
		assert element.is_declared
		assert element.content_model is None

	def test_add_element_with_content_model(self):
		dtd = DTD()
		content_model = EmptyContent()

		element = dtd.add_element(
			"document",
			content_model,
		)

		assert element.content_model is content_model
		assert element.is_declared

	def test_add_element_returns_canonical_element(self):
		dtd = DTD()

		element = dtd.add_element("document")

		assert dtd["document"] is element

	def test_duplicate_element_raises(self):
		dtd = DTD()

		dtd.add_element("document")

		with pytest.raises(DuplicateElementError):
			dtd.add_element("document")

	def test_duplicate_element_does_not_replace_original(self):
		dtd = DTD()

		original = dtd.add_element(
			"document",
			EmptyContent(),
		)

		with pytest.raises(DuplicateElementError):
			dtd.add_element(
				"document",
				AnyContent(),
			)

		assert dtd["document"] is original
		assert original.content_model == EmptyContent()

	def test_forward_reference_is_completed_by_declaration(self):
		dtd = DTD()

		parent = dtd.add_element(
			"document",
			ElementReference("article"),
		)

		referenced = dtd["article"]

		assert not referenced.is_declared
		assert referenced.dtd is dtd
		assert parent.children == (referenced,)

		declared = dtd.add_element(
			"article",
			EmptyContent(),
		)

		assert declared is referenced
		assert declared.is_declared
		assert declared.content_model == EmptyContent()
		assert dtd["article"] is referenced

	def test_forward_reference_preserves_relationships_when_completed(self):
		dtd = DTD()

		parent = dtd.add_element(
			"document",
			ElementReference("article"),
		)

		article = dtd["article"]

		assert parent.children == (article,)
		assert article.parents == (parent,)

		dtd.add_element(
			"article",
			EmptyContent(),
		)

		assert parent.children == (article,)
		assert article.parents == (parent,)


class TestDTDSetContentModel:
	def test_set_content_model_by_element(self):
		dtd = DTD()

		element = dtd.add_element("document")

		content_model = EmptyContent()

		dtd.set_content_model(
			element,
			content_model,
		)

		assert element.content_model is content_model

	def test_set_content_model_by_name(self):
		dtd = DTD()

		element = dtd.add_element("document")

		content_model = EmptyContent()

		dtd.set_content_model(
			"document",
			content_model,
		)

		assert element.content_model is content_model

	def test_set_content_model_replaces_existing_content_model(self):
		dtd = DTD()

		element = dtd.add_element(
			"document",
			EmptyContent(),
		)

		new_content_model = AnyContent()

		dtd.set_content_model(
			element,
			new_content_model,
		)

		assert element.content_model is new_content_model

	def test_set_content_model_updates_children(self):
		dtd = DTD()

		article = dtd.add_element("article")

		document = dtd.add_element(
			"document",
			ElementReference("article"),
		)

		assert document.children == (article,)
		assert article.parents == (document,)

		dtd.set_content_model(
			document,
			EmptyContent(),
		)

		assert document.children == ()
		assert article.parents == ()

	def test_set_content_model_updates_parent_relationships(self):
		dtd = DTD()

		child = dtd.add_element("child")
		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		assert child.parents == (parent,)

		dtd.set_content_model(
			parent,
			EmptyContent(),
		)

		assert child.parents == ()

	def test_set_content_model_replaces_relationships(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")

		parent = dtd.add_element(
			"parent",
			ElementReference("first"),
		)

		assert parent.children == (first,)
		assert first.parents == (parent,)
		assert second.parents == ()

		dtd.set_content_model(
			parent,
			ElementReference("second"),
		)

		assert parent.children == (second,)
		assert first.parents == ()
		assert second.parents == (parent,)

	def test_set_content_model_deduplicates_relationships(self):
		dtd = DTD()

		child = dtd.add_element("child")

		parent = dtd.add_element(
			"parent",
			Sequence(
				(
					ElementReference("child"),
					ElementReference("child"),
				)
			),
		)

		assert parent.children == (child,)
		assert child.parents == (parent,)

	def test_set_content_model_creates_forward_reference(self):
		dtd = DTD()

		parent = dtd.add_element("parent")

		dtd.set_content_model(
			parent,
			ElementReference("child"),
		)

		child = dtd["child"]

		assert not child.is_declared
		assert child.dtd is dtd
		assert parent.children == (child,)
		assert child.parents == (parent,)

	def test_set_content_model_requires_declared_element(self):
		dtd = DTD()

		dtd.add_element(
			"document",
			ElementReference("article"),
		)

		with pytest.raises(ElementNotFoundError):
			dtd.set_content_model(
				dtd["article"],
				EmptyContent(),
			)

	def test_set_content_model_rejects_element_from_another_dtd(self):
		first_dtd = DTD()
		second_dtd = DTD()

		element = first_dtd.add_element("document")
		second_dtd.add_element("document")

		with pytest.raises(ValueError):
			second_dtd.set_content_model(
				element,
				EmptyContent(),
			)

	def test_set_content_model_rejects_unknown_element_name(self):
		dtd = DTD()

		with pytest.raises(ElementNotFoundError):
			dtd.set_content_model(
				"document",
				EmptyContent(),
			)

	def test_set_content_model_invalid_model_does_not_remove_existing_relationships(self):
		dtd = DTD()

		child = dtd.add_element("child")

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		class UnsupportedContent(ContentModel):
			pass

		with pytest.raises(TypeError):
			dtd.set_content_model(
				parent,
				UnsupportedContent(),
			)

		assert parent.content_model == ElementReference("child")
		assert parent.children == (child,)
		assert child.parents == (parent,)

	def test_set_content_model_invalid_model_does_not_change_existing_model(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			EmptyContent(),
		)

		original_model = parent.content_model

		class UnsupportedContent(ContentModel):
			pass

		with pytest.raises(TypeError):
			dtd.set_content_model(
				parent,
				UnsupportedContent(),
			)

		assert parent.content_model is original_model


class TestDTDAttributes:
	def test_add_attribute_by_element(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(
			element,
			attribute,
		)

		assert element.attributes == (attribute,)

	def test_add_attribute_by_name(self):
		dtd = DTD()

		dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(
			"document",
			attribute,
		)

		assert dtd["document"].attributes == (attribute,)

	def test_add_multiple_attributes(self):
		dtd = DTD()

		element = dtd.add_element("document")

		first = make_attribute("id")
		second = make_attribute("class")

		dtd.add_attribute(element, first)
		dtd.add_attribute(element, second)

		assert element.attributes == (
			first,
			second,
		)

	def test_add_attribute_preserves_declaration_order(self):
		dtd = DTD()

		element = dtd.add_element("document")

		first = make_attribute("first")
		second = make_attribute("second")
		third = make_attribute("third")

		dtd.add_attribute(element, first)
		dtd.add_attribute(element, second)
		dtd.add_attribute(element, third)

		assert element.attributes == (
			first,
			second,
			third,
		)

	def test_duplicate_attribute_raises(self):
		dtd = DTD()

		element = dtd.add_element("document")

		first = make_attribute("id")
		second = Attribute(
			name="id",
			type=AttributeType.id(),
			default=AttributeDefault.implied(),
		)

		dtd.add_attribute(element, first)

		with pytest.raises(DuplicateAttributeError):
			dtd.add_attribute(element, second)

	def test_duplicate_attribute_does_not_replace_original(self):
		dtd = DTD()

		element = dtd.add_element("document")

		original = make_attribute("id")
		replacement = Attribute(
			name="id",
			type=AttributeType.id(),
			default=AttributeDefault.implied(),
		)

		dtd.add_attribute(element, original)

		with pytest.raises(DuplicateAttributeError):
			dtd.add_attribute(element, replacement)

		assert element.attributes == (original,)


class TestDTDAttributeAccess:
	def test_attribute_by_element(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(element, attribute)

		assert element.attribute("id") is attribute

	def test_attribute_by_getitem(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(element, attribute)

		assert element["id"] is attribute

	def test_has_attribute_is_true_for_existing_attribute(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(element, attribute)

		assert element.has_attribute("id")

	def test_has_attribute_is_false_for_missing_attribute(self):
		dtd = DTD()

		element = dtd.add_element("document")

		assert not element.has_attribute("id")

	def test_missing_attribute_raises_attribute_not_found_error(self):
		dtd = DTD()

		element = dtd.add_element("document")

		with pytest.raises(AttributeNotFoundError):
			element.attribute("id")

	def test_missing_attribute_by_getitem_raises_attribute_not_found_error(self):
		dtd = DTD()

		element = dtd.add_element("document")

		with pytest.raises(AttributeNotFoundError):
			element["id"]

	def test_attribute_access_preserves_declaration_identity(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(element, attribute)

		assert element.attribute("id") is attribute
		assert element["id"] is attribute

	def test_get_attribute_by_element(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(element, attribute)

		assert dtd.get_attribute(element, "id") is attribute

	def test_get_attribute_by_element_name(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(element, attribute)

		assert dtd.get_attribute("document", "id") is attribute

	def test_get_attribute_preserves_declaration_identity(self):
		dtd = DTD()

		element = dtd.add_element("document")
		attribute = make_attribute()

		dtd.add_attribute(element, attribute)

		assert dtd.get_attribute(element, "id") is attribute
		assert dtd.get_attribute("document", "id") is attribute

	def test_get_missing_attribute_raises_attribute_not_found_error(self):
		dtd = DTD()

		element = dtd.add_element("document")

		with pytest.raises(AttributeNotFoundError):
			dtd.get_attribute(element, "id")

	def test_get_attribute_rejects_element_from_another_dtd(self):
		first_dtd = DTD()
		second_dtd = DTD()

		element = first_dtd.add_element("document")

		with pytest.raises(ValueError):
			second_dtd.get_attribute(element, "id")

	def test_get_attribute_rejects_unknown_element_name(self):
		dtd = DTD()

		with pytest.raises(ElementNotFoundError):
			dtd.get_attribute("document", "id")


class TestDTDElementRelationships:
	def test_element_reference_creates_child_relationship(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		child = dtd["child"]

		assert parent.children == (child,)

	def test_element_reference_creates_parent_relationship(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		child = dtd["child"]

		assert child.parents == (parent,)

	def test_parent_can_be_looked_up_by_name(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		child = dtd["child"]

		assert child.parent("parent") is parent

	def test_missing_parent_raises_element_not_found_error(self):
		dtd = DTD()

		element = dtd.add_element("child")

		with pytest.raises(ElementNotFoundError):
			element.parent("parent")

	def test_child_can_be_looked_up_by_name(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		child = dtd["child"]

		assert parent.child("child") is child

	def test_missing_child_raises_element_not_found_error(self):
		dtd = DTD()

		element = dtd.add_element("parent")

		with pytest.raises(ElementNotFoundError):
			element.child("child")

	def test_parent_lookup_only_matches_name(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		child = dtd["child"]

		with pytest.raises(ElementNotFoundError):
			child.parent("other")

		assert child.parent("parent") is parent

	def test_child_lookup_only_matches_name(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		child = dtd["child"]

		with pytest.raises(ElementNotFoundError):
			parent.child("other")

		assert parent.child("child") is child

	def test_sequence_creates_all_direct_children(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")
		third = dtd.add_element("third")

		parent = dtd.add_element(
			"parent",
			Sequence(
				(
					ElementReference("first"),
					ElementReference("second"),
					ElementReference("third"),
				)
			),
		)

		assert parent.children == (
			first,
			second,
			third,
		)

		assert first.parents == (parent,)
		assert second.parents == (parent,)
		assert third.parents == (parent,)

	def test_choice_creates_all_direct_children(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")

		parent = dtd.add_element(
			"parent",
			Choice(
				(
					ElementReference("first"),
					ElementReference("second"),
				)
			),
		)

		assert parent.children == (
			first,
			second,
		)

	def test_occurrence_creates_child_relationship(self):
		dtd = DTD()

		child = dtd.add_element("child")

		parent = dtd.add_element(
			"parent",
			Occurrence.optional(
				ElementReference("child"),
			),
		)

		assert parent.children == (child,)
		assert child.parents == (parent,)

	def test_mixed_content_creates_child_relationships(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")

		parent = dtd.add_element(
			"parent",
			MixedContent.from_names(
				("first", "second"),
			),
		)

		assert parent.children == (
			first,
			second,
		)

	def test_pcdata_does_not_create_relationships(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			Pcdata(),
		)

		assert parent.children == ()

	def test_empty_content_does_not_create_relationships(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			EmptyContent(),
		)

		assert parent.children == ()

	def test_any_content_does_not_create_relationships(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			AnyContent(),
		)

		assert parent.children == ()

	def test_nested_content_models_create_direct_relationships(self):
		dtd = DTD()

		first = dtd.add_element("first")
		second = dtd.add_element("second")
		third = dtd.add_element("third")

		parent = dtd.add_element(
			"parent",
			Sequence(
				(
					ElementReference("first"),
					Choice(
						(
							ElementReference("second"),
							ElementReference("third"),
						)
					),
				)
			),
		)

		assert parent.children == (
			first,
			second,
			third,
		)

		assert first.parents == (parent,)
		assert second.parents == (parent,)
		assert third.parents == (parent,)

	def test_duplicate_references_create_single_child_relationship(self):
		dtd = DTD()

		child = dtd.add_element("child")

		parent = dtd.add_element(
			"parent",
			Sequence(
				(
					ElementReference("child"),
					Choice(
						(
							ElementReference("child"),
							ElementReference("child"),
						)
					),
				)
			),
		)

		assert parent.children == (child,)
		assert child.parents == (parent,)

	def test_multiple_parents_are_tracked(self):
		dtd = DTD()

		child = dtd.add_element("child")

		first_parent = dtd.add_element(
			"first_parent",
			ElementReference("child"),
		)

		second_parent = dtd.add_element(
			"second_parent",
			ElementReference("child"),
		)

		assert child.parents == (
			first_parent,
			second_parent,
		)

	def test_relationships_are_bidirectional(self):
		dtd = DTD()

		child = dtd.add_element("child")

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		assert child in parent.children
		assert parent in child.parents


class TestDTDContentModelValidation:
	def test_unsupported_content_model_raises_type_error(self):
		class UnsupportedContent(ContentModel):
			pass

		dtd = DTD()
		parent = dtd.add_element("parent")

		with pytest.raises(TypeError):
			dtd.set_content_model(
				parent,
				UnsupportedContent(),
			)

	def test_unsupported_nested_content_model_raises_type_error(self):
		class UnsupportedContent(ContentModel):
			pass

		dtd = DTD()
		parent = dtd.add_element("parent")

		with pytest.raises(TypeError):
			dtd.set_content_model(
				parent,
				Sequence(
					(
						ElementReference("child"),
						UnsupportedContent(),
					)
				),
			)

	def test_unsupported_content_model_does_not_create_relationships(self):
		class UnsupportedContent(ContentModel):
			pass

		dtd = DTD()
		parent = dtd.add_element("parent")

		with pytest.raises(TypeError):
			dtd.set_content_model(
				parent,
				UnsupportedContent(),
			)

		assert parent.children == ()
		assert parent.content_model is None

	def test_invalid_nested_content_model_does_not_create_relationships(self):
		class UnsupportedContent(ContentModel):
			pass

		dtd = DTD()
		parent = dtd.add_element("parent")

		with pytest.raises(TypeError):
			dtd.set_content_model(
				parent,
				Sequence(
					(
						ElementReference("child"),
						UnsupportedContent(),
					)
				),
			)

		assert parent.children == ()
		assert "child" not in dtd


class TestDTDCanonicalIdentity:
	def test_repeated_lookup_returns_same_element(self):
		dtd = DTD()

		element = dtd.add_element("document")

		assert dtd["document"] is element
		assert dtd["document"] is dtd["document"]

	def test_forward_reference_is_canonical(self):
		dtd = DTD()

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		child_from_lookup = dtd["child"]

		child_from_declaration = dtd.add_element(
			"child",
			EmptyContent(),
		)

		assert child_from_lookup is child_from_declaration
		assert parent.children == (child_from_lookup,)

	def test_multiple_references_share_canonical_element(self):
		dtd = DTD()

		first_parent = dtd.add_element(
			"first_parent",
			ElementReference("child"),
		)

		second_parent = dtd.add_element(
			"second_parent",
			ElementReference("child"),
		)

		child = dtd["child"]

		assert first_parent.children == (child,)
		assert second_parent.children == (child,)
		assert child.parents == (
			first_parent,
			second_parent,
		)


class TestDTDInvalidContentModels:
	def test_unsupported_content_model_does_not_mutate_existing_model(self):
		class UnsupportedContent(ContentModel):
			pass

		dtd = DTD()

		child = dtd.add_element("child")

		parent = dtd.add_element(
			"parent",
			ElementReference("child"),
		)

		original_model = parent.content_model
		original_children = parent.children
		original_parents = child.parents

		with pytest.raises(TypeError):
			dtd.set_content_model(
				parent,
				UnsupportedContent(),
			)

		assert parent.content_model is original_model
		assert parent.children == original_children
		assert child.parents == original_parents

