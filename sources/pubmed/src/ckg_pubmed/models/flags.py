"""Convert PubMed's enumerated ``(Y | N)`` attributes to booleans.

The generated views return attribute values as strings, exactly as they
appear in the XML. PubMed uses ``Y`` and ``N`` for ``MajorTopicYN``,
``ValidYN``, ``CompleteYN`` and ``EqualContrib``; ``yn`` turns those
into ``True`` and ``False`` in one place.
"""


def yn(value):
	"""Return ``True`` for ``"Y"``, ``False`` for ``"N"``, ``None`` for ``None``.

	``None`` stands for an absent ``#IMPLIED`` attribute with no default,
	such as ``EqualContrib``.

	Raises:
		ValueError: If ``value`` is any other string.
	"""
	if value is None:
		return None

	if value == "Y":
		return True

	if value == "N":
		return False

	raise ValueError(f"Expected 'Y' or 'N', got {value!r}")
