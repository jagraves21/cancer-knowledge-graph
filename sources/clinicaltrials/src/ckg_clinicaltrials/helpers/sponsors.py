"""Who runs and supports a trial."""

from dataclasses import dataclass

from ._common import protocol


@dataclass(frozen=True)
class Sponsor:
	"""An organization, and the site's class for it, such as ``"INDUSTRY"`` or ``"NIH"``.

	Universities, hospitals, and foundations are all ``"OTHER"``.
	"""

	name: str | None
	kind: str | None


def _sponsor(record):
	return Sponsor(record.get("name"), record.get("class"))


def get_lead_sponsor(trial):
	record = protocol(trial, "sponsorCollaboratorsModule").get("leadSponsor")

	return _sponsor(record) if record else None


def get_collaborators(trial):
	"""Return the other organizations that support the trial, in order."""
	return [_sponsor(record) for record in protocol(trial, "sponsorCollaboratorsModule").get("collaborators", [])]
