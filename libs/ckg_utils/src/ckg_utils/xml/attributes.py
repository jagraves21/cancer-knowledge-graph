from ._common import (
	format_path,
	validate_attribute_name,
	validate_element,
)

from ._conversion import (
	convert,
	to_bool,
	to_float,
	to_int,
)


def get_attribute(element, name):
	"""
	Return the required attribute value.

	Raises:
		TypeError: If element or name has an invalid type.
		ValueError: If name is empty.
		KeyError: If the attribute is not present.
	"""
	validate_element(element)
	validate_attribute_name(name)

	value = element.get(name)

	if value is None:
		raise KeyError(
			f"Required attribute not found: "
			f"{format_path((element.tag,))}/@{name}"
		)

	return value


def find_attribute(element, name):
	"""
	Return the optional attribute value.

	Returns:
		The attribute value or None if the attribute is absent.

	Raises:
		TypeError: If element or name has an invalid type.
		ValueError: If name is empty.
	"""
	validate_element(element)
	validate_attribute_name(name)

	return element.get(name)


def get_attribute_int(element, name):
	"""
	Return the required attribute value converted to an integer.
	"""
	value = get_attribute(element, name)

	return convert(
		value,
		to_int,
		(element.tag, f"@{name}"),
	)


def find_attribute_int(element, name):
	"""
	Return the optional attribute value converted to an integer.

	Returns:
		An integer or None if the attribute is absent.
	"""
	value = find_attribute(element, name)

	if value is None:
		return None

	return convert(
		value,
		to_int,
		(element.tag, f"@{name}"),
	)


def get_attribute_float(element, name):
	"""
	Return the required attribute value converted to a float.
	"""
	value = get_attribute(element, name)

	return convert(
		value,
		to_float,
		(element.tag, f"@{name}"),
	)


def find_attribute_float(element, name):
	"""
	Return the optional attribute value converted to a float.

	Returns:
		A float or None if the attribute is absent.
	"""
	value = find_attribute(element, name)

	if value is None:
		return None

	return convert(
		value,
		to_float,
		(element.tag, f"@{name}"),
	)


def get_attribute_bool(element, name):
	"""
	Return the required attribute value converted to a boolean.

	Accepted boolean values are:
		true, 1, yes
		false, 0, no
	"""
	value = get_attribute(element, name)

	return convert(
		value,
		to_bool,
		(element.tag, f"@{name}"),
	)


def find_attribute_bool(element, name):
	"""
	Return the optional attribute value converted to a boolean.

	Accepted boolean values are:
		true, 1, yes
		false, 0, no

	Returns:
		A boolean or None if the attribute is absent.
	"""
	value = find_attribute(element, name)

	if value is None:
		return None

	return convert(
		value,
		to_bool,
		(element.tag, f"@{name}"),
	)

