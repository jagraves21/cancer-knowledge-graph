from abc import ABC, abstractmethod
from pathlib import Path

from ..model import DTD


class Parser(ABC):
	"""Base interface for DTD parser implementations.

	Parser implementations must provide a way to parse DTD source supplied
	as a string. Parsing from files is provided by this base class through
	string parsing, but implementations may override it when they can
	handle files more efficiently or accurately.

	Parsers do not download anything. To parse a remote DTD, download it
	first (for example with ``ckg_utils.download.download_file``) and
	call :meth:`parse_file`.
	"""

	@property
	@abstractmethod
	def identifier(self) -> str:
		"""Return the unique identifier for this parser implementation."""

	@abstractmethod
	def parse_string(self, source: str) -> DTD:
		"""Parse DTD source supplied as a string.

		Args:
			source: The complete DTD source.

		Returns:
			The semantic DTD model produced by the parser.
		"""

	def parse_file(self, path: str | Path) -> DTD:
		"""Parse a DTD from a local file.

		The default implementation reads the file as text and delegates to
		:meth:`parse_string`.

		Args:
			path: The path to the DTD file.

		Returns:
			The semantic DTD model produced by the parser.
		"""

		path = Path(path)

		with path.open("r", encoding="utf-8") as file:
			return self.parse_string(file.read())
