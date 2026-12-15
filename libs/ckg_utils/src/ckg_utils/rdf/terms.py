"""RDF terms (IRIs and literals) written as N-Triples."""

import math
import re
from dataclasses import dataclass
from datetime import date, datetime


XSD = "http://www.w3.org/2001/XMLSchema#"
RDF_LANG_STRING = "http://www.w3.org/1999/02/22-rdf-syntax-ns#langString"

# Characters an N-Triples IRIREF may not hold (besides controls and space).
_IRI_FORBIDDEN = re.compile(r'[\x00-\x20<>"{}|^`\\]')

_LANGUAGE = re.compile(r"^[a-zA-Z]+(-[a-zA-Z0-9]+)*$")

_ESCAPES = {
	"\\": "\\\\",
	'"': '\\"',
	"\n": "\\n",
	"\r": "\\r",
	"\t": "\\t",
	"\b": "\\b",
	"\f": "\\f",
}

_NEEDS_ESCAPE = re.compile(r'[\\"\x00-\x1f\x7f]')


def _escape_char(match):
	char = match.group()

	return _ESCAPES.get(char) or f"\\u{ord(char):04X}"


def escape_string(value):
	"""Escape a string for the inside of an N-Triples literal."""
	return _NEEDS_ESCAPE.sub(_escape_char, value)


@dataclass(frozen=True, slots=True)
class IRI:
	"""An absolute IRI.

	Raises:
		ValueError: If ``value`` holds a character N-Triples forbids in
			an IRI (spaces, controls, ``<>"{}|^`` and backslash).
			Percent-encode such characters first.
	"""

	value: str

	def __post_init__(self):
		if not self.value or _IRI_FORBIDDEN.search(self.value):
			raise ValueError(f"Not a valid IRI for N-Triples: {self.value!r}")

	def n3(self):
		return f"<{self.value}>"

	def __str__(self):
		return self.value


@dataclass(frozen=True, slots=True)
class Literal:
	"""A literal: a plain string, a string with a language tag, or a typed value.

	``datatype`` is an ``IRI`` or ``None``; ``language`` is a BCP 47 tag
	or ``None``. A literal cannot have both.
	"""

	value: str
	datatype: IRI | None = None
	language: str | None = None

	def __post_init__(self):
		if not isinstance(self.value, str):
			raise TypeError("Literal value must be a str; use literal() to convert Python values")

		if self.datatype is not None and self.language is not None:
			raise ValueError("A literal cannot have both a datatype and a language tag")

		if self.language is not None and not _LANGUAGE.match(self.language):
			raise ValueError(f"Not a valid language tag: {self.language!r}")

	def n3(self):
		text = f'"{escape_string(self.value)}"'

		if self.language is not None:
			return f"{text}@{self.language}"

		if self.datatype is not None and self.datatype.value != XSD + "string":
			return f"{text}^^{self.datatype.n3()}"

		return text


def xsd(name):
	"""Return the IRI of an XML Schema datatype, such as ``xsd("integer")``."""
	return IRI(XSD + name)


def literal(value, datatype=None):
	"""Convert a Python value to a ``Literal``.

	``bool`` → ``xsd:boolean``, ``int`` → ``xsd:integer``, ``float`` →
	``xsd:double``, ``datetime`` → ``xsd:dateTime``, ``date`` →
	``xsd:date``, ``str`` → a plain literal. ``datatype`` (an ``IRI`` or
	an XSD name such as ``"gYear"``) overrides the type and is applied
	to ``str(value)``.
	"""
	if datatype is not None:
		if isinstance(datatype, str):
			datatype = xsd(datatype)

		return Literal(str(value), datatype)

	if isinstance(value, bool):
		return Literal("true" if value else "false", xsd("boolean"))

	if isinstance(value, int):
		return Literal(str(value), xsd("integer"))

	if isinstance(value, float):
		if math.isnan(value):
			text = "NaN"
		elif math.isinf(value):
			text = "INF" if value > 0 else "-INF"
		else:
			text = repr(value)

		return Literal(text, xsd("double"))

	if isinstance(value, datetime):
		return Literal(value.isoformat(), xsd("dateTime"))

	if isinstance(value, date):
		return Literal(value.isoformat(), xsd("date"))

	if isinstance(value, str):
		return Literal(value)

	raise TypeError(f"No literal conversion for {type(value).__name__}")


class Namespace:
	"""Make IRIs under a base: ``DCTERMS = Namespace("http://purl.org/dc/terms/")``, then ``DCTERMS.title``."""

	def __init__(self, base):
		self.base = base

	def __getattr__(self, name):
		if name.startswith("__"):
			raise AttributeError(name)

		return IRI(self.base + name)

	def __getitem__(self, name):
		return IRI(self.base + name)

	def __repr__(self):
		return f"Namespace({self.base!r})"


RDF = Namespace("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
RDFS = Namespace("http://www.w3.org/2000/01/rdf-schema#")
