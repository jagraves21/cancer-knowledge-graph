# Running Everything Locally

These guides take you from a fresh clone to the website running on your machine, reading MeSH, PubMed, RePORTER, ClinicalTrials.gov, drug approval, and PubTator3 databases you built yourself.

Every command runs from the repository root, and everything the guides download or build goes under `data/`, which git ignores.

## Quick Start

The fastest way to a working website, with a small part of the data. It takes a few minutes, plus up to 10 for step 5, which you can skip. It downloads about 1.5 GB, most of it for step 6, and needs only Python and uv, with the repository installed as in [Setup](../../README.md#setup).

```bash
# 1. MeSH
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026
uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--out data/mesh/build2026
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--root C04 --out data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/mesh/build2026 \
	--out data/mesh/build2026/mesh.duckdb --overwrite

# 2. PubMed
uv run sources/pubmed/scripts/build.py --in https://ftp.ncbi.nlm.nih.gov/pubmed/ \
	--out data/pubmed/build2026-quick --limit 1 --rate 0.1 \
	--mesh-filter data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/pubmed/build2026-quick \
	--out data/pubmed/build2026-quick/pubmed.duckdb --overwrite

# 3. RePORTER
uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ \
	--out data/reporter/build-quick --first-year 2024 --last-year 2024
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-quick \
	--out data/reporter/build-quick/reporter.duckdb --overwrite

# 4. ClinicalTrials.gov
uv run sources/clinicaltrials/scripts/build.py --in https://clinicaltrials.gov/ \
	--out data/clinicaltrials/build-quick --first-year 2024 --last-year 2024
uv run libs/ckg_duckdb/scripts/load.py data/clinicaltrials/build-quick \
	--out data/clinicaltrials/build-quick/clinicaltrials.duckdb --overwrite

# 5. Drug approvals
uv run sources/drugsfda/scripts/fetch.py --out data/drugsfda/raw
uv run sources/drugsfda/scripts/build.py --in data/drugsfda/raw --out data/drugsfda/build
uv run libs/ckg_duckdb/scripts/load.py data/drugsfda/build \
	--out data/drugsfda/build/drugsfda.duckdb --overwrite
uv run sources/chembl/scripts/fetch.py --out data/chembl/raw
uv run sources/chembl/scripts/build.py --in data/chembl/raw --out data/chembl/build
uv run libs/ckg_duckdb/scripts/load.py data/chembl/build \
	--out data/chembl/build/chembl.duckdb --overwrite

# 6. PubTator3
uv run sources/pubtator3/scripts/fetch.py --out data/pubtator3/raw
uv run sources/pubtator3/scripts/build.py --in data/pubtator3/raw --out data/pubtator3/build \
	--mesh-filter data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/pubtator3/build \
	--out data/pubtator3/build/pubtator3.duckdb --overwrite

# 7. The website
cp website/backend/examples/2026-pubmed-quick-reporter-quick.toml \
	website/backend/webapp.toml
cp website/frontend/examples/one-server.js \
	website/frontend/config.js
uv run website/backend/scripts/serve.py \
	--config website/backend/webapp.toml \
	--frontend website/frontend
```

Then open <http://127.0.0.1:8080/>. The charts are sparse, because the data is a small part of PubMed, one year of RePORTER, and the trials first posted in one year. The guides below explain each step and cover the larger builds.

## Dependencies

Python packages come from `uv sync --all-packages`, as in [Setup](../../README.md#setup), so only software outside Python is listed.

| Software | Version | Needed For | Get It |
|---|---|---|---|
| Python | 3.12 or Later | Every Guide | [python.org](https://www.python.org/downloads/) |
| uv | Any Recent | Every Guide | [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) |
| Java | 11 or Later (17 for Jena 5) | Jena and Fuseki | Any JDK, such as [Adoptium](https://adoptium.net/) |
| Apache Jena | 4.10.0 | Loading the RDF (`tdb2.tdbloader`) in [Setting Up PubMed](pubmed.md) | [archive.apache.org](https://archive.apache.org/dist/jena/binaries/) (`apache-jena-4.10.0`) |
| Apache Jena Fuseki | 4.10.0 | Serving the RDF (`fuseki-server`) in [Setting Up PubMed](pubmed.md) | [archive.apache.org](https://archive.apache.org/dist/jena/binaries/) (`apache-jena-fuseki-4.10.0`) |

Java, Jena, and Fuseki are only for the cancer papers as a graph. If you don't need that, you can skip them and the steps that use them.

See [Installing the Dependencies](dependencies.md) for help with macOS, Linux, and Windows.

## The Guides

Do them in this order:

| Step | Guide | What It Does | What It Makes |
|---|---|---|---|
| 1 | [Setting Up MeSH](mesh.md) | Downloads the 2026 MeSH descriptors, and builds the MeSH database and the cancer filter file. Takes a minute or two. | `data/mesh/build2026/`, with `mesh.duckdb` and `neoplasms.txt` |
| 2 | [Setting Up PubMed](pubmed.md) | Builds the PubMed database, and the cancer papers as a graph in Jena and Fuseki. Has a quick build of a few minutes and a 10% sample that takes hours. | `data/pubmed/build2026-quick/` or `data/pubmed/build2026-10/`, each with `pubmed.duckdb` and a Jena database |
| 3 | [Setting Up RePORTER](reporter.md) | Builds the database of NIH's funded projects, and the papers, clinical studies, and patents that go with them. Has a quick build of under a minute and a full build of about 10 minutes. | `data/reporter/build-quick/` or `data/reporter/build/`, each with `reporter.duckdb` |
| 4 | [Setting Up ClinicalTrials.gov](clinicaltrials.md) | Builds the database of clinical trials, and the MeSH terms, treatments, papers, and grants that go with them. Optional: without it, only the website's trial charts are missing. Has a quick build and a full build, each of a few minutes plus the download. | `data/clinicaltrials/build-quick/` or `data/clinicaltrials/build/`, each with `clinicaltrials.duckdb` |
| 5 | [Setting Up Drug Approvals](drugs.md) | Builds two databases: the FDA's drug approvals, and the diseases each drug treats and the genes it acts on, from ChEMBL. Optional: without it, only the website's Approved Drugs tab and its other drug approvals are missing. Takes up to about 10 minutes, nearly all of it downloading. | `data/drugsfda/build/`, with `drugsfda.duckdb`, and `data/chembl/build/`, with `chembl.duckdb` |
| 6 | [Setting Up PubTator3](pubtator3.md) | Builds the database of genes, drugs, and mutations that PubMed abstracts tie to cancers. Takes a few minutes, plus a download of 1.1 GB. | `data/pubtator3/build/`, with `pubtator3.duckdb` |
| 7 | [Running the Website](website.md) | Starts the API and the website, on one server or two. | Nothing; it reads the DuckDB files |

The guides share one layout: what you need first, the choices, what you end up with, the steps with a check and a summary of the commands, other options, Windows, and troubleshooting. If you only want the commands, go to the `Summary` at the end of each build.

## How the Guides Depend on Each Other

```mermaid
flowchart LR
    A["1. MeSH"] -->|neoplasms.txt| B["2. PubMed"]
    A -->|mesh.duckdb| D["7. Website"]
    B -->|pubmed.duckdb| D
    C["3. RePORTER"] -->|reporter.duckdb| D
    E["4. ClinicalTrials.gov"] -->|clinicaltrials.duckdb| D
    F["5. Drug Approvals"] -->|drugsfda.duckdb and chembl.duckdb| D
    A -->|neoplasms.txt| G["6. PubTator3"]
    G -->|pubtator3.duckdb| D
```

- **PubMed needs MeSH.** The PubMed build reads `neoplasms.txt` to decide which papers go into the graph.
- **RePORTER needs nothing.** You can do it at any point before the website.
- **ClinicalTrials.gov needs nothing.** You can do it at any point before the website, or skip it: only the trial charts are missing then.
- **Drug approvals need nothing.** You can do that guide at any point before the website, or skip it: only the Approved Drugs tab, and the approvals on the Timeline and Genes tabs, are missing then.
- **PubTator3 needs MeSH.** Its build reads `neoplasms.txt` to decide which relations to keep. You can do it at any point after MeSH and before the website.
- **The website needs the MeSH, PubMed, RePORTER, and PubTator3 databases,** the ClinicalTrials.gov one for its trial charts, and the two drug ones for its drug approvals. [`website/README.md`](../../website/README.md#files-the-website-uses) says which files it uses, which it ignores, and what happens when a database is missing.

## Which Builds Go Together

Any PubMed build works with any RePORTER build. The website has a config file for each pair in [`website/backend/examples/`](../../website/backend/examples/), all with the 2026 MeSH data. Each uses the trials build of the same kind as its RePORTER one: quick with quick, and full with full. The drug databases and PubTator3 have one build each, which every file uses. You copy the one for your builds and don't edit it (see [Configuring the API](website.md#configuring-the-api)).

| File | PubMed | RePORTER | Good For |
|---|---|---|---|
| `2026-pubmed-quick-reporter-quick.toml` | Quick Build | Quick Build | Trying everything out in minutes. |
| `2026-pubmed-quick-reporter-full.toml` | Quick Build | Full Build | NIH dollars for every year, without the hours the PubMed sample takes. |
| `2026-pubmed-10-reporter-quick.toml` | 10% Sample | Quick Build | Fuller paper counts, with one year of NIH dollars. |
| `2026-pubmed-10-reporter-full.toml` | 10% Sample | Full Build | Charts close to what the full data would show. |
