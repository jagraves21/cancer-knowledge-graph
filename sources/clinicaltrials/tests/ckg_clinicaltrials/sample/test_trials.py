import pytest

from ckg_clinicaltrials.sample import keep_trial


def test_the_same_trials_are_always_kept():
	kept = [number for number in range(60) if keep_trial(f"NCT{number:08d}", 0.1)]

	# Pinned: samples on disk stay valid only while these do not change.
	assert kept == [4, 10, 27, 32]


def test_a_smaller_rate_keeps_a_subset():
	ids = [f"NCT{number:08d}" for number in range(2000)]
	small = {value for value in ids if keep_trial(value, 0.05)}
	large = {value for value in ids if keep_trial(value, 0.2)}

	assert small < large
	assert 300 < len(large) < 500


def test_rejects_a_rate_outside_0_to_1():
	with pytest.raises(ValueError):
		keep_trial("NCT00000102", 1.5)
