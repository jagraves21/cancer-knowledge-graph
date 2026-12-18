import pytest

from ckg_utils.sample import keep
from ckg_pubmed.sample import keep_pmid, sample_fraction


PMIDS = [str(pmid) for pmid in range(1, 2001)]


@pytest.mark.parametrize(("rate", "salt"), [(0.1, ""), (0.5, "b")])
def test_keep_pmid_matches_the_shared_hash(rate, salt):
	assert [keep_pmid(pmid, rate, salt) for pmid in PMIDS] == [keep(pmid, rate, salt) for pmid in PMIDS]


def test_sample_fraction_is_reexported():
	assert sample_fraction("12345") == 0.8355925157972902


def test_invalid_rate():
	with pytest.raises(ValueError, match="rate must be between 0 and 1"):
		keep_pmid("1", 1.5)
