"""Decide which records belong to a sample, from a hash of their ID.

A record is in the sample when a hash of its key (an ID such as a PMID
or a grant number) and a salt falls below the sampling rate. The
decision depends only on the key, the rate and the salt, so:

- the same records are kept in every file, every update and every
  rerun, and updates always reach records the sample already has;
- a smaller rate keeps a subset of a larger one (with the same salt);
- a different salt draws a different, independent sample.

The hash must never change: a sample on disk stays valid only as long
as the same keys are kept. Tests pin a few values.
"""

import hashlib


def sample_fraction(key, salt=""):
	"""Return a number in ``[0, 1)`` derived from ``key`` and ``salt``.

	``key`` is converted with ``str`` and stripped of surrounding
	whitespace, so ``12345`` and ``" 12345 "`` give the same number.
	"""
	digest = hashlib.sha1(f"{salt}:{str(key).strip()}".encode()).digest()

	return int.from_bytes(digest[:8], "big") / 2 ** 64


def keep(key, rate, salt=""):
	"""Return whether ``key`` is in the sample of the given ``rate`` (0 to 1).

	Raises:
		ValueError: If ``rate`` is outside 0 to 1.
	"""
	if not 0 <= rate <= 1:
		raise ValueError(f"rate must be between 0 and 1, got {rate}")

	return sample_fraction(key, salt) < rate
