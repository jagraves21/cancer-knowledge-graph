"""Patterns for MeSH tree numbers and descriptor UIs.

A tree number is a category letter and two digits, then three digits per
level, joined with dots: ``C04``, ``C04.557``, ``C04.557.337``. The
category on its own (``C``, Diseases) is not a tree number in the data,
but is accepted as a root meaning every tree number that starts with it.
"""

import re


CATEGORY = re.compile(r"^[A-Z]$")
TREE_NUMBER = re.compile(r"^[A-Z]\d{2}(\.\d{3})*$")
DESCRIPTOR_UI = re.compile(r"^D\d+$")


def parent(tree_number):
	"""Return the tree number one level up (``C04.557`` gives ``C04``), or ``None`` at the top."""
	head, dot, _ = tree_number.rpartition(".")

	return head if dot else None
