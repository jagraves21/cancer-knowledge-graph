import pytest

from ckg_dtd.util.cardinality import combine_cardinalities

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

		# A branch of a repeated choice may never be taken.
		assert element_cardinalities(dtd, content_model) == [
			(dtd["A"], "*"),
			(dtd["B"], "*"),
			(dtd["C"], "1"),
		]

	def test_outer_and_inner_occurrences_combine(self):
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

	def test_nested_occurrences_combine(self):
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
			(dtd["A"], "*"),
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


@pytest.mark.parametrize(
	"outer, inner, expected",
	[
		("1", "1", "1"),
		("1", "?", "?"),
		("1", "+", "+"),
		("1", "*", "*"),
		("?", "1", "?"),
		("?", "?", "?"),
		("?", "+", "*"),
		("?", "*", "*"),
		("+", "1", "+"),
		("+", "?", "*"),
		("+", "+", "+"),
		("+", "*", "*"),
		("*", "1", "*"),
		("*", "?", "*"),
		("*", "+", "*"),
		("*", "*", "*"),
	],
)
def test_combine_cardinalities(outer, inner, expected):
	assert combine_cardinalities(outer, inner) == expected


class TestCombinedOccurrences:
	@staticmethod
	def cardinalities(content):
		from ckg_dtd import LxmlParser

		source = f"<!ELEMENT R {content}>\n" + "".join(
			f"<!ELEMENT {name} (#PCDATA)>\n" for name in "ABCD"
		)
		dtd = LxmlParser().parse_string(source)

		return [
			(element.name, cardinality)
			for element, cardinality in element_cardinalities(dtd, dtd["R"].content_model)
		]

	def test_repeated_choice_branches_are_optional(self):
		assert self.cardinalities("((A | B)+, C)") == [("A", "*"), ("B", "*"), ("C", "1")]

	def test_optional_repeat(self):
		assert self.cardinalities("((A+)?, B)") == [("A", "*"), ("B", "1")]

	def test_repeated_optional(self):
		assert self.cardinalities("((A?)+, B)") == [("A", "*"), ("B", "1")]

	def test_repeated_sequence_keeps_inner_optional(self):
		assert self.cardinalities("((A, B?)+)") == [("A", "+"), ("B", "*")]

	def test_single_branch_group_is_not_optional(self):
		assert self.cardinalities("((A), B)") == [("A", "1"), ("B", "1")]
