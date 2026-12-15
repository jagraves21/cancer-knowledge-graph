"""Generate ``pubmed_250101.py`` from the PubMed DTD.

``scripts/generate_models.py`` calls ``generate_models`` and the drift
test compares its output with the committed module, so both use the
same settings.

This module imports ``ckg_dtd``, which is only a development
dependency. Nothing in the runtime package imports this module.
"""

from pathlib import Path

from ckg_dtd import LxmlParser
from ckg_dtd.codegen import GeneratorConfig, generate_module


# Inline markup inside titles, abstracts and keywords. These elements get
# no class; their text stays part of the parent's ``value``.
IGNORED_ELEMENTS = frozenset({"b", "i", "sup", "sub", "u", "math", "DispFormula"})

DATE_BASE_CLASSES = {
	"ArticleDate": "CompleteDateView",
	"DateCompleted": "CompleteDateView",
	"DateRevised": "CompleteDateView",
	"PubDate": "PartialDateView",
	"BeginningDate": "PartialDateView",
	"EndingDate": "PartialDateView",
	"ContributionDate": "PartialDateView",
	"PubMedPubDate": "DateTimeView",
}

IMPORTS = (
	"from ckg_pubmed.models.dates import (",
	"\tCompleteDateView,",
	"\tDateTimeView,",
	"\tPartialDateView,",
	")",
)


def generator_config(dtd_name):
	"""Return the ``GeneratorConfig`` for the PubMed DTD named ``dtd_name``."""
	return GeneratorConfig(
		ignored_elements=IGNORED_ELEMENTS,
		base_classes=DATE_BASE_CLASSES,
		imports=IMPORTS,
		source_name=dtd_name,
	)


def generate_models(dtd_path):
	"""Return the source of the view module for the DTD at ``dtd_path``."""
	dtd_path = Path(dtd_path)
	dtd = LxmlParser().parse_file(dtd_path)

	return generate_module(dtd, generator_config(dtd_path.name))
