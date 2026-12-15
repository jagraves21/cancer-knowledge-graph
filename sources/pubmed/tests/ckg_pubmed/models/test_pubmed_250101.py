"""The committed generated module must match what the generator produces now."""

from pathlib import Path

import ckg_pubmed.models.pubmed_250101 as generated
from ckg_pubmed.models.codegen import generate_models
from ckg_pubmed.models.dates import CompleteDateView, DateTimeView, PartialDateView


PACKAGE = Path(__file__).parents[3]
DTD = PACKAGE / "dtd" / "pubmed_250101.dtd"
MODULE = PACKAGE / "src" / "ckg_pubmed" / "models" / "pubmed_250101.py"


def test_committed_module_is_up_to_date():
	assert MODULE.read_text(encoding="utf-8") == generate_models(DTD), (
		"pubmed_250101.py is out of date; run scripts/generate_models.py "
		"--dtd dtd/pubmed_250101.dtd --out src/ckg_pubmed/models/pubmed_250101.py"
	)


def test_date_base_classes():
	for name in ("ArticleDate", "DateCompleted", "DateRevised"):
		assert issubclass(getattr(generated, name), CompleteDateView)

	for name in ("PubDate", "BeginningDate", "EndingDate", "ContributionDate"):
		assert issubclass(getattr(generated, name), PartialDateView)

	assert issubclass(generated.PubMedPubDate, DateTimeView)


def test_inline_markup_has_no_classes():
	for name in ("I", "B", "Sup", "Sub", "U", "Math", "DispFormula"):
		assert not hasattr(generated, name)
