"""One DuckDB connection with every configured DuckDB store attached.

Each source's data is loaded into its own DuckDB file. ``Database``
attaches them all, read-only, to one in-memory connection under their
store names, so a single query can join across sources: ``pubmed.article_mesh`` to
``mesh.tree_numbers`` on the MeSH UI. That join is the "linking" the
webapp is for; the files themselves are never written here.

A store whose file is missing or unreadable is recorded as unavailable
instead of stopping the app, so ``/api/v1/status`` can say which
stores are down; routes that need one answer 503 with the reason.
"""

import logging
import threading
from dataclasses import dataclass

import duckdb

from ..exceptions import StoreUnavailableError


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StoreStatus:
	"""Whether a store could be opened, and why not."""

	name: str
	kind: str
	location: str
	available: bool
	error: str | None = None


class Database:
	"""The DuckDB stores of ``Settings``, attached read-only to one connection.

	Use ``cursor()`` once per request: DuckDB connections are not safe to
	share between threads, but cursors made from one are.
	"""

	def __init__(self, settings):
		self._lock = threading.Lock()
		self._connection = duckdb.connect()
		self._statuses = {}
		self._memo = {}
		self._memo_lock = threading.Lock()

		for store in settings.stores.values():
			if store.kind == "duckdb":
				self._statuses[store.name] = self._attach(store)

	def _attach(self, store):
		location = str(store.path)

		if not store.path.is_file():
			logger.warning("Store %s: no file at %s", store.name, location)

			return StoreStatus(store.name, store.kind, location, available=False, error=f"No file at {location}")

		try:
			self._connection.execute(f"ATTACH '{_sql(location)}' AS {store.name} (READ_ONLY)")
		except duckdb.Error as error:
			logger.warning("Store %s: cannot open %s: %s", store.name, location, error)

			return StoreStatus(store.name, store.kind, location, available=False, error=str(error))

		return StoreStatus(store.name, store.kind, location, available=True)

	def statuses(self):
		"""Every configured store's ``StoreStatus``, by name."""
		return dict(self._statuses)

	def require(self, *names):
		"""Raise ``StoreUnavailableError`` unless every named store is open."""
		for name in names:
			status = self._statuses.get(name)

			if status is None:
				raise StoreUnavailableError(f"Store '{name}' is not configured")

			if not status.available:
				raise StoreUnavailableError(f"Store '{name}' is unavailable: {status.error}")

	def cursor(self):
		"""A new cursor on the shared connection, for one request."""
		with self._lock:
			return self._connection.cursor()

	def memo(self, key, compute):
		"""The value of ``compute()`` for ``key``, computed once and then kept.

		The stores are read-only, so a result that depends only on them,
		such as papers per year over the whole database, never changes
		while the app runs. ``compute`` runs at most once per key.
		"""
		with self._memo_lock:
			if key not in self._memo:
				self._memo[key] = compute()

			return self._memo[key]

	def close(self):
		self._connection.close()


def _sql(text):
	return text.replace("'", "''")
