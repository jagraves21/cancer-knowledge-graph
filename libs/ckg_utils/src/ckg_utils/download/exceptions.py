class DownloadError(Exception):
	"""Base exception for download failures."""


class ChecksumError(DownloadError):
	"""Raised when a downloaded file does not match its checksum."""

	def __init__(self, path, expected, actual):
		super().__init__(
			f"MD5 mismatch for {path}: expected {expected}, got {actual}"
		)

		self.path = path
		self.expected = expected
		self.actual = actual
