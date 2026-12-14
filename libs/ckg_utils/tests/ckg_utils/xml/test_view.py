import xml.etree.ElementTree as ET

import pytest

from ckg_utils.xml.view import (
	CollectionView,
	MissingAttributeError,
	MissingChildError,
	TextView,
	XmlView,
	XmlViewError,
	attribute,
	child,
)


# View classes for the tests. Child descriptors find these by name in
# this module, so they can be declared in any order.

class Article(XmlView):
	tag = "Article"

	title = child("Title", "1")
	abstract = child("Abstract", "?")
	keyword = child("Keyword", "*")
	author_list = child("AuthorList", "?")
	language = child("Language", "+")
	pub_date = child("pub-date", "?", view="PubDate")

	pub_model = attribute("PubModel", required=True)
	status = attribute("Status", default="MEDLINE")
	owner = attribute("Owner")


class Title(TextView):
	tag = "Title"


class Abstract(TextView):
	tag = "Abstract"


class Keyword(TextView):
	tag = "Keyword"


class Language(TextView):
	tag = "Language"


class AuthorList(CollectionView):
	tag = "AuthorList"
	items = "author"

	author = child("Author", "*")


class Author(TextView):
	tag = "Author"


class PubDate(XmlView):
	tag = "pub-date"


class Broken(XmlView):
	tag = "Broken"

	thing = child("Thing", "?", view="NotDefinedAnywhere")


FULL = """
<Article PubModel="Print" Owner="NLM">
	<Title>CD4<sup>+</sup> T   cells</Title>
	<Abstract></Abstract>
	<Keyword>a</Keyword>
	<Keyword>b</Keyword>
	<AuthorList><Author>Smith</Author><Author>Jones</Author></AuthorList>
	<Language>eng</Language>
	<pub-date/>
</Article>
"""


@pytest.fixture
def article():
	return Article.from_xml(FULL)


class TestXmlView:
	def test_wraps_element(self):
		element = ET.fromstring("<Article/>")
		view = Article(element)

		assert view.element is element

	def test_rejects_wrong_tag(self):
		with pytest.raises(ValueError, match="expects <Article>"):
			Article(ET.fromstring("<Other/>"))

	def test_untagged_view_accepts_any_element(self):
		assert XmlView(ET.fromstring("<Anything/>")).element.tag == "Anything"

	def test_equality_is_by_element(self, article):
		element = article.element

		assert Article(element) == Article(element)
		assert hash(Article(element)) == hash(Article(element))
		assert Article(element) != Article(ET.fromstring("<Article/>"))

	def test_to_xml(self):
		assert Article.from_xml("<Article><Title>x</Title></Article>").to_xml() == (
			"<Article>\n\t<Title>x</Title>\n</Article>"
		)


class TestChildren:
	def test_required(self, article):
		assert isinstance(article.title, Title)

	def test_optional(self, article):
		assert isinstance(article.abstract, Abstract)
		assert Article.from_xml("<Article/>").abstract is None

	def test_zero_or_more(self, article):
		assert [keyword.value for keyword in article.keyword] == ["a", "b"]
		assert Article.from_xml("<Article/>").keyword == []

	def test_one_or_more(self, article):
		assert [language.value for language in article.language] == ["eng"]

	def test_view_name_differs_from_tag(self, article):
		assert isinstance(article.pub_date, PubDate)

	def test_missing_required_child(self):
		with pytest.raises(MissingChildError, match="<Article>/<Title>"):
			_ = Article.from_xml("<Article/>").title

	def test_missing_one_or_more_child(self):
		with pytest.raises(MissingChildError):
			_ = Article.from_xml("<Article/>").language

	@pytest.mark.parametrize("name", ["title", "abstract"])
	def test_single_child_occurring_twice(self, name):
		tag = name.capitalize()
		view = Article.from_xml(f"<Article><{tag}/><{tag}/></Article>")

		with pytest.raises(XmlViewError, match="at most one"):
			getattr(view, name)

	def test_only_direct_children_count(self):
		view = Article.from_xml("<Article><Wrapper><Keyword>x</Keyword></Wrapper></Article>")

		assert view.keyword == []

	def test_values_are_cached(self, article):
		assert article.title is article.title
		assert article.keyword is article.keyword

	def test_unknown_view_class(self):
		view = Broken.from_xml("<Broken><Thing/></Broken>")

		with pytest.raises(NameError, match="NotDefinedAnywhere"):
			_ = view.thing

	def test_descriptor_on_class(self):
		assert Article.title.tag == "Title"
		assert Article.title.cardinality == "1"
		assert Article.title.view_class is Title
		assert Article.keyword.is_list

	def test_rejects_bad_cardinality(self):
		with pytest.raises(ValueError, match="cardinality"):
			child("X", "2")


class TestAttributes:
	def test_present(self, article):
		assert article.pub_model == "Print"
		assert article.owner == "NLM"

	def test_default(self, article):
		assert article.status == "MEDLINE"

	def test_absent_optional(self):
		assert Article.from_xml('<Article PubModel="x"/>').owner is None

	def test_missing_required(self):
		with pytest.raises(MissingAttributeError, match="PubModel"):
			_ = Article.from_xml("<Article/>").pub_model


class TestTextView:
	def test_value_includes_inline_markup_and_collapses_whitespace(self, article):
		assert article.title.value == "CD4+ T cells"
		assert str(article.title) == "CD4+ T cells"

	def test_empty_element(self, article):
		assert article.abstract.value == ""

	def test_repr(self, article):
		assert repr(article.title) == "<Title 'CD4+ T cells'>"


class TestCollectionView:
	def test_sequence_protocol(self, article):
		authors = article.author_list

		assert len(authors) == 2
		assert [author.value for author in authors] == ["Smith", "Jones"]
		assert authors[1].value == "Jones"
		assert repr(authors) == "<AuthorList len=2>"

	def test_empty(self):
		assert len(AuthorList.from_xml("<AuthorList/>")) == 0
