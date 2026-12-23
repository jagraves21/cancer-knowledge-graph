"""scripts/serve.py serves this machine only unless --host says otherwise."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "serve.py"


@pytest.fixture
def serve(monkeypatch, tmp_path):
	"""Run the script's main() with a stand-in server, and return the host it was given."""
	spec = importlib.util.spec_from_file_location("ckg_clinicaltrials_serve_script", SCRIPT)
	script = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(script)
	hosts = []

	class FakeServer:
		def __init__(self, root, host, port, **kwargs):
			hosts.append(host)
			self.url = f"http://{host}:{port}/"

		def serve_forever(self):
			pass

	monkeypatch.setattr(script, "TrialsMirrorServer", FakeServer)

	def run(*args):
		monkeypatch.setattr(sys, "argv", ["serve.py", "--root", str(tmp_path), *args])
		script.main()

		return hosts[-1]

	return run


def test_serves_this_machine_only_by_default(serve, capsys):
	assert serve() == "127.0.0.1"
	assert "Other machines" not in capsys.readouterr().out


def test_host_opens_it_to_other_machines(serve, capsys):
	assert serve("--host", "0.0.0.0") == "0.0.0.0"
	assert "Other machines can connect" in capsys.readouterr().out
