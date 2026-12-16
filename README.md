# cancer-knowledge-graph
Understanding the economics of cancer research: tracking how funding turns into papers, clinical trials, and approved drugs.

## Layout

This is a [uv](https://docs.astral.sh/uv/) workspace. Each data source is an
independent package under `sources/`; shared, source-agnostic code lives
under `libs/`; `graph/` loads the sources' RDF into a graph database;
`webapp/` reads the databases the sources build and serves the API and
the website.

```text
cancer-knowledge-graph/
├── pyproject.toml      # workspace root: members, dev tools, pytest and ruff config
├── uv.lock
├── libs/
│   ├── ckg_utils/      # HTTP, XML and XML views, downloads, local mirrors
│   └── ckg_dtd/        # DTD model and parser, DTD-to-views code generator
├── sources/
│   ├── pubmed/         # PubMed: models, parsing, helpers, downloads, builds
│   └── mesh/           # MeSH: descriptor downloads, tree expansion into filter files
├── graph/              # loads the sources' RDF into Jena TDB2 named graphs; serves it with Fuseki
├── webapp/             # links the sources' databases; FastAPI API and the website
└── data/               # gitignored; data/<source>/raw and data/<source>/output
```

Every package uses a `src/` layout with a flat `ckg_` package name, and keeps
its tests in `tests/`, mirroring `src/`. Scripts take every input and output
path as an argument; nothing hardcodes the `data/` layout.

## Getting started

```bash
uv sync --all-packages   # create .venv with every package and the dev tools
uv run pytest            # all tests (network tests are skipped by default)
uv run ruff check        # lint
```

`main` is protected: changes land through pull requests, squash-merged once CI
(lint, plus tests on Python 3.12 and 3.13) passes.
