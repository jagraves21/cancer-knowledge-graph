"""Read trials, one at a time, from ClinicalTrials.gov's ZIP of studies."""

from .records import TrialParseError, iter_trials, read_trial


__all__ = [
	"TrialParseError",
	"iter_trials",
	"read_trial",
]
