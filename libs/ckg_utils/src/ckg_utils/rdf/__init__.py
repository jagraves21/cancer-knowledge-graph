"""RDF terms and a streaming N-Triples writer.

Terms know how to write themselves as N-Triples (``n3()``), with the
escaping the format requires. Nothing here parses RDF; use rdflib for
that, as the tests do.
"""

from .terms import RDF, RDFS, XSD, IRI, Literal, Namespace, escape_string, literal, xsd
from .writer import NTriplesWriter


__all__ = [
	"IRI",
	"RDF",
	"RDFS",
	"XSD",
	"Literal",
	"Namespace",
	"NTriplesWriter",
	"escape_string",
	"literal",
	"xsd",
]
