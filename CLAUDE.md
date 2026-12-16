# CLAUDE.md

Guidance for Claude when working in this repository. The layout and
getting-started commands are in `README.md`; each package has its own
README.

## Working with Jeff

- **No code until Jeff says go.** Discuss the plan first: what will
  change, where, and why. Write or change code only after an explicit
  "go". Reading code, running existing scripts and tests, and answering
  questions do not need one.
- **Jeff reviews and merges every PR himself.** Never merge or approve.
  Keep one goal per PR.
- **Ask before choices that change the goal**, such as a new
  dependency, a new package, a database or a file format. Recommend
  one option and say why.

## Target Platforms

- **Jeff's Mac:** Intel, macOS 10.15, Python 3.13, `uv`, and git older
  than 2.23. In instructions for him, use `git checkout -- <file>`, not
  `git restore`, and `git checkout <branch>`, not `git switch`.
- **Windows** may be used to deploy later. Write tooling in Python, not
  shell scripts; use `pathlib` for paths; find external tools with
  `shutil.which` (it handles `.bat` and `.exe`) and run them without a
  shell.
- **Every dependency must have wheels** for macOS 10.15 x86_64 on
  Python 3.12 and 3.13. Check `uv.lock` before adding one. `pyarrow` was
  dropped for this reason (#7).
- CI runs on Linux with Python 3.12 and 3.13.

## Code Conventions

- `uv` workspace: members are `libs/*`, `sources/*`, `graph` and `webapp`. Each
  package uses a `src/` layout with a flat `ckg_` name, and keeps tests
  in `tests/`, mirroring `src/`.
- Indent with **tabs**. Lint with `uv run ruff check` (line length 100,
  rules E, W, F, B).
- **Scripts take every input and output path as an argument.** Nothing
  hardcodes the `data/` layout; `data/` is git-ignored.
- **Keep native IDs** (PMID, MeSH UI, grant ID, DOI, ...). Never invent
  a private ID scheme.
- **Write outputs atomically:** write to a temporary file and move it
  into place, so a reader never sees a half-written file.
- Scripts exit with `sys.exit(f"Error: {error}")` for expected errors,
  draw `tqdm` progress bars that `--no-progress` turns off, and print a
  one-line summary at the end. Library functions take a `progress`
  argument and report nothing by default.
- Bump `SCHEMA_VERSION` when a database table or column changes, and
  `MAPPING_VERSION` (`ckg_pubmed`) when the RDF for the same record
  changes.
- Do not edit generated files, such as
  `sources/pubmed/src/ckg_pubmed/models/pubmed_250101.py`; regenerate
  them.

## Tests

```bash
uv run pytest                    # everything; network tests are skipped
uv run pytest sources/pubmed     # one package
uv run pytest -m network         # tests that need the internet
uv run ruff check
```

Mark tests that need the internet with `@pytest.mark.network`.

## Documentation

- **Use title case for every section title and every table column
  title** in README files, for example `## Preparing the Data for the
  Webapp` and `| Option | Default | Meaning |`.
- Each package README covers, in this order where it applies: an
  overview, a quick start, the layout, the concepts it relies on, one
  section per script (what it does, an options table, examples), the
  outputs, using the package from Python, how its data reaches the
  webapp, the databases, keeping data up to date, troubleshooting, and
  development.
- Run every command and code example before documenting it, and say in
  the PR which ones could not be run.
- Keep the README in step with the code in the same PR.

## Pull Requests

- Branch from the latest `main`. `main` is protected; PRs are
  squash-merged once CI (`ci-passed`: lint, plus tests on Python 3.12 and
  3.13 for every affected package) is green.
- Title in the imperative, saying what the change adds or fixes, for
  example "Add make_db.py: a DuckDB database from the PubMed build".
- The description says what changed, what was checked and how, and
  what the reviewer should decide.

## Data Stores

- **DuckDB** files are the webapp's stores, one per source, built by
  each source's `make_db.py` and listed in `webapp/webapp.toml`.
- **Apache Jena Fuseki (TDB2)** holds the RDF graph, loaded and served
  by the `graph/` package's scripts from `graph/graph.toml`. Each source
  loads into its own named graph (PubMed: `urn:ckg:graph:pubmed`), so
  sources can share a database or use separate ones. Jeff's Mac runs Jena
  and Fuseki 4.10.0 on Java 16 (Jena 5 needs Java 17, Jena 6 Java 21,
  and he keeps his Java); code must work with Jena 4.10, 5 and 6.
