"""The papers a trial lists."""

from dataclasses import dataclass

from ._common import protocol


@dataclass(frozen=True)
class Publication:
	"""A paper in PubMed.

	``kind`` says how it relates to the trial: ``"RESULT"`` is one the
	sponsor lists as reporting its results, ``"DERIVED"`` one the site
	found itself because the paper names the trial, and
	``"BACKGROUND"`` earlier work that the sponsor cites.
	"""

	pmid: int
	kind: str | None


def get_publications(trial):
	"""Return the papers that have a PMID, in order. Other citations are left out."""
	return [
		Publication(int(record["pmid"]), record.get("type"))
		for record in protocol(trial, "referencesModule").get("references", [])
		if record.get("pmid")
	]
