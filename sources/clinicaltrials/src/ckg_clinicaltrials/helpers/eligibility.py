"""Who can take part in a trial."""

from dataclasses import dataclass

from ._common import protocol


@dataclass(frozen=True)
class Eligibility:
	"""Ages are as the site writes them, such as ``"18 Years"`` or ``"6 Months"``."""

	sex: str | None
	minimum_age: str | None
	maximum_age: str | None


def get_eligibility(trial):
	module = protocol(trial, "eligibilityModule")

	return Eligibility(module.get("sex"), module.get("minimumAge"), module.get("maximumAge"))
