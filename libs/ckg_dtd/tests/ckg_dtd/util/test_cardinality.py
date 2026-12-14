import pytest

from ckg_dtd import (
	Choice,
	DTD,
	EmptyContent,
	ElementReference,
	Occurrence,
	OccurrenceKind,
	Sequence,
	element_cardinalities,
)


class TestElementCardinalities:
	def ref(self, name: str) -> ElementReference:
		return ElementReference(name)

	def test_required_elements(self):
		dtd = DTD()

		for name in ("A", "B", "C"):
			dtd.add_element(name)

		content_model = Sequence((
			self.ref("A"),
			self.ref("B"),
			self.ref("C"),
		))

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "1"),
			(dtd["B"], "1"),
			(dtd["C"], "1"),
		]

	def test_optional_elements(self):
		dtd = DTD()

		for name in ("A", "B"):
			dtd.add_element(name)

		content_model = Sequence((
			Occurrence(self.ref("A"), OccurrenceKind.OPTIONAL),
			Occurrence(self.ref("B"), OccurrenceKind.OPTIONAL),
		))

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "?"),
			(dtd["B"], "?"),
		]

	def test_zero_or_more_elements(self):
		dtd = DTD()

		for name in ("A", "B"):
			dtd.add_element(name)

		content_model = Sequence((
			Occurrence(self.ref("A"), OccurrenceKind.ZERO_OR_MORE),
			Occurrence(self.ref("B"), OccurrenceKind.ZERO_OR_MORE),
		))

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "*"),
			(dtd["B"], "*"),
		]

	def test_one_or_more_elements(self):
		dtd = DTD()

		for name in ("A", "B"):
			dtd.add_element(name)

		content_model = Sequence((
			Occurrence(self.ref("A"), OccurrenceKind.ONE_OR_MORE),
			Occurrence(self.ref("B"), OccurrenceKind.ONE_OR_MORE),
		))

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "+"),
			(dtd["B"], "+"),
		]

	def test_occurrence_applies_to_choice(self):
		dtd = DTD()

		for name in ("A", "B", "C"):
			dtd.add_element(name)

		content_model = Sequence((
			Occurrence(
				Choice((
					self.ref("A"),
					self.ref("B"),
				)),
				OccurrenceKind.ONE_OR_MORE,
			),
			self.ref("C"),
		))

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "+"),
			(dtd["B"], "+"),
			(dtd["C"], "1"),
		]

	def test_outer_occurrence_overrides_inner_occurrence(self):
		dtd = DTD()

		for name in ("A", "B"):
			dtd.add_element(name)

		content_model = Occurrence(
			Choice((
				Occurrence(
					self.ref("A"),
					OccurrenceKind.ONE_OR_MORE,
				),
				Occurrence(
					self.ref("B"),
					OccurrenceKind.OPTIONAL,
				),
			)),
			OccurrenceKind.ZERO_OR_MORE,
		)

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "*"),
			(dtd["B"], "*"),
		]

	def test_nested_outer_occurrence_overrides_inner_occurrences(self):
		dtd = DTD()

		for name in ("A", "B", "C"):
			dtd.add_element(name)

		content_model = Occurrence(
			Choice((
				Occurrence(
					Choice((
						Occurrence(
							self.ref("A"),
							OccurrenceKind.ONE_OR_MORE,
						),
						Occurrence(
							self.ref("B"),
							OccurrenceKind.OPTIONAL,
						),
					)),
					OccurrenceKind.ONE_OR_MORE,
				),
				self.ref("C"),
			)),
			OccurrenceKind.ZERO_OR_MORE,
		)

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "*"),
			(dtd["B"], "*"),
			(dtd["C"], "*"),
		]

	def test_duplicate_elements_are_preserved(self):
		dtd = DTD()

		for name in ("A", "B"):
			dtd.add_element(name)

		content_model = Choice((
			Occurrence(
				Choice((
					self.ref("A"),
					self.ref("B"),
				)),
				OccurrenceKind.ZERO_OR_MORE,
			),
			Occurrence(
				self.ref("A"),
				OccurrenceKind.ONE_OR_MORE,
			),
		))

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "*"),
			(dtd["B"], "*"),
			(dtd["A"], "+"),
		]

	def test_empty_content_returns_no_elements(self):
		dtd = DTD()
		dtd.add_element("A")

		content_model = EmptyContent()

		assert element_cardinalities(dtd, content_model) == []

	@pytest.mark.parametrize(
		"kind, expected",
		[
			(OccurrenceKind.OPTIONAL, "?"),
			(OccurrenceKind.ZERO_OR_MORE, "*"),
			(OccurrenceKind.ONE_OR_MORE, "+"),
		],
	)
	def test_occurrence_kinds(
		self,
		kind: OccurrenceKind,
		expected: str,
	):
		dtd = DTD()
		dtd.add_element("A")

		content_model = Occurrence(
			self.ref("A"),
			kind,
		)

		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], expected),
		]

