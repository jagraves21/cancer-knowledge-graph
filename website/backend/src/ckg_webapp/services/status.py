def get_status(database):
	"""Every configured store's ``StoreStatus``, in config file order."""
	return list(database.statuses().values())
