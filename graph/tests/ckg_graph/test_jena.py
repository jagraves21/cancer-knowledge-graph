import subprocess

import pytest

from ckg_graph.jena import Jena, JenaError, ToolNotFoundError

from .conftest import make_tool


def test_tool_found_in_its_folder(jena):
	assert jena.tool("tdb2.tdbloader").parent.parent == jena.home
	assert jena.tool("fuseki-server").parent == jena.fuseki_home


def test_tool_missing_from_its_folder(jena):
	with pytest.raises(ToolNotFoundError, match="check \\[jena\\] home"):
		jena.tool("tdb2.xloader")


def test_tool_found_on_path(tmp_path, monkeypatch):
	folder = tmp_path / "somewhere"
	path = make_tool(folder, "tdb2.tdbloader")
	monkeypatch.setenv("PATH", str(folder))

	assert Jena().tool("tdb2.tdbloader") == path

	with pytest.raises(ToolNotFoundError, match="not found on PATH"):
		Jena().tool("fuseki-server")


def test_run_passes_arguments_as_strings(jena, tmp_path):
	jena.run("tdb2.tdbcompact", "--loc", tmp_path)

	assert jena.runner.commands == [["tdb2.tdbcompact", "--loc", str(tmp_path)]]


def test_run_captures_output(tmp_path):
	def runner(command, capture_output, text, check):
		return subprocess.CompletedProcess(command, 0, "yes\n", "")

	folder = tmp_path / "jena"
	make_tool(folder / "bin", "tdb2.tdbquery")

	assert Jena(folder, runner=runner).run("tdb2.tdbquery", capture=True) == "yes\n"


def test_run_error_keeps_the_message_not_the_stack(jena):
	jena.runner.fail = "tdb2.tdbquery"

	with pytest.raises(JenaError) as error:
		jena.run("tdb2.tdbquery", capture=True)

	assert str(error.value) == "tdb2.tdbquery failed with exit code 1: org.example.Boom: it broke"
