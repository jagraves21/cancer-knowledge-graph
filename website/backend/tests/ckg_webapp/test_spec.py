from pathlib import Path

import yaml

from ckg_webapp.spec import openapi_document, render_openapi


COMMITTED = Path(__file__).parents[2] / "openapi.yaml"


def test_committed_openapi_matches_the_code():
	assert COMMITTED.read_text(encoding="utf-8") == render_openapi(), (
		"website/backend/openapi.yaml is out of date; run: uv run website/backend/scripts/export_openapi.py --out website/backend/openapi.yaml"
	)


def test_yaml_round_trips():
	assert yaml.safe_load(render_openapi()) == openapi_document()


def test_documents_every_route():
	paths = openapi_document()["paths"]

	assert set(paths) == {
		"/api/v1/status",
		"/api/v1/pubmed/terms",
		"/api/v1/pubmed/publications-per-year",
		"/api/v1/pubmed/papers-per-year",
		"/api/v1/pubmed/subterm-counts",
		"/api/v1/pubmed/publication-types-per-year",
		"/api/v1/pubmed/term-growth",
		"/api/v1/pubmed/co-topics",
		"/api/v1/pubmed/funding",
		"/api/v1/pubmed/terms-added",
		"/api/v1/pubmed/tree/branch",
		"/api/v1/pubmed/tree/children",
		"/api/v1/pubmed/tree/locations",
		"/api/v1/clinicaltrials/cancer-term-trials",
		"/api/v1/clinicaltrials/term-countries",
		"/api/v1/clinicaltrials/term-results",
		"/api/v1/clinicaltrials/term-treatments",
		"/api/v1/clinicaltrials/term-trials",
		"/api/v1/clinicaltrials/term-trials-by",
		"/api/v1/clinicaltrials/trials/{nct_id}",
		"/api/v1/clinicaltrials/trials-per-year",
		"/api/v1/drugs/approvals-per-year",
		"/api/v1/drugs/term-drugs",
		"/api/v1/drugs/term-targets",
		"/api/v1/genes/gene-dollars",
		"/api/v1/genes/gene-papers",
		"/api/v1/genes/term-genes",
		"/api/v1/reporter/cancer-categories",
		"/api/v1/reporter/dollars-per-year",
		"/api/v1/reporter/projects/{core_project_num}",
		"/api/v1/reporter/projects/{core_project_num}/trials",
		"/api/v1/reporter/cancer-term-dollars",
		"/api/v1/reporter/term-dollars",
		"/api/v1/reporter/term-dollars-by",
		"/api/v1/reporter/term-investigators",
		"/api/v1/reporter/term-papers",
		"/api/v1/reporter/term-recipients",
	}
	assert paths["/api/v1/pubmed/publications-per-year"]["get"]["operationId"] == "get_pubmed_publications_per_year"
