from fastapi import APIRouter

from ckg_webapp.api import get_database
from ckg_webapp.config import parse_settings
from ckg_webapp.main import create_app

from .conftest import settings_for


def test_status_when_ready(stores, client_for):
	client = client_for(settings_for(**stores))

	response = client.get("/api/v1/status")

	assert response.status_code == 200
	body = response.json()
	assert body["ready"] is True
	assert body["version"] == "0.1.0"
	assert [store["name"] for store in body["stores"]] == ["pubmed", "mesh"]
	assert body["stores"][0]["info"]["sample_rate"] == 0.1
	assert body["stores"][1]["info"]["mesh_year"] == 2027


def test_status_with_a_missing_store(stores, client_for, tmp_path):
	client = client_for(settings_for(pubmed=stores["pubmed"], mesh=tmp_path / "nowhere.duckdb"))

	body = client.get("/api/v1/status").json()

	assert body["ready"] is False
	assert body["stores"][1]["available"] is False
	assert "No file" in body["stores"][1]["error"]


def test_status_with_no_stores(client_for):
	body = client_for(parse_settings({})).get("/api/v1/status").json()

	assert body == {"version": "0.1.0", "ready": True, "stores": []}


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
