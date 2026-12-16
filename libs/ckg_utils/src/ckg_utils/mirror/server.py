"""Serve a local directory as a read-only mirror of a bulk-download site.

Tests and offline development can point a downloader's base URL at a
``MirrorServer`` instead of the real site. Directory pages use the same
Apache index format that ``parse_listing`` reads.
"""

import logging
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from ..download.checksum import format_md5_sidecar, md5_file
from ..io import write_text_atomic
from .listing import render_listing


logger = logging.getLogger(__name__)


class MirrorRequestHandler(SimpleHTTPRequestHandler):
	"""Static file handler that renders Apache-style directory pages.

	A directory's ``index.html``, if present, is served as is; otherwise
	a page is rendered from the files on disk. ``prefix`` is the URL path
	the mirror root is served under; other paths are not found.
	"""

	def __init__(self, *args, prefix="/", **kwargs):
		self.prefix = prefix
		super().__init__(*args, **kwargs)

	def send_head(self):
		url_path = urlsplit(self.path).path

		if not (url_path.startswith(self.prefix) or url_path + "/" == self.prefix):
			self.send_error(404, "File not found")
			return None

		return super().send_head()

	def translate_path(self, path):
		url_path = urlsplit(path).path

		if url_path.startswith(self.prefix):
			url_path = url_path[len(self.prefix) - 1:]
		else:
			url_path = "/"

		return super().translate_path(url_path)

	def list_directory(self, path):
		try:
			content = render_listing(
				path,
				url_path=self.path.split("?", 1)[0],
			).encode("utf-8")
		except OSError:
			self.send_error(404, "No permission to list directory")
			return None

		self.send_response(200)
		self.send_header("Content-Type", "text/html; charset=utf-8")
		self.send_header("Content-Length", str(len(content)))
		self.end_headers()
		self.wfile.write(content)

		return None

	def log_message(self, format, *args):
		logger.debug("%s - %s", self.address_string(), format % args)


def write_md5_sidecars(root, pattern="*.gz", force=False):
	"""Write ``<file>.md5`` next to every file under ``root`` matching
	``pattern``.

	Existing checksum files are kept unless ``force`` is True.

	Returns:
		The list of checksum files written.
	"""
	written = []

	for path in sorted(Path(root).rglob(pattern)):
		if not path.is_file():
			continue

		sidecar = path.with_name(f"{path.name}.md5")

		if sidecar.exists() and not force:
			continue

		write_text_atomic(sidecar, format_md5_sidecar(path.name, md5_file(path)))
		written.append(sidecar)

		logger.info("%s", sidecar)

	return written


class MirrorServer:
	"""HTTP server for a local mirror directory.

	Use as a context manager to run it on a background thread, which is
	convenient in tests::

		with MirrorServer(root) as server:
			client = SomeDownloader(base_url=server.url)

	Or call ``serve_forever`` to run it in the foreground.

	Args:
		root: Directory to serve.
		host: Interface to bind.
		port: Port to bind; 0 picks a free port.
		prefix: URL path to serve ``root`` under, such as ``"/pubmed/"``,
			so URLs match the real site's. Defaults to the server root.
	"""

	def __init__(self, root, host="127.0.0.1", port=0, prefix="/"):
		self.root = Path(root).resolve()

		if not self.root.is_dir():
			raise NotADirectoryError(self.root)

		self.prefix = f"/{prefix.strip('/')}/" if prefix.strip("/") else "/"

		handler = partial(
			MirrorRequestHandler,
			directory=str(self.root),
			prefix=self.prefix,
		)
		self._server = ThreadingHTTPServer((host, port), handler)
		self._thread = None

	@property
	def host(self):
		return self._server.server_address[0]

	@property
	def port(self):
		return self._server.server_address[1]

	@property
	def url(self):
		"""Base URL of the mirror root, ending in ``/`` (including the prefix)."""
		return f"http://{self.host}:{self.port}{self.prefix}"

	def start(self):
		"""Start serving on a background daemon thread."""
		if self._thread is not None:
			raise RuntimeError("Server already started")

		self._thread = threading.Thread(
			target=self._server.serve_forever,
			kwargs={"poll_interval": 0.05},
			daemon=True,
		)
		self._thread.start()

		return self

	def serve_forever(self):
		"""Serve in the current thread until interrupted."""
		logger.info("Serving %s at %s", self.root, self.url)

		try:
			self._server.serve_forever()
		except KeyboardInterrupt:
			logger.info("Stopping server")
		finally:
			self._server.server_close()

	def stop(self):
		"""Stop the server and release its socket."""
		if self._thread is not None:
			self._server.shutdown()
			self._thread.join()
			self._thread = None

		self._server.server_close()

	def __enter__(self):
		return self.start()

	def __exit__(self, *exc_info):
		self.stop()
