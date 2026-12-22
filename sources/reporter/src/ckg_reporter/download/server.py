"""Serve a local ExPORTER directory at RePORTER's own URL paths.

``ExporterMirrorServer`` answers the two requests ``ExporterClient``
makes, from what ``fetch_mirror`` recorded in ``manifest.json``:

- ``POST /services/exporter/allFilesInfo`` lists a group's files on disk;
- ``POST /services/exporter/GetGroupDetails`` describes a whole-file
  group (clinical studies, patents), with no date when it is not on disk;
- ``GET /services/exporter/DownloadFromDocService?DocType=...&KeyId=...``
  serves a file directly (RePORTER answers with a redirect).

Point ``fetch.py --base-url`` or an ``ExporterClient`` at its ``url`` to
copy or sample the local copy instead of NIH's site.
"""

import json
import logging
import shutil
import threading
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .client import DETAILS_PATH, DOWNLOAD_PATH, LIST_PATH
from .manifest import MANIFEST_NAME, Manifest


logger = logging.getLogger(__name__)


class ExporterRequestHandler(BaseHTTPRequestHandler):
	"""Answer ExPORTER's list and download requests from a local directory."""

	def __init__(self, *args, root, **kwargs):
		self.root = root
		super().__init__(*args, **kwargs)

	def do_POST(self):
		path = urlsplit(self.path).path

		# RePORTER's own page asks for getGroupDetails and GetGroupDetails alike.
		if path.lower() == "/" + DETAILS_PATH.lower():
			details = True
		elif path == "/" + LIST_PATH:
			details = False
		else:
			self.send_error(404, "Not found")
			return

		length = int(self.headers.get("Content-Length") or 0)

		try:
			group = json.loads(self.rfile.read(length) or b"{}")["file_group"]
		except (ValueError, KeyError, TypeError):
			self._send_json(400, {"message": "Not a valid request."})
			return

		entries = self._manifest().entries(group)

		if not details:
			self._send_json(200, entries)
		elif entries:
			self._send_json(200, entries[0])
		else:
			# No date, so ExporterClient lists no file for the group.
			self._send_json(200, {"file_id": 0, "created_date": None, "file_size": None, "file_group": None})

	def do_GET(self):
		url = urlsplit(self.path)

		if url.path != "/" + DOWNLOAD_PATH:
			self.send_error(404, "Not found")
			return

		query = parse_qs(url.query)
		doc_type = (query.get("DocType") or [""])[0]
		key = (query.get("KeyId") or [""])[0]
		path = self._manifest().find(doc_type, key)
		file = self.root / path if path else None

		if file is None or not file.is_file():
			self.send_error(404, "File not found")
			return

		self.send_response(200)
		self.send_header("Content-Type", "text/csv" if file.suffix.lower() == ".csv" else "application/zip")
		self.send_header("Content-Length", str(file.stat().st_size))
		self.send_header("Content-Disposition", f'attachment; filename="{file.name}"')
		self.end_headers()

		with file.open("rb") as handle:
			shutil.copyfileobj(handle, self.wfile)

	def _manifest(self):
		# Read on each request, so files fetched while serving show up.
		return Manifest.load(self.root)

	def _send_json(self, status, value):
		body = json.dumps(value).encode("utf-8")

		self.send_response(status)
		self.send_header("Content-Type", "application/json; charset=utf-8")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def log_message(self, format, *args):
		logger.debug("%s - %s", self.address_string(), format % args)


class ExporterMirrorServer:
	"""HTTP server for a local ExPORTER directory.

	Use as a context manager to run it on a background thread::

		with ExporterMirrorServer(root) as server:
			client = ExporterClient(server.url)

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

		handler = partial(ExporterRequestHandler, root=self.root)
		self._server = ThreadingHTTPServer((host, port), handler)
		self._thread = None

	@property
	def url(self):
		"""Base URL to give an ``ExporterClient``, ending in ``/``."""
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
