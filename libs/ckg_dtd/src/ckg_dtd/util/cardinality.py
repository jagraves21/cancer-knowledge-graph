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

	An occurrence indicator applies to every element contained within
	the term it modifies. An outer occurrence indicator overrides an
	inner occurrence indicator.

	A Choice makes each branch optional when it does not itself have
	an explicit outer occurrence indicator. An explicit occurrence
	inside a choice branch is preserved.

	Duplicate element references are preserved when an element occurs
	in multiple branches or positions of the content model.

	For example:

		(A | B)
		-> [(A, "?"), (B, "?")]

		(A | B)+ C
		-> [(A, "+"), (B, "+"), (C, "1")]

		(A+ | B?)*
		-> [(A, "*"), (B, "*")]

		((A | B)+ | C)*
		-> [(A, "*"), (B, "*"), (C, "*")]

		((Pagination, ELocationID*) | ELocationID+)
		-> [
			(Pagination, "?"),
			(ELocationID, "*"),
			(ELocationID, "+"),
		]
	"""

	result: list[tuple[Element, str]] = []

	def optionalize(cardinality: str) -> str:
		"""Make a branch optional without overriding its upper bound."""

		if cardinality == "1":
			return "?"

		if cardinality == "?":
			return "?"

		if cardinality == "+":
			return "*"

		if cardinality == "*":
			return "*"

		raise ValueError(
			f"Unsupported cardinality: {cardinality}"
		)

	def visit(
		model: ContentModel,
		cardinality: str = "1",
		choice_branch: bool = False,
	) -> None:
		if isinstance(model, ElementReference):
			effective_cardinality = cardinality

			if choice_branch:
				effective_cardinality = optionalize(
					effective_cardinality
				)

			result.append((
				dtd[model.name],
				effective_cardinality,
			))
			return

		if isinstance(model, Occurrence):
			# An explicit occurrence indicator overrides an outer
			# cardinality, except when an outer occurrence has already
			# established the effective cardinality.
			if cardinality == "1":
				effective_cardinality = model.kind.value
			else:
				effective_cardinality = cardinality

			visit(
				model.term,
				effective_cardinality,
				choice_branch=False,
			)
			return

		if isinstance(model, Sequence):
			for term in model.terms:
				visit(
					term,
					cardinality,
					choice_branch=choice_branch,
				)
			return

		if isinstance(model, Choice):
			# If this Choice is not already controlled by an outer
			# occurrence indicator, each branch is optional.
			branch_is_optional = cardinality == "1"

			for term in model.terms:
				visit(
					term,
					cardinality,
					choice_branch=branch_is_optional,
				)
			return

		if isinstance(model, MixedContent):
			for element in model.elements:
				result.append((
					dtd[element.name],
					"*",
				))
			return

		if isinstance(model, (EmptyContent, AnyContent, Pcdata)):
			return

		raise TypeError(
			f"Unsupported content model type: "
			f"{type(model).__name__}"
		)

	visit(content_model)

	return result

