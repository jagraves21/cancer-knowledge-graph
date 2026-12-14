class TransportError(Exception):
	"""Base exception for all transport errors."""


class HTTPError(TransportError):
	"""Raised when an HTTP request fails."""

	def __init__(
		self,
		message,
		status=None,
		url=None,
	):
		super().__init__(message)

		self.status = status
		self.url = url
