from ..model import (
	AnyContent,
	Choice,
	ContentModel,
	DTD,
	Element,
	ElementReference,
	EmptyContent,
	MixedContent,
	Occurrence,
	Pcdata,
	Sequence,
)


# A cardinality is a (minimum, maximum) pair of occurrence counts, with
# minimum in {0, 1} and maximum in {1, MANY}. Working with bounds makes
# nesting a matter of multiplying them, instead of special cases.
MANY = 2

_SYMBOLS = {
	(1, 1): "1",
	(0, 1): "?",
	(1, MANY): "+",
	(0, MANY): "*",
}

_BOUNDS = {symbol: bounds for bounds, symbol in _SYMBOLS.items()}


def combine_cardinalities(outer: str, inner: str) -> str:
	"""Return the cardinality of an ``inner`` term nested in an ``outer`` one.

	The minimums and maximums multiply: a term that may be absent stays
	optional, and a term that may repeat stays repeatable. For example
	``(A+)?`` and ``(A?)+`` are both ``*``, and ``(A?)?`` is ``?``.
	"""

	outer_min, outer_max = _BOUNDS[outer]
	inner_min, inner_max = _BOUNDS[inner]

	return _SYMBOLS[(
		outer_min * inner_min,
		min(outer_max * inner_max, MANY),
	)]


def element_cardinalities(
	dtd: DTD,
	content_model: ContentModel,
) -> list[tuple[Element, str]]:
	"""Return elements and their effective cardinalities.

	Cardinalities are represented by:

		1   exactly one
		?   zero or one
		*   zero or more
		+   one or more

	The effective cardinality of an element is the combination of every
	occurrence indicator between it and the root of the content model
	(see ``combine_cardinalities``). A branch of a choice with more than
	one branch is optional, because another branch may be taken instead.

	Duplicate element references are preserved when an element occurs
	in multiple branches or positions of the content model.

	For example:

		(A | B)
		-> [(A, "?"), (B, "?")]

		(A | B)+, C
		-> [(A, "*"), (B, "*"), (C, "1")]

		(A+)?
		-> [(A, "*")]

		(A+ | B?)*
		-> [(A, "*"), (B, "*")]

		((Pagination, ELocationID*) | ELocationID+)
		-> [
			(Pagination, "?"),
			(ELocationID, "*"),
			(ELocationID, "*"),
		]
	"""

	result: list[tuple[Element, str]] = []

	def visit(model: ContentModel, cardinality: str) -> None:
		if isinstance(model, ElementReference):
			result.append((dtd[model.name], cardinality))
			return

		if isinstance(model, Occurrence):
			visit(
				model.term,
				combine_cardinalities(cardinality, model.kind.value),
			)
			return

		if isinstance(model, Sequence):
			for term in model.terms:
				visit(term, cardinality)
			return

		if isinstance(model, Choice):
			if len(model.terms) > 1:
				cardinality = combine_cardinalities(cardinality, "?")

			for term in model.terms:
				visit(term, cardinality)
			return

		if isinstance(model, MixedContent):
			for element in model.elements:
				result.append((dtd[element.name], "*"))
			return

		if isinstance(model, (EmptyContent, AnyContent, Pcdata)):
			return

		raise TypeError(
			f"Unsupported content model type: "
			f"{type(model).__name__}"
		)

	visit(content_model, "1")

	return result
