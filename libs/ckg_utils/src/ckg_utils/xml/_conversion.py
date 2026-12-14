from ._common import format_path


def convert(value, converter, path):
	if isinstance(value, list):
		return [
			converter(item, path)
			for item in value
		]

	return converter(value, path)


def to_int(value, path):
	try:
		return int(value)
	except (TypeError, ValueError) as exc:
		raise ValueError(
			f"Invalid integer value at "
			f"{format_path(path)}: {value!r}"
		) from exc


def to_float(value, path):
	try:
		return float(value)
	except (TypeError, ValueError) as exc:
		raise ValueError(
			f"Invalid float value at "
			f"{format_path(path)}: {value!r}"
		) from exc


def to_bool(value, path):
	normalized = value.strip().lower()

	if normalized in {"true", "1", "yes"}:
		return True

	if normalized in {"false", "0", "no"}:
		return False

	raise ValueError(
		f"Invalid boolean value at "
		f"{format_path(path)}: {value!r}"
	)

