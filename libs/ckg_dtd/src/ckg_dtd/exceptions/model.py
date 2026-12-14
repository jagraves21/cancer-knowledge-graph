class ModelError(Exception):
	"""Base class for errors raised by the DTD information model."""


class DuplicateElementError(ModelError):
	"""Raised when an element is declared more than once in a DTD."""


class DuplicateAttributeError(ModelError):
	"""Raised when an attribute is declared more than once on an element."""


class ElementNotFoundError(ModelError):
	"""Raised when a requested element does not exist in a DTD."""


class AttributeNotFoundError(ModelError):
	"""Raised when a requested attribute does not exist on an element."""

