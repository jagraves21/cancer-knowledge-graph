"""Where a trial takes place."""

from ._common import protocol


def _locations(trial):
	return protocol(trial, "contactsLocationsModule").get("locations", [])


def get_countries(trial):
	"""Return the countries with a site, each once, in alphabetical order."""
	return sorted({record["country"] for record in _locations(trial) if record.get("country")})


def get_site_count(trial):
	"""Return how many sites the trial lists, or ``None`` if it lists none."""
	return len(_locations(trial)) or None
