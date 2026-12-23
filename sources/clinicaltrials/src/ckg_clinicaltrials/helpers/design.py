"""How a trial is set up."""

from dataclasses import dataclass

from ._common import protocol


@dataclass(frozen=True)
class Design:
	"""The design. The first four are for interventional studies, the last two for observational ones."""

	primary_purpose: str | None
	allocation: str | None
	intervention_model: str | None
	masking: str | None
	observational_model: str | None
	time_perspective: str | None


@dataclass(frozen=True)
class Enrollment:
	"""How many participants. ``kind`` is ``"ACTUAL"``, ``"ESTIMATED"``, or ``None``."""

	count: int
	kind: str | None


def _design(trial):
	return protocol(trial, "designModule")


def get_study_type(trial):
	"""Return ``"INTERVENTIONAL"``, ``"OBSERVATIONAL"``, or ``"EXPANDED_ACCESS"``."""
	return _design(trial).get("studyType")


def get_phases(trial):
	"""Return the phases, such as ``["PHASE1", "PHASE2"]`` for a Phase 1/2 trial.

	``["NA"]`` is an interventional study without phases, such as one of
	a device. Other studies have none.
	"""
	return list(_design(trial).get("phases", []))


def get_enrollment(trial):
	record = _design(trial).get("enrollmentInfo", {})

	if record.get("count") is None:
		return None

	return Enrollment(record["count"], record.get("type"))


def get_design(trial):
	info = _design(trial).get("designInfo", {})

	return Design(
		primary_purpose=info.get("primaryPurpose"),
		allocation=info.get("allocation"),
		intervention_model=info.get("interventionModel"),
		masking=info.get("maskingInfo", {}).get("masking"),
		observational_model=info.get("observationalModel"),
		time_perspective=info.get("timePerspective"),
	)
