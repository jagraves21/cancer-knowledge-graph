# Running Everything Locally

These guides take you from a fresh clone to the website running on your machine, reading MeSH and PubMed databases you built yourself. Do them in order: each step uses files the one before it made.

Every command runs from the repository root, and everything the guides download or build goes under `data/`, which git ignores.

## Dependencies

Install everything here before starting the guides. Python packages come from `uv sync --all-packages`, as in [Setup](../../README.md#setup) in the top-level README, so only software outside Python is listed.

| Software | Version | Needed For | Get It |
|---|---|---|---|
| Python | 3.12 or Later | Every Step | [python.org](https://www.python.org/downloads/) |
| uv | Any Recent | Every Step | [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) |
| Java | 11 or Later (17 for Jena 5) | Jena and Fuseki | Any JDK, such as [Adoptium](https://adoptium.net/) |
| Apache Jena | 4.10.0 | Loading the RDF (`tdb2.tdbloader`), Step 2 | [archive.apache.org](https://archive.apache.org/dist/jena/binaries/) (`apache-jena-4.10.0`) |
| Apache Jena Fuseki | 4.10.0 | Serving the RDF (`fuseki-server`), Step 2 | [archive.apache.org](https://archive.apache.org/dist/jena/binaries/) (`apache-jena-fuseki-4.10.0`) |

See [Installing the Dependencies](dependencies.md) for help with macOS, Linux, and Windows.

## The Steps

| Step | Guide | What It Does | What It Makes |
|---|---|---|---|
| 1 | [Setting Up MeSH](mesh.md) | Downloads the 2026 MeSH descriptors and builds the cancer filter file and the MeSH database. Takes a few minutes. | `data/mesh/build2026/neoplasms.txt` and `data/mesh/build2026/mesh.duckdb` |
| 2 | [Setting Up PubMed](pubmed.md) | Builds the PubMed database and the cancer papers as RDF, loads the RDF into Jena, and starts Fuseki. Has a quick build of a few minutes and a 10% sample that takes hours. | `data/pubmed/build2026-quick/` or `data/pubmed/build2026-10/`, each with `pubmed.duckdb` and a Jena database |
| 3 | [Running the Website](website.md) | Starts the API and the website, on one server or two. | Nothing; it reads the two DuckDB files |

## How the Steps Depend on Each Other

```mermaid
flowchart LR
    A["1. MeSH"] -->|neoplasms.txt| B["2. PubMed"]
    A -->|mesh.duckdb| C["3. Website"]
    B -->|pubmed.duckdb| C
```

- **PubMed needs MeSH.** The PubMed build reads `neoplasms.txt` to decide which papers go into the RDF, so do step 1 first.
- **The website needs both.** It reads `mesh.duckdb` for term names and the MeSH tree, and one `pubmed.duckdb` for the papers. Its example configs point at these paths, with one for each PubMed build.
- **The website does not need Jena or Fuseki yet.** No page uses the RDF so far, so for the website alone you can skip the Jena and Fuseki steps of step 2.
- **The quick build is enough to try the website.** It makes the same files as the 10% sample, only fewer papers, so the charts are sparse but everything works.

## Other Sources

These guides build sources the website can do without for now. Each needs nothing from the steps above, and nothing outside Python. The API reads RePORTER for NIH's dollars, but no page shows them yet.

| Guide | What It Does | What It Makes |
|---|---|---|
| [Setting Up RePORTER](reporter.md) | Builds NIH's funded projects and the papers that list them. Has a quick build of under a minute and a full build that takes about 10 minutes. | `data/reporter/build-quick/` or `data/reporter/build/`, each with `reporter.duckdb` |
