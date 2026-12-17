import pytest

from ckg_webapp.exceptions import StoreUnavailableError
from ckg_webapp.stores import Database

from .conftest import settings_for


def test_attaches_stores_under_their_names(stores):
	database = Database(settings_for(**stores))

	try:
		cursor = database.cursor()
		rows = cursor.execute(
			"SELECT a.pmid, d.name FROM pubmed.articles AS a JOIN pubmed.article_mesh AS m USING (pmid) JOIN mesh.descriptors AS d ON d.ui = m.ui WHERE a.pmid <= 2 ORDER BY a.pmid, d.name"
		).fetchall()
	finally:
		database.close()

	assert rows == [(1, "Lung Neoplasms"), (2, "Lung Neoplasms"), (2, "Small Cell Lung Carcinoma")]


def test_stores_are_read_only(stores):
	database = Database(settings_for(**stores))

	try:
		with pytest.raises(Exception, match="read-only"):
			database.cursor().execute("INSERT INTO pubmed.articles VALUES (7, 2022, 'J')")
	finally:
		database.close()


def test_memo_computes_once_per_key(stores):
	database = Database(settings_for(**stores))
	calls = []

	def compute():
		calls.append(1)
		return len(calls)

	try:
		assert database.memo("a", compute) == 1
		assert database.memo("a", compute) == 1
		assert database.memo("b", compute) == 2
	finally:
		database.close()


def test_missing_file_is_unavailable(stores, tmp_path):
	database = Database(settings_for(pubmed=stores["pubmed"], mesh=tmp_path / "nowhere.duckdb"))

	try:
		status = database.statuses()["mesh"]

		assert not status.available
		assert "No file" in status.error

		database.require("pubmed")

		with pytest.raises(StoreUnavailableError, match="'mesh' is unavailable"):
			database.require("pubmed", "mesh")

		with pytest.raises(StoreUnavailableError, match="'grants' is not configured"):
			database.require("grants")
	finally:
		database.close()


def test_unreadable_file_is_unavailable(tmp_path):
	bad = tmp_path / "bad.duckdb"
	bad.write_text("not a database")
	database = Database(settings_for(pubmed=bad))

	try:
		status = database.statuses()["pubmed"]
	finally:
		database.close()

	assert not status.available
	assert status.error
