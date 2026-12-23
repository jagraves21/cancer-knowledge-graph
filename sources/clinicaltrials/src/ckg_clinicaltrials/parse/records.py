"""Read trials from the ZIP that ``fetch_mirror`` writes.

A trial is the site's JSON as Python's own ``dict``, with a
``protocolSection``, a ``derivedSection``, and, when it has posted
results, a ``resultsSection``. ``ckg_clinicaltrials.helpers`` turns one
into plain values.
"""

import json
import zipfile

from ..sample import member_nct_id


class TrialParseError(ValueError):
	"""Raised when a file in the ZIP is not the trial its name says."""


def read_trial(archive, name):
	"""Return the trial in the member ``name`` of an open ``ZipFile``.

	Raises:
		TrialParseError: If the member is not JSON, or its NCT ID is not
			the one in its name.
	"""
	try:
		trial = json.loads(archive.read(name))
		found = trial["protocolSection"]["identificationModule"]["nctId"]
	except (ValueError, KeyError, TypeError) as error:
		raise TrialParseError(f"{name} is not a trial: {type(error).__name__}: {error}") from error

	if found != member_nct_id(name):
		raise TrialParseError(f"{name} holds {found}")

	return trial


def iter_trials(source):
	"""Yield every trial of the ZIP at ``source``, in its order.

	Raises:
		TrialParseError: At the first file that is not a trial.
	"""
	with zipfile.ZipFile(source) as archive:
		for name in archive.namelist():
			yield read_trial(archive, name)
