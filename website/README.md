# The Website

The website that explores the project's data. This page says what each page shows, and which of the files built from the data sources the website uses and which it ignores. To build those files and start the website, follow the guides in [`docs/local-setup/`](../docs/local-setup/).

**Contents**

1. [Quick Start](#quick-start)
2. [The Two Parts](#the-two-parts)
3. [The Pages](#the-pages)
4. [Files the Website Uses](#files-the-website-uses)
5. [Files the Website Ignores](#files-the-website-ignores)
6. [When a Database Is Missing](#when-a-database-is-missing)

## Quick Start

From the repository root, once the databases for the quick builds are made:

```bash
cp website/backend/examples/quick.toml \
	website/backend/webapp.toml
cp website/frontend/examples/one-server.js \
	website/frontend/config.js
uv run website/backend/scripts/serve.py \
	--config website/backend/webapp.toml \
	--frontend website/frontend
```

Then open <http://127.0.0.1:8080/>. [Running the Website](../docs/local-setup/website.md) covers the other builds, running it on two servers, and what to do when something goes wrong.

## The Two Parts

| Directory | What It Holds |
|---|---|
| [`backend/`](backend/) | The `ckg_webapp` package: a FastAPI app that reads the databases and serves the API under `/api/v1`. Its README covers the API, the config file, and the code layout. |
| [`frontend/`](frontend/) | The website itself: plain HTML, CSS, and JavaScript with no build step. It gets all its data from the API. |

The website only reads data. It never downloads or builds any, and it opens every database read-only.

## The Pages

| Page | What It Shows | Databases It Uses |
|---|---|---|
| Home (`index.html`) | What the site is about, questions about a cancer you choose, and examples that open the other pages. | MeSH and PubMed, to search for a cancer |
| Trends (`trends.html`) | Papers, NIH dollars, and clinical trials per year for the cancer terms you pick. | MeSH, PubMed, RePORTER, and ClinicalTrials.gov |
| Breakdown (`breakdown.html`) | A term's papers per year, split by its subterms. | MeSH and PubMed |
| Profile (`profile.html`) | A timeline of a term's NIH dollars, papers, clinical trials, and newly approved drugs, then its kinds of research, genes, drugs, techniques, clinical trials, approved drugs, and funders, and where its NIH dollars go, each on its own tab. | MeSH, PubMed, RePORTER, PubTator3, ClinicalTrials.gov, ChEMBL, and Drugs@FDA |
| Landscape (`landscape.html`) | Every cancer term at once: which are growing, how they rank, what NIH spends on them, and how much they are tested in trials, each on its own tab. | MeSH, PubMed, RePORTER, and ClinicalTrials.gov |
| Tree (`tree.html`) | Where each term sits in the MeSH tree, as an outline or a radial tree of one branch. | MeSH and PubMed |

## Files the Website Uses

The website reads seven DuckDB files. Its config file, `website/backend/webapp.toml`, says where each one is. [`backend/examples/`](backend/examples/) has one to copy for every combination of builds in the guides, such as `quick.toml` for the quick builds.

| Database | Made By | Tables It Reads | What They Are For |
|---|---|---|---|
| `mesh.duckdb` | [Setting Up MeSH](../docs/local-setup/mesh.md) | `descriptors` and `tree_numbers` | Finding terms by name, and knowing which terms are under which. |
| `pubmed.duckdb` | [Setting Up PubMed](../docs/local-setup/pubmed.md) | `articles` and `article_mesh` | Counting papers by year, term, kind of research, and funder. |
| `reporter.duckdb` | [Setting Up RePORTER](../docs/local-setup/reporter.md) | `projects`, `project_publications`, and `clinical_studies` | NIH's dollars, who received them, and the papers and clinical trials of each project. |
| `pubtator3.duckdb` | [Setting Up PubTator3](../docs/local-setup/pubtator3.md) | `relations` and `genes` | Counting the papers that tie each gene to a cancer, listing them, and tracing NIH's dollars to those genes. |
| `clinicaltrials.duckdb` | [Setting Up ClinicalTrials.gov](../docs/local-setup/clinicaltrials.md) | `trials`, `trial_mesh`, `trial_interventions`, `trial_publications`, and `trial_grants` | Counting clinical trials by year, term, phase, status, sponsor, treatment, and country, and those that reported results, and showing each one with its treatments, papers, and grants. |
| `chembl.duckdb` | [Setting Up Drug Approvals](../docs/local-setup/drugs.md) | `drugs`, `drug_names`, `drug_indications`, `indication_refs`, and `drug_targets` | Listing the drugs approved for each cancer, counting them by year, and marking them on the genes they act on. |
| `drugsfda.duckdb` | [Setting Up Drug Approvals](../docs/local-setup/drugs.md) | `applications` and `products` | The day the FDA first approved each of those drugs. |

## Files the Website Ignores

These files are built too, but no page or API route in the current version reads them. Nothing on the website changes if they are missing.

| File or Table | Made By | What It Is For |
|---|---|---|
| `rdf/*.nt.gz`, and the Jena database and Fuseki server made from them | [Setting Up PubMed](../docs/local-setup/pubmed.md) | Querying the cancer papers as a graph, with SPARQL. If you only want the website, skip the Jena and Fuseki steps. |
| `latest` in `pubmed.duckdb` | [Setting Up PubMed](../docs/local-setup/pubmed.md) | Which input file each paper's newest record came from. |
| `patents` in `reporter.duckdb` | [Setting Up RePORTER](../docs/local-setup/reporter.md) | The patents NIH ties to each project. |
| `submissions` in `drugsfda.duckdb` | [Setting Up Drug Approvals](../docs/local-setup/drugs.md) | Every approval and later change of each application. |
| The drugs and mutations in `relations` in `pubtator3.duckdb` | [Setting Up PubTator3](../docs/local-setup/pubtator3.md) | What else PubMed abstracts tie to cancers, and to genes. |
| `database_info` in every database | Every Guide | What each database was built from, for people to check. |
| The Parquet files and `build.json` | Every Guide | Making the DuckDB files. The website does not open them itself. |
| `neoplasms.txt` | [Setting Up MeSH](../docs/local-setup/mesh.md) | Choosing which papers go into the RDF when PubMed is built, and which relations are kept when PubTator3 is. |

When a page starts or stops using one of these, update this section and the tables above in the same pull request.

## When a Database Is Missing

The server still starts, and `/api/v1/status` says which database is down.

| Missing Database | What Happens |
|---|---|
| `mesh.duckdb` or `pubmed.duckdb` | No page can show its data. |
| `reporter.duckdb` | Breakdown and Tree work in full. On Trends, Profile, and Landscape, a notice takes the place of the parts about NIH projects and dollars, and the rest works. The timeline on Profile leaves out the dollars, and the Genes tab shows only papers. |
| `pubtator3.duckdb` | On Profile, a notice takes the place of the Genes tab. Everything else works. |
| `clinicaltrials.duckdb` | On Trends, a notice takes the place of the chart when Show is Trials or % of Cancer Trials. On Profile, one takes the place of the Clinical Trials tab, and the timeline leaves out the trials. Everything else works. |
| `chembl.duckdb` | On Profile, a notice takes the place of the Approved Drugs tab, the timeline leaves out the drugs, and the Genes tab marks no approvals. Everything else works. |
| `drugsfda.duckdb` | On Profile, the Approved Drugs and Genes tabs have only the year of each approval, from ChEMBL. Everything else works. |
