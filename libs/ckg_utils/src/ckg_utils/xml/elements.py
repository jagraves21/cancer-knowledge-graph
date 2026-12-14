from ._common import (
	format_path,
	validate_element,
	validate_path,
)

from ._conversion import (
	convert,
	to_bool,
	to_float,
	to_int,
)


def get(element, *path):
	"""
	Return the element(s) located by the given XML path.

	Every intermediate path component must match exactly one
	element. The final component may match one or multiple
	elements.

	If no path is provided, the input element is returned.

	Raises:
		TypeError: If element or a path component has an invalid type.
		ValueError: If a path component is empty or an intermediate
			component matches multiple elements.
		KeyError: If a required element is not found.
	"""
	validate_element(element)
	validate_path(path)

	if not path:
		return element

	current = [element]

	for index, tag in enumerate(path):
		matches = []

		for parent in current:
			matches.extend(
				child
				for child in parent
				if child.tag == tag
			)

		if not matches:
			raise KeyError(
				f"Required element not found: "
				f"{format_path(path[:index + 1])}"
			)

		if index < len(path) - 1 and len(matches) > 1:
			raise ValueError(
				"Expected exactly one element at "
				f"{format_path(path[:index + 1])}, "
				f"found {len(matches)}"
			)

		current = matches

	if len(current) == 1:
		return current[0]

	return current


def find(element, *path):
	"""
	Return the element(s) located by the given XML path, if present.

	Every intermediate path component must match exactly one
	element. The final component may match one or multiple
	elements.

	If no path is provided, the input element is returned.

	Returns:
		The matching element, list of matching elements, or None.

	Raises:
		TypeError: If element or a path component has an invalid type.
		ValueError: If a path component is empty or an intermediate
			component matches multiple elements.
	"""
	validate_element(element)
	validate_path(path)

	if not path:
		return element

	current = [element]

	for index, tag in enumerate(path):
		matches = []

		for parent in current:
			matches.extend(
				child
				for child in parent
				if child.tag == tag
			)

		if not matches:
			return None

		if index < len(path) - 1 and len(matches) > 1:
			raise ValueError(
				"Expected exactly one element at "
				f"{format_path(path[:index + 1])}, "
				f"found {len(matches)}"
			)

		current = matches

	if len(current) == 1:
		return current[0]

	return current


def get_string(element, *path):
	"""
	Return the text content of the required element(s).

	Returns:
		A string for a single matching element or a list of strings
		for multiple matching final elements.
	"""
	value = get(element, *path)

	if isinstance(value, list):
		return [
			element_text(item)
			for item in value
		]

	return element_text(value)


def find_string(element, *path):
	"""
	Return the text content of an optional element(s).

	Returns:
		A string, list of strings, or None if the element is absent.
	"""
	value = find(element, *path)

	if value is None:
		return None

	if isinstance(value, list):
		return [
			element_text(item)
			for item in value
		]

	return element_text(value)


def get_int(element, *path):
	"""
	Return the required element value converted to an integer.

	Returns:
		An integer for a single matching element or a list of
		integers for multiple matching final elements.
	"""
	value = get_string(element, *path)

	return convert(
		value,
		to_int,
		path,
	)


def find_int(element, *path):
	"""
	Return the optional element value converted to an integer.

	Returns:
		An integer, list of integers, or None if the element is absent.
	"""
	value = find_string(element, *path)

	if value is None:
		return None

	return convert(
		value,
		to_int,
		path,
	)


def get_float(element, *path):
	"""
	Return the required element value converted to a float.

	Returns:
		A float for a single matching element or a list of floats
		for multiple matching final elements.
	"""
	value = get_string(element, *path)

	return convert(
		value,
		to_float,
		path,
	)


def find_float(element, *path):
	"""
	Return the optional element value converted to a float.

	Returns:
		A float, list of floats, or None if the element is absent.
	"""
	value = find_string(element, *path)

	if value is None:
		return None

	return convert(
		value,
		to_float,
		path,
	)


def get_bool(element, *path):
	"""
	Return the required element value converted to a boolean.

	Accepted boolean values are:
		true, 1, yes
		false, 0, no

	Returns:
		A boolean for a single matching element or a list of
		booleans for multiple matching final elements.
	"""
	value = get_string(element, *path)

	return convert(
		value,
		to_bool,
		path,
	)


def find_bool(element, *path):
	"""
	Return the optional element value converted to a boolean.

	Accepted boolean values are:
		true, 1, yes
		false, 0, no

	Returns:
		A boolean, list of booleans, or None if the element is absent.
	"""
	value = find_string(element, *path)

	if value is None:
		return None

	return convert(
		value,
		to_bool,
		path,
	)


def element_text(element):
	"""
	Return normalized text content from an XML element.

	All descendant text is concatenated in document order and runs of
	whitespace are collapsed to a single space.

	Raises:
		TypeError: If element is not an ElementTree Element.
		ValueError: If the element contains no text.
	"""
	validate_element(element)

	# Join without separators so inline markup such as
	# ``CD4<sup>+</sup>`` stays ``CD4+``, then collapse whitespace.
	text = " ".join("".join(element.itertext()).split())

	if not text:
		raise ValueError(
			"Element contains no text"
		)

	return text

