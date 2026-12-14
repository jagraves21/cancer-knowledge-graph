from ckg_dtd import DTDParseError, DTDParserError, ModelError


def test_parse_error_is_parser_error():
	assert issubclass(DTDParseError, DTDParserError)
	assert not issubclass(DTDParseError, ModelError)
	assert str(DTDParseError("message")) == "message"
