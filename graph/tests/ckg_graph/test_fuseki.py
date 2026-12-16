import pytest

from ckg_graph.fuseki import (
	check_dataset_name,
	endpoint_url,
	fuseki_config,
	server_command,
	server_environment,
	write_fuseki_config,
)


def test_fuseki_config(tmp_path):
	text = fuseki_config(tmp_path / "knowledge", dataset="ckg")

	assert 'fuseki:name "ckg"' in text
	assert f'tdb2:location "{(tmp_path / "knowledge").resolve().as_posix()}"' in text
	assert "tdb2:unionDefaultGraph true" in text
	# Read-only: queries and graph reads, no update or graph writes.
	assert "fuseki:update" not in text
	assert "fuseki:gsp-rw" not in text


def test_fuseki_config_without_union(tmp_path):
	assert "tdb2:unionDefaultGraph false" in fuseki_config(tmp_path, union_default_graph=False)


def test_fuseki_config_escapes_the_location(tmp_path):
	folder = tmp_path / 'odd "name"'

	assert '\\"name\\"' in fuseki_config(folder)


@pytest.mark.parametrize("name", ["", "/knowledge", "a b", "-x", 'k"'])
def test_bad_dataset_names(name):
	with pytest.raises(ValueError):
		check_dataset_name(name)


def test_server_command(jena, tmp_path):
	command = server_command(jena, tmp_path / "f.ttl", port=3031)

	assert command[1:] == [f"--config={tmp_path / 'f.ttl'}", "--port", "3031", "--localhost"]
	assert server_command(jena, "f.ttl", localhost=False)[-1] == "3030"


def test_endpoint_url():
	assert endpoint_url() == "http://localhost:3030/knowledge/sparql"
	assert endpoint_url("ckg", 3031) == "http://localhost:3031/ckg/sparql"


def test_write_fuseki_config(tmp_path):
	path = write_fuseki_config(tmp_path / "dataset.ttl", tmp_path / "db", dataset="ckg")

	assert 'fuseki:name "ckg"' in path.read_text()


def test_server_environment(tmp_path):
	env = server_environment(tmp_path)

	assert env["FUSEKI_BASE"] == str(tmp_path)
	assert "PATH" in env
