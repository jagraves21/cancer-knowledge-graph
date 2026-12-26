API_VERSION = "0.1.0"

API_DESCRIPTION = """\
The Cancer Knowledge Graph (CKG) tracks how cancer research funding turns
into papers, clinical trials and approved drugs.

The API serves the data the CKG sources build: each source writes its
own store, and the API reads them together.

## Status

Use `GET /api/v1/status` to see which stores are configured, whether
each one could be opened, and what it was built from.

## PubMed

Use `GET /api/v1/pubmed/terms?q=lung` to find cancer terms (MeSH
descriptors under C04 Neoplasms), then
`GET /api/v1/pubmed/publications-per-year?term=D008175&term=D001943`
for papers per year for each term.

Counts come from the PubMed build the server was given.

## RePORTER

Use `GET /api/v1/reporter/dollars-per-year` for the dollars NIH awarded
each fiscal year, in all and by institute, and
`GET /api/v1/reporter/term-dollars?term=D008175` for the dollars that
go to a cancer term, traced through the papers projects list.
`GET /api/v1/reporter/cancer-categories` gives the dollars in NIH's own
cancer spending categories, and
`GET /api/v1/reporter/term-papers?term=D008175` lists a term's papers
with the NIH projects that list them, and
`GET /api/v1/reporter/projects/R01CA288849` describes one project, with
its clinical trials at `projects/R01CA288849/trials`.

## ClinicalTrials.gov

Use `GET /api/v1/clinicaltrials/trials-per-year?term=D008175` for the
interventional trials of a cancer term started each year, with the
trials of any cancer term beside them, and `term-trials-by` to split a
term's trials by phase, status, or sponsor. `term-treatments` lists the
drugs or techniques its trials test most, `term-trials` the trials
themselves, and `trials/{nct_id}` everything about one of them.
`cancer-term-trials` counts the trials and papers of every cancer term
at once.

## Drugs

Use `GET /api/v1/drugs/term-drugs?term=D015464` for the drugs approved
for a cancer term, from ChEMBL, with the date of each one's first FDA
approval from Drugs@FDA, and `approvals-per-year` for the same drugs by
year.

## Genes

Use `GET /api/v1/genes/term-genes?term=D015464` for the genes that the
most of a cancer term's papers tie to it, per year, as PubTator3 reads
their abstracts, and `gene-papers?term=D015464&gene=25` for the papers
behind one of them.
"""

OPENAPI_TAGS = [
	{
		"name": "Status",
		"description": "Which data stores are up.",
	},
	{
		"name": "PubMed",
		"description": "Find cancer terms and count papers per year.",
	},
	{
		"name": "RePORTER",
		"description": "NIH's awards and the dollars behind them.",
	},
	{
		"name": "ClinicalTrials.gov",
		"description": "Clinical trials of cancer terms.",
	},
	{
		"name": "Drugs",
		"description": "Drugs approved for cancer terms.",
	},
	{
		"name": "Genes",
		"description": "Genes tied to cancer terms.",
	},
]
