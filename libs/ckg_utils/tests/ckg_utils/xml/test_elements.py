import xml.etree.ElementTree as ET

import pytest

from ckg_utils import xml


ARTICLE = ET.fromstring(
	"""
	<Article>
		<PMID>12345</PMID>
		<Title>CD4<sup>+</sup> T   cells in <i>vivo</i></Title>
		<Empty></Empty>
		<Score>0.75</Score>
		<Open>yes</Open>
		<Bad>abc</Bad>
		<AuthorList>
			<Author><LastName>Smith</LastName></Author>
			<Author><LastName>Jones</LastName></Author>
		</AuthorList>
		<Year>2020</Year>
		<Year>2021</Year>
		<Flag>true</Flag>
		<Flag>0</Flag>
	</Article>
	"""
)


class TestGet:
	def test_no_path_returns_element(self):
		assert xml.get(ARTICLE) is ARTICLE

	def test_single_match(self):
		assert xml.get(ARTICLE, "PMID").tag == "PMID"

	def test_nested_multiple_final_matches(self):
		authors = xml.get(ARTICLE, "AuthorList", "Author")

		assert isinstance(authors, list)
		assert len(authors) == 2

	def test_missing_raises_key_error_with_path(self):
		with pytest.raises(KeyError, match="AuthorList/Missing"):
			xml.get(ARTICLE, "AuthorList", "Missing")

	def test_ambiguous_intermediate_raises(self):
		with pytest.raises(ValueError, match="Expected exactly one element at AuthorList/Author"):
			xml.get(ARTICLE, "AuthorList", "Author", "LastName")

	def test_rejects_non_element(self):
		with pytest.raises(TypeError):
			xml.get("not an element", "PMID")

	@pytest.mark.parametrize("path, error", [((1,), TypeError), (("",), ValueError)])
	def test_rejects_bad_path(self, path, error):
		with pytest.raises(error):
			xml.get(ARTICLE, *path)


class TestFind:
	def test_missing_returns_none(self):
		assert xml.find(ARTICLE, "Missing") is None
		assert xml.find(ARTICLE, "AuthorList", "Missing") is None

	def test_found(self):
		assert xml.find(ARTICLE, "PMID").tag == "PMID"

	def test_ambiguous_intermediate_still_raises(self):
		with pytest.raises(ValueError):
			xml.find(ARTICLE, "AuthorList", "Author", "LastName")


class TestText:
	def test_inline_markup_is_not_split(self):
		assert xml.get_string(ARTICLE, "Title") == "CD4+ T cells in vivo"

	def test_list_of_strings(self):
		names = [
			xml.get_string(author, "LastName")
			for author in xml.get(ARTICLE, "AuthorList", "Author")
		]

		assert names == ["Smith", "Jones"]

	def test_get_string_multiple(self):
		assert xml.get_string(ARTICLE, "Year") == ["2020", "2021"]

	def test_empty_element_raises(self):
		with pytest.raises(ValueError, match="no text"):
			xml.get_string(ARTICLE, "Empty")

	def test_find_string_missing(self):
		assert xml.find_string(ARTICLE, "Missing") is None


class TestConversions:
	def test_int(self):
		assert xml.get_int(ARTICLE, "PMID") == 12345
		assert xml.get_int(ARTICLE, "Year") == [2020, 2021]
		assert xml.find_int(ARTICLE, "Missing") is None

	def test_float(self):
		assert xml.get_float(ARTICLE, "Score") == 0.75
		assert xml.find_float(ARTICLE, "Missing") is None

	def test_bool(self):
		assert xml.get_bool(ARTICLE, "Open") is True
		assert xml.get_bool(ARTICLE, "Flag") == [True, False]
		assert xml.find_bool(ARTICLE, "Missing") is None

	@pytest.mark.parametrize("getter", [xml.get_int, xml.get_float, xml.get_bool])
	def test_invalid_value_names_path(self, getter):
		with pytest.raises(ValueError, match="at Bad"):
			getter(ARTICLE, "Bad")

	def test_required_missing_raises(self):
		with pytest.raises(KeyError):
			xml.get_int(ARTICLE, "Missing")
