import pytest

from ckg_utils.sample import keep, sample_fraction


KEYS = [str(key) for key in range(1, 20001)]


def kept(rate, salt=""):
	return {key for key in KEYS if keep(key, rate, salt)}


def test_fraction_is_stable_and_in_range():
	assert sample_fraction("12345") == sample_fraction("12345")
	assert sample_fraction(" 12345 ") == sample_fraction(12345)
	assert all(0 <= sample_fraction(key) < 1 for key in KEYS[:1000])


@pytest.mark.parametrize(
	("key", "salt", "expected"),
	[
		("12345", "", 0.8355925157972902),
		("12345", "b", 0.16185916592476704),
		("R01CA123456", "", 0.2562904958793189),
	],
)
def test_fraction_never_changes(key, salt, expected):
	# Samples already on disk depend on these exact values.
	assert sample_fraction(key, salt) == expected


def test_rate_bounds():
	assert kept(0) == set()
	assert kept(1) == set(KEYS)


def test_rate_is_roughly_respected():
	assert 1800 <= len(kept(0.1)) <= 2200


def test_smaller_rate_is_a_subset():
	assert kept(0.01) < kept(0.1) < kept(0.5)


def test_salt_draws_another_sample():
	plain = kept(0.1)
	salted = kept(0.1, salt="b")

	assert plain != salted
	assert kept(0.01, salt="b") < salted


@pytest.mark.parametrize("rate", [-0.1, 1.5])
def test_invalid_rate(rate):
	with pytest.raises(ValueError, match="rate must be between 0 and 1"):
		keep("1", rate)
