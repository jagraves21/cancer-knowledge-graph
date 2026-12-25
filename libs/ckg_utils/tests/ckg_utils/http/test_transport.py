import gzip
import time
import urllib.parse

import pytest

from ckg_utils.http import HTTPError, HTTPTransport


def make_transport(**kwargs):
	kwargs.setdefault("min_request_interval", 0)
	kwargs.setdefault("retry_delay", 0)
	kwargs.setdefault("timeout", 5)

	return HTTPTransport(**kwargs)


class TestInit:
	@pytest.mark.parametrize(
		"kwargs",
		[
			{"timeout": 0},
			{"timeout": -1},
			{"retry_delay": -1},
			{"max_retries": -1},
			{"min_request_interval": -0.1},
		],
	)
	def test_rejects_invalid_values(self, kwargs):
		with pytest.raises(ValueError):
			HTTPTransport(**kwargs)

	def test_defaults(self):
		transport = HTTPTransport()

		assert transport.min_request_interval == HTTPTransport.DEFAULT_MIN_REQUEST_INTERVAL
		assert transport.user_agent == HTTPTransport.DEFAULT_USER_AGENT

	def test_rejects_unsupported_method(self, scripted_server):
		with pytest.raises(ValueError, match="Unsupported HTTP method"):
			make_transport().request(scripted_server.url, method="PUT")


class TestRequests:
	def test_get_returns_body(self, scripted_server):
		scripted_server.responses = [(200, b"hello")]

		assert make_transport().get(scripted_server.url) == b"hello"

	def test_get_encodes_params_in_query(self, scripted_server):
		make_transport().get(scripted_server.url + "esearch", params={"term": "a b", "n": 2})

		request = scripted_server.requests[0]
		path, _, query = request["path"].partition("?")

		assert request["method"] == "GET"
		assert path == "/esearch"
		assert urllib.parse.parse_qs(query) == {"term": ["a b"], "n": ["2"]}

	def test_unzips_a_gzipped_reply_when_asked_for(self, scripted_server):
		scripted_server.responses = [
			(200, gzip.compress(b"hello"), {"Content-Encoding": "gzip"}),
			(200, b"plain"),
		]
		transport = make_transport(accept_gzip=True)

		assert transport.get(scripted_server.url) == b"hello"
		assert transport.get(scripted_server.url) == b"plain"
		assert scripted_server.requests[0]["headers"]["Accept-Encoding"] == "gzip"

	def test_reports_the_size_of_each_reply_as_sent(self, scripted_server):
		zipped = gzip.compress(b"[" + b" " * 5000 + b"]")
		scripted_server.responses = [(200, zipped, {"Content-Encoding": "gzip"}), (503, b"busy"), (200, b"[1]")]
		transport = make_transport(accept_gzip=True)
		sizes = []

		transport.get(scripted_server.url, received=sizes.append)
		transport.post(scripted_server.url, received=sizes.append)
		transport.post_json(scripted_server.url, {}, received=sizes.append)

		assert sizes == [len(zipped), 3, 3]

	def test_does_not_ask_for_gzip_by_default(self, scripted_server):
		make_transport().get(scripted_server.url)

		assert scripted_server.requests[0]["headers"]["Accept-Encoding"] == "identity"

	def test_post_encodes_params_in_body(self, scripted_server):
		make_transport().post(scripted_server.url, params={"id": "1,2"})

		request = scripted_server.requests[0]

		assert request["method"] == "POST"
		assert urllib.parse.parse_qs(request["body"].decode()) == {"id": ["1,2"]}

	def test_post_json_sends_and_parses_json(self, scripted_server):
		scripted_server.responses = [(200, b'[{"fy": 2024}]')]

		assert make_transport().post_json(scripted_server.url, {"file_group": "LINK"}) == [{"fy": 2024}]

		request = scripted_server.requests[0]

		assert request["method"] == "POST"
		assert request["headers"]["Content-Type"] == "application/json"
		assert request["body"] == b'{"file_group": "LINK"}'

	def test_json_body_needs_post(self, scripted_server):
		with pytest.raises(ValueError, match="JSON body needs method POST"):
			make_transport().request(scripted_server.url, json={"a": 1})

	def test_sends_user_agent(self, scripted_server):
		make_transport(user_agent="ckg-test/1").get(scripted_server.url)

		assert scripted_server.requests[0]["headers"]["User-Agent"] == "ckg-test/1"

	def test_get_text_decodes(self, scripted_server):
		scripted_server.responses = [(200, "café".encode("utf-8"))]

		assert make_transport().get_text(scripted_server.url) == "café"


class TestRetries:
	@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
	def test_retries_retryable_status(self, scripted_server, status):
		scripted_server.responses = [(status, b""), (200, b"ok")]

		assert make_transport(max_retries=1).get(scripted_server.url) == b"ok"
		assert len(scripted_server.requests) == 2

	def test_does_not_retry_client_error(self, scripted_server):
		scripted_server.responses = [(404, b"")]

		with pytest.raises(HTTPError) as info:
			make_transport(max_retries=3).get(scripted_server.url)

		assert info.value.status == 404
		assert info.value.url == scripted_server.url
		assert len(scripted_server.requests) == 1

	def test_gives_up_after_max_retries(self, scripted_server):
		scripted_server.responses = [(503, b"")]

		with pytest.raises(HTTPError) as info:
			make_transport(max_retries=2).get(scripted_server.url)

		assert info.value.status == 503
		assert len(scripted_server.requests) == 3

	def test_connection_error_raises_http_error(self):
		transport = make_transport(max_retries=1, timeout=1)

		# Port 9 on localhost is (almost) never listening.
		with pytest.raises(HTTPError) as info:
			transport.get("http://127.0.0.1:9/")

		assert info.value.status is None

	def test_backoff_doubles(self, monkeypatch):
		delays = []
		monkeypatch.setattr(time, "sleep", delays.append)

		transport = make_transport(retry_delay=1)

		for attempt in range(3):
			transport._wait_before_retry(attempt)

		assert delays == [1, 2, 4]


class TestRateLimit:
	def test_waits_between_requests(self, scripted_server):
		transport = make_transport(min_request_interval=0.2)

		start = time.monotonic()
		transport.get(scripted_server.url)
		transport.get(scripted_server.url)

		assert time.monotonic() - start >= 0.2

	def test_failed_attempts_count_toward_rate_limit(self, scripted_server):
		scripted_server.responses = [(503, b""), (200, b"ok")]
		transport = make_transport(min_request_interval=0.2, max_retries=1)

		start = time.monotonic()
		transport.get(scripted_server.url)

		assert time.monotonic() - start >= 0.2


class TestStream:
	def test_stream_returns_open_response(self, scripted_server):
		scripted_server.responses = [(200, b"streamed")]

		with make_transport().stream(scripted_server.url) as response:
			assert response.read() == b"streamed"

	def test_stream_raises_on_error(self, scripted_server):
		scripted_server.responses = [(404, b"")]

		with pytest.raises(HTTPError):
			make_transport().stream(scripted_server.url)


class TestDownload:
	def test_writes_file_and_creates_parents(self, scripted_server, tmp_path):
		scripted_server.responses = [(200, b"x" * 10_000)]
		output = tmp_path / "a" / "b" / "file.bin"

		result = make_transport().download(scripted_server.url, output, chunk_size=1000)

		assert result == output
		assert output.read_bytes() == b"x" * 10_000

	def test_reports_progress_per_chunk(self, scripted_server, tmp_path):
		scripted_server.responses = [(200, b"x" * 2500)]
		chunks = []

		make_transport().download(scripted_server.url, tmp_path / "f", chunk_size=1000, progress=chunks.append)

		assert chunks == [1000, 1000, 500]

	def test_removes_partial_file_on_failure(self, scripted_server, tmp_path):
		scripted_server.responses = [(404, b"")]
		output = tmp_path / "file.bin"

		with pytest.raises(HTTPError):
			make_transport().download(scripted_server.url, output)

		assert not output.exists()

	def test_rejects_bad_chunk_size(self, scripted_server, tmp_path):
		with pytest.raises(ValueError):
			make_transport().download(scripted_server.url, tmp_path / "f", chunk_size=0)
