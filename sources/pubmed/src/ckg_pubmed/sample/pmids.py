"""Decide which PMIDs belong to a sample.

A PMID is in the sample when a hash of it falls below the sampling
rate. The decision depends only on the PMID, the rate and the salt, so:

- the same articles are kept in the baseline, in every update file, in
  E-utilities pulls and in every rerun, and updates and deletions always
  reach articles the sample already has;
- a smaller rate keeps a subset of a larger one (with the same salt);
- a different salt draws a different, independent sample.
"""

import hashlib


def sample_fraction(pmid, salt=""):
	"""Return a number in ``[0, 1)`` derived from ``pmid`` and ``salt``."""
	digest = hashlib.sha1(f"{salt}:{str(pmid).strip()}".encode()).digest()

	return int.from_bytes(digest[:8], "big") / 2 ** 64


def keep_pmid(pmid, rate, salt=""):
	"""Return whether ``pmid`` is in the sample of the given ``rate`` (0 to 1).

	Raises:
		ValueError: If ``rate`` is outside 0 to 1.
	"""
	if not 0 <= rate <= 1:
		raise ValueError(f"rate must be between 0 and 1, got {rate}")

	return sample_fraction(pmid, salt) < rate
