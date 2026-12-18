"""Decide which PMIDs belong to a sample.

A PMID is in the sample when a hash of it falls below the sampling
rate (see ``ckg_utils.sample``). The decision depends only on the PMID,
the rate and the salt, so the same articles are kept in the baseline,
in every update file, in E-utilities pulls and in every rerun, and
updates and deletions always reach articles the sample already has.
"""

from ckg_utils.sample import keep, sample_fraction


def keep_pmid(pmid, rate, salt=""):
	"""Return whether ``pmid`` is in the sample of the given ``rate`` (0 to 1).

	Raises:
		ValueError: If ``rate`` is outside 0 to 1.
	"""
	return keep(pmid, rate, salt)


__all__ = ["keep_pmid", "sample_fraction"]
