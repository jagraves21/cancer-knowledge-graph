from dataclasses import dataclass
from enum import Enum


class AttributeTypeKind(Enum):
	"""The kinds of attribute types defined by XML DTDs."""

	CDATA = "CDATA"
	ID = "ID"
	IDREF = "IDREF"
	IDREFS = "IDREFS"
	ENTITY = "ENTITY"
	ENTITIES = "ENTITIES"
	NMTOKEN = "NMTOKEN"
	NMTOKENS = "NMTOKENS"
	NOTATION = "NOTATION"
	ENUMERATION = "ENUMERATION"

	def __str__(self) -> str:
		return self.value


@dataclass(frozen=True, slots=True)
class AttributeType:
	"""The type of a DTD attribute.

	For simple XML DTD attribute types, ``values`` is empty.

	For ``ENUMERATION`` and ``NOTATION`` types, ``values`` contains the
	allowed names in declaration order.
	"""

	kind: AttributeTypeKind
	values: tuple[str, ...] = ()

	def __post_init__(self) -> None:
		"""Validate the attribute type."""

		if self.kind in (
			AttributeTypeKind.ENUMERATION,
			AttributeTypeKind.NOTATION,
		):
			if not self.values:
				raise ValueError(
					f"{self.kind.value} attribute types require at least one value"
				)

			if len(set(self.values)) != len(self.values):
				raise ValueError(
					f"{self.kind.value} attribute types cannot contain duplicate values"
				)

			if any(not value for value in self.values):
				raise ValueError(
					f"{self.kind.value} attribute types cannot contain empty values"
				)

			return

		if self.values:
			raise ValueError(
				f"{self.kind.value} attribute types cannot have allowed values"
			)

	@classmethod
	def cdata(cls) -> "AttributeType":
		"""Create a CDATA attribute type."""

		return cls(AttributeTypeKind.CDATA)

	@classmethod
	def id(cls) -> "AttributeType":
		"""Create an ID attribute type."""

		return cls(AttributeTypeKind.ID)

	@classmethod
	def idref(cls) -> "AttributeType":
		"""Create an IDREF attribute type."""

		return cls(AttributeTypeKind.IDREF)

	@classmethod
	def idrefs(cls) -> "AttributeType":
		"""Create an IDREFS attribute type."""

		return cls(AttributeTypeKind.IDREFS)

	@classmethod
	def entity(cls) -> "AttributeType":
		"""Create an ENTITY attribute type."""

		return cls(AttributeTypeKind.ENTITY)

	@classmethod
	def entities(cls) -> "AttributeType":
		"""Create an ENTITIES attribute type."""

		return cls(AttributeTypeKind.ENTITIES)

	@classmethod
	def nmtoken(cls) -> "AttributeType":
		"""Create an NMTOKEN attribute type."""

		return cls(AttributeTypeKind.NMTOKEN)

	@classmethod
	def nmtokens(cls) -> "AttributeType":
		"""Create an NMTOKENS attribute type."""

		return cls(AttributeTypeKind.NMTOKENS)

	@classmethod
	def notation(cls, values: tuple[str, ...]) -> "AttributeType":
		"""Create a NOTATION attribute type."""

		return cls(AttributeTypeKind.NOTATION, values)

	@classmethod
	def enumeration(cls, values: tuple[str, ...]) -> "AttributeType":
		"""Create an enumeration attribute type."""

		return cls(AttributeTypeKind.ENUMERATION, values)

	@property
	def is_enumeration(self) -> bool:
		"""Whether this is an enumeration attribute type."""

		return self.kind is AttributeTypeKind.ENUMERATION

	@property
	def is_notation(self) -> bool:
		"""Whether this is a NOTATION attribute type."""

		return self.kind is AttributeTypeKind.NOTATION

	@property
	def has_values(self) -> bool:
		"""Whether this attribute type has allowed values."""

		return bool(self.values)

	def __str__(self) -> str:
		"""Return the DTD representation of the attribute type."""

		if self.kind is AttributeTypeKind.ENUMERATION:
			return f"({' | '.join(self.values)})"

		if self.kind is AttributeTypeKind.NOTATION:
			return f"NOTATION ({' | '.join(self.values)})"

		return self.kind.value

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the attribute type."""

		if self.values:
			return f"AttributeType({self.kind!r}, {self.values!r})"

		return f"AttributeType({self.kind!r})"


class AttributeDefaultKind(Enum):
	"""The kinds of default declarations allowed for DTD attributes."""

	REQUIRED = "#REQUIRED"
	IMPLIED = "#IMPLIED"
	VALUE = "value"
	FIXED = "#FIXED"

	def __str__(self) -> str:
		return self.value


@dataclass(frozen=True, slots=True)
class AttributeDefault:
	"""The default declaration associated with a DTD attribute."""

	kind: AttributeDefaultKind
	value: str | None = None

	def __post_init__(self) -> None:
		"""Validate the default declaration."""

		if self.kind in (
			AttributeDefaultKind.REQUIRED,
			AttributeDefaultKind.IMPLIED,
		):
			if self.value is not None:
				raise ValueError(
					f"{self.kind.value} attributes cannot have a default value"
				)

			return

		if self.value is None:
			raise ValueError(
				f"{self.kind.value} attributes require a default value"
			)

	@classmethod
	def required(cls) -> "AttributeDefault":
		"""Create a required attribute declaration."""

		return cls(AttributeDefaultKind.REQUIRED)

	@classmethod
	def implied(cls) -> "AttributeDefault":
		"""Create an implied attribute declaration."""

		return cls(AttributeDefaultKind.IMPLIED)

	@classmethod
	def with_value(cls, value: str) -> "AttributeDefault":
		"""Create an attribute declaration with a default value."""

		return cls(AttributeDefaultKind.VALUE, value)

	@classmethod
	def fixed(cls, value: str) -> "AttributeDefault":
		"""Create a fixed attribute declaration."""

		return cls(AttributeDefaultKind.FIXED, value)

	@property
	def is_required(self) -> bool:
		"""Whether the attribute is required."""

		return self.kind is AttributeDefaultKind.REQUIRED

	@property
	def is_implied(self) -> bool:
		"""Whether the attribute is implied."""

		return self.kind is AttributeDefaultKind.IMPLIED

	@property
	def is_fixed(self) -> bool:
		"""Whether the attribute has a fixed value."""

		return self.kind is AttributeDefaultKind.FIXED

	@property
	def has_value(self) -> bool:
		"""Whether the attribute has a default value."""

		return self.value is not None

	def __str__(self) -> str:
		"""Return the DTD representation of the default declaration."""

		if self.kind is AttributeDefaultKind.VALUE:
			return f'"{self.value}"'

		if self.kind is AttributeDefaultKind.FIXED:
			return f'#FIXED "{self.value}"'

		return self.kind.value

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the default declaration."""

		if self.value is None:
			return f"AttributeDefault({self.kind!r})"

		return f"AttributeDefault({self.kind!r}, {self.value!r})"


@dataclass(frozen=True, slots=True)
class Attribute:
	"""A declaration of an attribute belonging to a DTD element."""

	name: str
	type: AttributeType
	default: AttributeDefault

	def __post_init__(self) -> None:
		"""Validate the attribute declaration."""

		if not self.name:
			raise ValueError("Attribute name cannot be empty")

	def __str__(self) -> str:
		"""Return the DTD representation of the attribute."""

		return f"{self.name} {self.type} {self.default}"

	def __repr__(self) -> str:
		"""Return an unambiguous representation of the attribute."""

		return (
			f"Attribute("
			f"name={self.name!r}, "
			f"type={self.type!r}, "
			f"default={self.default!r}"
			f")"
		)

