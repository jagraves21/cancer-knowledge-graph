class StoreUnavailableError(Exception):
	"""Raised when a route needs a store that is not configured or could not be opened."""


class NotFoundError(LookupError):
	"""Raised when a requested item, such as a MeSH descriptor, does not exist. Answered with 404."""


class InvalidRequestError(ValueError):
	"""Raised when a request is well-formed but asks for something impossible. Answered with 422."""
