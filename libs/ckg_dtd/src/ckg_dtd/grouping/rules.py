from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator

from ..model import (
	DTD,
	Element,
	MixedContent,
	Pcdata,
)

from .disjoint_set import DisjointSetUnion


class GroupingRule(ABC):
	"""Base class for an element grouping rule."""

	def __init__(
		self,
		debug: bool = False,
	) -> None:
		self.debug = debug

	@abstractmethod
	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		"""Apply the rule to the model."""
		raise NotImplementedError

	@staticmethod
	def _is_excluded(
		element: Element,
		excluded_elements: frozenset[Element],
	) -> bool:
		return element in excluded_elements

	@classmethod
	def _parents(
		cls,
		element: Element,
		excluded_elements: frozenset[Element],
	) -> Iterator[Element]:
		for parent in element.parents:
			if not cls._is_excluded(
				parent,
				excluded_elements,
			):
				yield parent

	@classmethod
	def _children(
		cls,
		element: Element,
		excluded_elements: frozenset[Element],
	) -> Iterator[Element]:
		for child in element.children:
			if not cls._is_excluded(
				child,
				excluded_elements,
			):
				yield child

	@staticmethod
	def _contains_pcdata(
		element: Element,
	) -> bool:
		"""Return whether an element directly contains PCDATA."""

		return isinstance(
			element.content_model,
			(Pcdata, MixedContent),
		)

	def _skip(
		self,
		element: Element,
		reason: str,
	) -> None:
		if not self.debug:
			return

		print(
			f"SKIPPING {element.name} "
			f"({reason})"
		)

	def _merge(
		self,
		groups: DisjointSetUnion[Element],
		element: Element,
		parent: Element,
	) -> None:
		if self.debug:
			print(
				f"MERGING {element.name} → "
				f"{parent.name}"
			)

		groups.union(
			parent,
			element,
		)


class GroupLeafPcdataChildRule(GroupingRule):
	"""Group a child with its only parent when the child
	has no children and directly contains PCDATA.
	"""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for child in model.elements:
			if self._is_excluded(
				child,
				excluded_elements,
			):
				continue

			parents = tuple(
				self._parents(
					child,
					excluded_elements,
				)
			)

			if len(parents) != 1:
				self._skip(
					child,
					f"{len(parents)} parents",
				)
				continue

			children = tuple(
				self._children(
					child,
					excluded_elements,
				)
			)

			if children:
				self._skip(
					child,
					f"{len(children)} children",
				)
				continue

			if not self._contains_pcdata(child):
				self._skip(
					child,
					"no PCDATA",
				)
				continue

			self._merge(
				groups,
				child,
				parents[0],
			)


class GroupSinglePcdataChildRule(GroupingRule):
	"""Group an element with its only child when that child
	directly contains PCDATA.
	"""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for element in model.elements:
			if self._is_excluded(
				element,
				excluded_elements,
			):
				continue

			children = tuple(
				self._children(
					element,
					excluded_elements,
				)
			)

			if len(children) != 1:
				self._skip(
					element,
					f"{len(children)} children",
				)
				continue

			child = children[0]

			if not self._contains_pcdata(child):
				self._skip(
					element,
					f"child {child.name} has no "
					"PCDATA",
				)
				continue

			self._merge(
				groups,
				child,
				element,
			)


class GroupParentWithPcdataChildrenRule(GroupingRule):
	"""Group an element with its only parent when all of its
	children directly contain PCDATA.
	"""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for element in model.elements:
			if self._is_excluded(
				element,
				excluded_elements,
			):
				continue

			parents = tuple(
				self._parents(
					element,
					excluded_elements,
				)
			)

			if len(parents) != 1:
				self._skip(
					element,
					f"{len(parents)} parents",
				)
				continue

			children = tuple(
				self._children(
					element,
					excluded_elements,
				)
			)

			if not children:
				self._skip(
					element,
					"no children",
				)
				continue

			if not all(
				self._contains_pcdata(child)
				for child in children
			):
				self._skip(
					element,
					"not all children contain "
					"PCDATA",
				)
				continue

			self._merge(
				groups,
				element,
				parents[0],
			)


class GroupPcdataRule(GroupingRule):
	"""Group an element with its only parent when the element
	directly contains PCDATA.
	"""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for element in model.elements:
			if self._is_excluded(
				element,
				excluded_elements,
			):
				continue

			parents = tuple(
				self._parents(
					element,
					excluded_elements,
				)
			)

			if len(parents) != 1:
				self._skip(
					element,
					f"{len(parents)} parents",
				)
				continue

			if not self._contains_pcdata(element):
				self._skip(
					element,
					"no PCDATA",
				)
				continue

			self._merge(
				groups,
				element,
				parents[0],
			)


class GroupPcdataParentRule(GroupingRule):
	"""Group an element with its only parent when the parent
	directly contains PCDATA.
	"""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for element in model.elements:
			if self._is_excluded(
				element,
				excluded_elements,
			):
				continue

			parents = tuple(
				self._parents(
					element,
					excluded_elements,
				)
			)

			if len(parents) != 1:
				self._skip(
					element,
					f"{len(parents)} parents",
				)
				continue

			parent = parents[0]

			if not self._contains_pcdata(parent):
				self._skip(
					element,
					f"parent {parent.name} has "
					"no PCDATA",
				)
				continue

			self._merge(
				groups,
				element,
				parent,
			)


class GroupSingleChildRule(GroupingRule):
	"""Group an element with its only child."""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for element in model.elements:
			if self._is_excluded(
				element,
				excluded_elements,
			):
				continue

			children = tuple(
				self._children(
					element,
					excluded_elements,
				)
			)

			if len(children) != 1:
				self._skip(
					element,
					f"{len(children)} children",
				)
				continue

			child = children[0]

			self._merge(
				groups,
				child,
				element,
			)


class GroupSingleParentRule(GroupingRule):
	"""Group an element with its only parent."""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for element in model.elements:
			if self._is_excluded(
				element,
				excluded_elements,
			):
				continue

			parents = tuple(
				self._parents(
					element,
					excluded_elements,
				)
			)

			if len(parents) != 1:
				self._skip(
					element,
					f"{len(parents)} parents",
				)
				continue

			parent = parents[0]

			self._merge(
				groups,
				element,
				parent,
			)


class GroupChildPrefixRule(GroupingRule):
	"""Group a child with its only parent when the child name
	is a prefix of the parent name.
	"""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for child in model.elements:
			if self._is_excluded(
				child,
				excluded_elements,
			):
				continue

			parents = tuple(
				self._parents(
					child,
					excluded_elements,
				)
			)

			if len(parents) != 1:
				self._skip(
					child,
					f"{len(parents)} parents",
				)
				continue

			parent = parents[0]

			if not parent.name.startswith(child.name):
				self._skip(
					child,
					f"{child.name} is not a prefix "
					f"of {parent.name}",
				)
				continue

			self._merge(
				groups,
				child,
				parent,
			)


class GroupLeafChildRule(GroupingRule):
	"""Group a child with its only parent when the child
	has no children.
	"""

	def apply(
		self,
		model: DTD,
		groups: DisjointSetUnion[Element],
		excluded_elements: frozenset[Element],
	) -> None:
		for child in model.elements:
			if self._is_excluded(
				child,
				excluded_elements,
			):
				continue

			parents = tuple(
				self._parents(
					child,
					excluded_elements,
				)
			)

			if len(parents) != 1:
				self._skip(
					child,
					f"{len(parents)} parents",
				)
				continue

			children = tuple(
				self._children(
					child,
					excluded_elements,
				)
			)

			if children:
				self._skip(
					child,
					f"{len(children)} children",
				)
				continue

			self._merge(
				groups,
				child,
				parents[0],
			)

