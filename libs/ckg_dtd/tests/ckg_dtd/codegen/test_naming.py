import pytest

from ckg_dtd.codegen import attribute_name, class_name, snake_case


@pytest.mark.parametrize(
	"name, expected",
	[
		("PMID", "pmid"),
		("MedlineCitation", "medline_citation"),
		("ISSNLinking", "issn_linking"),
		("ELocationID", "e_location_id"),
		("CompleteYN", "complete_yn"),
		("pub-date", "pub_date"),
		("mml:math", "mml_math"),
		("infon", "infon"),
		("2nd", "_2nd"),
	],
)
def test_snake_case(name, expected):
	assert snake_case(name) == expected


def test_snake_case_needs_letters():
	with pytest.raises(ValueError):
		snake_case("--")


@pytest.mark.parametrize(
	"name, expected",
	[
		("Title", "title"),
		("class", "class_"),
		("Value", "value_"),
		("tag", "tag_"),
		("element", "element_"),
		("items", "items_"),
	],
)
def test_attribute_name_avoids_keywords_and_reserved(name, expected):
	assert attribute_name(name) == expected


@pytest.mark.parametrize(
	"name, expected",
	[
		("PubmedArticle", "PubmedArticle"),
		("infon", "Infon"),
		("pub-date", "PubDate"),
		("mml:math", "MmlMath"),
		("class", "Class"),
		("2nd", "_2nd"),
	],
)
def test_class_name(name, expected):
	assert class_name(name) == expected
