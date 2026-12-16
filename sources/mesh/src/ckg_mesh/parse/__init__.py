"""Stream descriptor records from NLM's MeSH descriptor XML (``desc{year}.xml`` / ``.gz``)."""

from .exceptions import MeshParseError

from .records import iter_descriptors, read_descriptors


__all__ = [
	"MeshParseError",

	"iter_descriptors",
	"read_descriptors",
]
