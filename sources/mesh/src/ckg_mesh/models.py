"""Plain values read from a MeSH descriptor record."""

from dataclasses import dataclass


# DescriptorClass attribute values, as documented by NLM.
TOPICAL = "1"
PUBLICATION_TYPE = "2"
CHECK_TAG = "3"
GEOGRAPHIC = "4"


@dataclass(frozen=True)
class Descriptor:
	"""A MeSH descriptor: its UI, preferred name, tree numbers and class.

	``tree_numbers`` are in file order; a descriptor can sit in several
	places in the hierarchy (and check tags sit in none).
	``descriptor_class`` is the record's ``DescriptorClass`` attribute
	(``"1"`` topical, ``"2"`` publication type, ``"3"`` check tag,
	``"4"`` geographic).
	"""

	ui: str
	name: str
	tree_numbers: tuple[str, ...] = ()
	descriptor_class: str = TOPICAL
