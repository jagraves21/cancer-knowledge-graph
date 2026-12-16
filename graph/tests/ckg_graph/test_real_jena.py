"""Runs against a real Jena, when one is available; skipped otherwise.

Set CKG_JENA_HOME (and CKG_FUSEKI_HOME for the server test) to the
Jena download folders, or put the tools on PATH.
"""

import json
import os
import shutil
import socket
import subprocess
import time
import urllib.parse
import urllib.request

import pytest

from ckg_graph import Jena, Source, graph_sizes, load_sources, make_database
from ckg_graph.fuseki import server_command, server_environment, write_fuseki_config


JENA_HOME = os.environ.get("CKG_JENA_HOME")
FUSEKI_HOME = os.environ.get("CKG_FUSEKI_HOME")

needs_jena = pytest.mark.skipif(
	not JENA_HOME and shutil.which("tdb2.tdbloader") is None,
	reason="Jena not found: set CKG_JENA_HOME or put tdb2.tdbloader on PATH",
)
needs_fuseki = pytest.mark.skipif(
	not FUSEKI_HOME and shutil.which("fuseki-server") is None,
	reason="Fuseki not found: set CKG_FUSEKI_HOME or put fuseki-server on PATH",
)


@pytest.fixture
def sources(tmp_path):
	pubmed = tmp_path / "pubmed"
	pubmed.mkdir()
	(pubmed / "a.nt").write_text(
		"<https://pubmed.ncbi.nlm.nih.gov/1> <http://purl.org/dc/terms/title> \"One\" .\n"
		"<https://pubmed.ncbi.nlm.nih.gov/2> <http://purl.org/dc/terms/title> \"Two\" .\n"
	)
	mesh = tmp_path / "mesh.nt"
	mesh.write_text("<http://id.nlm.nih.gov/mesh/D009369> <http://www.w3.org/2000/01/rdf-schema#label> \"Neoplasms\" .\n")

	return [Source("pubmed", "urn:ckg:graph:pubmed", pubmed), Source("mesh", "urn:ckg:graph:mesh", mesh)]


@needs_jena
def test_make_load_and_replace(tmp_path, sources):
	jena = Jena(JENA_HOME, FUSEKI_HOME)
	database = tmp_path / "knowledge"
	quiet = {"log": lambda _: None}

	make_database(jena, database, sources, **quiet)
	assert graph_sizes(jena, database) == {"urn:ckg:graph:mesh": 1, "urn:ckg:graph:pubmed": 2}

	(sources[0].path / "a.nt").write_text("<https://pubmed.ncbi.nlm.nih.gov/3> <http://purl.org/dc/terms/title> \"Three\" .\n")
	result = load_sources(jena, database, sources, replace=True, **quiet)

	assert result.replaced == ["pubmed", "mesh"]
	assert graph_sizes(jena, database) == {"urn:ckg:graph:mesh": 1, "urn:ckg:graph:pubmed": 1}


@needs_jena
@needs_fuseki
def test_serve_read_only_with_union_default_graph(tmp_path, sources):
	jena = Jena(JENA_HOME, FUSEKI_HOME)
	database = tmp_path / "knowledge"
	make_database(jena, database, sources, log=lambda _: None)

	with socket.socket() as probe:
		probe.bind(("127.0.0.1", 0))
		port = probe.getsockname()[1]

	base = tmp_path / "fuseki"
	base.mkdir()
	config = write_fuseki_config(base / "dataset.ttl", database)
	server = subprocess.Popen(
		server_command(jena, config, port=port),
		cwd=base,
		env=server_environment(base),
		stdout=subprocess.DEVNULL,
		stderr=subprocess.DEVNULL,
	)

	try:
		base = f"http://127.0.0.1:{port}/knowledge"
		count = _wait_for(lambda: _select(f"{base}/sparql", "SELECT (COUNT(*) AS ?n) { ?s ?p ?o }"))
		assert count == 3

		update = urllib.request.Request(f"{base}/update", data=b"update=CLEAR+ALL", method="POST")
		with pytest.raises(urllib.error.HTTPError):
			urllib.request.urlopen(update, timeout=10)
	finally:
		server.terminate()
		server.wait(timeout=30)


def _select(url, query):
	data = urllib.parse.urlencode({"query": query}).encode()
	request = urllib.request.Request(url, data=data, headers={"Accept": "application/sparql-results+json"})

	with urllib.request.urlopen(request, timeout=10) as response:
		return int(json.load(response)["results"]["bindings"][0]["n"]["value"])


def _wait_for(call, seconds=60):
	deadline = time.monotonic() + seconds

	while True:
		try:
			return call()
		except OSError:
			if time.monotonic() > deadline:
				raise

			time.sleep(0.5)
