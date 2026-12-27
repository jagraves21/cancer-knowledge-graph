# CKG: Cancer Knowledge Graph

The purpose of this project is to understand the economics of cancer research: how research funding turns into papers, clinical trials, and approved drugs. It does this by bringing together publicly available data sources, such as PubMed and MeSH, and exploring them through a website.

## Philosophy

- **One package per data source.** Each data source has its own package in `sources/`. No source depends on another: each one can be downloaded, prepared, and used on its own.
- **Native IDs.** Each source keeps the IDs its publisher uses, such as PMIDs, MeSH descriptor UIs, grant IDs, and DOIs. Nothing is mapped to a custom ID scheme. Sources connect where they already share an ID: a PubMed article lists the MeSH descriptor UIs it is indexed with, so PubMed and MeSH data join on those UIs without either knowing about the other.
- **Shared code lives in `libs/`.** Code that is not about one source, such as HTTP, XML parsing, downloads, and local mirrors, goes in a package under `libs/`, which any source may use.
- **The webapp knows nothing about the sources.** It reads prepared data from databases and files, never from the source packages (see [The Webapp](#the-webapp)).

## Data Source Packages

Every package in `sources/` provides the same four things for its data source:

1. **Access.** Ways to download the data, or a sample of it, from the publisher, and to keep a local copy up to date.
2. **Preparation.** Turning the raw data into the forms the project uses: a database file, RDF, flat files, or whatever the data needs.
3. **A Python API** for working with the data from code.
4. **Scripts** that wrap the API, so the common steps are one command each.

| Source | Package | What It Holds |
|---|---|---|
| [PubMed](sources/pubmed/) | `ckg_pubmed` | Biomedical papers: titles, journals, authors, MeSH indexing, grants. |
| [MeSH](sources/mesh/) | `ckg_mesh` | NLM's Medical Subject Headings: descriptor names and the subject tree. |
| [NIH RePORTER](sources/reporter/) | `ckg_reporter` | NIH-funded projects by fiscal year: costs, institutes, and organizations, and the papers, clinical studies, and patents that go with each project. |
| [ClinicalTrials.gov](sources/clinicaltrials/) | `ckg_clinicaltrials` | Registered clinical trials: phases, status, conditions, treatments, sponsors, papers, and results. |
| [Drugs@FDA](sources/drugsfda/) | `ckg_drugsfda` | The FDA's drug approvals: applications, products and their active ingredients, and the date of each approval. |
| [ChEMBL](sources/chembl/) | `ckg_chembl` | Approved drugs, every name they go by, the diseases they are approved for, as MeSH terms, and the genes they act on. |
| [PubTator3](sources/pubtator3/) | `ckg_pubtator3` | Genes, drugs, and mutations tied to diseases in PubMed abstracts, found by NCBI's text mining. |

## Project Tree

```text
cancer-knowledge-graph/
├── README.md
├── LICENSE
├── docs/                 # documentation
│   └── local-setup/       # guides: build the databases and run the website locally
├── pyproject.toml         # uv workspace root: members, dev tools, pytest, and ruff config
├── uv.lock
├── libs/                  # shared, source-agnostic code
│   ├── ckg_utils/         # HTTP, XML and XML views, downloads, local mirrors, sampling
│   ├── ckg_dtd/           # DTD model and parser, DTD-to-views code generator
│   └── ckg_duckdb/        # Parquet files, such as a source's build, into a DuckDB file
├── sources/               # one package per data source
│   ├── pubmed/            # PubMed: downloads, sampling, parsing, builds
│   ├── mesh/              # MeSH: descriptor downloads, tree expansion, builds
│   ├── reporter/          # NIH RePORTER: ExPORTER downloads, sampling by project, builds
│   ├── clinicaltrials/    # ClinicalTrials.gov: downloads, sampling by trial, builds
│   ├── drugsfda/          # Drugs@FDA: downloads, builds
│   ├── chembl/            # ChEMBL: approved drugs, their diseases, and their targets, builds
│   └── pubtator3/         # PubTator3: genes and drugs tied to diseases, downloads, builds
├── website/               # the API and the website
│   ├── backend/           # ckg_webapp: the FastAPI app (API routes, services, data stores)
│   │   └── examples/      # webapp configs for the builds in docs/local-setup/
│   └── frontend/          # the website: plain HTML, CSS, and JavaScript
│       └── examples/      # website configs for one server or two
└── data/                  # git-ignored; downloads and prepared data
```

This is a [uv](https://docs.astral.sh/uv/) workspace. Every package uses a `src/` layout with a flat `ckg_` package name, and keeps its tests in `tests/`, mirroring `src/`. Each package has its own README.

## The Webapp

The data is explored through the website in `website/`, which is built in layers that each know as little as possible:

```mermaid
flowchart LR
    A["Source packages<br/>(sources/)"] -->|prepare| B["Files, loaded<br/>into databases"]
    C["webapp.toml"] -.->|where the data lives| D["Backend API<br/>(FastAPI)"]
    B --> D
    D -->|JSON| E["Website<br/>(browser)"]
```

- **The website** gets all its data from the backend API. It knows nothing about the data sources or how the data is stored.
- **The backend API** reads databases and files. It knows how to query them, but nothing about the packages in `sources/`: it never imports them, and it never downloads or builds data.
- **The source packages** prepare the data. Their scripts write it out as files, such as Parquet and RDF, which are then loaded into databases the API can reach.
- **The config** (a TOML file, `website/backend/webapp.toml`, copied from `website/backend/examples/`) tells the API where each database or file lives. Pointing the API at new data is a config change, not a code change.

## Running the Website

### Setup

You need **Python 3.12** or later and **[uv](https://docs.astral.sh/uv/)**. Clone the repository and install it:

```bash
git clone https://github.com/jagraves21/cancer-knowledge-graph.git
cd cancer-knowledge-graph
uv sync --all-packages
```

`uv sync --all-packages` creates `.venv/` with every package in this repository, installed in editable mode, plus the development tools (pytest, pytest-xdist, and ruff). Run any script or Python file through it with `uv run`, for example `uv run sources/pubmed/scripts/fetch.py --help`.

### Building the Data and Starting the Website

The guides in [`docs/local-setup/`](docs/local-setup/) build every database on your machine and then start the website. [The overview](docs/local-setup/README.md) explains how the steps depend on each other. In order:

1. [Setting Up MeSH](docs/local-setup/mesh.md): the MeSH database and the cancer filter file.
2. [Setting Up PubMed](docs/local-setup/pubmed.md): the PubMed database and the RDF in Jena and Fuseki, as a quick build or a 10% sample.
3. [Setting Up PubTator3](docs/local-setup/pubtator3.md): the genes, drugs, and mutations that PubMed abstracts tie to cancers. The website needs it for its Genes tab.
4. [Setting Up RePORTER](docs/local-setup/reporter.md): the database of NIH's funded projects, as a quick build or a full build.
5. [Setting Up ClinicalTrials.gov](docs/local-setup/clinicaltrials.md): the database of clinical trials, as a quick build or a full build. Optional: without it, only the website's trial charts are missing.
6. [Setting Up Drug Approvals](docs/local-setup/drugs.md): the FDA's drug approvals and, from ChEMBL, the diseases each drug treats and the genes it acts on. Optional: without it, only the website's Approved Drugs tab and its other drug approvals are missing.
7. [Running the Website](docs/local-setup/website.md): the API and the website, on one server or two.

To see it working first, the overview's [Quick Start](docs/local-setup/README.md#quick-start) has every command for a small version. [The website's README](website/README.md) says what each page shows, and which of the files you build it uses.

## Development

### Requirements

- Code written in **Python 3.12** or later.
- **[uv](https://docs.astral.sh/uv/)** for installing packages and running tests and scripts.
- The repository set up as in [Setup](#setup).

### Tests and Linting

```bash
uv run pytest                    # every package, one test at a time
uv run pytest -n auto            # every package, on all of your cores
uv run pytest sources/pubmed     # one package
uv run pytest -m network         # only the tests that need the internet
uv run ruff check                # lint
```

Tests that need the internet are marked `@pytest.mark.network` and are skipped by default, so the normal run works offline.

### Adding a Data Source

1. Create `sources/<name>/` with a `pyproject.toml`, the code in `src/ckg_<name>/`, tests in `tests/ckg_<name>/` (mirroring `src/`), command-line scripts in `scripts/`, and a `README.md`. Copy the layout of `sources/mesh/`, the smallest existing source.
2. Depend on `libs/` packages as needed, never on another source.
3. Keep the publisher's IDs as they are.
4. Run `uv sync --all-packages`. Every folder under `sources/` is a workspace member, so the new package is picked up automatically, by CI as well.

Code that more than one source could use belongs in a package under `libs/` instead.

### Code Style

- Indent with tabs; `uv run ruff check` must pass.
- Scripts take every input and output path as an argument. Nothing assumes a fixed `data/` layout.
- Write output files atomically: write to a temporary file and move it into place, so a reader never sees a half-written file.

### Contributing

Work on a branch and open a pull request against `main`. CI runs the linter and the tests, on Python 3.12 and 3.13, for every package the change affects (a change to documentation alone runs neither); a pull request is merged once CI passes. Keep a package's README up to date with its code in the same pull request.

## License

The CKG project is released under the [MIT License](LICENSE).
