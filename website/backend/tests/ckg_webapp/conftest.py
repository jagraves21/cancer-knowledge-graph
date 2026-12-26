"""Small stores with the tables the webapp reads, and a client for the app.

The MeSH tree is a trimmed, synthetic piece of the real one:

	C04            Neoplasms (D009369)
	C04.588        Neoplasms by Site (D009371)
	C04.588.180    Breast Neoplasms (D001943)
	C04.588.894.797.520       Lung Neoplasms (D008175), also C08.381.540
	C04.588.894.797.520.109   Small Cell Lung Carcinoma (D055752), also C08.381.540.140
	C08.381.540.200           Adenocarcinoma of Lung (D000077192), only under C08 here
	A04.411        Lung (D008168), an organ, not a cancer term

Papers (PMID: year, MeSH):

	1: 2019, Lung Neoplasms
	2: 2020, Small Cell Lung Carcinoma (major) and Lung Neoplasms
	3: 2020, Adenocarcinoma of Lung
	4: 2022, Breast Neoplasms
	5: no year, Lung Neoplasms
	6: 2021, Lung
	7: 2021, no MeSH terms yet
"""

import duckdb
import pytest
from fastapi.testclient import TestClient

from ckg_webapp.config import parse_settings
from ckg_webapp.main import create_app


DESCRIPTORS = [
	("D009369", "Neoplasms", ["C04"], 1966),
	("D009371", "Neoplasms by Site", ["C04.588"], 1998),
	("D001943", "Breast Neoplasms", ["C04.588.180"], 1966),
	("D008175", "Lung Neoplasms", ["C04.588.894.797.520", "C08.381.540"], 1966),
	("D055752", "Small Cell Lung Carcinoma", ["C04.588.894.797.520.109", "C08.381.540.140"], 2014),
	("D000077192", "Adenocarcinoma of Lung", ["C08.381.540.200"], 2019),
	("D008168", "Lung", ["A04.411"], None),
]

ARTICLES = [
	(1, 2019, [("D008175", False)]),
	(2, 2020, [("D055752", True), ("D008175", False)]),
	(3, 2020, [("D000077192", True)]),
	(4, 2022, [("D001943", True)]),
	(5, None, [("D008175", True)]),
	(6, 2021, [("D008168", False)]),
	(7, 2021, []),
]


def make_pubmed(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute("CREATE TABLE articles (pmid BIGINT PRIMARY KEY, year SMALLINT, journal VARCHAR)")
		connection.execute("CREATE TABLE article_mesh (pmid BIGINT, ui VARCHAR, major BOOLEAN)")

		for pmid, year, headings in ARTICLES:
			connection.execute("INSERT INTO articles VALUES (?, ?, 'J')", [pmid, year])

			for ui, major in headings:
				connection.execute("INSERT INTO article_mesh VALUES (?, ?, ?)", [pmid, ui, major])

		connection.execute(
			"""
			CREATE TABLE database_info AS
			SELECT 1 AS schema_version, TIMESTAMPTZ '2026-12-16 06:00:00+00' AS created_utc,
				7 AS articles
			"""
		)

	return path


def make_mesh(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute("CREATE TABLE descriptors (ui VARCHAR PRIMARY KEY, name VARCHAR, descriptor_class VARCHAR, year_introduced SMALLINT)")
		connection.execute("CREATE TABLE tree_numbers (ui VARCHAR, tree_number VARCHAR, parent VARCHAR)")

		for ui, name, numbers, introduced in DESCRIPTORS:
			connection.execute("INSERT INTO descriptors VALUES (?, ?, '1', ?)", [ui, name, introduced])

			for number in numbers:
				parent = number.rpartition(".")[0] or None
				connection.execute("INSERT INTO tree_numbers VALUES (?, ?, ?)", [ui, number, parent])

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


@pytest.fixture
def client(stores, client_for):
	return client_for(settings_for(**stores))
