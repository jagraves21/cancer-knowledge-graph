"""End-to-end tests: DTD -> generated module -> views over real XML."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from ckg_dtd.codegen import GeneratorConfig, generate_module
from ckg_utils.xml.view import (
	CollectionView,
	MissingAttributeError,
	MissingChildError,
	TextView,
	XmlView,
	attribute,
	child,
)


FIXTURES = Path(__file__).parents[1] / "fixtures"

PUBMED_CONFIG = GeneratorConfig(
	ignored_elements=frozenset({"b", "i", "sup", "sub", "u", "math", "DispFormula"}),
	source_name="pubmed_250101.dtd",
)

LIBRARY_DTD = """
<!ELEMENT Library (Book*)>
<!ELEMENT Book (Title, Author+, Note?, Section*)>
<!ATTLIST Book id ID #REQUIRED lang CDATA "en">
<!ELEMENT Title (#PCDATA | i)*>
<!ELEMENT i (#PCDATA)>
<!ELEMENT Author (#PCDATA)>
<!ELEMENT Note (#PCDATA)>
<!ELEMENT Section (Title, Section*)>
"""

LIBRARY_XML = """
<Library>
	<Book id="b1">
		<Title>The <i>Origin</i>   of Species</Title>
		<Author>Darwin</Author>
		<Section><Title>One</Title><Section><Title>One.A</Title></Section></Section>
	</Book>
	<Book id="b2" lang="fr">
		<Title>Second</Title>
		<Author>A</Author>
		<Author>B</Author>
		<Note>signed</Note>
	</Book>
</Library>
"""


@pytest.fixture
def library(parse, load_module):
	config = GeneratorConfig(ignored_elements=frozenset({"i"}))

	return load_module(generate_module(parse(LIBRARY_DTD), config))


class TestLibrary:
	def test_classes(self, library):
		assert library.__all__ == ["Author", "Book", "Library", "Note", "Section", "Title"]
		assert issubclass(library.Library, CollectionView)
		assert issubclass(library.Title, TextView)
		assert issubclass(library.Book, XmlView)
		assert not hasattr(library, "I")

	def test_descriptors(self, library):
		assert isinstance(library.Book.author, child)
		assert library.Book.author.cardinality == "+"
		assert isinstance(library.Book.lang, attribute)
		assert library.Book.lang.default == "en"
		assert library.Book.id.required

	def test_reading(self, library):
		books = library.Library.from_xml(LIBRARY_XML)

		assert len(books) == 2
		first, second = books

		assert first.title.value == "The Origin of Species"
		assert [author.value for author in second.author] == ["A", "B"]
		assert first.note is None
		assert second.note.value == "signed"
		assert (first.id, first.lang, second.lang) == ("b1", "en", "fr")

	def test_recursive_elements(self, library):
		book = library.Library.from_xml(LIBRARY_XML)[0]

		(section,) = book.section
		(subsection,) = section.section

		assert subsection.title.value == "One.A"
		assert subsection.section == []

	def test_dtd_violations_raise_on_access(self, library):
		book = library.Book.from_xml("<Book><Title>t</Title></Book>")

		with pytest.raises(MissingChildError):
			_ = book.author

		with pytest.raises(MissingAttributeError):
			_ = book.id

	def test_without_config_every_element_gets_a_class(self, parse):
		source = generate_module(parse(LIBRARY_DTD))

		compile(source, "generated.py", "exec")
		assert "class I(TextView):" in source


@pytest.fixture(scope="module")
def source(pubmed_dtd):
	return generate_module(pubmed_dtd, PUBMED_CONFIG)


class TestPubmed:
	@pytest.fixture
	def views(self, source, load_module):
		return load_module(source)

	@pytest.fixture
	def articles(self, views):
		root = ET.parse(FIXTURES / "pubmed_articles.xml").getroot()

		return views.PubmedArticleSet(root).pubmed_article

	def test_regeneration_is_stable(self, source, pubmed_dtd):
		assert generate_module(pubmed_dtd, PUBMED_CONFIG) == source

	def test_expected_shape(self, views):
		assert issubclass(views.AuthorList, CollectionView)
		assert issubclass(views.ArticleTitle, TextView)
		assert views.Article.e_location_id.cardinality == "*"
		assert views.PubmedArticleSet.pubmed_article.cardinality == "*"
		assert not hasattr(views, "Sup")

	def test_reads_fixture_articles(self, articles):
		assert [article.medline_citation.pmid.value for article in articles] == ["30981", "30989", "30985"]

		citation = articles[0].medline_citation
		article = citation.article

		assert article.article_title.value
		assert article.pub_model
		assert len(article.author_list) >= 1
		assert all(heading.descriptor_name.value for heading in citation.mesh_heading_list)
		assert citation.mesh_heading_list[0].descriptor_name.ui.startswith("D")

	def test_every_field_of_every_article_is_readable(self, views, articles):
		# Touch every descriptor recursively: nothing in real data may
		# contradict the generated cardinalities.
		count = 0

		def walk(view):
			nonlocal count
			count += 1

			for name, descriptor in vars(type(view)).items():
				if isinstance(descriptor, (child, attribute)):
					value = getattr(view, name)

					for item in value if isinstance(value, list) else [value]:
						if isinstance(item, XmlView):
							walk(item)

			if isinstance(view, TextView):
				assert isinstance(view.value, str)

		for article in articles:
			walk(article)

		assert count > 100
