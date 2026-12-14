"""Python names for DTD element and attribute names."""

import keyword
import re


# Names already used by the view base classes in ``ckg_utils.xml.view``.
# A generated attribute with one of these names gets a trailing "_".
RESERVED_ATTRIBUTE_NAMES = frozenset({
	"element",
	"from_xml",
	"items",
	"tag",
	"to_xml",
	"value",
})


def snake_case(name: str) -> str:
	"""Convert an XML name to ``snake_case``.

	``MedlineCitation`` becomes ``medline_citation``, ``ISSNLinking``
	becomes ``issn_linking`` and ``pub-date`` becomes ``pub_date``.
	"""

	name = re.sub(r"[^0-9A-Za-z]+", "_", name)
	name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
	name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
	name = name.strip("_").lower()

	if not name:
		raise ValueError("Name has no letters or digits")

	if name[0].isdigit():
		name = f"_{name}"

	return name


def attribute_name(name: str) -> str:
	"""Return a safe Python attribute name for an XML name."""

	result = snake_case(name)

	if keyword.iskeyword(result) or result in RESERVED_ATTRIBUTE_NAMES:
		result = f"{result}_"

	return result


def class_name(name: str) -> str:
	"""Return a Python class name for an XML element name.

	Names that are already valid identifiers keep their spelling with
	the first letter capitalized (``PubmedArticle``, ``Infon``). Other
	names are split on punctuation and joined in ``CamelCase``
	(``pub-date`` becomes ``PubDate``).
	"""

	if name.isidentifier() and not keyword.iskeyword(name):
		result = name[0].upper() + name[1:]
	else:
		parts = re.split(r"[^0-9A-Za-z]+", name)
		result = "".join(part[0].upper() + part[1:] for part in parts if part)

	if not result:
		raise ValueError(f"Cannot make a class name from {name!r}")

	if result[0].isdigit():
		result = f"_{result}"

	return result
