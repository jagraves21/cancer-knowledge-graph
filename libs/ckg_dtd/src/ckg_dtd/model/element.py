from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..exceptions import (
	AttributeNotFoundError,
	ElementNotFoundError,
)

from .attribute import Attribute
from .content import ContentModel

if TYPE_CHECKING:
	from .dtd import DTD


@dataclass(eq=False, slots=True)
class Element:
	"""A declaration of an element in a DTD."""

	name: str
	_content_model: ContentModel | None = None
	_dtd: DTD | None = field(default=None, repr=False)
	_declared: bool = field(default=False, repr=False)
	_attributes: dict[str, Attribute] = field(
		default_factory=dict,
		repr=False,
	)
	_parents: dict[str, Element] = field(
		default_factory=dict,
		repr=False,
	)
	_children: dict[str, Element] = field(
		default_factory=dict,
		repr=False,
	)

	def __post_init__(self) -> None:
		"""Validate the element."""

		if not self.name:
			raise ValueError("Element name cannot be empty")

	@property
	def dtd(self) -> DTD | None:
		"""The DTD that owns this element."""

		return self._dtd

	@property
	def content_model(self) -> ContentModel | None:
		"""The content model declared for this element."""

		return self._content_model

	@property
	def attributes(self) -> tuple[Attribute, ...]:
		"""The attributes declared on this element."""

		return tuple(self._attributes.values())

	def attribute(self, name: str) -> Attribute:
		"""Return an attribute declared on this element.

		Raises:
			AttributeNotFoundError: If no attribute with the given name is
				declared.
		"""

		try:
			return self._attributes[name]
		except KeyError as exc:
			raise AttributeNotFoundError(
				f"Attribute {name!r} is not declared on element "
				f"{self.name!r}"
			) from exc

	def has_attribute(self, name: str) -> bool:
		"""Return whether an attribute with the given name exists."""

		return name in self._attributes

	@property
	def parents(self) -> tuple[Element, ...]:
		"""The elements that may directly contain this element."""

		return tuple(self._parents.values())

	def parent(self, name: str) -> Element:
		"""Return a parent element by name.

		Raises:
			ElementNotFoundError: If no parent with the given name exists.
		"""

		try:
			return self._parents[name]
		except KeyError as exc:
			raise ElementNotFoundError(
				f"Element {self.name!r} has no parent named {name!r}"
			) from exc

	@property
	def children(self) -> tuple[Element, ...]:
		"""The elements that may occur directly within this element."""

		return tuple(self._children.values())

	def child(self, name: str) -> Element:
		"""Return a child element by name.

		Raises:
			ElementNotFoundError: If no child with the given name exists.
		"""

		try:
			return self._children[name]
		except KeyError as exc:
			raise ElementNotFoundError(
				f"Element {self.name!r} has no child named {name!r}"
			) from exc

	@property
	def is_declared(self) -> bool:
		"""Whether this element has an actual element declaration."""

		return self._declared

	def _declare(
		self,
		content_model: ContentModel | None,
	) -> None:
		"""Complete the element declaration during model construction."""

		self._content_model = content_model
		self._declared = True

	def _add_attribute(self, attribute: Attribute) -> None:
		"""Add an attribute declaration during model construction."""

		self._attributes[attribute.name] = attribute

	def _has_attribute(self, name: str) -> bool:
		"""Return whether an attribute with the given name exists."""

		return name in self._attributes

	def _set_content_model(self, content_model: ContentModel) -> None:
		"""Set the content model during model construction."""

		self._content_model = content_model

	def _add_parent(self, parent: Element) -> None:
		"""Add a parent relationship during model construction."""

		self._parents.setdefault(parent.name, parent)

	def _remove_parent(self, parent: Element) -> None:
		"""Remove a parent relationship during model construction."""

		self._parents.pop(parent.name, None)

	def _add_child(self, child: Element) -> None:
		"""Add a child relationship during model construction."""

		self._children.setdefault(child.name, child)

	def _remove_child(self, child: Element) -> None:
		"""Remove a child relationship during model construction."""

		self._children.pop(child.name, None)

	def _clear_parents(self) -> None:
		"""Clear all parent relationships during model construction."""

		self._parents.clear()

	def _clear_children(self) -> None:
		"""Clear all child relationships during model construction."""

		self._children.clear()

	def __getitem__(self, name: str) -> Attribute:
		"""Return an attribute declared on this element."""

		return self.attribute(name)

	def __str__(self) -> str:
		"""Return a human-readable description of the element."""

		lines = [self.name]

		if self.content_model is None:
			lines.append("  Content Model: None")
		else:
			lines.append(f"  Content Model: ({self.content_model})")

		if self.attributes:
			lines.append("  Attributes:")

			for attribute in self.attributes:
				line = f"    {attribute}"
				lines.append(line)

		return "\n".join(lines)

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the element."""

		return (
			f"Element("
			f"name={self.name!r}, "
			f"content_model={self.content_model!r}, "
			f"declared={self.is_declared}"
			f")"
	)

