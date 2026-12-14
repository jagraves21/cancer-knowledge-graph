import pytest

from ckg_dtd import (
	AnyContent,
	Choice,
	ContentModel,
	ElementReference,
	EmptyContent,
	MixedContent,
	Occurrence,
	OccurrenceKind,
	Pcdata,
	Sequence,
)


class TestContentModel:
	def test_can_be_instantiated(self):
		content = ContentModel()

		assert isinstance(content, ContentModel)


class TestEmptyContent:
	def test_creates_empty_content(self):
		content = EmptyContent()

		assert isinstance(content, EmptyContent)
		assert isinstance(content, ContentModel)

	def test_is_frozen_dataclass(self):
		content = EmptyContent()

		assert content.__dataclass_params__.frozen


class TestAnyContent:
	def test_creates_any_content(self):
		content = AnyContent()

		assert isinstance(content, AnyContent)
		assert isinstance(content, ContentModel)

	def test_is_frozen_dataclass(self):
		content = AnyContent()

		assert content.__dataclass_params__.frozen


class TestPcdata:
	def test_creates_pcdata(self):
		content = Pcdata()

		assert isinstance(content, Pcdata)
		assert isinstance(content, ContentModel)

	def test_is_frozen_dataclass(self):
		content = Pcdata()

		assert content.__dataclass_params__.frozen


class TestElementReference:
	def test_creates_element_reference(self):
		reference = ElementReference("article")

		assert reference.name == "article"
		assert isinstance(reference, ContentModel)

	def test_empty_name_raises(self):
		with pytest.raises(ValueError):
			ElementReference("")

	def test_is_immutable(self):
		reference = ElementReference("article")

		with pytest.raises(AttributeError):
			reference.name = "book"


class TestSequence:
	def test_creates_sequence(self):
		first = ElementReference("title")
		second = ElementReference("author")

		sequence = Sequence(
			terms=(first, second),
		)

		assert sequence.terms == (first, second)
		assert isinstance(sequence, ContentModel)

	def test_preserves_term_order(self):
		first = ElementReference("title")
		second = ElementReference("author")
		third = ElementReference("date")

		sequence = Sequence(
			terms=(first, second, third),
		)

		assert sequence.terms == (
			first,
			second,
			third,
		)

	def test_empty_terms_raises(self):
		with pytest.raises(ValueError):
			Sequence(())

	def test_is_immutable(self):
		term = ElementReference("title")
		sequence = Sequence((term,))

		with pytest.raises(AttributeError):
			sequence.terms = (ElementReference("author"),)


class TestChoice:
	def test_creates_choice(self):
		first = ElementReference("book")
		second = ElementReference("article")

		choice = Choice(
			terms=(first, second),
		)

		assert choice.terms == (first, second)
		assert isinstance(choice, ContentModel)

	def test_preserves_term_order(self):
		first = ElementReference("book")
		second = ElementReference("article")
		third = ElementReference("report")

		choice = Choice(
			terms=(first, second, third),
		)

		assert choice.terms == (
			first,
			second,
			third,
		)

	def test_empty_terms_raises(self):
		with pytest.raises(ValueError):
			Choice(())

	def test_is_immutable(self):
		term = ElementReference("book")
		choice = Choice((term,))

		with pytest.raises(AttributeError):
			choice.terms = (ElementReference("article"),)


class TestOccurrenceKind:
	def test_values(self):
		assert OccurrenceKind.OPTIONAL.value == "?"
		assert OccurrenceKind.ZERO_OR_MORE.value == "*"
		assert OccurrenceKind.ONE_OR_MORE.value == "+"

	def test_members_are_distinct(self):
		assert (
			OccurrenceKind.OPTIONAL
			is not OccurrenceKind.ZERO_OR_MORE
		)

		assert (
			OccurrenceKind.ZERO_OR_MORE
			is not OccurrenceKind.ONE_OR_MORE
		)

		assert (
			OccurrenceKind.OPTIONAL
			is not OccurrenceKind.ONE_OR_MORE
		)


class TestOccurrence:
	def test_creates_occurrence(self):
		term = ElementReference("paragraph")

		occurrence = Occurrence(
			term=term,
			kind=OccurrenceKind.OPTIONAL,
		)

		assert occurrence.term is term
		assert occurrence.kind is OccurrenceKind.OPTIONAL
		assert isinstance(occurrence, ContentModel)

	def test_optional(self):
		term = ElementReference("paragraph")

		occurrence = Occurrence.optional(term)

		assert occurrence.term is term
		assert occurrence.kind is OccurrenceKind.OPTIONAL
		assert occurrence.is_optional
		assert not occurrence.is_zero_or_more
		assert not occurrence.is_one_or_more

	def test_zero_or_more(self):
		term = ElementReference("paragraph")

		occurrence = Occurrence.zero_or_more(term)

		assert occurrence.term is term
		assert occurrence.kind is OccurrenceKind.ZERO_OR_MORE
		assert not occurrence.is_optional
		assert occurrence.is_zero_or_more
		assert not occurrence.is_one_or_more

	def test_one_or_more(self):
		term = ElementReference("paragraph")

		occurrence = Occurrence.one_or_more(term)

		assert occurrence.term is term
		assert occurrence.kind is OccurrenceKind.ONE_OR_MORE
		assert not occurrence.is_optional
		assert not occurrence.is_zero_or_more
		assert occurrence.is_one_or_more

	def test_is_immutable(self):
		term = ElementReference("paragraph")
		occurrence = Occurrence.optional(term)

		with pytest.raises(AttributeError):
			occurrence.term = ElementReference("section")

		with pytest.raises(AttributeError):
			occurrence.kind = OccurrenceKind.ONE_OR_MORE


class TestMixedContent:
	def test_creates_mixed_content(self):
		first = ElementReference("paragraph")
		second = ElementReference("emphasis")

		content = MixedContent(
			elements=(first, second),
		)

		assert content.elements == (
			first,
			second,
		)
		assert isinstance(content, ContentModel)

	def test_preserves_element_order(self):
		first = ElementReference("paragraph")
		second = ElementReference("emphasis")
		third = ElementReference("link")

		content = MixedContent(
			elements=(first, second, third),
		)

		assert content.elements == (
			first,
			second,
			third,
		)

	def test_from_names(self):
		content = MixedContent.from_names(
			(
				"paragraph",
				"emphasis",
			)
		)

		assert content.elements == (
			ElementReference("paragraph"),
			ElementReference("emphasis"),
		)

	def test_from_names_preserves_order(self):
		content = MixedContent.from_names(
			(
				"paragraph",
				"emphasis",
				"link",
			)
		)

		assert tuple(
			element.name
			for element in content.elements
		) == (
			"paragraph",
			"emphasis",
			"link",
		)

	def test_duplicate_element_names_raise(self):
		with pytest.raises(ValueError):
			MixedContent(
				elements=(
					ElementReference("paragraph"),
					ElementReference("paragraph"),
				)
			)

	def test_duplicate_names_detected_from_references(self):
		first = ElementReference("paragraph")
		second = ElementReference("paragraph")

		with pytest.raises(ValueError):
			MixedContent(
				elements=(first, second),
			)

	def test_empty_elements_are_allowed(self):
		content = MixedContent(
			elements=(),
		)

		assert content.elements == ()

	def test_is_immutable(self):
		content = MixedContent.from_names(
			("paragraph",)
		)

		with pytest.raises(AttributeError):
			content.elements = (
				ElementReference("section"),
			)

