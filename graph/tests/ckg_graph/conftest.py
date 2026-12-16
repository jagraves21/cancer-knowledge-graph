"""A fake Jena: records the commands it is asked to run and answers queries from a script.

``FakeRunner`` stands in for ``subprocess.run``. ``tdb2.tdbloader``
creates the ``--loc`` directory (as the real one does) and records
which graph it loaded; ``tdb2.tdbquery`` answers ASK and the graph
count query from those records; ``tdb2.tdbupdate`` drops a graph.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from ckg_graph import Jena


class FakeRunner:
	def __init__(self):
		self.commands = []
		self.graphs = {}   # (database, graph) -> triples
		self.fail = None   # tool name that should fail

	def __call__(self, command, capture_output=False, text=False, check=False):
		name = Path(command[0]).name
		args = command[1:]
		self.commands.append([name, *args])

		if name == self.fail:
			return subprocess.CompletedProcess(command, 1, "", "org.example.Boom: it broke\n\tat x.y(z.java:1)\n")

		location = args[args.index("--loc") + 1] if "--loc" in args else None

		if name == "tdb2.tdbloader":
			Path(location).mkdir(parents=True, exist_ok=True)
			(Path(location) / "Data-0001").mkdir(exist_ok=True)
			graph = args[args.index("--graph") + 1]
			files = args[args.index("--graph") + 2:]
			self.graphs[(location, graph)] = self.graphs.get((location, graph), 0) + len(files)
			return subprocess.CompletedProcess(command, 0, "" if capture_output else None, "")

		if name == "tdb2.tdbquery":
			query = Path(next(a for a in args if a.startswith("--query="))[len("--query="):]).read_text()

			if query.startswith("ASK"):
				graph = query.split("<", 1)[1].split(">", 1)[0]
				answer = {"head": {}, "boolean": (location, graph) in self.graphs}
			else:
				rows = [
					{"g": {"type": "uri", "value": graph}, "triples": {"type": "literal", "value": str(count)}}
					for (database, graph), count in sorted(self.graphs.items())
					if database == location
				]
				answer = {"head": {"vars": ["g", "triples"]}, "results": {"bindings": rows}}

			return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")

		if name == "tdb2.tdbupdate":
			update = Path(next(a for a in args if a.startswith("--update="))[len("--update="):]).read_text()
			graph = update.split("<", 1)[1].split(">", 1)[0]
			self.graphs.pop((location, graph), None)
			return subprocess.CompletedProcess(command, 0, "", "")

		return subprocess.CompletedProcess(command, 0, "" if capture_output else None, "")


def make_tool(folder, name):
	"""Create an executable stand-in for a tool in ``folder``."""
	folder.mkdir(parents=True, exist_ok=True)

	if sys.platform == "win32":
		path = folder / f"{name}.bat"
		path.write_text("@echo off\n")
	else:
		path = folder / name
		path.write_text("#!/bin/sh\n")
		path.chmod(0o755)

	return path


@pytest.fixture
def jena(tmp_path):
	"""A ``Jena`` whose tools exist in a temporary folder and whose runner is a ``FakeRunner``."""
	home = tmp_path / "apache-jena"
	fuseki_home = tmp_path / "apache-jena-fuseki"
	bin_dir = home / ("bat" if sys.platform == "win32" else "bin")

	for name in ("tdb2.tdbloader", "tdb2.tdbquery", "tdb2.tdbupdate", "tdb2.tdbcompact"):
		make_tool(bin_dir, name)

	make_tool(fuseki_home, "fuseki-server")

	return Jena(home, fuseki_home, runner=FakeRunner())


@pytest.fixture
def rdf_dir(tmp_path):
	"""A source directory with two N-Triples files and a file that is not RDF."""
	folder = tmp_path / "rdf"
	folder.mkdir()
	(folder / "b.nt.gz").write_bytes(b"")
	(folder / "a.nt").write_text("<a:s> <a:p> <a:o> .\n")
	(folder / "notes.txt").write_text("not RDF\n")

	return folder
