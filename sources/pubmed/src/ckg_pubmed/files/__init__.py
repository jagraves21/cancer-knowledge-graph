"""Read DOCTYPEs from, and write, PubMed XML files."""

from .doctype import (
	DEFAULT_DOCTYPE,
	SUPPORTED_DTDS,
	UnsupportedDTDWarning,
	check_dtd,
	dtd_name,
	find_doctype,
	peek_doctype,
)

from .writer import ArticleSetWriter


__all__ = [
	"DEFAULT_DOCTYPE",
	"SUPPORTED_DTDS",
	"UnsupportedDTDWarning",
	"check_dtd",
	"dtd_name",
	"find_doctype",
	"peek_doctype",

	"ArticleSetWriter",
]
