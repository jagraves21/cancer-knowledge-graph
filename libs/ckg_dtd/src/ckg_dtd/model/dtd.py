from __future__ import annotations

from collections.abc import Iterator

from ..exceptions import (
	DuplicateAttributeError,
	DuplicateElementError,
	ElementNotFoundError,
)

from .attribute import Attribute

from .content import (
	AnyContent,
	Choice,
	ContentModel,
	ElementReference,
	EmptyContent,
	MixedContent,
	Occurrence,
	Pcdata,
	Sequence,
)

from .element import Element


class DTD:
	"""A semantic representation of a Document Type Definition."""

	def __init__(self) -> None:
		"""Create an empty DTD."""

		self._elements: dict[str, Element] = {}

	@property
	def elements(self) -> tuple[Element, ...]:
		"""Return all elements in the DTD in declaration order."""

		return tuple(self._elements.values())

	@property
	def declared_elements(self) -> tuple[Element, ...]:
		"""Return elements that have actual element declarations."""

		return tuple(
			element
			for element in self._elements.values()
			if element.is_declared
		)

	@property
	def unresolved_elements(self) -> tuple[Element, ...]:
		"""Return elements referenced but not actually declared."""

		return tuple(
			element
			for element in self._elements.values()
			if not element.is_declared
		)

	@property
	def element_names(self) -> tuple[str, ...]:
		"""Return the names of all elements in the DTD."""

		return tuple(self._elements)

	def element(self, name: str) -> Element:
		"""Return an element by name.

		Raises:
			ElementNotFoundError: If the element does not exist.
		"""

		return self[name]

	def has_element(self, name: str) -> bool:
		"""Return whether an element with the given name exists."""

		return name in self._elements

	def add_element(
		self,
		name: str,
		content_model: ContentModel | None = None,
	) -> Element:
		"""Add an element declaration to the DTD.

		If an element was previously encountered only as a reference from
		another content model, that existing element is completed rather
		than replaced.

		Args:
			name: The name of the element.
			content_model: The content model declared for the element.

		Returns:
			The canonical Element object for the declaration.

		Raises:
			DuplicateElementError: If the element has already been declared.
		"""

		existing = self._elements.get(name)

		if existing is not None:
			if existing.is_declared:
				raise DuplicateElementError(
					f"Element {name!r} is already declared in this DTD"
				)

			existing._declare(content_model)

			if content_model is not None:
				self._update_relationships(existing, content_model)

			return existing

		element = Element(
			name=name,
			_content_model=content_model,
			_dtd=self,
			_declared=True,
		)

		self._elements[name] = element

		if content_model is not None:
			self._update_relationships(element, content_model)

		return element

	def set_content_model(
		self,
		element: Element | str,
		content_model: ContentModel,
	) -> None:
		"""Set or replace an element's content model.

		The element must belong to this DTD and must already be declared.

		Args:
			element: The element or element name to update.
			content_model: The new content model.

		Raises:
			ElementNotFoundError: If an element name is not declared.
			ValueError: If an element belonging to another DTD is supplied.
			TypeError: If the content model contains an unsupported model type.
		"""

		target = self._get_owned_element(element)

		if not target.is_declared:
			raise ElementNotFoundError(
				f"Element {target.name!r} is not declared in this DTD"
			)

		# Validate the complete content model before changing the element.
		self._element_names(content_model)

		self._remove_relationships(target)
		target._set_content_model(content_model)
		self._update_relationships(target, content_model)

	def add_attribute(
		self,
		element: Element | str,
		attribute: Attribute,
	) -> None:
		"""Add an attribute declaration to an element.

		Args:
			element: The element or element name receiving the attribute.
			attribute: The attribute declaration to add.

		Raises:
			ElementNotFoundError: If an element name is not declared.
			ValueError: If an element belonging to another DTD is supplied.
			DuplicateAttributeError: If an attribute with the same name is
				already declared on the element.
		"""

		target = self._get_owned_element(element)

		if target._has_attribute(attribute.name):
			raise DuplicateAttributeError(
				f"Attribute {attribute.name!r} is already declared on "
				f"element {target.name!r}"
			)

		target._add_attribute(attribute)

	def get_attribute(
		self,
		element: Element | str,
		name: str,
	) -> Attribute:
		"""Return an attribute declared on an element.

		Args:
			element: The element or element name.
			name: The attribute name.

		Returns:
			The requested attribute.

		Raises:
			ElementNotFoundError: If the element does not exist.
			ValueError: If an element belonging to another DTD is supplied.
			AttributeNotFoundError: If the attribute does not exist.
		"""

		target = self._get_owned_element(element)

		return target.attribute(name)

	def _get_owned_element(self, element: Element | str) -> Element:
		"""Resolve an element and ensure that this DTD owns it."""

		if isinstance(element, str):
			return self[element]

		if element.dtd is not self:
			raise ValueError(
				f"Element {element.name!r} does not belong to this DTD"
			)

		return element

	def _remove_relationships(self, element: Element) -> None:
		"""Remove all relationships associated with an element."""

		for child in element.children:
			child._remove_parent(element)

		for parent in element.parents:
			parent._remove_child(element)

		element._clear_parents()
		element._clear_children()

	def _update_relationships(
		self,
		element: Element,
		content_model: ContentModel,
	) -> None:
		"""Update direct parent/child relationships from a content model."""

		for child_name in self._element_names(content_model):
			child = self._get_or_create_element(child_name)

			element._add_child(child)
			child._add_parent(element)

	def _get_or_create_element(self, name: str) -> Element:
		"""Return the canonical element for a name, creating a reference if needed."""

		existing = self._elements.get(name)

		if existing is not None:
			return existing

		element = Element(
			name=name,
			_dtd=self,
			_declared=False,
		)

		self._elements[name] = element

		return element

	def _element_names(self, content_model: ContentModel) -> tuple[str, ...]:
		"""Return the distinct element names referenced by a content model."""

		names: list[str] = []
		seen: set[str] = set()

		def add(name: str) -> None:
			if name not in seen:
				seen.add(name)
				names.append(name)

		def visit(model: ContentModel) -> None:
			if isinstance(model, ElementReference):
				add(model.name)
				return

			if isinstance(model, (EmptyContent, AnyContent, Pcdata)):
				return

			if isinstance(model, (Sequence, Choice)):
				for term in model.terms:
					visit(term)
				return

			if isinstance(model, Occurrence):
				visit(model.term)
				return

			if isinstance(model, MixedContent):
				for element in model.elements:
					add(element.name)
				return

			raise TypeError(
				f"Unsupported content model type: {type(model).__name__}"
			)

		visit(content_model)

		return tuple(names)

	def __contains__(self, name: str) -> bool:
		"""Return whether an element with the given name exists."""

		return name in self._elements

	def __getitem__(self, name: str) -> Element:
		"""Return the element with the given name.

		Raises:
			ElementNotFoundError: If the element does not exist.
		"""

		try:
			return self._elements[name]
		except KeyError as exc:
			raise ElementNotFoundError(
				f"Element {name!r} does not exist in this DTD"
			) from exc

	def __iter__(self) -> Iterator[Element]:
		"""Iterate over elements in declaration order."""

		return iter(self._elements.values())

	def __len__(self) -> int:
		"""Return the number of elements in the DTD."""

		return len(self._elements)

	def __str__(self) -> str:
		"""Return a compact human-readable description of the DTD."""

		elements = [
			element.name
			for element in self._elements.values()
			if element.is_declared
		]

		limit = 3
		shown = elements[:limit]

		lines = [f"DTD ({len(elements)} elements)"]
		lines.extend(f"  {name}" for name in shown)

		remaining = len(elements) - len(shown)

		if remaining > 0:
			lines.append(f"  ... {remaining} more")

		return "\n".join(lines)

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the DTD."""

		return f"DTD(elements={len(self._elements)})"

