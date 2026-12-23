"""A trial's IDs and titles."""

from ._common import protocol


def _identification(trial):
	return protocol(trial, "identificationModule")


def get_nct_id(trial):
	"""Return the NCT ID, such as ``"NCT00000102"``."""
	return _identification(trial)["nctId"]


def get_nct_id_aliases(trial):
	"""Return older or duplicate NCT IDs that now lead to this trial."""
	return list(_identification(trial).get("nctIdAliases", []))


def get_org_study_id(trial):
	"""Return the ID the sponsor gave the trial."""
	return _identification(trial).get("orgStudyIdInfo", {}).get("id")


def get_brief_title(trial):
	return _identification(trial).get("briefTitle")


def get_official_title(trial):
	return _identification(trial).get("officialTitle")


def get_acronym(trial):
	return _identification(trial).get("acronym")
