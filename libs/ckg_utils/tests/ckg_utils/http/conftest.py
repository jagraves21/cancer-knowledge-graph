import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class ScriptedServer:
	"""Local HTTP server that replies with a scripted list of responses.

	Each response is ``(status, body_bytes)``, or ``(status, body_bytes,
	headers)`` to send more headers. Once the script runs out,
	the last response is repeated. Every request is recorded.
	"""

	def __init__(self):
		self.responses = [(200, b"ok")]
		self.requests = []

		server = self

		class Handler(BaseHTTPRequestHandler):
			def _reply(self):
				length = int(self.headers.get("Content-Length") or 0)
				body = self.rfile.read(length) if length else b""

				server.requests.append({
					"method": self.command,
					"path": self.path,
					"body": body,
					"headers": dict(self.headers),
				})

				if len(server.responses) > 1:
					status, payload, *extra = server.responses.pop(0)
				else:
					status, payload, *extra = server.responses[0]

				self.send_response(status)
				self.send_header("Content-Length", str(len(payload)))

				for name, value in (extra[0] if extra else {}).items():
					self.send_header(name, value)

				self.end_headers()
				self.wfile.write(payload)

			do_GET = _reply
			do_POST = _reply

			def log_message(self, *args):
				pass

		self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
		self._thread = threading.Thread(
			target=self._httpd.serve_forever,
			kwargs={"poll_interval": 0.01},
			daemon=True,
		)

	@property
	def url(self):
		host, port = self._httpd.server_address
		return f"http://{host}:{port}/"

	def start(self):
		self._thread.start()

	def stop(self):
		self._httpd.shutdown()
		self._httpd.server_close()


@pytest.fixture
def scripted_server():
	server = ScriptedServer()
	server.start()

	yield server

	server.stop()
