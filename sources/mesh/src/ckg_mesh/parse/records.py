"""Read ``DescriptorRecord`` elements from MeSH descriptor XML.

The descriptor file is about 300 MB of XML, so records are streamed and
each element is cleared once its fields are read. Only the record's own
``DescriptorUI``, ``DescriptorName/String``, ``DateIntroduced/Year`` and
``TreeNumberList`` are read: the same element names also appear deeper in a record (concepts,
terms, see-related and pharmacological-action references), so lookups
are by direct child only.

Every function accepts what ``ckg_utils.io.open_input`` accepts: a path,
``bytes``, or a binary stream, gzip-compressed or not (detected from the
contents).
"""

import xml.etree.ElementTree as ET

from ckg_utils.io import open_input

from ..models import TOPICAL, Descriptor
from .exceptions import MeshParseError


RECORD = "DescriptorRecord"


def iter_descriptors(source):
	"""Yield a ``Descriptor`` for each ``DescriptorRecord``, in file order.

	Raises:
		MeshParseError: If the XML is not well-formed, or a record has no
			UI or no name.
	"""
	with open_input(source) as stream:
		try:
			yield from _iter_descriptors(stream, _name(source))
		except ET.ParseError as error:
			raise MeshParseError(f"Invalid MeSH XML in {_name(source)}: {error}") from error


def read_descriptors(source):
	"""Return every descriptor in ``source`` as ``{ui: Descriptor}``, in file order."""
	return {descriptor.ui: descriptor for descriptor in iter_descriptors(source)}


def _iter_descriptors(stream, name):
	depth = 0
	root = None

	for event, element in ET.iterparse(stream, events=("start", "end")):
		if event == "start":
			if root is None:
				root = element

			depth += 1
			continue

		depth -= 1

		# Records are direct children of DescriptorRecordSet.
		if depth != 1:
			continue

		if element.tag == RECORD:
			yield _descriptor(element, name)

		element.clear()
		root.remove(element)


def _descriptor(record, name):
	ui = _text(record.find("DescriptorUI"))
	label = _text(record.find("DescriptorName/String"))

	if not ui or not label:
		raise MeshParseError(f"{name}: DescriptorRecord without a DescriptorUI or DescriptorName ({ui!r})")

	tree_numbers = tuple(
		text
		for text in (_text(number) for number in record.findall("TreeNumberList/TreeNumber"))
		if text
	)

	year = _text(record.find("DateIntroduced/Year"))

	return Descriptor(
		ui=ui,
		name=label,
		tree_numbers=tree_numbers,
		descriptor_class=record.get("DescriptorClass", TOPICAL),
		year_introduced=int(year) if year and year.isdigit() else None,
	)


def _text(element):
	if element is None or element.text is None:
		return None

	return element.text.strip()


def _name(source):
	if isinstance(source, (bytes, bytearray)):
		return "<bytes>"

	return str(getattr(source, "name", source))
