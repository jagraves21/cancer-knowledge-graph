from fastapi import APIRouter

from ckg_webapp.api import get_database
from ckg_webapp.config import parse_settings
from ckg_webapp.main import create_app

from .conftest import settings_for


def test_status_when_ready(stores, client_for):
	client = client_for(settings_for(**stores))

	response = client.get("/api/v1/status")

	assert response.status_code == 200
	assert response.json() == {
		"stores": [
			{"name": "pubmed", "available": True},
			{"name": "mesh", "available": True},
		]
	}


def test_status_with_a_missing_store(stores, client_for, tmp_path):
	client = client_for(settings_for(pubmed=stores["pubmed"], mesh=tmp_path / "nowhere.duckdb"))

	body = client.get("/api/v1/status").json()

	assert body == {
		"stores": [
			{"name": "pubmed", "available": True},
			{"name": "mesh", "available": False},
		]
	}


def test_status_with_no_stores(client_for):
	body = client_for(parse_settings({})).get("/api/v1/status").json()

	assert body == {"stores": []}


def test_unavailable_store_is_503(tmp_path):
	from fastapi.testclient import TestClient

	app = create_app(settings_for(mesh=tmp_path / "nowhere.duckdb"))
	router = APIRouter()

	@router.get("/api/v1/needs-mesh")
	def needs_mesh():
		database = app.state.database
		database.require("mesh")

	app.include_router(router)

	with TestClient(app) as client:
		response = client.get("/api/v1/needs-mesh")

	assert response.status_code == 503
	assert "'mesh' is unavailable" in response.json()["detail"]


def test_database_dependency_can_be_overridden(client_for):
	class Fake:
		def statuses(self):
			return {}

	app_client = client_for(parse_settings({}))
	app_client.app.dependency_overrides[get_database] = lambda: Fake()

	assert app_client.get("/api/v1/status").json()["stores"] == []


def test_frontend_is_served_at_root(stores, client_for, tmp_path):
	frontend = tmp_path / "frontend"
	frontend.mkdir()
	(frontend / "index.html").write_text("<h1>CKG</h1>")

	client = client_for(settings_for(**stores), frontend=frontend)

	assert client.get("/").text == "<h1>CKG</h1>"
	assert client.get("/api/v1/status").status_code == 200


def test_without_frontend_only_the_api_is_served(stores, client_for):
	client = client_for(settings_for(**stores))

	assert client.get("/").status_code == 404


def test_openapi_lists_status(client_for):
	schema = client_for(parse_settings({})).get("/openapi.json").json()

	assert schema["paths"]["/api/v1/status"]["get"]["operationId"] == "get_status"
