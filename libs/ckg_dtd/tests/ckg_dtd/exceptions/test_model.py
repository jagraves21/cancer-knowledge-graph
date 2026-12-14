import pytest

from ckg_dtd import (
	AttributeNotFoundError,
	DTDParserError,
	DuplicateAttributeError,
	DuplicateElementError,
	ElementNotFoundError,
	ModelError,
)


@pytest.mark.parametrize(
	"error",
	[AttributeNotFoundError, DuplicateAttributeError, DuplicateElementError, ElementNotFoundError],
)
def test_model_errors(error):
	assert issubclass(error, ModelError)
	assert not issubclass(error, DTDParserError)
	assert str(error("message")) == "message"
