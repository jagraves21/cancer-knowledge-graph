from fastapi import Request

from ..stores import Database


def get_database(request: Request) -> Database:
	"""The app's ``Database``, for routes to take with ``Depends``.

	Tests can swap it with ``app.dependency_overrides[get_database]``.
	"""
	return request.app.state.database
