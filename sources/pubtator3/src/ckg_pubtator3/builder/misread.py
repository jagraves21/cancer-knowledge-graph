"""The names PubTator3 often reads as the wrong gene.

``misread_names.csv`` lists them, one per line: the gene PubTator3
gives, the words it read, and the gene they mean, if they mean one. It
was made by looking at the words behind the genes that are most often
tied to a cancer (December 2026 files), so rarer mistakes are not in it.
"""

import csv
from dataclasses import dataclass
from pathlib import Path


MISREAD_NAMES = Path(__file__).with_name("misread_names.csv")


@dataclass(frozen=True)
class MisreadName:
	"""Words read as the wrong gene.

	``text`` in lower case matches any case; with a capital letter it
	matches exactly (``Ph1`` is the Philadelphia chromosome, but ``PH1``
	is a disease of the gene AGXT). ``meant_gene_id`` is ``None`` when
	the words are not the name of one gene.
	"""

	gene_id: str
	symbol: str
	text: str
	meant_gene_id: str | None
	meant_symbol: str | None
	meaning: str


def load_misread_names(path=MISREAD_NAMES):
	"""Read a list of misread names, by default the one in this package."""
	with Path(path).open(encoding="utf-8", newline="") as handle:
		return tuple(
			MisreadName(**{name: value or None for name, value in row.items()}) for row in csv.DictReader(handle)
		)
