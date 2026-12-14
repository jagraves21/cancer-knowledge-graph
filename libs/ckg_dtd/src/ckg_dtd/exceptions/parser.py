class DTDParserError(Exception):
	"""Base class for errors raised by DTD parsers."""


class DTDParseError(DTDParserError):
	"""Raised when a DTD cannot be parsed."""

