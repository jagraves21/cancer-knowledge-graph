"""Small stores shaped like the sources' make_db.py output, and a client for the app."""

import duckdb
import pytest
from fastapi.testclient import TestClient

from ckg_webapp.config import parse_settings
from ckg_webapp.main import create_app


def make_pubmed(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute("CREATE TABLE articles (pmid BIGINT PRIMARY KEY, year SMALLINT)")
		connection.execute("INSERT INTO articles VALUES (1, 2020), (2, 2021)")
		connection.execute(
			"""
			CREATE TABLE database_info AS
			SELECT 1 AS schema_version, TIMESTAMPTZ '2026-12-16 06:00:00+00' AS created_utc,
				2 AS articles, 0.1::DOUBLE AS sample_rate
			"""
		)

	return path


def make_mesh(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute("CREATE TABLE descriptors (ui VARCHAR PRIMARY KEY, name VARCHAR)")
		connection.execute("INSERT INTO descriptors VALUES ('D009369', 'Neoplasms')")
		connection.execute("CREATE TABLE database_info AS SELECT 1 AS schema_version, 2027 AS mesh_year")

	return path


def settings_for(**paths):
	return parse_settings({"stores": {name: {"kind": "duckdb", "path": str(path)} for name, path in paths.items()}})


@pytest.fixture
def stores(tmp_path):
	return {
		"pubmed": make_pubmed(tmp_path / "pubmed.duckdb"),
		"mesh": make_mesh(tmp_path / "mesh.duckdb"),
	}


@pytest.fixture
def client_for():
	"""Call with ``Settings`` (and create_app options) to get a running ``TestClient``."""
	clients = []

	def make(settings, **options):
		client = TestClient(create_app(settings, **options))
		client.__enter__()
		clients.append(client)

		return client

	yield make

	for client in clients:
		client.__exit__(None, None, None)
