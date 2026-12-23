"""Serve a local ClinicalTrials.gov directory at the site's own URL paths.

``TrialsMirrorServer`` answers what a whole or sampled download needs,
from what ``fetch_mirror`` recorded in ``manifest.json``:

- ``GET /api/v2/version`` gives the data's time;
- ``GET /api/v2/stats/size`` gives how many studies the directory holds;
- ``GET /api/v2/studies/download?format=json.zip`` serves the ZIP.

It cannot search, so it cannot serve a range of years.
"""

import json
import logging
import shutil
import threading
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .client import DOWNLOAD_PATH, SIZE_PATH, VERSION_PATH
from .manifest import MANIFEST_NAME, Manifest


logger = logging.getLogger(__name__)


class TrialsRequestHandler(BaseHTTPRequestHandler):
	"""Answer ClinicalTrials.gov's version, size, and download requests from a local directory."""

	def __init__(self, *args, root, **kwargs):
		self.root = root
		super().__init__(*args, **kwargs)

	def do_GET(self):
		url = urlsplit(self.path)
		# Read on each request, so data fetched while serving shows up.
		manifest = Manifest.load(self.root)

		if manifest.studies is None or not manifest.path.is_file():
			self.send_error(404, "No studies here yet")
		elif url.path == "/" + VERSION_PATH:
			self._send_json({"apiVersion": "2", "dataTimestamp": manifest.studies["data_timestamp"]})
		elif url.path == "/" + SIZE_PATH:
			self._send_json({"totalStudies": manifest.studies["trials"]})
		elif url.path == "/" + DOWNLOAD_PATH and parse_qs(url.query).get("format") == ["json.zip"]:
			self._send_file(manifest.path)
		else:
			self.send_error(404, "Not served by this mirror")

	def _send_file(self, path):
		with path.open("rb") as handle:
			self.send_response(200)
			self.send_header("Content-Type", "application/zip")
			self.send_header("Content-Length", str(path.stat().st_size))
			self.send_header("Content-Disposition", f"attachment; filename={path.name}")
			self.end_headers()
			shutil.copyfileobj(handle, self.wfile)

	def _send_json(self, value):
		body = json.dumps(value).encode("utf-8")

		self.send_response(200)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def log_message(self, format, *args):
		logger.debug("%s - %s", self.address_string(), format % args)


class TrialsMirrorServer:
	"""HTTP server for a local ClinicalTrials.gov directory.

	Use as a context manager to run it on a background thread::

		with TrialsMirrorServer(root) as server:
			client = TrialsClient(server.url)

	Or call ``serve_forever`` to run it in the foreground.

	Args:
		root: Directory filled by ``fetch_mirror``.
		host: Interface to bind.
		port: Port to bind; 0 picks a free port.
	"""

	def __init__(self, root, host="127.0.0.1", port=0):
		self.root = Path(root).resolve()

		if not (self.root / MANIFEST_NAME).is_file():
			raise FileNotFoundError(f"{self.root} has no {MANIFEST_NAME}; fill it with fetch.py first")

		handler = partial(TrialsRequestHandler, root=self.root)
		self._server = ThreadingHTTPServer((host, port), handler)
		self._thread = None

	@property
	def url(self):
		"""Base URL to give a ``TrialsClient``, ending in ``/``."""
		host, port = self._server.server_address[:2]

		return f"http://{host}:{port}/"

	def start(self):
		"""Start serving on a background daemon thread."""
		if self._thread is not None:
			raise RuntimeError("Server already started")

		self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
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
