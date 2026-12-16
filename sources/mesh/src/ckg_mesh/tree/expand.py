"""Turn branches of the MeSH tree into the descriptors under them.

A descriptor is under a branch when any of its tree numbers is the
branch's tree number or starts with it followed by a dot. Descriptors
sit in several places in the tree, so one under ``C04`` may also be under
``C15``; it is kept because one of its places is under ``C04``.
"""

from dataclasses import dataclass

from .numbers import CATEGORY, DESCRIPTOR_UI, TREE_NUMBER


class UnknownRootError(ValueError):
	"""Raised when a root is not a tree number, category or descriptor UI found in the data."""


@dataclass(frozen=True)
class Root:
	"""A branch to expand: what was asked for and the tree numbers it stands for.

	``label`` names it for people: the descriptor's name, or the category.
	"""

	query: str
	tree_numbers: tuple[str, ...]
	label: str


def resolve_roots(descriptors, queries):
	"""Resolve each query to a ``Root``.

	A query is a tree number (``C04``), a category letter (``C``), or a
	descriptor UI (``D009369``), which stands for every tree number of
	that descriptor.

	Args:
		descriptors: ``{ui: Descriptor}``, as ``read_descriptors`` returns.
		queries: The roots asked for.

	Raises:
		UnknownRootError: If a query is malformed, names a tree number or
			UI not in ``descriptors``, or a UI with no tree numbers.
	"""
	by_tree_number = {
		number: descriptor
		for descriptor in descriptors.values()
		for number in descriptor.tree_numbers
	}

	roots = []

	for raw in queries:
		query = raw.strip().upper()

		if CATEGORY.match(query):
			if not any(number.startswith(query) for number in by_tree_number):
				raise UnknownRootError(f"No tree numbers in category {query!r}")

			roots.append(Root(query, (query,), f"category {query}"))

		elif TREE_NUMBER.match(query):
			descriptor = by_tree_number.get(query)

			if descriptor is None:
				raise UnknownRootError(f"No descriptor has tree number {query!r}")

			roots.append(Root(query, (query,), descriptor.name))

		elif DESCRIPTOR_UI.match(query):
			descriptor = descriptors.get(query)

			if descriptor is None:
				raise UnknownRootError(f"No descriptor with UI {query!r}")

			if not descriptor.tree_numbers:
				raise UnknownRootError(f"{query} ({descriptor.name}) has no tree numbers")

			roots.append(Root(query, descriptor.tree_numbers, descriptor.name))

		else:
			raise UnknownRootError(
				f"Not a tree number, category or descriptor UI: {raw!r} (expected e.g. C04, C or D009369)"
			)

	return roots


def is_under(tree_number, root):
	"""Return True if ``tree_number`` is ``root`` or below it.

	``root`` is a tree number or a category letter.
	"""
	if CATEGORY.match(root):
		return tree_number.startswith(root)

	return tree_number == root or tree_number.startswith(root + ".")


def descriptors_under(descriptors, roots):
	"""Return the descriptors with a tree number under any of ``roots``, sorted by UI.

	Args:
		descriptors: ``{ui: Descriptor}`` or any iterable of ``Descriptor``.
		roots: ``Root`` objects from ``resolve_roots``, or plain tree
			numbers and category letters.
	"""
	if isinstance(descriptors, dict):
		descriptors = descriptors.values()

	prefixes = tuple(
		number
		for root in roots
		for number in (root.tree_numbers if isinstance(root, Root) else (root,))
	)

	found = [
		descriptor
		for descriptor in descriptors
		if any(is_under(number, prefix) for number in descriptor.tree_numbers for prefix in prefixes)
	]

	return sorted(found, key=lambda descriptor: descriptor.ui)
