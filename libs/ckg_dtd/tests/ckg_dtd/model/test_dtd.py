import pytest

from ckg_dtd import (
	DTD,
	Attribute,
	AttributeDefault,
	AttributeNotFoundError,
	AttributeType,
	DuplicateAttributeError,
	DuplicateElementError,
	ElementNotFoundError,
	ElementReference,
	Pcdata,
	Sequence,
)


def implied(name):
	return Attribute(name, AttributeType.cdata(), AttributeDefault.implied())


@pytest.fixture
def dtd():
	dtd = DTD()
	dtd.add_element("Article", Sequence((ElementReference("Title"), ElementReference("Author"))))
	dtd.add_element("Title", Pcdata())

	return dtd


class TestElements:
	def test_references_create_undeclared_elements(self, dtd):
		assert dtd.element_names == ("Article", "Title", "Author")
		assert [element.name for element in dtd.declared_elements] == ["Article", "Title"]
		assert [element.name for element in dtd.unresolved_elements] == ["Author"]

	def test_declaring_a_referenced_element_completes_it(self, dtd):
		author = dtd["Author"]

		declared = dtd.add_element("Author", Pcdata())

		assert declared is author
		assert author.is_declared
		assert dtd.unresolved_elements == ()

	def test_duplicate_declaration_is_rejected(self, dtd):
		with pytest.raises(DuplicateElementError):
			dtd.add_element("Title")

	def test_lookup(self, dtd):
		assert "Title" in dtd
		assert dtd.has_element("Title")
		assert dtd.element("Title") is dtd["Title"]
		assert len(dtd) == 3
		assert [element.name for element in dtd] == ["Article", "Title", "Author"]

	def test_missing_element(self, dtd):
		assert "Missing" not in dtd

		with pytest.raises(ElementNotFoundError):
			dtd["Missing"]


class TestRelationships:
	def test_parents_and_children(self, dtd):
		article, title = dtd["Article"], dtd["Title"]

		assert article.children == (title, dtd["Author"])
		assert title.parents == (article,)
		assert article.child("Title") is title
		assert title.parent("Article") is article

	def test_missing_relationship(self, dtd):
		with pytest.raises(ElementNotFoundError):
			dtd["Title"].child("Article")

	def test_replacing_a_content_model_updates_relationships(self, dtd):
		dtd.set_content_model("Article", ElementReference("Title"))

		assert dtd["Article"].children == (dtd["Title"],)
		assert dtd["Author"].parents == ()

	def test_content_model_needs_a_declared_element(self, dtd):
		with pytest.raises(ElementNotFoundError):
			dtd.set_content_model("Author", Pcdata())

	def test_elements_of_another_dtd_are_rejected(self, dtd):
		other = DTD()
		other.add_element("Title")

		with pytest.raises(ValueError):
			dtd.add_attribute(other["Title"], implied("lang"))


class TestAttributes:
	def test_add_and_get(self, dtd):
		dtd.add_attribute("Title", implied("lang"))

		assert dtd.get_attribute("Title", "lang") == implied("lang")
		assert dtd["Title"]["lang"] == implied("lang")
		assert dtd["Title"].has_attribute("lang")
		assert dtd["Title"].attributes == (implied("lang"),)

	def test_duplicate_is_rejected(self, dtd):
		dtd.add_attribute("Title", implied("lang"))

		with pytest.raises(DuplicateAttributeError):
			dtd.add_attribute("Title", implied("lang"))

	def test_missing(self, dtd):
		with pytest.raises(AttributeNotFoundError):
			dtd.get_attribute("Title", "lang")


def test_str_summarises_declared_elements(dtd):
	assert str(dtd) == "DTD (2 elements)\n  Article\n  Title"
