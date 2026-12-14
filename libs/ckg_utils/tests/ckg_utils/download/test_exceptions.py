from ckg_utils.download import ChecksumError, DownloadError


def test_checksum_error_details():
	error = ChecksumError("f.gz", "a" * 32, "b" * 32)

	assert isinstance(error, DownloadError)
	assert error.path == "f.gz"
	assert error.expected == "a" * 32
	assert error.actual == "b" * 32
	assert "f.gz" in str(error)
