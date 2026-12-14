import xml.etree.ElementTree as ET

import pytest

from ckg_utils import xml


ELEMENT = ET.fromstring(
	'<ArticleId IdType="pmc" Version="3" Weight="1.5" Major="Y" Valid="true" Bad="x"/>'
)


def test_get_attribute():
	assert xml.get_attribute(ELEMENT, "IdType") == "pmc"


def test_get_attribute_missing_raises():
	with pytest.raises(KeyError, match="ArticleId/@Missing"):
		xml.get_attribute(ELEMENT, "Missing")


def test_find_attribute_missing_returns_none():
	assert xml.find_attribute(ELEMENT, "Missing") is None


def test_typed_getters():
	assert xml.get_attribute_int(ELEMENT, "Version") == 3
	assert xml.get_attribute_float(ELEMENT, "Weight") == 1.5
	assert xml.get_attribute_bool(ELEMENT, "Valid") is True


def test_typed_finders_missing():
	assert xml.find_attribute_int(ELEMENT, "Missing") is None
	assert xml.find_attribute_float(ELEMENT, "Missing") is None
	assert xml.find_attribute_bool(ELEMENT, "Missing") is None


def test_y_is_not_a_bool():
	# MeSH uses MajorTopicYN="Y"/"N"; that mapping belongs to the
	# source, not to the generic helpers.
	with pytest.raises(ValueError):
		xml.get_attribute_bool(ELEMENT, "Major")


@pytest.mark.parametrize(
	"getter",
	[xml.get_attribute_int, xml.get_attribute_float, xml.get_attribute_bool],
)
def test_invalid_value_names_attribute(getter):
	with pytest.raises(ValueError, match="@Bad"):
		getter(ELEMENT, "Bad")


@pytest.mark.parametrize("name, error", [(1, TypeError), ("", ValueError)])
def test_rejects_bad_name(name, error):
	with pytest.raises(error):
		xml.find_attribute(ELEMENT, name)
