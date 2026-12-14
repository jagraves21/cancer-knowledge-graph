import pytest

from ckg_dtd import DTD, Parser


class RecordingParser(Parser):
	"""Minimal parser that records what the base class passes it."""

	def __init__(self):
		self.sources = []

	@property
	def identifier(self):
		return "recording"

	def parse_string(self, source):
		self.sources.append(source)
		return DTD()


def test_parser_is_abstract():
	with pytest.raises(TypeError):
		Parser()


def test_parse_file_reads_utf8_and_delegates(tmp_path):
	path = tmp_path / "x.dtd"
	path.write_text("<!ELEMENT résumé EMPTY>", encoding="utf-8")
	parser = RecordingParser()

	assert isinstance(parser.parse_file(str(path)), DTD)
	assert parser.sources == ["<!ELEMENT résumé EMPTY>"]


def test_parse_file_missing(tmp_path):
	with pytest.raises(FileNotFoundError):
		RecordingParser().parse_file(tmp_path / "missing.dtd")


def test_parsers_do_not_download():
	assert not hasattr(Parser, "parse_url")
