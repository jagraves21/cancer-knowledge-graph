import pytest

from ckg_pubmed.sample import keep_pmid, sample_fraction


PMIDS = [str(pmid) for pmid in range(1, 20001)]


def kept(rate, salt=""):
	return {pmid for pmid in PMIDS if keep_pmid(pmid, rate, salt)}


def test_fraction_is_stable_and_in_range():
	assert sample_fraction("12345") == sample_fraction("12345")
	assert sample_fraction(" 12345 ") == sample_fraction(12345)
	assert all(0 <= sample_fraction(pmid) < 1 for pmid in PMIDS[:1000])


def test_rate_bounds():
	assert kept(0) == set()
	assert kept(1) == set(PMIDS)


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
		keep_pmid("1", rate)
