
import pytest

from ckg_dtd import (
	DTD,
	Parser,
)


class StubParser(Parser):
	"""Concrete parser used to test the Parser base class."""

	def __init__(self):
		self.sources: list[str] = []

	@property
	def identifier(self) -> str:
		return "stub"

	def parse_string(self, source: str) -> DTD:
		self.sources.append(source)
		return DTD()


class TestParser:

	def test_parser_is_abstract(self):
		with pytest.raises(TypeError):
			Parser()

	def test_identifier_is_required(self):
		parser = StubParser()

		assert parser.identifier == "stub"

	def test_parse_string_is_called(self):
		parser = StubParser()

		result = parser.parse_string("<!ELEMENT root EMPTY>")

		assert isinstance(result, DTD)
		assert parser.sources == [
			"<!ELEMENT root EMPTY>",
		]


class TestParserFile:

	def test_parse_file_reads_file(self, tmp_path):
		source = "<!ELEMENT root EMPTY>"
		path = tmp_path / "test.dtd"
		path.write_text(source, encoding="utf-8")

		parser = StubParser()

		result = parser.parse_file(path)

		assert isinstance(result, DTD)
		assert parser.sources == [source]

	def test_parse_file_accepts_string_path(self, tmp_path):
		source = "<!ELEMENT root EMPTY>"
		path = tmp_path / "test.dtd"
		path.write_text(source, encoding="utf-8")

		parser = StubParser()

		result = parser.parse_file(str(path))

		assert isinstance(result, DTD)
		assert parser.sources == [source]

	def test_parse_file_preserves_utf8_content(self, tmp_path):
		source = "<!ELEMENT résumé EMPTY>"
		path = tmp_path / "test.dtd"
		path.write_text(source, encoding="utf-8")

		parser = StubParser()

		parser.parse_file(path)

		assert parser.sources == [source]

	def test_parse_file_propagates_file_not_found(self, tmp_path):
		parser = StubParser()

		with pytest.raises(FileNotFoundError):
			parser.parse_file(
				tmp_path / "missing.dtd"
			)
