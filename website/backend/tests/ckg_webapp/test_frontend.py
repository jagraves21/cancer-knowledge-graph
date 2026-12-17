from pathlib import Path

from .conftest import settings_for


FRONTEND = Path(__file__).parents[3] / "frontend"


def test_serves_the_pubmed_page_and_its_files(stores, client_for):
	client = client_for(settings_for(**stores), frontend=FRONTEND)

	page = client.get("/")

	assert page.status_code == 200
	assert "PubMed publications over time" in page.text

	for path in ("css/style.css", "js/api.js", "js/chart.js", "js/app.js", "vendor/d3/d3.min.js"):
		response = client.get("/" + path)

		assert response.status_code == 200, path
		assert response.content


def test_page_loads_every_script_it_needs():
	page = (FRONTEND / "index.html").read_text(encoding="utf-8")

	for path in ("vendor/d3/d3.min.js", "js/api.js", "js/chart.js", "js/app.js"):
		assert f'src="{path}"' in page
		assert (FRONTEND / path).is_file()


def test_page_loads_its_config_before_the_api_script():
	page = (FRONTEND / "index.html").read_text(encoding="utf-8")

	assert page.index('src="config.js"') < page.index('src="js/api.js"')


def test_example_config_uses_the_api_on_the_same_server():
	example = (FRONTEND / "config.example.js").read_text(encoding="utf-8")

	assert 'apiBase: "/api/v1",' in example


def test_vendored_d3_is_7_9_2():
	first_line = (FRONTEND / "vendor" / "d3" / "d3.min.js").read_text(encoding="utf-8").splitlines()[0]

	assert first_line.startswith("// https://d3js.org v7.9.2 ")


def test_api_paths_used_by_the_page_exist(client_for):
	from ckg_webapp.config import parse_settings

	paths = client_for(parse_settings({})).get("/openapi.json").json()["paths"]
	script = (FRONTEND / "js" / "api.js").read_text(encoding="utf-8")

	assert 'var DEFAULT_BASE = "/api/v1";' in script

	for route in ("/status", "/pubmed/terms", "/pubmed/publications-per-year"):
		assert f'"{route}"' in script
		assert "/api/v1" + route in paths
