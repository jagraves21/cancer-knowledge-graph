"""The treatments, tests, and procedures a trial studies."""

from dataclasses import dataclass

from ._common import protocol


@dataclass(frozen=True)
class Intervention:
	"""``kind`` is the site's type, such as ``"DRUG"``. ``name`` is the sponsor's wording, often with a dose."""

	kind: str | None
	name: str | None
	other_names: tuple[str, ...]


def get_interventions(trial):
	"""Return the interventions, in order. A placebo is listed like any other."""
	return [
		Intervention(record.get("type"), record.get("name"), tuple(record.get("otherNames", [])))
		for record in protocol(trial, "armsInterventionsModule").get("interventions", [])
	]
