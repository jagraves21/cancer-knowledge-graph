import re
from pathlib import Path

import pytest

from .conftest import settings_for


FRONTEND = Path(__file__).parents[3] / "frontend"

PAGES = sorted(FRONTEND.glob("*.html"))

# Scripts every page loads, in this order: each one uses only those before it.
SHARED_SCRIPTS = [
	"vendor/d3/d3.min.js",
	"config.js",
	"js/api.js",
	"js/util.js",
	"js/layout.js",
	"js/panel.js",
	"js/nav.js",
]


def scripts(page):
	return re.findall(r'<script src="([^"]+)"></script>', page.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path, heading", [("/", "Explore Cancer Research"), ("/trends.html", "PubMed Publications Over Time")])
def test_serves_a_page_and_its_files(path, heading, stores, client_for):
	client = client_for(settings_for(**stores), frontend=FRONTEND)

	page = client.get(path)

	assert page.status_code == 200
	assert heading in page.text

	html = FRONTEND / ("index.html" if path == "/" else path[1:])

	for file in ["css/style.css"] + [file for file in scripts(html) if file != "config.js"]:
		response = client.get("/" + file)

		assert response.status_code == 200, file
		assert response.content


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_page_loads_scripts_that_exist(page):
	for path in scripts(page):
		# config.js is copied from examples/ and git-ignored.
		assert path == "config.js" or (FRONTEND / path).is_file(), path


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_page_loads_the_shared_scripts_first_and_its_own_script_last(page):
	loaded = scripts(page)

	assert loaded[: len(SHARED_SCRIPTS)] == SHARED_SCRIPTS
	assert loaded[-1].startswith("js/pages/")
	assert 'id="site-nav"' in page.read_text(encoding="utf-8")


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_page_links_the_icons_and_the_manifest(page):
	links = re.findall(r'<link rel="(?:icon|apple-touch-icon|manifest)" href="([^"]+)"', page.read_text(encoding="utf-8"))

	assert links == [
		"icons/favicon.ico",
		"icons/favicon-16x16.png",
		"icons/favicon-32x32.png",
		"icons/favicon.svg",
		"icons/apple-touch-icon.png",
		"site.webmanifest",
	]

	for link in links:
		assert (FRONTEND / link).is_file(), link


def test_manifest_lists_icons_of_the_sizes_it_says(stores, client_for):
	response = client_for(settings_for(**stores), frontend=FRONTEND).get("/site.webmanifest")

	assert response.status_code == 200
	assert response.headers["content-type"].startswith("application/manifest+json")

	icons = response.json()["icons"]

	assert [icon["sizes"] for icon in icons] == ["192x192", "512x512"]

	for icon in icons:
		header = (FRONTEND / icon["src"]).read_bytes()[:24]
		# A PNG's width and height are two 4-byte numbers after its first 16 bytes.
		assert "x".join(str(int.from_bytes(header[at : at + 4], "big")) for at in (16, 20)) == icon["sizes"]


def test_navigation_links_only_pages_that_exist():
	script = (FRONTEND / "js" / "nav.js").read_text(encoding="utf-8")
	hrefs = re.findall(r'href: "([^"]+)"', script)

	assert hrefs[0] == "trends.html"

	for href in hrefs:
		assert (FRONTEND / href).is_file(), href


def test_home_page_examples_open_sections_that_exist():
	index = (FRONTEND / "index.html").read_text(encoding="utf-8")
	anchors = re.findall(r'href="([\w.]+)\?[^"#]*#([^"]+)"', index)

	assert anchors

	for page, section in anchors:
		assert f'id="{section}"' in (FRONTEND / page).read_text(encoding="utf-8"), f"{page}#{section}"
		script = FRONTEND / "js" / "pages" / f"{Path(page).stem}.js"
		assert "layout.scrollToSection(" in script.read_text(encoding="utf-8"), f"{script.name} cannot open at #{section}"


def test_home_page_examples_name_the_page_and_tab_they_open():
	index = (FRONTEND / "index.html").read_text(encoding="utf-8")
	# Each link ends with the section to open at, which the test above checks.
	cards = re.findall(r'<li><a href="([\w.]+)\?([^"#]*)#[\w-]+"><strong>.*?</span> <small>(.*?)</small>', index)

	assert len(cards) == index.count("<small>")

	for page, query, label in cards:
		html = (FRONTEND / page).read_text(encoding="utf-8")
		tab = re.search(r"\btab=(\w+)", query)
		names = [page.removesuffix(".html").capitalize()]

		if tab:
			names += re.findall(rf'data-tab="{tab.group(1)}"[^>]*>(.*?)</button>', html)
			assert len(names) == 2, f"{page} has no tab {tab.group(1)}"

		assert label == ", ".join(names)


def test_links_to_other_websites_open_in_a_new_tab():
	for page in PAGES:
		for link in re.findall(r'<a\b[^>]*href="https?://[^>]*>', page.read_text(encoding="utf-8")):
			assert 'target="_blank"' in link and 'rel="noopener"' in link, f"{page.name}: {link}"

	# Scripts make them only through util.outsideLink, from addresses in constants named ..._URL.
	for script in (FRONTEND / "js").rglob("*.js"):
		text = script.read_text(encoding="utf-8")

		assert not re.search(r"""\.href = (\w+_URL\b|["']https?://)""", text), script.name
		assert script.name == "util.js" or "_blank" not in text, script.name


def test_example_configs_point_at_the_api():
	one_server = (FRONTEND / "examples" / "one-server.js").read_text(encoding="utf-8")
	two_servers = (FRONTEND / "examples" / "two-servers.js").read_text(encoding="utf-8")

	assert 'apiBase: "/api/v1",' in one_server
	assert 'apiBase: "http://127.0.0.1:8080/api/v1",' in two_servers


def test_vendored_d3_is_7_9_2():
	first_line = (FRONTEND / "vendor" / "d3" / "d3.min.js").read_text(encoding="utf-8").splitlines()[0]

	assert first_line.startswith("// https://d3js.org v7.9.2 ")


def test_trial_filters_offer_every_group():
	from ckg_webapp.services.trials import SPLITS

	page = (FRONTEND / "profile.html").read_text(encoding="utf-8")

	for split in ("phase", "status"):
		menu = re.search(rf'<select id="trial-list-{split}">(.*?)</select>', page, re.DOTALL).group(1)
		options = dict(re.findall(r'<option value="([^"]+)">([^<]+)</option>', menu))

		assert options == SPLITS[split][1]


def test_api_paths_used_by_the_page_exist(client_for):
	from ckg_webapp.config import parse_settings

	paths = client_for(parse_settings({})).get("/openapi.json").json()["paths"]
	script = (FRONTEND / "js" / "api.js").read_text(encoding="utf-8")

	assert 'var DEFAULT_BASE = "/api/v1";' in script

	for route in (
		"/status",
		"/pubmed/terms",
		"/pubmed/publications-per-year",
		"/pubmed/papers-per-year",
		"/pubmed/subterm-counts",
		"/pubmed/publication-types-per-year",
		"/pubmed/term-growth",
		"/pubmed/co-topics",
		"/pubmed/funding",
		"/pubmed/tree/branch",
		"/pubmed/tree/children",
		"/pubmed/tree/locations",
		"/clinicaltrials/cancer-term-trials",
		"/clinicaltrials/term-countries",
		"/clinicaltrials/term-results",
		"/clinicaltrials/term-treatments",
		"/clinicaltrials/term-trials",
		"/clinicaltrials/term-trials-by",
		"/clinicaltrials/trials-per-year",
		"/drugs/approvals-per-year",
		"/drugs/term-drugs",
		"/drugs/term-targets",
		"/genes/gene-dollars",
		"/genes/gene-papers",
		"/genes/term-genes",
	):
		assert f'"{route}"' in script
		assert "/api/v1" + route in paths
