import xml.etree.ElementTree as ET

import pytest

from ckg_utils.xml import pretty_xml


def test_indents_with_tabs():
	element = ET.fromstring("<a><b>1</b></a>")

	assert pretty_xml(element) == "<a>\n\t<b>1</b>\n</a>"


def test_does_not_modify_input():
	element = ET.fromstring("<a><b>1</b></a>")
	before = ET.tostring(element)

	pretty_xml(element)

	assert ET.tostring(element) == before


def test_rejects_non_element():
	with pytest.raises(TypeError):
		pretty_xml("<a/>")
