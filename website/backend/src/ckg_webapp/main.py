import logging
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import clinicaltrials_router, drugs_router, genes_router, pubmed_router, reporter_router, status_router
from .exceptions import StoreUnavailableError
from .openapi import (
	API_DESCRIPTION,
	API_VERSION,
	OPENAPI_TAGS,
)
from .stores import Database


logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"


def create_app(settings, *, frontend=None, cors_origins=None):
	"""Build the app.

	Args:
		settings: ``Settings`` from ``load_settings``.
		frontend: Directory of the website to serve at ``/``; without it
			only the API is served.
		cors_origins: Origins allowed to call the API from a page served
			somewhere else. Not needed when ``frontend`` is given.
	"""

	@asynccontextmanager
	async def lifespan(app):
		app.state.database = Database(settings)

		try:
			yield
		finally:
			app.state.database.close()

	app = FastAPI(
		title="CKG API",
		summary="Data behind the Cancer Knowledge Graph website.",
		description=API_DESCRIPTION,
		version=API_VERSION,
		openapi_tags=OPENAPI_TAGS,
		lifespan=lifespan,
	)

	app.add_middleware(
		CORSMiddleware,
		allow_origins=cors_origins or [],
		allow_methods=["GET"],
		allow_headers=["*"],
	)

	@app.exception_handler(StoreUnavailableError)
	async def store_unavailable(request: Request, exc: StoreUnavailableError):
		logger.warning("Store unavailable: path=%s, error=%s", request.url.path, exc)

		return JSONResponse(status_code=503, content={"detail": str(exc)})

	for router in (status_router, pubmed_router, reporter_router, clinicaltrials_router, drugs_router, genes_router):
		app.include_router(
			router,
			prefix=API_PREFIX,
		)

	if frontend is not None:
		app.mount(
			"/",
			StaticFiles(
				directory=Path(frontend).resolve(),
				html=True,
			),
			name="frontend",
		)

	return app


def run(settings, *, host="127.0.0.1", port=8080, frontend=None, cors_origins=None):
	"""Serve the app with uvicorn until interrupted."""
	logging.basicConfig(
		level=logging.INFO,
		format="%(asctime)s %(levelname)s %(name)s: %(message)s",
	)

	app = create_app(settings, frontend=frontend, cors_origins=cors_origins)

	uvicorn.run(app, host=host, port=port)
