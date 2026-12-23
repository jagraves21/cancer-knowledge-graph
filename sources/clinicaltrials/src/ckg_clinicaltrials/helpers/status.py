"""A trial's status and dates."""

from dataclasses import dataclass
from datetime import date

from ._common import protocol


@dataclass(frozen=True)
class TrialDate:
	"""A date, which the trial may give only to the month.

	``value`` is then the first of that month, and ``month_only`` is
	true. ``kind`` is ``"ACTUAL"`` or ``"ESTIMATED"``, or ``None`` on
	older records that do not say.
	"""

	value: date
	month_only: bool
	kind: str | None


def _status(trial):
	return protocol(trial, "statusModule")


def _trial_date(trial, name):
	record = _status(trial).get(name)

	if not record or not record.get("date"):
		return None

	text = record["date"]
	month_only = len(text) == len("2024-05")

	return TrialDate(date.fromisoformat(f"{text}-01" if month_only else text), month_only, record.get("type"))


def _day(trial, name):
	found = _trial_date(trial, name)

	return found.value if found else None


def get_status(trial):
	"""Return the recruitment status, such as ``"RECRUITING"`` or ``"COMPLETED"``.

	``"UNKNOWN"`` is the site's word for a trial past its completion
	date whose status has not been confirmed for two years.
	"""
	return _status(trial).get("overallStatus")


def get_why_stopped(trial):
	"""Return why the trial stopped early, in the sponsor's words."""
	return _status(trial).get("whyStopped")


def get_start_date(trial):
	return _trial_date(trial, "startDateStruct")


def get_primary_completion_date(trial):
	"""Return when the last participant was, or will be, examined for the primary outcome."""
	return _trial_date(trial, "primaryCompletionDateStruct")


def get_completion_date(trial):
	return _trial_date(trial, "completionDateStruct")


def get_first_submitted(trial):
	"""Return the day the trial was first submitted to the site."""
	text = _status(trial).get("studyFirstSubmitDate")

	return date.fromisoformat(text) if text else None


def get_first_posted(trial):
	"""Return the day the trial first appeared on the site."""
	return _day(trial, "studyFirstPostDateStruct")


def get_results_first_posted(trial):
	"""Return the day the trial's results first appeared on the site."""
	return _day(trial, "resultsFirstPostDateStruct")


def get_last_updated(trial):
	"""Return the day the trial's newest version was posted."""
	return _day(trial, "lastUpdatePostDateStruct")


def has_results(trial):
	"""Return whether results are posted on the site."""
	return bool(trial.get("hasResults"))
