"""Decide what to generate for each DTD element.

This module turns a ``DTD`` into ``ViewSpec`` objects: plain data that
says which class, base class, child attributes and XML attributes each
element gets. ``render`` then turns the specs into source code. Keeping
the two apart means the decisions can be tested without parsing code.
"""

from dataclasses import dataclass

from ..model import (
	DTD,
	Element,
	ElementReference,
	MixedContent,
	Occurrence,
	OccurrenceKind,
	Pcdata,
)
from ..util import element_cardinalities

from .config import GeneratorConfig
from .naming import attribute_name, class_name


TEXT_BASE = "TextView"
COLLECTION_BASE = "CollectionView"
DEFAULT_BASE = "XmlView"


@dataclass(frozen=True)
class ChildSpec:
	"""One child descriptor: ``name = child(tag, cardinality, view)``."""

	name: str
	tag: str
	cardinality: str
	view: str


@dataclass(frozen=True)
class AttributeSpec:
	"""One attribute descriptor: ``name = attribute(xml_name, ...)``."""

	name: str
	xml_name: str
	required: bool
	default: str | None


@dataclass(frozen=True)
class ViewSpec:
	"""Everything needed to write one view class."""

	class_name: str
	tag: str
	base: str
	declaration: str
	children: tuple[ChildSpec, ...]
	attributes: tuple[AttributeSpec, ...]
	items: str | None = None


def plan_views(dtd: DTD, config: GeneratorConfig) -> tuple[ViewSpec, ...]:
	"""Return one ``ViewSpec`` per generated element, sorted by class name.

	Elements that are ignored or only referenced (never declared) are
	skipped, and children referring to them get no descriptor.

	Raises:
		ValueError: If two elements map to the same class name, or two
			descriptors on one class map to the same attribute name.
	"""

	elements = [
		element
		for element in dtd.elements
		if element.is_declared
		and element.name not in config.ignored_elements
	]

	generated = {element.name for element in elements}
	class_names = _class_names(elements)

	specs = [
		_plan_view(dtd, element, generated, class_names, config)
		for element in elements
	]

	return tuple(sorted(specs, key=lambda spec: spec.class_name))


def child_cardinalities(dtd: DTD, element: Element) -> dict[str, str]:
	"""Return each distinct child of ``element`` with its cardinality.

	When a child appears more than once in the content model, such as
	``ELocationID`` in ``((Pagination, ELocationID*) | ELocationID+)``,
	the result may repeat and is only required if every occurrence is.
	"""

	if element.content_model is None:
		return {}

	merged: dict[str, str] = {}

	for child, cardinality in element_cardinalities(dtd, element.content_model):
		if child.name in merged:
			merged[child.name] = _merge(merged[child.name], cardinality)
		else:
			merged[child.name] = cardinality

	return merged


def _merge(first: str, second: str) -> str:
	required = first in ("1", "+") and second in ("1", "+")
	return "+" if required else "*"


def _class_names(elements: list[Element]) -> dict[str, str]:
	names: dict[str, str] = {}
	owners: dict[str, str] = {}

	for element in elements:
		name = class_name(element.name)

		if name in owners:
			raise ValueError(
				f"Elements {owners[name]!r} and {element.name!r} "
				f"both map to class name {name!r}"
			)

		owners[name] = element.name
		names[element.name] = name

	return names


def _plan_view(
	dtd: DTD,
	element: Element,
	generated: set[str],
	class_names: dict[str, str],
	config: GeneratorConfig,
) -> ViewSpec:
	children = tuple(
		ChildSpec(
			name=attribute_name(tag),
			tag=tag,
			cardinality=cardinality,
			view=class_names[tag],
		)
		for tag, cardinality in child_cardinalities(dtd, element).items()
		if tag in generated
	)

	attributes = _attributes(element, {child.name for child in children})

	_check_unique(element, children, attributes)

	items = _collection_items(element, children)

	if element.name in config.base_classes:
		base = config.base_classes[element.name]
	elif _has_text(element):
		base = TEXT_BASE
	elif items is not None:
		base = COLLECTION_BASE
	else:
		base = DEFAULT_BASE

	return ViewSpec(
		class_name=class_names[element.name],
		tag=element.name,
		base=base,
		declaration=_declaration(element),
		children=children,
		attributes=attributes,
		items=items if base == COLLECTION_BASE else None,
	)


def _attributes(element: Element, taken: set[str]) -> tuple[AttributeSpec, ...]:
	specs = []

	for declared in sorted(element.attributes, key=lambda item: item.name):
		name = attribute_name(declared.name)

		# An attribute named like a child element (e.g. both a
		# <Type> child and a Type="..." attribute) gets a suffix.
		if name in taken:
			name = f"{name.rstrip('_')}_attribute"

		specs.append(
			AttributeSpec(
				name=name,
				xml_name=declared.name,
				required=declared.default.is_required,
				default=declared.default.value,
			)
		)

	return tuple(specs)


def _check_unique(element, children, attributes) -> None:
	seen: set[str] = set()

	for spec in (*children, *attributes):
		if spec.name in seen:
			raise ValueError(
				f"Element {element.name!r} has two members "
				f"named {spec.name!r}"
			)

		seen.add(spec.name)


def _has_text(element: Element) -> bool:
	return isinstance(element.content_model, (Pcdata, MixedContent))


def _collection_items(element: Element, children) -> str | None:
	"""Return the child attribute name if the element is a list wrapper.

	A list wrapper's content is exactly one repeated child, such as
	``AuthorList (Author+)`` or ``KeywordList (Keyword*)``.
	"""

	model = element.content_model

	if not (
		isinstance(model, Occurrence)
		and isinstance(model.term, ElementReference)
		and model.kind in (OccurrenceKind.ZERO_OR_MORE, OccurrenceKind.ONE_OR_MORE)
	):
		return None

	for child in children:
		if child.tag == model.term.name:
			return child.name

	return None


def _declaration(element: Element) -> str:
	content = str(element.content_model)

	if content not in ("EMPTY", "ANY") and not content.startswith("("):
		content = f"({content})"

	lines = [f"<!ELEMENT {element.name} {content}>"]

	for declared in sorted(element.attributes, key=lambda item: item.name):
		lines.append(f"<!ATTLIST {element.name} {declared}>")

	return "\n".join(lines)
