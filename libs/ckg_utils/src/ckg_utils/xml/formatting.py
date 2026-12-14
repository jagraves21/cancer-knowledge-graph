import xml.etree.ElementTree as ET

from ._common import validate_element


def pretty_xml(element):
	"""
	Return a pretty-printed XML string.

	The input element is copied before indentation so the original
	element is not modified.

	Raises:
		TypeError: If element is not an ElementTree Element.
	"""
	validate_element(element)

	copy = ET.fromstring(
		ET.tostring(
			element,
			encoding="unicode",
		)
	)

	ET.indent(copy, "\t")

	return ET.tostring(
		copy,
		encoding="unicode",
	)

