from ckg_utils.http import HTTPError, TransportError


def test_http_error_is_transport_error():
	assert issubclass(HTTPError, TransportError)


def test_http_error_keeps_status_and_url():
	error = HTTPError("boom", status=503, url="http://example/")

	assert str(error) == "boom"
	assert error.status == 503
	assert error.url == "http://example/"


def test_http_error_defaults():
	error = HTTPError("boom")

	assert error.status is None
	assert error.url is None
