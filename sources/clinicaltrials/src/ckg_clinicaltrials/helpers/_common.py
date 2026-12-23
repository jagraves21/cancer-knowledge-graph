def protocol(trial, module):
	"""A module of the trial's protocol section, or an empty ``dict``."""
	return trial["protocolSection"].get(module, {})


def derived(trial, module):
	"""A module of the part the site works out itself, or an empty ``dict``."""
	return trial.get("derivedSection", {}).get(module, {})
