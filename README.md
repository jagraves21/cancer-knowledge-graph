# CKG: Cancer Knowledge Graph

The purpose of this project is to understand the economics of cancer
research: how research funding turns into papers, clinical trials and
approved drugs. It does this by bringing together publicly available
data sources, such as PubMed and MeSH, and exploring them through a
website.

**Contents**

1. [Philosophy](#philosophy)
2. [Data Source Packages](#data-source-packages)
3. [Project Tree](#project-tree)
4. [The Webapp](#the-webapp)
5. [Running the Website](#running-the-website)
6. [Development](#development)
7. [License](#license)

## Philosophy

- **One package per data source.** Each data source has its own
  package in `sources/`. No source depends on another: each one can be
  downloaded, prepared and used on its own.
- **Native IDs.** Each source keeps the IDs its publisher uses, such as
  PMIDs, MeSH descriptor UIs, grant IDs and DOIs. Nothing is mapped to
  a custom ID scheme. Sources connect where they already share an ID:
  a PubMed article lists the MeSH descriptor UIs it is indexed with, so
  PubMed and MeSH data join on those UIs without either knowing about
  the other.
- **Shared code lives in `libs/`.** Code that is not about one source,
  such as HTTP, XML parsing, downloads and local mirrors, goes in a
  package under `libs/`, which any source may use.
- **The webapp knows nothing about the sources.** It reads prepared
  data from databases and files, never from the source packages (see
  [The Webapp](#the-webapp)).

## Data Source Packages

Every package in `sources/` provides the same four things for its data
source:

1. **Access.** Ways to download the data, or a sample of it, from the
   publisher, and to keep a local copy up to date.
2. **Preparation.** Turning the raw data into the forms the project
   uses: a database file, RDF, flat files, or whatever the data needs.
3. **A Python API** for working with the data from code.
4. **Scripts** that wrap the API, so the common steps are one command
   each.

| Source | Package | What It Holds |
|---|---|---|
| [PubMed](sources/pubmed/README.md) | `ckg_pubmed` | Biomedical papers: titles, journals, authors, MeSH indexing, grants. |
| [MeSH](sources/mesh/README.md) | `ckg_mesh` | NLM's Medical Subject Headings: descriptor names and the subject tree. |

## Project Tree

```text
cancer-knowledge-graph/
├── README.md
├── CLAUDE.md              # conventions for working in this repository
├── LICENSE
├── pyproject.toml         # uv workspace root: members, dev tools, pytest and ruff config
├── uv.lock
├── libs/                  # shared, source-agnostic code
│   ├── ckg_utils/         # HTTP, XML and XML views, downloads, local mirrors
│   └── ckg_dtd/           # DTD model and parser, DTD-to-views code generator
├── sources/               # one package per data source
│   ├── pubmed/            # PubMed: downloads, sampling, parsing, builds, database
│   └── mesh/              # MeSH: descriptor downloads, tree expansion, database
├── webapp/                # the API and the website
│   ├── src/ckg_webapp/    # FastAPI app: API routes, services, data stores
│   ├── frontend/          # the website: plain HTML, CSS and JavaScript
│   └── webapp.example.toml
└── data/                  # git-ignored; downloads and prepared data
```

This is a [uv](https://docs.astral.sh/uv/) workspace. Every package
uses a `src/` layout with a flat `ckg_` package name, and keeps its
tests in `tests/`, mirroring `src/`. Each package has its own README.

## The Webapp

The data is explored through the website in `webapp/`, which is built
in layers that each know as little as possible:

```mermaid
flowchart LR
    A["Source packages<br/>(sources/)"] -->|prepare| B["Databases and files"]
    C["webapp.toml"] -.->|where the data lives| D["Backend API<br/>(FastAPI)"]
    B --> D
    D -->|JSON| E["Website<br/>(browser)"]
```

- **The website** gets all its data from the backend API. It knows
  nothing about the data sources or how the data is stored.
- **The backend API** reads databases and files. It knows how to query
  them, but nothing about the packages in `sources/`: it never imports
  them, and it never downloads or builds data.
- **The source packages** prepare the data. Their scripts write it out
  as databases or files, which are then loaded where the API can reach
  them.
- **The config** (`webapp/webapp.toml`) tells the API where each
  database or file lives. Pointing the API at new data is a config
  change, not a code change.

## Running the Website

TBD.

## Development

Install every package and the development tools into `.venv`:

```bash
uv sync --all-packages
```

Run the tests and the linter:

```bash
uv run pytest                    # every package; tests that need the internet are skipped
uv run pytest sources/pubmed     # one package
uv run pytest -m network         # only the tests that need the internet
uv run ruff check
```

- **CI** runs the linter, and the tests on Python 3.12 and 3.13 for
  every package a change affects, on each pull request.
- **Pull requests.** `main` is protected: changes land through pull
  requests, squash-merged once CI passes.
- **Conventions** for code, tests, documentation and platforms are in
  [`CLAUDE.md`](CLAUDE.md).

## License

MIT. See [`LICENSE`](LICENSE).
