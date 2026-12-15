def text(view):
	"""Return a text view's value, or ``None`` if the element is absent."""
	return view.value if view is not None else None
