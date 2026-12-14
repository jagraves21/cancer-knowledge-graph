import pytest

from ckg_dtd import Element


def test_element_needs_a_name():
	with pytest.raises(ValueError):
		Element("")


def test_str_shows_content_model_and_attributes(parse):
	dtd = parse(
		"<!ELEMENT Title (#PCDATA)>"
		"<!ATTLIST Title lang CDATA #IMPLIED>"
	)

	assert str(dtd["Title"]) == (
		"Title\n"
		"  Content Model: ((#PCDATA)*)\n"
		"  Attributes:\n"
		"    lang CDATA #IMPLIED"
	)


def test_undeclared_reference(parse):
	dtd = parse("<!ELEMENT Article (Missing)>")
	missing = dtd["Missing"]

	assert not missing.is_declared
	assert missing.content_model is None
	assert missing.dtd is dtd
