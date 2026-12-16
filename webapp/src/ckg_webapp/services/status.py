from ..openapi import API_VERSION


def get_status(database):
	"""Return ``(version, ready, statuses)`` for the configured stores."""
	statuses = list(database.statuses().values())
	ready = all(status.available for status in statuses)

	return API_VERSION, ready, statuses
