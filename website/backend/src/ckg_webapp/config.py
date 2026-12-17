"""Read the webapp's config file.

The config file is TOML. Each ``[stores.<name>]`` table names one data
store; the name is how services refer to it (for a DuckDB store, it is
also the schema it is attached as, so ``pubmed.articles``):

	[stores.pubmed]
	kind = "duckdb"
	path = "data/pubmed/build2026-quick/pubmed.duckdb"

	[stores.mesh]
	kind = "duckdb"
	path = "data/mesh/build2026/mesh.duckdb"

Relative paths are relative to the directory the server is started
from, like every path given to the repo's scripts.
"""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


KINDS = ("duckdb",)

_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


class ConfigError(ValueError):
	"""Raised when the config file is missing, malformed or names an unknown kind of store."""


@dataclass(frozen=True)
class StoreConfig:
	"""One ``[stores.<name>]`` table."""

	name: str
	kind: str
	path: Path


@dataclass(frozen=True)
class Settings:
	"""Everything the app needs to know about where its data lives."""

	stores: dict[str, StoreConfig] = field(default_factory=dict)


def load_settings(path):
	"""Read ``path`` into ``Settings``.

	Raises:
		ConfigError: If the file cannot be read or parsed, or a store is
			missing ``kind`` or ``path``, has an unknown ``kind``, or a
			name that is not a lowercase identifier.
	"""
	path = Path(path)

	try:
		data = tomllib.loads(path.read_text(encoding="utf-8"))
	except OSError as error:
		raise ConfigError(f"Cannot read config file {path}: {error}") from error
	except tomllib.TOMLDecodeError as error:
		raise ConfigError(f"Invalid TOML in {path}: {error}") from error

	return parse_settings(data, source=str(path))


def parse_settings(data, *, source="config"):
	"""Turn an already-parsed config ``dict`` into ``Settings``."""
	tables = data.get("stores", {})

	if not isinstance(tables, dict):
		raise ConfigError(f"{source}: [stores] must be a table")

	stores = {}

	for name, table in tables.items():
		where = f"{source}: [stores.{name}]"

		if not _NAME.match(name):
			raise ConfigError(f"{where}: store names are lowercase letters, digits and _, starting with a letter")

		if not isinstance(table, dict):
			raise ConfigError(f"{where} must be a table")

		kind = table.get("kind")

		if kind not in KINDS:
			raise ConfigError(f"{where}: kind must be one of {', '.join(KINDS)}, not {kind!r}")

		location = table.get("path")

		if not isinstance(location, str) or not location:
			raise ConfigError(f"{where}: a {kind} store needs a path")

		stores[name] = StoreConfig(name=name, kind=kind, path=Path(location))

	return Settings(stores=stores)
