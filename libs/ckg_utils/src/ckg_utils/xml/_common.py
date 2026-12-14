import xml.etree.ElementTree as ET


def format_path(path):
	return "/".join(path)


def validate_element(element):
	if not isinstance(element, ET.Element):
		raise TypeError(
			"Expected xml.etree.ElementTree.Element, "
			f"got {type(element).__name__}"
		)


def validate_path(path):
	for tag in path:
		if not isinstance(tag, str):
			raise TypeError(
				"XML path components must be strings, "
				f"got {type(tag).__name__}"
			)

		if not tag:
			raise ValueError(
				"XML path components cannot be empty"
			)


def validate_attribute_name(name):
	if not isinstance(name, str):
		raise TypeError(
			"Attribute name must be a string, "
			f"got {type(name).__name__}"
		)

	if not name:
		raise ValueError(
			"Attribute name cannot be empty"
		)

