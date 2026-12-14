from dataclasses import dataclass
from enum import Enum


class ContentModel:
	"""Base class for all DTD content models."""

	def __str__(self) -> str:
		raise NotImplementedError

	def __repr__(self) -> str:
		return f"{type(self).__name__}()"


@dataclass(frozen=True, slots=True)
class EmptyContent(ContentModel):
	"""A content model that permits an element to contain no content."""

	def __str__(self) -> str:
		return "EMPTY"

	def __repr__(self) -> str:
		return "EmptyContent()"


@dataclass(frozen=True, slots=True)
class AnyContent(ContentModel):
	"""A content model that permits any content."""

	def __str__(self) -> str:
		return "ANY"

	def __repr__(self) -> str:
		return "AnyContent()"


@dataclass(frozen=True, slots=True)
class Pcdata(ContentModel):
	"""Parsed character data in a mixed content model."""

	def __str__(self) -> str:
		return "#PCDATA"

	def __repr__(self) -> str:
		return "Pcdata()"


@dataclass(frozen=True, slots=True)
class ElementReference(ContentModel):
	"""A reference to an element by name."""

	name: str

	def __post_init__(self) -> None:
		"""Validate the element reference."""

		if not self.name:
			raise ValueError("Element reference name cannot be empty")

	def __str__(self) -> str:
		return self.name

	def __repr__(self) -> str:
		return f"ElementReference({self.name!r})"


@dataclass(frozen=True, slots=True)
class Sequence(ContentModel):
	"""A sequence of content-model terms."""

	terms: tuple[ContentModel, ...]

	def __post_init__(self) -> None:
		"""Validate the sequence."""

		if not self.terms:
			raise ValueError("A sequence must contain at least one term")

	def __str__(self) -> str:
		"""Return the DTD representation of the sequence."""

		return ", ".join(
			_format_term(term, parent=self)
			for term in self.terms
		)

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the sequence."""

		return f"Sequence({self.terms!r})"


@dataclass(frozen=True, slots=True)
class Choice(ContentModel):
	"""A choice between multiple content-model terms."""

	terms: tuple[ContentModel, ...]

	def __post_init__(self) -> None:
		"""Validate the choice."""

		if not self.terms:
			raise ValueError("A choice must contain at least one term")

	def __str__(self) -> str:
		"""Return the DTD representation of the choice."""

		return " | ".join(
			_format_term(term, parent=self)
			for term in self.terms
		)

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the choice."""

		return f"Choice({self.terms!r})"


class OccurrenceKind(Enum):
	"""The occurrence indicators allowed by XML DTD content models."""

	OPTIONAL = "?"
	ZERO_OR_MORE = "*"
	ONE_OR_MORE = "+"

	def __str__(self) -> str:
		return self.value


@dataclass(frozen=True, slots=True)
class Occurrence(ContentModel):
	"""An occurrence constraint applied to a content-model term."""

	term: ContentModel
	kind: OccurrenceKind

	@property
	def is_optional(self) -> bool:
		"""Whether the term may occur zero or one times."""

		return self.kind is OccurrenceKind.OPTIONAL

	@property
	def is_zero_or_more(self) -> bool:
		"""Whether the term may occur zero or more times."""

		return self.kind is OccurrenceKind.ZERO_OR_MORE

	@property
	def is_one_or_more(self) -> bool:
		"""Whether the term must occur at least once and may repeat."""

		return self.kind is OccurrenceKind.ONE_OR_MORE

	@classmethod
	def optional(cls, term: ContentModel) -> "Occurrence":
		"""Create an optional content-model term."""

		return cls(term, OccurrenceKind.OPTIONAL)

	@classmethod
	def zero_or_more(cls, term: ContentModel) -> "Occurrence":
		"""Create a zero-or-more content-model term."""

		return cls(term, OccurrenceKind.ZERO_OR_MORE)

	@classmethod
	def one_or_more(cls, term: ContentModel) -> "Occurrence":
		"""Create a one-or-more content-model term."""

		return cls(term, OccurrenceKind.ONE_OR_MORE)

	def __str__(self) -> str:
		"""Return the DTD representation of the occurrence."""

		return (
			f"{_format_term(self.term, parent=self)}"
			f"{self.kind.value}"
		)

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the occurrence."""

		return (
			f"Occurrence("
			f"{self.term!r}, "
			f"{self.kind!r}"
			f")"
		)


@dataclass(frozen=True, slots=True)
class MixedContent(ContentModel):
	"""A mixed content model containing parsed character data and elements."""

	elements: tuple[ElementReference, ...]

	def __post_init__(self) -> None:
		"""Validate the mixed content model."""

		names = tuple(element.name for element in self.elements)

		if len(set(names)) != len(names):
			raise ValueError(
				"Mixed content models cannot contain duplicate element names"
			)

	def __str__(self) -> str:
		"""Return the DTD representation of the mixed content model."""

		if not self.elements:
			return "(#PCDATA)*"

		names = " | ".join(
			str(element)
			for element in self.elements
		)

		return f"(#PCDATA | {names})*"

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the mixed content model."""

		return f"MixedContent({self.elements!r})"

	@classmethod
	def from_names(cls, names: tuple[str, ...]) -> "MixedContent":
		"""Create a mixed content model from element names."""

		return cls(
			tuple(
				ElementReference(name)
				for name in names
			)
		)


def _format_term(
	term: ContentModel,
	parent: ContentModel,
) -> str:
	"""Format a content-model term, adding parentheses when necessary."""

	if isinstance(parent, Occurrence):
		if isinstance(term, (Sequence, Choice)):
			return f"({term})"

		return str(term)

	if isinstance(parent, Sequence):
		if isinstance(term, Choice):
			return f"({term})"

		return str(term)

	if isinstance(parent, Choice):
		if isinstance(term, Sequence):
			return f"({term})"

		return str(term)

	return str(term)

