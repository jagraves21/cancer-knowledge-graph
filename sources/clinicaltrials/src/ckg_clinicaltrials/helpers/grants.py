"""The grants and contracts a trial names among its IDs."""

import re
from dataclasses import dataclass

from ._common import protocol


# The site's ID types for federal agencies' grants and contracts.
AGENCY_TYPES = frozenset({"NIH", "AHRQ", "CDC", "FDA", "SAMHSA", "VA"})
OTHER_GRANT = "OTHER_GRANT"

# A grant number: application type, activity code, institute, and serial
# number, then "-" and the year, such as 5R01CA123456-07A1. Its core
# number is the part in the group.
_GRANT = re.compile(r"^\d?([A-Z][A-Z0-9]{2}[A-Z]{2}\d{6})(?:-|$)")
# A contract number, such as N01CM62208, 271201400069C-0-0-1, or 75N91020C00043-0-9999-1.
_CONTRACT = re.compile(r"^([A-Z]\d{2}[A-Z]{2}\d{5}|(?:HHSN)?\d{12}[A-Z]|\d{2}[A-Z]\d{5}[A-Z]\d{5})(?:-|$)")


@dataclass(frozen=True)
class Grant:
	"""``grant_id`` is as the site writes it; ``kind`` is an agency, such as ``"NIH"``, or ``"OTHER_GRANT"``.

	``core_project_num`` is NIH RePORTER's number for the project, or
	``None`` for other funders and for IDs in no known form.
	"""

	grant_id: str
	kind: str
	core_project_num: str | None


def core_project_num(grant_id):
	"""Return the core project number in a federal grant or contract number, or ``None``.

	``"5R01CA123456-07A1"`` gives ``"R01CA123456"``, and a contract such
	as ``"271201400069C-0-0-1"`` the part before its first ``-``.
	"""
	text = grant_id.strip().upper()
	match = _GRANT.match(text) or _CONTRACT.match(text)

	return match.group(1) if match else None


def get_grants(trial):
	"""Return the grants and contracts, in order, each ID once."""
	module = protocol(trial, "identificationModule")
	grants = {}

	for record in [*module.get("secondaryIdInfos", []), module.get("orgStudyIdInfo", {})]:
		kind = record.get("type")
		grant_id = record.get("id")

		if grant_id and (kind in AGENCY_TYPES or kind == OTHER_GRANT):
			core = core_project_num(grant_id) if kind in AGENCY_TYPES else None
			grants.setdefault((kind, grant_id), Grant(grant_id, kind, core))

	return list(grants.values())
