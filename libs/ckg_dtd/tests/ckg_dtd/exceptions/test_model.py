import pytest

from ckg_dtd import (
	AttributeNotFoundError,
	DTDParserError,
	DuplicateAttributeError,
	DuplicateElementError,
	ElementNotFoundError,
	ModelError,
)


class TestModelError:
	def test_is_exception(self):
		error = ModelError("error")

		assert isinstance(error, Exception)

	def test_preserves_message(self):
		error = ModelError("test message")

		assert str(error) == "test message"


class TestDuplicateElementError:
	def test_inherits_model_error(self):
		error = DuplicateElementError("error")

		assert isinstance(error, ModelError)
		assert isinstance(error, Exception)

	def test_preserves_message(self):
		error = DuplicateElementError("test message")

		assert str(error) == "test message"


class TestDuplicateAttributeError:
	def test_inherits_model_error(self):
		error = DuplicateAttributeError("error")

		assert isinstance(error, ModelError)
		assert isinstance(error, Exception)

	def test_preserves_message(self):
		error = DuplicateAttributeError("test message")

		assert str(error) == "test message"


class TestElementNotFoundError:
	def test_inherits_model_error(self):
		error = ElementNotFoundError("error")

		assert isinstance(error, ModelError)
		assert isinstance(error, Exception)

	def test_preserves_message(self):
		error = ElementNotFoundError("test message")

		assert str(error) == "test message"


class TestAttributeNotFoundError:
	def test_inherits_model_error(self):
		error = AttributeNotFoundError("error")

		assert isinstance(error, ModelError)
		assert isinstance(error, Exception)

	def test_preserves_message(self):
		error = AttributeNotFoundError("test message")

		assert str(error) == "test message"


class TestExceptionHierarchy:
	@pytest.mark.parametrize(
		"exception_type",
		(
			DuplicateElementError,
			DuplicateAttributeError,
			ElementNotFoundError,
			AttributeNotFoundError,
		),
	)
	def test_model_exceptions_are_model_errors(
		self,
		exception_type,
	):
		error = exception_type("error")

		assert isinstance(error, ModelError)
		assert not isinstance(error, DTDParserError)
