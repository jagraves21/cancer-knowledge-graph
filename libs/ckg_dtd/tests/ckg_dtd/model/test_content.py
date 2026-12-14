import pytest

from ckg_dtd import (
	AnyContent,
	Choice,
	ElementReference,
	EmptyContent,
	MixedContent,
	Occurrence,
	OccurrenceKind,
	Pcdata,
	Sequence,
)


A, B, C = ElementReference("A"), ElementReference("B"), ElementReference("C")


@pytest.mark.parametrize(
	"model, text",
	[
		(EmptyContent(), "EMPTY"),
		(AnyContent(), "ANY"),
		(Pcdata(), "#PCDATA"),
		(A, "A"),
		(Sequence((A, B)), "A, B"),
		(Choice((A, B)), "A | B"),
		(Occurrence.optional(A), "A?"),
		(Occurrence.zero_or_more(Sequence((A, B))), "(A, B)*"),
		(Sequence((A, Choice((B, C)))), "A, (B | C)"),
		(Choice((A, Sequence((B, C)))), "A | (B, C)"),
		(Occurrence.one_or_more(Choice((A, B))), "(A | B)+"),
		(MixedContent(()), "(#PCDATA)*"),
		(MixedContent.from_names(("A", "B")), "(#PCDATA | A | B)*"),
	],
)
def test_dtd_syntax(model, text):
	assert str(model) == text


@pytest.mark.parametrize(
	"factory, kind",
	[
		(Occurrence.optional, OccurrenceKind.OPTIONAL),
		(Occurrence.zero_or_more, OccurrenceKind.ZERO_OR_MORE),
		(Occurrence.one_or_more, OccurrenceKind.ONE_OR_MORE),
	],
)
def test_occurrence_factories(factory, kind):
	occurrence = factory(A)

	assert occurrence.kind is kind
	assert occurrence.term == A
	assert occurrence.is_optional == (kind is OccurrenceKind.OPTIONAL)
	assert occurrence.is_zero_or_more == (kind is OccurrenceKind.ZERO_OR_MORE)
	assert occurrence.is_one_or_more == (kind is OccurrenceKind.ONE_OR_MORE)


def test_models_are_values():
	assert Sequence((A, B)) == Sequence((A, B))
	assert hash(Choice((A, B))) == hash(Choice((A, B)))
	assert Sequence((A, B)) != Sequence((B, A))


@pytest.mark.parametrize(
	"build",
	[
		lambda: ElementReference(""),
		lambda: Sequence(()),
		lambda: Choice(()),
		lambda: MixedContent.from_names(("A", "A")),
	],
)
def test_invalid_models_are_rejected(build):
	with pytest.raises(ValueError):
		build()
