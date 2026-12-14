from ckg_dtd import (
	DTDParseError,
	DTDParserError,
	ModelError,
)


class TestDTDParserError:
	def test_is_exception(self):
		error = DTDParserError("error")

		assert isinstance(error, Exception)

	def test_preserves_message(self):
		error = DTDParserError("test message")

		assert str(error) == "test message"


class TestDTDParseError:
	def test_inherits_parser_error(self):
		error = DTDParseError("error")

		assert isinstance(error, DTDParserError)
		assert isinstance(error, Exception)

	def test_preserves_message(self):
		error = DTDParseError("test message")

		assert str(error) == "test message"


def test_parser_errors_are_not_model_errors():
	error = DTDParseError("error")

	assert isinstance(error, DTDParserError)
	assert not isinstance(error, ModelError)
