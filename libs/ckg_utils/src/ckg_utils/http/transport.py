import gzip
import json as json_module
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .exceptions import HTTPError


class HTTPTransport:
	"""Provide HTTP requests with rate limiting and automatic retries.

	Requests are rate-limited to prevent them from occurring too
	close together. Retryable HTTP errors and connection errors are
	retried with exponential backoff.
	"""

	DEFAULT_MIN_REQUEST_INTERVAL = 0.34
	DEFAULT_DOWNLOAD_CHUNK_SIZE = 1024 * 1024
	DEFAULT_USER_AGENT = "ckg-utils/0.1"
	RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})

	def __init__(
		self,
		timeout=30,
		min_request_interval=None,
		max_retries=3,
		retry_delay=1,
		user_agent=None,
		accept_gzip=False,
	):
		"""Initialize an HTTP transport.

		Args:
			timeout: Maximum time in seconds to wait for a request.
			min_request_interval: Minimum time between requests.
				Defaults to ``DEFAULT_MIN_REQUEST_INTERVAL``.
			max_retries: Maximum number of retries after a failed request.
			retry_delay: Initial delay in seconds before retrying.
				Each subsequent retry doubles this delay.
			user_agent: Value of the ``User-Agent`` header.
				Defaults to ``DEFAULT_USER_AGENT``.
			accept_gzip: Ask servers to gzip the replies that ``request``
				(and ``get``, ``get_text``, ``post``, and ``post_json``)
				reads whole, and unzip them. ``stream`` and ``download``
				give the bytes as served and never ask.

		Raises:
			ValueError: If any timing or retry value is invalid.
		"""
		if timeout <= 0:
			raise ValueError("timeout must be greater than zero.")

		if retry_delay < 0:
			raise ValueError("retry_delay cannot be negative.")

		if max_retries < 0:
			raise ValueError("max_retries cannot be negative.")

		if min_request_interval is None:
			min_request_interval = self.DEFAULT_MIN_REQUEST_INTERVAL

		if min_request_interval < 0:
			raise ValueError(
				"min_request_interval cannot be negative."
			)

		self.timeout = timeout
		self.min_request_interval = min_request_interval
		self.max_retries = max_retries
		self.retry_delay = retry_delay
		self.user_agent = user_agent or self.DEFAULT_USER_AGENT
		self.accept_gzip = accept_gzip
		self._last_request_time = None

	def get(self, url, params=None, received=None):
		"""Send an HTTP GET request.

		Args:
			url: URL to request.
			params: Optional query parameters.
			received: As for ``request``.

		Returns:
			The complete response body as bytes.
		"""
		return self.request(url, params=params, method="GET", received=received)

	def post(self, url, params=None, received=None):
		"""Send an HTTP POST request.

		Args:
			url: URL to request.
			params: Optional form parameters.
			received: As for ``request``.

		Returns:
			The complete response body as bytes.
		"""
		return self.request(url, params=params, method="POST", received=received)

	def post_json(self, url, payload, received=None):
		"""Send ``payload`` as a JSON body in an HTTP POST request and parse the JSON reply.

		Args:
			url: URL to request.
			payload: A value ``json.dumps`` can encode.
			received: As for ``request``.

		Returns:
			The decoded JSON response.
		"""
		return json_module.loads(self.request(url, method="POST", json=payload, received=received))

	def request(self, url, params=None, method="GET", json=None, received=None):
		"""Send an HTTP request with rate limiting and retries.

		Args:
			url: URL to request.
			params: Optional request parameters.
			method: HTTP method. Only ``GET`` and ``POST`` are supported.
			json: Optional value sent as a JSON body (``POST`` only), in
				place of ``params``.
			received: Optional callable, given the size of the reply's body
				as it was sent, before any unzipping.

		Returns:
			The complete response body as bytes.

		Raises:
			HTTPError: If the request fails after all applicable retries.
			ValueError: If the HTTP method is unsupported.
		"""
		request_url, request_data, headers = self._prepare_request(
			url,
			params,
			method,
			json,
		)

		if self.accept_gzip:
			headers["Accept-Encoding"] = "gzip"

		last_error = None

		for attempt in range(self.max_retries + 1):
			self._wait_for_rate_limit()

			try:
				with self._open(
					request_url,
					data=request_data,
					method=method,
					headers=headers,
				) as response:
					data = response.read()
					encoding = response.headers.get("Content-Encoding", "")

				if received is not None:
					received(len(data))

				return gzip.decompress(data) if encoding.lower() == "gzip" else data

			except urllib.error.HTTPError as error:
				last_error = error

				if not self._should_retry(error, attempt):
					raise self._http_error(
						error,
						request_url,
						"HTTP request failed",
					) from error

			except urllib.error.URLError as error:
				last_error = error

				if attempt >= self.max_retries:
					raise HTTPError(
						f"HTTP request failed: {request_url}",
						url=request_url,
					) from error

			if attempt < self.max_retries:
				self._wait_before_retry(attempt)

		raise HTTPError(
			"HTTP request failed after "
			f"{self.max_retries + 1} attempts: {request_url}",
			url=request_url,
		) from last_error

	def stream(self, url, params=None, method="GET", json=None):
		"""Open an HTTP response as a stream.

		Retries occur only while establishing the connection. Errors
		that occur while reading the response are propagated directly
		to the caller.

		The caller is responsible for closing the returned response.

		Args:
			url: URL to request.
			params: Optional request parameters.
			method: HTTP method. Only ``GET`` and ``POST`` are supported.
			json: Optional value sent as a JSON body (``POST`` only), in
				place of ``params``.

		Returns:
			The open HTTP response.

		Raises:
			HTTPError: If the connection fails after all retries.
			ValueError: If the HTTP method is unsupported.
		"""
		request_url, request_data, headers = self._prepare_request(
			url,
			params,
			method,
			json,
		)

		last_error = None

		for attempt in range(self.max_retries + 1):
			self._wait_for_rate_limit()

			try:
				response = self._open(
					request_url,
					data=request_data,
					method=method,
					headers=headers,
				)

				return response

			except urllib.error.HTTPError as error:
				last_error = error

				if not self._should_retry(error, attempt):
					raise self._http_error(
						error,
						request_url,
						"HTTP stream failed",
					) from error

			except urllib.error.URLError as error:
				last_error = error

				if attempt >= self.max_retries:
					raise HTTPError(
						f"HTTP stream failed: {request_url}",
						url=request_url,
					) from error

			if attempt < self.max_retries:
				self._wait_before_retry(attempt)

		raise HTTPError(
			"HTTP stream failed after "
			f"{self.max_retries + 1} attempts: {request_url}",
			url=request_url,
		) from last_error

	def get_text(
		self,
		url,
		params=None,
		encoding="utf-8",
	):
		"""Send a GET request and decode the response as text.

		Args:
			url: URL to request.
			params: Optional query parameters.
			encoding: Character encoding used to decode the response.

		Returns:
			The decoded response text.
		"""
		data = self.get(url, params=params)
		return data.decode(encoding, errors="replace")

	def download(
		self,
		url,
		output,
		params=None,
		method="GET",
		chunk_size=None,
		progress=None,
	):
		"""Stream an HTTP response directly to a local file.

		The response body is read incrementally, so the complete
		response is never loaded into memory.

		Args:
			url: URL to request.
			output: Destination file path.
			params: Optional request parameters.
			method: HTTP method. Only ``GET`` and ``POST`` are supported.
			chunk_size: Number of bytes to read at a time. Defaults to
				``DEFAULT_DOWNLOAD_CHUNK_SIZE``.
			progress: Optional callable, given the size of each chunk
				written. Chunks of a retried attempt are reported too.

		Returns:
			The destination path as a ``Path`` object.

		Raises:
			HTTPError: If the download or file write fails.
			ValueError: If ``chunk_size`` or the HTTP method is invalid.
		"""
		if chunk_size is None:
			chunk_size = self.DEFAULT_DOWNLOAD_CHUNK_SIZE

		if chunk_size <= 0:
			raise ValueError("chunk_size must be greater than zero.")

		output = Path(output)
		output.parent.mkdir(parents=True, exist_ok=True)

		request_url, request_data, headers = self._prepare_request(
			url,
			params,
			method,
		)

		last_error = None

		for attempt in range(self.max_retries + 1):
			self._wait_for_rate_limit()

			try:
				with self._open(
					request_url,
					data=request_data,
					method=method,
					headers=headers,
				) as response:
					with output.open("wb") as output_file:
						while chunk := response.read(chunk_size):
							output_file.write(chunk)

							if progress is not None:
								progress(len(chunk))

				return output

			except urllib.error.HTTPError as error:
				last_error = error

				if not self._should_retry(error, attempt):
					self._remove_partial_file(output)

					raise self._http_error(
						error,
						request_url,
						"HTTP download failed",
					) from error

			except urllib.error.URLError as error:
				last_error = error

				if attempt >= self.max_retries:
					self._remove_partial_file(output)

					raise HTTPError(
						f"HTTP download failed: {request_url}",
						url=request_url,
					) from error

			except OSError as error:
				self._remove_partial_file(output)

				raise HTTPError(
					f"Could not write HTTP download to {output}: {error}",
					url=request_url,
				) from error

			if attempt < self.max_retries:
				self._remove_partial_file(output)
				self._wait_before_retry(attempt)

		self._remove_partial_file(output)

		raise HTTPError(
			"HTTP download failed after "
			f"{self.max_retries + 1} attempts: {request_url}",
			url=request_url,
		) from last_error

	def _open(self, url, data=None, method="GET", headers=None):
		"""Open an HTTP request."""
		request = urllib.request.Request(
			url,
			data=data,
			method=method,
			headers={"User-Agent": self.user_agent, **(headers or {})},
		)

		try:
			return urllib.request.urlopen(request, timeout=self.timeout)
		finally:
			# Failed attempts count toward the rate limit too, so a
			# server returning errors is not hammered with retries.
			self._mark_request()

	def _prepare_request(self, url, params=None, method="GET", json=None):
		"""Build a URL, request body and extra headers from the supplied parameters."""
		params = {} if params is None else dict(params)
		method = method.upper()

		if json is not None and method != "POST":
			raise ValueError("A JSON body needs method POST.")

		if method == "GET":
			query = urllib.parse.urlencode(params)

			if query:
				url = f"{url}?{query}"

			return url, None, {}

		if method == "POST":
			if json is not None:
				data = json_module.dumps(json).encode("utf-8")
				return url, data, {"Content-Type": "application/json"}

			data = urllib.parse.urlencode(params).encode("utf-8")
			return url, data, {}

		raise ValueError(f"Unsupported HTTP method: {method}")

	def _mark_request(self):
		"""Record the time at which a request was made."""
		self._last_request_time = time.monotonic()

	def _wait_before_retry(self, attempt):
		"""Wait using exponential backoff before the next retry."""
		delay = self.retry_delay * (2 ** attempt)

		if delay > 0:
			time.sleep(delay)

	def _wait_for_rate_limit(self):
		"""Wait until the minimum request interval has elapsed."""
		if self._last_request_time is None:
			return

		elapsed = time.monotonic() - self._last_request_time

		if elapsed < self.min_request_interval:
			time.sleep(self.min_request_interval - elapsed)

	def _should_retry(self, error, attempt):
		"""Return whether an HTTP error should be retried."""
		if attempt >= self.max_retries:
			return False

		return error.code in self.RETRYABLE_STATUS_CODES

	def _http_error(self, error, url, message):
		"""Create an ``HTTPError`` from a urllib HTTP error."""
		return HTTPError(
			f"{message} with HTTP status {error.code}: {url}",
			status=error.code,
			url=url,
		)

	def _remove_partial_file(self, output):
		"""Remove a partially written download if it exists."""
		try:
			output.unlink()
		except FileNotFoundError:
			pass

