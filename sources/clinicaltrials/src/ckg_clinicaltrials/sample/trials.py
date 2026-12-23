"""Decide which trials belong to a sample.

A trial is kept when a hash of its NCT ID (such as ``NCT00000102``)
falls below the rate (see ``ckg_utils.sample``). The same trials are
therefore kept in every download, and a smaller rate keeps a subset of
a larger one.
"""

from ckg_utils.sample import keep


def keep_trial(nct_id, rate, salt=""):
	"""Return whether the trial is in the sample of the given ``rate`` (0 to 1).

	Raises:
		ValueError: If ``rate`` is outside 0 to 1.
	"""
	return keep(nct_id, rate, salt)
