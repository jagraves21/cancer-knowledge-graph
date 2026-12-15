"""Typed, lazy views over PubMed XML.

``pubmed_250101`` is generated from ``sources/pubmed/dtd/pubmed_250101.dtd``
by ``scripts/generate_models.py``; do not edit it by hand. Its date
elements inherit from the classes in ``dates``, and ``flags.yn`` turns
PubMed's ``Y``/``N`` attributes into booleans.
"""

from .dates import (
	CompleteDateView,
	DateParts,
	DateTimeView,
	PartialDateView,
	parse_month,
	year_from_text,
)

from .flags import yn

from . import pubmed_250101

from .pubmed_250101 import (
	DeleteCitation,
	MedlineCitation,
	PubmedArticle,
	PubmedArticleSet,
	PubmedData,
)


__all__ = [
	"CompleteDateView",
	"DateParts",
	"DateTimeView",
	"PartialDateView",
	"parse_month",
	"year_from_text",

	"yn",

	"pubmed_250101",

	"DeleteCitation",
	"MedlineCitation",
	"PubmedArticle",
	"PubmedArticleSet",
	"PubmedData",
]
