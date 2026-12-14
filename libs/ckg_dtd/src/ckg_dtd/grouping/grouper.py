from __future__ import annotations

from collections.abc import Iterable

from ..exceptions import ElementNotFoundError
from ..model import DTD, Element

from .disjoint_set import DisjointSetUnion
from .rules import GroupingRule


class ElementGrouper:
	"""Apply grouping rules to a DTD model."""

	def __init__(
		self,
		*rules: GroupingRule,
	) -> None:
		self._rules = rules

	def apply(
		self,
		model: DTD,
		excluded_elements: Iterable[Element | str] = (),
	) -> DisjointSetUnion[Element]:
		"""Apply all grouping rules and return the resulting DSU."""

		elements = tuple(model.elements)
		excluded_elements = self._normalize_excluded_elements(
			model,
			excluded_elements,
		)

		groups = DisjointSetUnion(elements)

		for rule in self._rules:
			rule.apply(
				model,
				groups,
				excluded_elements,
			)

		return groups

	@staticmethod
	def _normalize_excluded_elements(
		model: DTD,
		excluded_elements: Iterable[Element | str],
	) -> frozenset[Element]:
		"""Normalize excluded elements to canonical DTD elements."""

		normalized: set[Element] = set()

		for excluded in excluded_elements:
			if isinstance(excluded, str):
				try:
					element = model[excluded]
				except (KeyError, ElementNotFoundError) as exc:
					raise ValueError(
						f"Excluded element {excluded!r} "
						"does not exist in the DTD"
					) from exc

			elif isinstance(excluded, Element):
				if excluded.dtd is not model:
					raise ValueError(
						f"Excluded element {excluded.name!r} "
						"does not belong to this DTD"
					)

				try:
					element = model[excluded.name]
				except (KeyError, ElementNotFoundError) as exc:
					raise ValueError(
						f"Excluded element {excluded.name!r} "
						"cannot be normalized in this DTD"
					) from exc

			else:
				raise TypeError(
					"Excluded elements must be str or Element, "
					f"not {type(excluded).__name__}"
				)

			normalized.add(element)

		return frozenset(normalized)

