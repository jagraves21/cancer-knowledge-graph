"""MeSH tree numbers, and the descriptors under a branch of the hierarchy."""

from .expand import (
	Root,
	UnknownRootError,
	descriptors_under,
	is_under,
	resolve_roots,
)

from .numbers import (
	CATEGORY,
	DESCRIPTOR_UI,
	TREE_NUMBER,
	parent,
)


__all__ = [
	"Root",
	"UnknownRootError",
	"descriptors_under",
	"is_under",
	"resolve_roots",

	"CATEGORY",
	"DESCRIPTOR_UI",
	"TREE_NUMBER",
	"parent",
]
